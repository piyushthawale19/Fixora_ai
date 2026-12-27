from datetime import date, datetime, timezone
from typing import Any, Dict, List

from langsmith import traceable
from sqlalchemy.orm import Session

from app.agents.state import FixoraAgentState
from app.db.models import WaitingList
from app.schemas.agents import AgentDecisionOutput
from app.schemas.operations import STANDARD_SLOTS
from app.services.scheduling import (
    find_compatible_technician_for_slot,
    get_available_slots_for_date,
    is_slot_available,
)


@traceable(name="decision_agent_node", tags=["decision-agent"])
def run_decision_agent(state: FixoraAgentState, db: Session) -> Dict[str, Any]:
    """
    Agent 3: Decision Agent.
    Uses deterministic business rules + real database availability checks so an LLM
    can never override technician capacity, slot constraints, or safety escalations.
    """
    now_iso = datetime.now(timezone.utc).isoformat()
    trace = list(state.get("execution_trace") or [])
    outcome = state.get("calling_outcome", "")
    extracted = state.get("extracted_details") or {}
    rag = state.get("rag_result")
    transcript = list(state.get("transcript_messages") or [])

    service_date = date.fromisoformat(state["service_date"])
    appliance = extracted.get("appliance") or state["appliance"]
    service_area = state["service_area"]
    visit_id = state["visit_id"]
    existing_slot = state["existing_slot_id"]
    existing_tech_id = state.get("assigned_technician_id")

    decision_obj: AgentDecisionOutput
    reply = state.get("agent_reply", "")

    # 1. Urgent safety issue (Test Case 6) — highest priority override
    if extracted.get("urgency") == "urgent":
        reply = (
            "SAFETY ALERT: Please stop using the appliance immediately, switch off the main power supply "
            "if safe to do so, and move away if there is smoke or fire. Contact local emergency services "
            "if there is immediate danger. I have escalated your case to a human specialist right now."
        )
        decision_obj = AgentDecisionOutput(
            decision="human_handoff",
            reason="Customer reported a burning smell or electrical/fire hazard, requiring urgent human safety review.",
            priority="urgent",
            human_handoff_required=True,
        )

    # 2. RAG escalation for exact repair cost / unsupported question (Test Case 7)
    elif rag and rag.get("escalate_to_human"):
        reply = rag.get("answer") or (
            "A human coordinator will review your question and confirm the exact repair details."
        )
        decision_obj = AgentDecisionOutput(
            decision="human_handoff",
            reason=rag.get("escalation_reason")
            or "RAG knowledge base could not verify an exact answer; escalated to human coordinator.",
            priority="high",
            human_handoff_required=True,
        )

    # 3. Cancelled visit -> release slot and check waiting list opportunity
    elif outcome == "cancelled":
        matching_wait = (
            db.query(WaitingList)
            .filter(
                WaitingList.status == "waiting",
                WaitingList.service_area == service_area,
                WaitingList.appliance == appliance,
            )
            .first()
        )
        note = (
            f" Released slot {existing_slot} can be allocated to waiting-list customer #{matching_wait.id}."
            if matching_wait
            else ""
        )
        reply = f"Your appointment for {existing_slot} has been cancelled and the slot has been released."
        decision_obj = AgentDecisionOutput(
            decision="cancel_and_release_slot",
            reason=f"Customer pressed 2 / requested cancellation; slot {existing_slot} released.{note}",
            priority="normal",
            human_handoff_required=False,
            allocated_waiting_list_id=matching_wait.id if matching_wait else None,
        )

    # 4. Ambiguous preferred time or unclear details (Test Case 4)
    elif extracted.get("intent") == "clarification_needed" or (
        outcome != "reschedule_requested" and not extracted.get("is_clear", True)
    ):
        missing = extracted.get("missing_fields") or ["preferred_time_slot"]
        available = get_available_slots_for_date(
            db, service_date=service_date, appliance=appliance, service_area=service_area
        )
        alt_slots = sorted({opt["slot_id"] for opt in available})
        reply = (
            "Could you please confirm a specific 2-hour window from our operating slots "
            "(10:00-12:00, 12:00-14:00, 14:00-16:00, or 16:00-18:00)? "
            "I am also flagging this for a human coordinator to follow up if the time remains unclear."
        )
        decision_obj = AgentDecisionOutput(
            decision="human_handoff",
            reason=f"Ambiguous or missing details ({', '.join(missing)}); refused to invent a slot and escalated to human review.",
            priority="normal",
            human_handoff_required=True,
            recommended_slots=alt_slots,
        )

    # 5. Reschedule requested (including Test Case 3 override & Test Case 5 full-slot check)
    elif outcome == "reschedule_requested" or extracted.get("intent") == "reschedule":
        requested_slot = extracted.get("preferred_time_slot")
        if not requested_slot or requested_slot not in STANDARD_SLOTS:
            available = get_available_slots_for_date(
                db, service_date=service_date, appliance=appliance, service_area=service_area
            )
            alt_slots = sorted({opt["slot_id"] for opt in available})
            reply = (
                "We have released your original slot and marked your visit for rescheduling. "
                f"Available slots in {service_area}: {', '.join(alt_slots) if alt_slots else 'none remaining — escalating to human review'}."
            )
            decision_obj = AgentDecisionOutput(
                decision="offer_alternative_slots" if alt_slots else "human_handoff",
                reason="Customer requested reschedule without specifying an open standard slot; old slot released and alternatives offered.",
                priority="normal",
                human_handoff_required=not bool(alt_slots),
                recommended_slots=alt_slots,
            )
        else:
            # Check real DB availability for compatible technician in requested_slot
            compat_tech = find_compatible_technician_for_slot(
                db,
                service_date=service_date,
                slot_id=requested_slot,
                appliance=appliance,
                service_area=service_area,
                exclude_visit_id=visit_id,
            )
            if compat_tech is None:
                # Test Case 5: Requested slot is already full!
                available = get_available_slots_for_date(
                    db, service_date=service_date, appliance=appliance, service_area=service_area
                )
                alt_slots = sorted({opt["slot_id"] for opt in available})
                if alt_slots:
                    reply = (
                        f"The requested slot {requested_slot} in {service_area} is already full. "
                        f"Available alternative slots are: {', '.join(alt_slots)}. "
                        "Your visit will remain pending until you select an available slot."
                    )
                else:
                    reply = (
                        f"The requested slot {requested_slot} in {service_area} is full and no automatic "
                        "alternatives are open. I am escalating to a human coordinator."
                    )
                decision_obj = AgentDecisionOutput(
                    decision="offer_alternative_slots" if alt_slots else "human_handoff",
                    reason=(
                        f"Requested slot {requested_slot} is already fully booked in {service_area}; "
                        "prevented double-booking and suggested available alternatives."
                    ),
                    priority="normal",
                    human_handoff_required=not bool(alt_slots),
                    recommended_slots=alt_slots,
                )
            else:
                reply = (
                    f"Your visit has been rescheduled to {requested_slot} on {service_date} "
                    f"with technician {compat_tech.name}. Your previous slot ({existing_slot}) has been released."
                )
                decision_obj = AgentDecisionOutput(
                    decision="reschedule_slot",
                    reason=f"Assigned compatible technician {compat_tech.name} in available slot {requested_slot} and released {existing_slot}.",
                    priority="normal",
                    human_handoff_required=False,
                    recommended_slots=[requested_slot],
                )

    # 6. Confirmed visit (with optional RAG informative answer if customer asked e.g. operating hours)
    else:
        slot_ok = (
            existing_tech_id is not None
            and is_slot_available(
                db,
                technician_id=existing_tech_id,
                service_date=service_date,
                slot_id=existing_slot,
                exclude_visit_id=visit_id,
            )
        )
        if not slot_ok:
            compat_tech = find_compatible_technician_for_slot(
                db,
                service_date=service_date,
                slot_id=existing_slot,
                appliance=appliance,
                service_area=service_area,
                exclude_visit_id=visit_id,
            )
            if compat_tech is None:
                available = get_available_slots_for_date(
                    db, service_date=service_date, appliance=appliance, service_area=service_area
                )
                alt_slots = sorted({opt["slot_id"] for opt in available})
                reply = (
                    f"Slot {existing_slot} is currently unavailable. Available slots: {', '.join(alt_slots)}."
                )
                decision_obj = AgentDecisionOutput(
                    decision="offer_alternative_slots",
                    reason="Original technician slot had a conflict; offered available alternatives.",
                    priority="high",
                    human_handoff_required=not bool(alt_slots),
                    recommended_slots=alt_slots,
                )
            else:
                reply = f"Appointment confirmed for {existing_slot} on {service_date} with {compat_tech.name}."
                decision_obj = AgentDecisionOutput(
                    decision="retain_appointment",
                    reason=f"Confirmed visit and assigned available compatible technician {compat_tech.name}.",
                    priority="normal",
                    human_handoff_required=False,
                )
        else:
            extra_rag = f" {rag['answer']}" if (rag and rag.get("answered")) else ""
            reply = f"Thank you! Tomorrow's visit for {appliance} ({existing_slot}) is confirmed.{extra_rag}"
            decision_obj = AgentDecisionOutput(
                decision="retain_appointment",
                reason="Customer confirmed appointment and provided valid appliance, landmark, and time details.",
                priority="normal",
                human_handoff_required=False,
            )

    if reply and (not transcript or transcript[-1].get("text") != reply):
        transcript.append({"role": "agent", "text": reply, "timestamp": now_iso})

    trace.append(
        {
            "agent": "decision_agent",
            "decision": decision_obj.decision,
            "priority": decision_obj.priority,
            "human_handoff_required": decision_obj.human_handoff_required,
            "timestamp": now_iso,
        }
    )

    return {
        "agent_reply": reply,
        "transcript_messages": transcript,
        "decision": decision_obj.model_dump(),
        "execution_trace": trace,
    }
