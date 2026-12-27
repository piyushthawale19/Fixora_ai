from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.models import User, WaitingList
from app.db.postgres import get_db
from app.schemas.operations import (
    WaitingListAllocateRequest,
    WaitingListOut,
    mask_phone,
)
from app.services.scheduling import SlotConflictError, allocate_waiting_list_entry

router = APIRouter(prefix="/waiting-list", tags=["Waiting List"])


def _wait_to_out(w: WaitingList) -> WaitingListOut:
    return WaitingListOut(
        id=w.id,
        customer_id=w.customer_id,
        customer_name=w.customer.name,
        customer_phone_masked=mask_phone(w.customer.phone),
        appliance=w.appliance,
        service_area=w.service_area,
        preferred_date=w.preferred_date,
        preferred_slot=w.preferred_slot,
        priority=w.priority,
        status=w.status,
        allocated_visit_id=w.allocated_visit_id,
        created_at=w.created_at,
    )


@router.get("", response_model=List[WaitingListOut])
def list_waiting_list(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    rows = db.query(WaitingList).order_by(WaitingList.id).all()
    return [_wait_to_out(w) for w in rows]


@router.post("/allocate")
def allocate_from_waiting_list(
    payload: WaitingListAllocateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    entry = db.query(WaitingList).filter(WaitingList.id == payload.waiting_list_id).first()
    if entry is None:
        raise HTTPException(status_code=404, detail="Waiting-list entry not found")

    try:
        visit, sched = allocate_waiting_list_entry(
            db,
            waiting_entry=entry,
            technician_id=payload.technician_id,
            slot_id=payload.slot_id,
            service_date=payload.service_date,
            actor=user.email,
        )
    except SlotConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return {
        "message": f"Allocated slot {sched.slot_id} to {entry.customer.name}",
        "waiting_list_id": entry.id,
        "visit_id": visit.id,
        "technician_id": sched.technician_id,
        "slot_id": sched.slot_id,
        "service_date": sched.service_date.isoformat(),
    }

