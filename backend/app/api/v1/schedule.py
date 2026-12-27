from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.models import Technician, TechnicianSchedule, User, Visit
from app.db.postgres import get_db
from app.schemas.operations import (
    STANDARD_SLOTS,
    ScheduleAllocateRequest,
    ScheduleSlotOut,
    TechnicianOut,
    mask_phone,
)
from app.services.scheduling import SlotConflictError, assign_technician_slot

router = APIRouter(tags=["Schedule & Technicians"])


@router.get("/technicians", response_model=List[TechnicianOut])
def list_technicians(
    service_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    target_date = service_date or get_settings().get_service_date()
    technicians = db.query(Technician).order_by(Technician.id).all()
    schedules = (
        db.query(TechnicianSchedule)
        .filter(TechnicianSchedule.service_date == target_date)
        .all()
    )
    booked_by_tech = {}
    for s in schedules:
        booked_by_tech.setdefault(s.technician_id, set()).add(s.slot_id)

    return [
        TechnicianOut(
            id=t.id,
            name=t.name,
            phone_masked=mask_phone(t.phone),
            service_area=t.service_area,
            supported_appliances=t.supported_appliances or [],
            active=t.active,
            assigned_count=len(booked_by_tech.get(t.id, set())),
            available_slots=[slot for slot in STANDARD_SLOTS if slot not in booked_by_tech.get(t.id, set())],
        )
        for t in technicians
    ]


@router.get("/schedule", response_model=List[ScheduleSlotOut])
def get_schedule(
    service_date: Optional[date] = Query(default=None),
    technician_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    target_date = service_date or get_settings().get_service_date()
    tech_q = db.query(Technician).filter(Technician.active.is_(True))
    if technician_id is not None:
        tech_q = tech_q.filter(Technician.id == technician_id)
    technicians = tech_q.order_by(Technician.id).all()

    sched_rows = (
        db.query(TechnicianSchedule)
        .filter(TechnicianSchedule.service_date == target_date)
        .all()
    )
    sched_map = {(s.technician_id, s.slot_id): s for s in sched_rows}

    slots: List[ScheduleSlotOut] = []
    for tech in technicians:
        for slot_id in STANDARD_SLOTS:
            entry = sched_map.get((tech.id, slot_id))
            if entry is not None:
                v = entry.visit
                if status and v.status != status:
                    continue
                slots.append(
                    ScheduleSlotOut(
                        slot_id=slot_id,
                        technician_id=tech.id,
                        technician_name=tech.name,
                        service_area=tech.service_area,
                        service_date=target_date,
                        is_booked=True,
                        visit_id=v.id,
                        customer_name=v.customer.name,
                        appliance=v.appliance,
                        address_landmark=v.address_landmark,
                        visit_status=v.status,
                    )
                )
            else:
                if status and status != "available":
                    continue
                slots.append(
                    ScheduleSlotOut(
                        slot_id=slot_id,
                        technician_id=tech.id,
                        technician_name=tech.name,
                        service_area=tech.service_area,
                        service_date=target_date,
                        is_booked=False,
                    )
                )
    return slots


@router.post("/schedule/allocate")
def allocate_schedule_slot(
    payload: ScheduleAllocateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    visit = db.query(Visit).filter(Visit.id == payload.visit_id).first()
    if visit is None:
        raise HTTPException(status_code=404, detail="Visit not found")

    try:
        sched = assign_technician_slot(
            db,
            visit=visit,
            technician_id=payload.technician_id,
            service_date=payload.service_date,
            slot_id=payload.slot_id,
            new_status="confirmed",
            actor=user.email,
            reason="Manual slot allocation via Schedule page",
        )
    except SlotConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return {
        "message": "Slot allocated successfully",
        "schedule_id": sched.id,
        "visit_id": visit.id,
        "technician_id": sched.technician_id,
        "slot_id": sched.slot_id,
        "service_date": sched.service_date.isoformat(),
    }

