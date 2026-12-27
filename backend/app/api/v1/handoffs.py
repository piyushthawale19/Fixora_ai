from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.agents.graph import resume_fixora_workflow
from app.api.deps import get_current_user
from app.db.models import BookingEvent, HumanHandoff, User, Visit
from app.db.postgres import get_db
from app.schemas.operations import HandoffResolveRequest, HumanHandoffOut
from app.services.scheduling import (
    SlotConflictError,
    assign_technician_slot,
    find_compatible_technician_for_slot,
    release_visit_slot,
)

router = APIRouter(prefix="/handoffs", tags=["Human Handoffs"])


def _to_out(h: HumanHandoff) -> HumanHandoffOut:
    return HumanHandoffOut(
        id=h.id,
        visit_id=h.visit_id,
        customer_id=h.customer_id,
        customer_name=h.customer.name,
        appliance=h.visit.appliance,
        slot_id=h.visit.slot_id,
        service_date=h.visit.service_date,
        thread_id=h.thread_id,
        priority=h.priority,
        reason=h.reason,
        safety_alert=h.safety_alert,
        status=h.status,
        resolution_notes=h.resolution_notes,
        resolved_by=h.resolved_by,
        resolved_at=h.resolved_at,
        created_at=h.created_at,
    )


@router.get("", response_model=List[HumanHandoffOut])
def list_handoffs(
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(HumanHandoff)
    if status:
        q = q.filter(HumanHandoff.status == status)
    rows = q.order_by(HumanHandoff.created_at.desc(), HumanHandoff.id.desc()).all()
    return [_to_out(h) for h in rows]


@router.post("/{handoff_id}/resolve")
def resolve_handoff(
    handoff_id: int,
    payload: HandoffResolveRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    handoff = db.query(HumanHandoff).filter(HumanHandoff.id == handoff_id).first()
    if handoff is None:
        raise HTTPException(status_code=404, detail="Handoff record not found")

    if handoff.thread_id and not handoff.thread_id.startswith("seed-"):
        try:
            return resume_fixora_workflow(
                db=db,
                thread_id=handoff.thread_id,
                resolution_notes=payload.resolution_notes,
                approved_slot_id=payload.new_slot_id,
                approved_status=payload.new_visit_status or "confirmed",
                resolved_by=user.email,
            )
        except SlotConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError:
            pass

    visit = db.query(Visit).filter(Visit.id == handoff.visit_id).first()
    prev_status = visit.status if visit else None
    new_status = payload.new_visit_status or "confirmed"

    if visit:
        if new_status == "cancelled":
            release_visit_slot(
                db, visit, new_status="cancelled", actor=user.email, reason=payload.resolution_notes
            )
        elif new_status == "rescheduled" and payload.new_slot_id:
            tech = find_compatible_technician_for_slot(
                db,
                service_date=visit.service_date,
                slot_id=payload.new_slot_id,
                appliance=visit.appliance,
                service_area=visit.customer.service_area,
                exclude_visit_id=visit.id,
            )
            if tech is None:
                raise HTTPException(
                    status_code=409,
                    detail=f"No compatible technician free in {payload.new_slot_id}.",
                )
            try:
                assign_technician_slot(
                    db,
                    visit=visit,
                    technician_id=tech.id,
                    service_date=visit.service_date,
                    slot_id=payload.new_slot_id,
                    new_status="rescheduled",
                    actor=user.email,
                    reason=payload.resolution_notes,
                )
            except SlotConflictError as exc:
                raise HTTPException(status_code=409, detail=str(exc)) from exc
        else:
            visit.status = new_status
            db.add(
                BookingEvent(
                    visit_id=visit.id,
                    event_type="handoff_resolved",
                    previous_status=prev_status,
                    new_status=new_status,
                    previous_slot_id=visit.slot_id,
                    new_slot_id=visit.slot_id,
                    technician_id=visit.assigned_technician_id,
                    actor=user.email,
                    reason=payload.resolution_notes,
                )
            )

    handoff.status = "resolved"
    handoff.resolution_notes = payload.resolution_notes
    handoff.resolved_by = user.email
    handoff.resolved_at = datetime.now(timezone.utc)
    db.commit()

    return {
        "message": "Handoff resolved",
        "handoff_id": handoff.id,
        "visit_id": handoff.visit_id,
        "status": "resolved",
    }

