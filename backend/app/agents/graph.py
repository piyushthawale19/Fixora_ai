from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional
import uuid

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from langsmith import traceable
from sqlalchemy.orm import Session

from app.agents.calling_agent import run_calling_agent
from app.agents.decision_agent import run_decision_agent
from app.agents.detail_agent import run_detail_agent
from app.agents.llm_provider import configure_langsmith_env
from app.agents.rag_node import run_rag_lookup
from app.agents.state import FixoraAgentState
from app.core.config import get_settings
from app.db.models import BookingEvent, CallResponse, Customer, HumanHandoff, Visit
from app.db.mongo import mongo_store
from app.services.scheduling import (
    SlotConflictError,
    assign_technician_slot,
    find_compatible_technician_for_slot,
    release_visit_slot,
)

# Shared in-process LangGraph checkpointer supporting interrupt / resume for human handoffs
_CHECKPOINTER = MemorySaver()


def _save_mongo_records(
    visit: Visit,
    state: FixoraAgentState,
    decision: Dict[str, Any],
) -> Optional[str]:
    now = datetime.now(timezone.utc)
    t_res = mongo_store.call_transcripts.insert_one(
        {
            "visit_id": visit.id,
            "customer_id": visit.customer_id,
            "thread_id": state.get("thread_id"),
            "language": (state.get("extracted_details") or {}).get("language")
            or state.get("customer_language"),
            "messages": state.get("transcript_messages") or [],
            "calling_outcome": state.get("calling_outcome"),
            "created_at": now,
        }
    )
    transcript_id = str(t_res.inserted_id)

    if state.get("extracted_details"):
        mongo_store.extracted_customer_details.insert_one(
            {
                "visit_id": visit.id,
                "customer_id": visit.customer_id,
                "thread_id": state.get("thread_id"),
                "original_text": state.get("customer_message") or "",
                "extracted_json": state["extracted_details"],
                "created_at": now,
            }
        )

    mongo_store.agent_decision_logs.insert_one(
        {
            "visit_id": visit.id,
            "customer_id": visit.customer_id,
            "thread_id": state.get("thread_id"),
            "agent_chain": [step.get("agent") for step in (state.get("execution_trace") or [])],
            "execution_trace": state.get("execution_trace") or [],
            "rag_result": state.get("rag_result"),
            "decision": decision.get("decision"),
            "reason": decision.get("reason"),
            "priority": decision.get("priority", "normal"),
            "human_handoff_required": bool(decision.get("human_handoff_required", False)),
            "handoff": {
                "required": bool(decision.get("human_handoff_required", False)),
                "status": "open" if decision.get("human_handoff_required") else "none",
            },
            "test_case_tag": state.get("test_case_tag"),
            "created_at": now,
        }
    )
    return transcript_id


def _build_graph(db: Session):
    """Build and compile the connected Fixora LangGraph StateGraph bound to the request DB session."""

    def load_booking(state: FixoraAgentState) -> Dict[str, Any]:
        visit = db.query(Visit).filter(Visit.id == state["visit_id"]).first()
        if visit is None:
            raise ValueError(f"Visit {state['visit_id']} not found")
        customer = visit.customer
        now_iso = datetime.now(timezone.utc).isoformat()
        trace = list(state.get("execution_trace") or [])
        trace.append({"agent": "load_booking", "visit_id": visit.id, "timestamp": now_iso})
        return {
            "customer_id": customer.id,
            "customer_name": customer.name,
            "customer_language": customer.language,
            "service_area": customer.service_area,
            "appliance": visit.appliance,
            "existing_problem": visit.problem,
            "existing_landmark": visit.address_landmark,
            "service_date": visit.service_date.isoformat(),
            "existing_slot_id": visit.slot_id,
            "existing_status": visit.status,
            "assigned_technician_id": visit.assigned_technician_id,
            "do_not_call": customer.do_not_call,
            "execution_trace": trace,
        }

    def calling_node(state: FixoraAgentState) -> Dict[str, Any]:
        return run_calling_agent(state)

    def save_call_response(state: FixoraAgentState) -> Dict[str, Any]:
        visit = db.query(Visit).filter(Visit.id == state["visit_id"]).first()
        if visit is None:
            return {}
        now = datetime.now(timezone.utc)
        outcome = state.get("calling_outcome", "")

        if outcome != "blocked_dnc":
            visit.call_attempts += 1
            visit.last_call_at = now
            db.commit()

        return {}

    def detail_node(state: FixoraAgentState) -> Dict[str, Any]:
        return run_detail_agent(state)

    def rag_node(state: FixoraAgentState) -> Dict[str, Any]:
        return run_rag_lookup(state, db)

    def decision_node(state: FixoraAgentState) -> Dict[str, Any]:
        return run_decision_agent(state, db)

    def non_detail_decision(state: FixoraAgentState) -> Dict[str, Any]:
        outcome = state.get("calling_outcome", "")
        if outcome == "wrong_key":
            decision = {
                "decision": "retry_dtmf",
                "reason": f"Invalid DTMF input '{state.get('keypad_input')}'; original booking retained and retry prompt issued.",
                "priority": "normal",
                "human_handoff_required": False,
            }
        elif outcome == "no_answer":
            decision = {
                "decision": "hold_for_retry",
                "reason": "Customer did not answer outbound call; original booking preserved for follow-up.",
                "priority": "normal",
                "human_handoff_required": False,
            }
        elif outcome in ("do_not_call", "blocked_dnc"):
            decision = {
                "decision": "suppress_future_calls",
                "reason": "Customer requested Do Not Call; opt-out saved and automated calls blocked.",
                "priority": "normal",
                "human_handoff_required": False,
            }
        else:
            decision = {
                "decision": "retain_appointment",
                "reason": "Processed non-detail call outcome.",
                "priority": "normal",
                "human_handoff_required": False,
            }
        return {"decision": decision}

    def human_handoff_interrupt(state: FixoraAgentState) -> Dict[str, Any]:
        """
        Creates a HumanHandoff record + CallResponse + MongoDB audit BEFORE invoking LangGraph interrupt()
        so the operational queue displays the escalated case immediately while the graph waits for resume.
        """
        visit = db.query(Visit).filter(Visit.id == state["visit_id"]).first()
        customer = db.query(Customer).filter(Customer.id == state["customer_id"]).first()
        decision = dict(state.get("decision") or {})
        extracted = state.get("extracted_details") or {}
        now = datetime.now(timezone.utc)

        if visit is not None:
            prev_status = visit.status
            visit.status = "human_handoff"
            if extracted.get("problem"):
                visit.problem = extracted["problem"]
            if extracted.get("address_landmark"):
                visit.address_landmark = extracted["address_landmark"]
            if customer is not None and extracted.get("language"):
                customer.language = extracted["language"]

            db.add(
                BookingEvent(
                    visit_id=visit.id,
                    event_type="human_handoff_created",
                    previous_status=prev_status,
                    new_status="human_handoff",
                    previous_slot_id=visit.slot_id,
                    new_slot_id=visit.slot_id,
                    technician_id=visit.assigned_technician_id,
                    actor="decision_agent",
                    reason=decision.get("reason"),
                )
            )

            handoff = HumanHandoff(
                visit_id=visit.id,
                customer_id=visit.customer_id,
                thread_id=state.get("thread_id"),
                priority=decision.get("priority", "high"),
                reason=decision.get("reason", "Escalated for human coordinator review."),
                safety_alert=(extracted.get("urgency") == "urgent"),
                status="open",
            )
            db.add(handoff)
            db.flush()

            transcript_id = _save_mongo_records(visit, state, decision)
            call_resp = CallResponse(
                visit_id=visit.id,
                customer_id=visit.customer_id,
                response_type="human_handoff",
                keypad_input=state.get("keypad_input"),
                response_text=state.get("customer_message"),
                call_status="escalated",
                agent_decision=decision.get("decision"),
                decision_reason=decision.get("reason"),
                handoff_required=True,
                mongo_transcript_id=transcript_id,
            )
            db.add(call_resp)
            db.commit()
            db.refresh(handoff)
            db.refresh(call_resp)

            handoff_id = handoff.id
            call_response_id = call_resp.id
        else:
            handoff_id = None
            call_response_id = None
            transcript_id = None

        # LangGraph native HITL interruption — pauses graph execution until Command(resume=...)
        human_resolution = interrupt(
            {
                "handoff_id": handoff_id,
                "visit_id": state["visit_id"],
                "reason": decision.get("reason"),
                "priority": decision.get("priority", "high"),
            }
        )

        trace = list(state.get("execution_trace") or [])
        trace.append(
            {
                "agent": "human_handoff_resumed",
                "resolution": human_resolution,
                "timestamp": now.isoformat(),
            }
        )
        return {
            "handoff_id": handoff_id,
            "call_response_id": call_response_id,
            "mongo_transcript_id": transcript_id,
            "human_resolution": human_resolution,
            "interrupted_for_human": False,
            "execution_trace": trace,
        }

    def schedule_update(state: FixoraAgentState) -> Dict[str, Any]:
        visit = db.query(Visit).filter(Visit.id == state["visit_id"]).first()
        customer = db.query(Customer).filter(Customer.id == state["customer_id"]).first()
        if visit is None or customer is None:
            return {}

        outcome = state.get("calling_outcome", "")
        extracted = state.get("extracted_details") or {}
        decision = dict(state.get("decision") or {})
        human_res = state.get("human_resolution")
        service_date = date.fromisoformat(state["service_date"])

        # Apply human resolution if graph resumed from interrupt
        if human_res:
            approved_status = human_res.get("approved_status", "confirmed")
            approved_slot = human_res.get("approved_slot_id") or visit.slot_id
            if approved_status == "cancelled":
                release_visit_slot(
                    db, visit, new_status="cancelled", actor="human_coordinator",
                    reason=human_res.get("resolution_notes", "Cancelled after human review"),
                )
            elif approved_status == "rescheduled":
                tech = find_compatible_technician_for_slot(
                    db,
                    service_date=service_date,
                    slot_id=approved_slot,
                    appliance=visit.appliance,
                    service_area=customer.service_area,
                    exclude_visit_id=visit.id,
                )
                if tech:
                    assign_technician_slot(
                        db,
                        visit=visit,
                        technician_id=tech.id,
                        service_date=service_date,
                        slot_id=approved_slot,
                        new_status="rescheduled",
                        actor="human_coordinator",
                        reason=human_res.get("resolution_notes", "Rescheduled after human review"),
                    )
            else:
                visit.status = "confirmed"
                db.commit()
            return {}

        # Update extracted problem/landmark/language cleanly
        if extracted.get("problem"):
            visit.problem = extracted["problem"]
        if extracted.get("address_landmark"):
            visit.address_landmark = extracted["address_landmark"]
        if extracted.get("language"):
            customer.language = extracted["language"]

        dec_name = decision.get("decision")

        if outcome == "do_not_call":
            customer.do_not_call = True
            visit.status = "do_not_call"
            db.add(
                BookingEvent(
                    visit_id=visit.id,
                    event_type="do_not_call_opt_out",
                    previous_status=state.get("existing_status"),
                    new_status="do_not_call",
                    previous_slot_id=visit.slot_id,
                    new_slot_id=visit.slot_id,
                    technician_id=visit.assigned_technician_id,
                    actor="calling_agent",
                    reason="Customer requested not to be called again",
                )
            )
            db.commit()
        elif outcome == "wrong_key":
            # Retain original booking & slot; record wrong_key attempt
            db.add(
                BookingEvent(
                    visit_id=visit.id,
                    event_type="wrong_key_retained",
                    previous_status=visit.status,
                    new_status=visit.status,
                    previous_slot_id=visit.slot_id,
                    new_slot_id=visit.slot_id,
                    technician_id=visit.assigned_technician_id,
                    actor="calling_agent",
                    reason=f"Invalid DTMF '{state.get('keypad_input')}'; booking retained",
                )
            )
            db.commit()
        elif outcome == "no_answer":
            prev = visit.status
            visit.status = "no_answer"
            db.add(
                BookingEvent(
                    visit_id=visit.id,
                    event_type="no_answer",
                    previous_status=prev,
                    new_status="no_answer",
                    previous_slot_id=visit.slot_id,
                    new_slot_id=visit.slot_id,
                    technician_id=visit.assigned_technician_id,
                    actor="calling_agent",
                    reason="No answer; original slot preserved",
                )
            )
            db.commit()
        elif dec_name == "cancel_and_release_slot":
            release_visit_slot(
                db,
                visit=visit,
                new_status="cancelled",
                actor="decision_agent",
                reason=decision.get("reason", "Customer cancelled"),
            )
        elif dec_name == "offer_alternative_slots":
            # Test Case 3 & 5: override earlier confirmation, release old slot if moving, keep pending
            if visit.assigned_technician_id is not None:
                release_visit_slot(
                    db,
                    visit=visit,
                    new_status="reschedule_requested",
                    actor="decision_agent",
                    reason=decision.get("reason", "Awaiting customer selection of available slot"),
                )
            else:
                visit.status = "reschedule_requested"
                db.commit()
        elif dec_name == "reschedule_slot":
            target_slot = extracted.get("preferred_time_slot") or visit.slot_id
            tech = find_compatible_technician_for_slot(
                db,
                service_date=service_date,
                slot_id=target_slot,
                appliance=visit.appliance,
                service_area=customer.service_area,
                exclude_visit_id=visit.id,
            )
            if tech is not None:
                try:
                    assign_technician_slot(
                        db,
                        visit=visit,
                        technician_id=tech.id,
                        service_date=service_date,
                        slot_id=target_slot,
                        new_status="rescheduled",
                        actor="decision_agent",
                        reason=decision.get("reason", "Rescheduled via AI agent"),
                    )
                except SlotConflictError:
                    release_visit_slot(
                        db,
                        visit=visit,
                        new_status="reschedule_requested",
                        actor="decision_agent",
                        reason="Slot conflict during assignment; pending reschedule",
                    )
        elif dec_name == "retain_appointment":
            if visit.assigned_technician_id is not None:
                try:
                    assign_technician_slot(
                        db,
                        visit=visit,
                        technician_id=visit.assigned_technician_id,
                        service_date=service_date,
                        slot_id=visit.slot_id,
                        new_status="confirmed",
                        actor="decision_agent",
                        reason=decision.get("reason", "Confirmed via AI workflow"),
                    )
                except SlotConflictError:
                    visit.status = "reschedule_requested"
                    db.commit()
            else:
                tech = find_compatible_technician_for_slot(
                    db,
                    service_date=service_date,
                    slot_id=visit.slot_id,
                    appliance=visit.appliance,
                    service_area=customer.service_area,
                    exclude_visit_id=visit.id,
                )
                if tech:
                    assign_technician_slot(
                        db,
                        visit=visit,
                        technician_id=tech.id,
                        service_date=service_date,
                        slot_id=visit.slot_id,
                        new_status="confirmed",
                        actor="decision_agent",
                        reason=decision.get("reason", "Confirmed and assigned technician"),
                    )
        return {}

    def persist_final(state: FixoraAgentState) -> Dict[str, Any]:
        # If human_handoff_interrupt already persisted the initial CallResponse, skip duplicate insert
        if state.get("call_response_id"):
            return {}

        visit = db.query(Visit).filter(Visit.id == state["visit_id"]).first()
        if visit is None:
            return {}

        outcome = state.get("calling_outcome", "")
        decision = dict(state.get("decision") or {})
        transcript_id = _save_mongo_records(visit, state, decision)

        response_type_map = {
            "confirmed_dtmf": "confirm",
            "cancelled": "cancel",
            "reschedule_requested": "reschedule",
            "wrong_key": "wrong_key",
            "no_answer": "no_answer",
            "do_not_call": "do_not_call",
            "blocked_dnc": "do_not_call",
        }
        rtype = response_type_map.get(outcome, "confirm")
        cstatus = "no_answer" if outcome == "no_answer" else ("blocked" if outcome == "blocked_dnc" else "completed")

        call_resp = CallResponse(
            visit_id=visit.id,
            customer_id=visit.customer_id,
            response_type=rtype,
            keypad_input=state.get("keypad_input"),
            response_text=state.get("customer_message"),
            call_status=cstatus,
            agent_decision=decision.get("decision"),
            decision_reason=decision.get("reason"),
            handoff_required=bool(decision.get("human_handoff_required", False)),
            mongo_transcript_id=transcript_id,
        )
        db.add(call_resp)
        db.commit()
        db.refresh(call_resp)
        return {
            "call_response_id": call_resp.id,
            "mongo_transcript_id": transcript_id,
        }

    def route_after_call(state: FixoraAgentState) -> str:
        outcome = state.get("calling_outcome", "")
        if outcome in ("no_answer", "wrong_key", "do_not_call", "blocked_dnc"):
            return "non_detail_decision"
        if outcome == "cancelled":
            return "decision_agent"
        return "detail_agent"

    def route_after_decision(state: FixoraAgentState) -> str:
        decision = state.get("decision") or {}
        if decision.get("human_handoff_required"):
            return "human_handoff_interrupt"
        return "schedule_update"

    builder = StateGraph(FixoraAgentState)
    builder.add_node("load_booking", load_booking)
    builder.add_node("calling_agent", calling_node)
    builder.add_node("save_call_response", save_call_response)
    builder.add_node("non_detail_decision", non_detail_decision)
    builder.add_node("detail_agent", detail_node)
    builder.add_node("rag_lookup", rag_node)
    builder.add_node("decision_agent", decision_node)
    builder.add_node("human_handoff_interrupt", human_handoff_interrupt)
    builder.add_node("schedule_update", schedule_update)
    builder.add_node("persist_final", persist_final)

    builder.add_edge(START, "load_booking")
    builder.add_edge("load_booking", "calling_agent")
    builder.add_edge("calling_agent", "save_call_response")
    builder.add_conditional_edges(
        "save_call_response",
        route_after_call,
        {
            "non_detail_decision": "non_detail_decision",
            "decision_agent": "decision_agent",
            "detail_agent": "detail_agent",
        },
    )
    builder.add_edge("non_detail_decision", "schedule_update")
    builder.add_edge("detail_agent", "rag_lookup")
    builder.add_edge("rag_lookup", "decision_agent")
    builder.add_conditional_edges(
        "decision_agent",
        route_after_decision,
        {
            "human_handoff_interrupt": "human_handoff_interrupt",
            "schedule_update": "schedule_update",
        },
    )
    builder.add_edge("human_handoff_interrupt", "schedule_update")
    builder.add_edge("schedule_update", "persist_final")
    builder.add_edge("persist_final", END)

    return builder.compile(checkpointer=_CHECKPOINTER)


def run_fixora_workflow(
    db: Session,
    visit_id: int,
    keypad_input: Optional[str] = None,
    customer_message: Optional[str] = None,
    no_answer: bool = False,
    language: Optional[str] = None,
    test_case_tag: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute the connected LangGraph workflow for a repair visit."""
    langsmith_enabled = configure_langsmith_env()
    thread_id = f"visit-{visit_id}-{uuid.uuid4().hex[:8]}"
    tags: List[str] = ["fixora-graph", "calling-agent", "detail-agent", "decision-agent"]
    if test_case_tag:
        tags.append(test_case_tag)

    @traceable(name="fixora_langgraph_workflow", tags=tags)
    def _execute() -> Dict[str, Any]:
        graph = _build_graph(db)
        initial_state: FixoraAgentState = {
            "thread_id": thread_id,
            "visit_id": visit_id,
            "keypad_input": keypad_input,
            "customer_message": customer_message,
            "no_answer": no_answer,
            "requested_language": language,
            "test_case_tag": test_case_tag,
            "execution_trace": [],
        }
        settings = get_settings()
        config = {
            "configurable": {"thread_id": thread_id},
            "tags": tags,
            "metadata": {
                "agent_id": settings.LANGSMITH_AGENT_ID,
                "agent_environment": settings.LANGSMITH_AGENT_ENVIRONMENT,
                "visit_id": visit_id,
            },
            "run_name": f"fixora-visit-{visit_id}" + (f"-{test_case_tag}" if test_case_tag else ""),
        }
        return graph.invoke(initial_state, config=config)

    result = _execute()
    interrupted = bool(result.get("__interrupt__"))

    # Fetch the persisted handoff & call_response IDs created prior to interrupt()
    handoff_id = result.get("handoff_id")
    call_response_id = result.get("call_response_id")
    if interrupted and (handoff_id is None or call_response_id is None):
        latest_handoff = (
            db.query(HumanHandoff)
            .filter(HumanHandoff.thread_id == thread_id)
            .order_by(HumanHandoff.id.desc())
            .first()
        )
        if latest_handoff:
            handoff_id = latest_handoff.id
        latest_call = (
            db.query(CallResponse)
            .filter(CallResponse.visit_id == visit_id)
            .order_by(CallResponse.id.desc())
            .first()
        )
        if latest_call:
            call_response_id = latest_call.id

    return {
        "thread_id": thread_id,
        "visit_id": visit_id,
        "call_response_id": call_response_id,
        "handoff_id": handoff_id,
        "calling_outcome": result.get("calling_outcome", ""),
        "agent_reply": result.get("agent_reply", ""),
        "extracted_details": result.get("extracted_details"),
        "rag_result": result.get("rag_result"),
        "decision": result.get("decision") or {},
        "execution_trace": result.get("execution_trace") or [],
        "interrupted_for_human": interrupted,
        "langsmith_enabled": langsmith_enabled,
    }


def resume_fixora_workflow(
    db: Session,
    thread_id: str,
    resolution_notes: str,
    approved_slot_id: Optional[str] = None,
    approved_status: str = "confirmed",
    resolved_by: str = "admin",
) -> Dict[str, Any]:
    """Resume an interrupted LangGraph workflow thread after human coordinator review."""
    handoff = (
        db.query(HumanHandoff)
        .filter(HumanHandoff.thread_id == thread_id)
        .order_by(HumanHandoff.id.desc())
        .first()
    )
    if handoff is None:
        raise ValueError(f"No handoff thread found for '{thread_id}'.")

    visit = db.query(Visit).filter(Visit.id == handoff.visit_id).first()
    if approved_status == "rescheduled":
        if not approved_slot_id:
            raise SlotConflictError("Please select an approved slot when rescheduling.")
        if visit is not None:
            tech_check = find_compatible_technician_for_slot(
                db,
                service_date=visit.service_date,
                slot_id=approved_slot_id,
                appliance=visit.appliance,
                service_area=visit.customer.service_area,
                exclude_visit_id=visit.id,
            )
            if tech_check is None:
                raise SlotConflictError(
                    f"No compatible technician available in {visit.customer.service_area} for {approved_slot_id}."
                )

    handoff.status = "resolved"
    handoff.resolution_notes = resolution_notes
    handoff.resolved_by = resolved_by
    handoff.resolved_at = datetime.now(timezone.utc)
    db.commit()

    graph = _build_graph(db)
    config = {"configurable": {"thread_id": thread_id}}
    snapshot = graph.get_state(config)

    resume_payload = {
        "resolution_notes": resolution_notes,
        "approved_slot_id": approved_slot_id,
        "approved_status": approved_status,
        "resolved_by": resolved_by,
    }

    if snapshot and snapshot.next:
        result = graph.invoke(Command(resume=resume_payload), config=config)
        return {
            "thread_id": thread_id,
            "resumed_via": "langgraph_checkpointer",
            "visit_id": handoff.visit_id,
            "handoff_id": handoff.id,
            "status": "resolved",
            "decision": result.get("decision") or {},
            "execution_trace": result.get("execution_trace") or [],
        }

    # Resilient DB fallback if process restarted after interrupt
    visit = db.query(Visit).filter(Visit.id == handoff.visit_id).first()
    if visit:
        if approved_status == "cancelled":
            release_visit_slot(db, visit, new_status="cancelled", actor=resolved_by, reason=resolution_notes)
        elif approved_status == "rescheduled" and approved_slot_id:
            tech = find_compatible_technician_for_slot(
                db,
                service_date=visit.service_date,
                slot_id=approved_slot_id,
                appliance=visit.appliance,
                service_area=visit.customer.service_area,
                exclude_visit_id=visit.id,
            )
            if tech:
                assign_technician_slot(
                    db,
                    visit=visit,
                    technician_id=tech.id,
                    service_date=visit.service_date,
                    slot_id=approved_slot_id,
                    new_status="rescheduled",
                    actor=resolved_by,
                    reason=resolution_notes,
                )
        else:
            visit.status = approved_status
            db.commit()

    return {
        "thread_id": thread_id,
        "resumed_via": "database_recovery",
        "visit_id": handoff.visit_id,
        "handoff_id": handoff.id,
        "status": "resolved",
    }

