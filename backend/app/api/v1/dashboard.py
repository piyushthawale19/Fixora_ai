from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.models import (
    CallResponse,
    HumanHandoff,
    Technician,
    TechnicianSchedule,
    User,
    Visit,
    WaitingList,
)
from app.db.postgres import get_db
from app.schemas.operations import (
    STANDARD_SLOTS,
    CallResponseOut,
    DashboardSummaryOut,
    TechnicianOut,
    mask_phone,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummaryOut)
def get_dashboard_summary(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    settings = get_settings()
    service_date = settings.get_service_date()

    visits = db.query(Visit).filter(Visit.service_date == service_date).all()
    total_visits = len(visits)

    confirmed_visits = sum(1 for v in visits if v.status in ("confirmed", "rescheduled"))
    pending_confirmations = sum(1 for v in visits if v.status == "scheduled")
    cancellation_requests = sum(1 for v in visits if v.status == "cancelled")
    rescheduling_requests = sum(1 for v in visits if v.status == "reschedule_requested")
    no_answer_calls = sum(1 for v in visits if v.status == "no_answer")

    technicians = db.query(Technician).filter(Technician.active.is_(True)).order_by(Technician.id).all()
    schedules = db.query(TechnicianSchedule).filter(TechnicianSchedule.service_date == service_date).all()
    booked_by_tech = {}
    for s in schedules:
        booked_by_tech.setdefault(s.technician_id, set()).add(s.slot_id)

    tech_summary = []
    for t in technicians:
        booked = booked_by_tech.get(t.id, set())
        avail = [slot for slot in STANDARD_SLOTS if slot not in booked]
        tech_summary.append(
            TechnicianOut(
                id=t.id,
                name=t.name,
                phone_masked=mask_phone(t.phone),
                service_area=t.service_area,
                supported_appliances=t.supported_appliances or [],
                active=t.active,
                assigned_count=len(booked),
                available_slots=avail,
            )
        )

    waiting_list_customers = db.query(WaitingList).filter(WaitingList.status == "waiting").count()
    open_handoffs = (
        db.query(HumanHandoff)
        .filter(HumanHandoff.status != "resolved")
        .order_by(HumanHandoff.created_at.desc())
        .all()
    )
    urgent_cases = sum(1 for h in open_handoffs if h.priority == "urgent" or h.safety_alert)
    human_handoffs = len(open_handoffs)

    status_counts = {}
    for v in visits:
        status_counts[v.status] = status_counts.get(v.status, 0) + 1
    status_distribution = [
        {"status": k, "count": val} for k, val in sorted(status_counts.items())
    ]

    recent_call_rows = (
        db.query(CallResponse)
        .order_by(CallResponse.created_at.desc(), CallResponse.id.desc())
        .limit(8)
        .all()
    )
    recent_calls = [
        CallResponseOut(
            id=c.id,
            visit_id=c.visit_id,
            customer_id=c.customer_id,
            customer_name=c.customer.name,
            customer_phone_masked=mask_phone(c.customer.phone),
            appliance=c.visit.appliance,
            service_date=c.visit.service_date,
            slot_id=c.visit.slot_id,
            response_type=c.response_type,
            keypad_input=c.keypad_input,
            response_text=c.response_text,
            call_status=c.call_status,
            agent_decision=c.agent_decision,
            decision_reason=c.decision_reason,
            handoff_required=c.handoff_required,
            mongo_transcript_id=c.mongo_transcript_id,
            created_at=c.created_at,
        )
        for c in recent_call_rows
    ]

    alerts = []
    for h in open_handoffs[:5]:
        alerts.append(
            {
                "id": h.id,
                "visit_id": h.visit_id,
                "severity": "urgent" if (h.priority == "urgent" or h.safety_alert) else "warning",
                "title": "Safety Escalation" if h.safety_alert else "Human Handoff Required",
                "message": f"{h.customer.name} ({h.visit.appliance}): {h.reason}",
                "created_at": h.created_at.isoformat(),
            }
        )

    return DashboardSummaryOut(
        service_date=service_date,
        timezone=settings.APP_TIMEZONE,
        total_visits=total_visits,
        confirmed_visits=confirmed_visits,
        pending_confirmations=pending_confirmations,
        cancellation_requests=cancellation_requests,
        rescheduling_requests=rescheduling_requests,
        no_answer_calls=no_answer_calls,
        available_technicians=len(technicians),
        waiting_list_customers=waiting_list_customers,
        urgent_cases=urgent_cases,
        human_handoffs=human_handoffs,
        status_distribution=status_distribution,
        technician_summary=tech_summary,
        recent_calls=recent_calls,
        alerts=alerts,
    )

