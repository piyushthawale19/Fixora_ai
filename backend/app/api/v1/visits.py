from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.agents.graph import run_fixora_workflow
from app.api.deps import get_current_user
from app.db.models import User, Visit
from app.db.postgres import get_db
from app.schemas.agents import CustomerDetailsSubmitRequest
from app.schemas.operations import VisitOut, VisitUpdate, mask_phone
from app.services.scheduling import SlotConflictError, assign_technician_slot, release_visit_slot

router = APIRouter(prefix="/visits", tags=["Visits"])


def visit_to_out(v: Visit) -> VisitOut:
    return VisitOut(
        id=v.id,
        customer_id=v.customer_id,
        customer_name=v.customer.name,
        customer_phone_masked=mask_phone(v.customer.phone),
        customer_language=v.customer.language,
        customer_do_not_call=v.customer.do_not_call,
        service_area=v.customer.service_area,
        appliance=v.appliance,
        problem=v.problem,
        address_landmark=v.address_landmark,
        service_date=v.service_date,
        slot_id=v.slot_id,
        status=v.status,
        assigned_technician_id=v.assigned_technician_id,
        assigned_technician_name=v.technician.name if v.technician else None,
        call_attempts=v.call_attempts,
        last_call_at=v.last_call_at,
        created_at=v.created_at,
        updated_at=v.updated_at,
    )


@router.get("", response_model=List[VisitOut])
def list_visits(
    status: Optional[str] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Visit)
    if status:
        q = q.filter(Visit.status == status)
    rows = q.order_by(Visit.service_date, Visit.slot_id, Visit.id).offset(skip).limit(limit).all()
    return [visit_to_out(v) for v in rows]


@router.get("/{visit_id}", response_model=VisitOut)
def get_visit(
    visit_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    v = db.query(Visit).filter(Visit.id == visit_id).first()
    if v is None:
        raise HTTPException(status_code=404, detail="Visit not found")
    return visit_to_out(v)


@router.patch("/{visit_id}", response_model=VisitOut)
def update_visit(
    visit_id: int,
    payload: VisitUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    v = db.query(Visit).filter(Visit.id == visit_id).first()
    if v is None:
        raise HTTPException(status_code=404, detail="Visit not found")

    if payload.problem is not None:
        v.problem = payload.problem
    if payload.address_landmark is not None:
        v.address_landmark = payload.address_landmark

    if payload.status == "cancelled":
        release_visit_slot(db, v, new_status="cancelled", actor=user.email, reason="Updated via Visits API")
        db.refresh(v)
        return visit_to_out(v)

    if (payload.slot_id or payload.service_date) and v.assigned_technician_id is not None:
        try:
            assign_technician_slot(
                db,
                visit=v,
                technician_id=v.assigned_technician_id,
                service_date=payload.service_date or v.service_date,
                slot_id=payload.slot_id or v.slot_id,
                new_status=payload.status or v.status,
                actor=user.email,
                reason="Updated via Visits API",
            )
        except SlotConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
    elif payload.status is not None:
        v.status = payload.status
        db.commit()

    db.refresh(v)
    return visit_to_out(v)


@router.post("/{visit_id}/details")
def submit_customer_details(
    visit_id: int,
    payload: CustomerDetailsSubmitRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    v = db.query(Visit).filter(Visit.id == visit_id).first()
    if v is None:
        raise HTTPException(status_code=404, detail="Visit not found")

    result = run_fixora_workflow(
        db=db,
        visit_id=visit_id,
        keypad_input="1",
        customer_message=payload.customer_message,
        no_answer=False,
        language=payload.language,
        test_case_tag="detail-collection",
    )
    return result

