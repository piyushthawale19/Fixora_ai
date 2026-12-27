from datetime import date
from typing import List, Optional, Tuple

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import (
    BookingEvent,
    Technician,
    TechnicianSchedule,
    Visit,
    WaitingList,
)
from app.schemas.operations import STANDARD_SLOTS


class SlotConflictError(Exception):
    """Raised when a technician slot is already occupied or incompatible."""


def get_available_slots_for_date(
    db: Session,
    service_date: date,
    appliance: Optional[str] = None,
    service_area: Optional[str] = None,
) -> List[dict]:
    """Return available (technician_id, technician_name, slot_id, service_area) options for a date."""
    tech_query = db.query(Technician).filter(Technician.active.is_(True))
    if service_area:
        tech_query = tech_query.filter(Technician.service_area == service_area)
    technicians = tech_query.order_by(Technician.id).all()

    booked_rows = (
        db.query(TechnicianSchedule.technician_id, TechnicianSchedule.slot_id)
        .filter(TechnicianSchedule.service_date == service_date)
        .all()
    )
    booked_set = {(row.technician_id, row.slot_id) for row in booked_rows}

    options: List[dict] = []
    for tech in technicians:
        if appliance and appliance not in (tech.supported_appliances or []):
            continue
        for slot_id in STANDARD_SLOTS:
            if (tech.id, slot_id) not in booked_set:
                options.append(
                    {
                        "technician_id": tech.id,
                        "technician_name": tech.name,
                        "service_area": tech.service_area,
                        "service_date": service_date.isoformat(),
                        "slot_id": slot_id,
                    }
                )
    return options


def is_slot_available(
    db: Session,
    technician_id: int,
    service_date: date,
    slot_id: str,
    exclude_visit_id: Optional[int] = None,
) -> bool:
    q = db.query(TechnicianSchedule).filter(
        TechnicianSchedule.technician_id == technician_id,
        TechnicianSchedule.service_date == service_date,
        TechnicianSchedule.slot_id == slot_id,
    )
    if exclude_visit_id is not None:
        q = q.filter(TechnicianSchedule.visit_id != exclude_visit_id)
    return q.first() is None


def find_compatible_technician_for_slot(
    db: Session,
    service_date: date,
    slot_id: str,
    appliance: str,
    service_area: str,
    exclude_visit_id: Optional[int] = None,
) -> Optional[Technician]:
    """Find an active technician matching area + appliance who is free in slot_id."""
    if slot_id not in STANDARD_SLOTS:
        return None
    technicians = (
        db.query(Technician)
        .filter(Technician.active.is_(True), Technician.service_area == service_area)
        .order_by(Technician.id)
        .all()
    )
    for tech in technicians:
        if appliance not in (tech.supported_appliances or []):
            continue
        if is_slot_available(db, tech.id, service_date, slot_id, exclude_visit_id=exclude_visit_id):
            return tech
    return None


def assign_technician_slot(
    db: Session,
    visit: Visit,
    technician_id: int,
    service_date: date,
    slot_id: str,
    new_status: str = "confirmed",
    actor: str = "system",
    reason: str = "Slot assigned",
) -> TechnicianSchedule:
    """
    Transactionally assign or move a visit to (technician_id, service_date, slot_id).
    Protected by PostgreSQL UNIQUE (technician_id, service_date, slot_id) and UNIQUE (visit_id).
    """
    if slot_id not in STANDARD_SLOTS:
        raise SlotConflictError(f"Unsupported slot '{slot_id}'. Valid slots: {', '.join(STANDARD_SLOTS)}")

    tech = db.query(Technician).filter(Technician.id == technician_id, Technician.active.is_(True)).first()
    if tech is None:
        raise SlotConflictError(f"Technician {technician_id} not found or inactive.")

    if visit.appliance not in (tech.supported_appliances or []):
        raise SlotConflictError(
            f"Technician {tech.name} does not support {visit.appliance}."
        )

    # Lock existing schedule rows for target slot when dialect supports SELECT FOR UPDATE
    existing_target_q = db.query(TechnicianSchedule).filter(
        TechnicianSchedule.technician_id == technician_id,
        TechnicianSchedule.service_date == service_date,
        TechnicianSchedule.slot_id == slot_id,
    )
    if db.bind and db.bind.dialect.name != "sqlite":
        existing_target_q = existing_target_q.with_for_update()
    existing_target = existing_target_q.first()

    if existing_target and existing_target.visit_id != visit.id:
        raise SlotConflictError(
            f"Slot {slot_id} on {service_date} is already booked for technician {tech.name}."
        )

    prev_status = visit.status
    prev_slot = visit.slot_id

    # Remove old schedule row if moving visit to a different slot or technician
    current_sched = db.query(TechnicianSchedule).filter(TechnicianSchedule.visit_id == visit.id).first()
    if current_sched:
        if (
            current_sched.technician_id == technician_id
            and current_sched.service_date == service_date
            and current_sched.slot_id == slot_id
        ):
            current_sched.status = new_status
            visit.status = new_status
            db.add(
                BookingEvent(
                    visit_id=visit.id,
                    event_type="slot_confirmed",
                    previous_status=prev_status,
                    new_status=new_status,
                    previous_slot_id=prev_slot,
                    new_slot_id=slot_id,
                    technician_id=technician_id,
                    actor=actor,
                    reason=reason,
                )
            )
            db.commit()
            db.refresh(current_sched)
            return current_sched
        db.delete(current_sched)
        db.flush()

    new_sched = TechnicianSchedule(
        technician_id=technician_id,
        visit_id=visit.id,
        service_date=service_date,
        slot_id=slot_id,
        status=new_status,
    )
    db.add(new_sched)

    visit.assigned_technician_id = technician_id
    visit.service_date = service_date
    visit.slot_id = slot_id
    visit.status = new_status

    db.add(
        BookingEvent(
            visit_id=visit.id,
            event_type="slot_assigned",
            previous_status=prev_status,
            new_status=new_status,
            previous_slot_id=prev_slot,
            new_slot_id=slot_id,
            technician_id=technician_id,
            actor=actor,
            reason=reason,
        )
    )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise SlotConflictError(
            f"Database constraint prevented duplicate booking for technician {tech.name} in {slot_id}."
        ) from exc

    db.refresh(new_sched)
    return new_sched


def release_visit_slot(
    db: Session,
    visit: Visit,
    new_status: str,
    actor: str = "system",
    reason: str = "Slot released",
) -> None:
    """Release any technician_schedule reservation held by visit and update status."""
    prev_status = visit.status
    prev_slot = visit.slot_id
    prev_tech = visit.assigned_technician_id

    existing_sched = db.query(TechnicianSchedule).filter(TechnicianSchedule.visit_id == visit.id).first()
    if existing_sched:
        db.delete(existing_sched)

    visit.assigned_technician_id = None
    visit.status = new_status

    db.add(
        BookingEvent(
            visit_id=visit.id,
            event_type="slot_released",
            previous_status=prev_status,
            new_status=new_status,
            previous_slot_id=prev_slot,
            new_slot_id=visit.slot_id,
            technician_id=prev_tech,
            actor=actor,
            reason=reason,
        )
    )
    db.commit()


def allocate_waiting_list_entry(
    db: Session,
    waiting_entry: WaitingList,
    technician_id: Optional[int] = None,
    slot_id: Optional[str] = None,
    service_date: Optional[date] = None,
    actor: str = "admin",
) -> Tuple[Visit, TechnicianSchedule]:
    """
    Allocate an open, compatible slot to a waiting-list customer.
    Checks technician availability, service area, appliance compatibility, preferred time, and conflicts.
    """
    if waiting_entry.status != "waiting":
        raise SlotConflictError(f"Waiting-list entry #{waiting_entry.id} is already '{waiting_entry.status}'.")

    target_date = service_date or waiting_entry.preferred_date
    target_slot = slot_id or waiting_entry.preferred_slot

    if target_slot not in STANDARD_SLOTS:
        raise SlotConflictError(f"Invalid slot '{target_slot}'.")

    if technician_id is not None:
        tech = db.query(Technician).filter(Technician.id == technician_id, Technician.active.is_(True)).first()
        if tech is None:
            raise SlotConflictError(f"Technician {technician_id} not found or inactive.")
        if tech.service_area != waiting_entry.service_area:
            raise SlotConflictError(
                f"Area mismatch: technician covers {tech.service_area}, customer is in {waiting_entry.service_area}."
            )
        if waiting_entry.appliance not in (tech.supported_appliances or []):
            raise SlotConflictError(
                f"Skill mismatch: technician {tech.name} does not service {waiting_entry.appliance}."
            )
        if not is_slot_available(db, tech.id, target_date, target_slot):
            raise SlotConflictError(
                f"Slot {target_slot} on {target_date} is already occupied for {tech.name}."
            )
    else:
        tech = find_compatible_technician_for_slot(
            db,
            service_date=target_date,
            slot_id=target_slot,
            appliance=waiting_entry.appliance,
            service_area=waiting_entry.service_area,
        )
        if tech is None:
            raise SlotConflictError(
                f"No available compatible technician in {waiting_entry.service_area} for "
                f"{waiting_entry.appliance} at {target_slot} on {target_date}."
            )

    customer = waiting_entry.customer
    new_visit = Visit(
        customer_id=waiting_entry.customer_id,
        appliance=waiting_entry.appliance,
        problem=f"Waitlist allocation ({waiting_entry.priority} priority) — {waiting_entry.appliance} inspection",
        address_landmark=customer.address,
        service_date=target_date,
        slot_id=target_slot,
        status="confirmed",
        assigned_technician_id=tech.id,
        call_attempts=0,
    )
    db.add(new_visit)
    db.flush()

    sched = TechnicianSchedule(
        technician_id=tech.id,
        visit_id=new_visit.id,
        service_date=target_date,
        slot_id=target_slot,
        status="confirmed",
    )
    db.add(sched)

    waiting_entry.status = "allocated"
    waiting_entry.allocated_visit_id = new_visit.id

    db.add(
        BookingEvent(
            visit_id=new_visit.id,
            event_type="waitlist_allocated",
            previous_status=None,
            new_status="confirmed",
            previous_slot_id=None,
            new_slot_id=target_slot,
            technician_id=tech.id,
            actor=actor,
            reason=f"Allocated waiting-list #{waiting_entry.id} ({customer.name}) to {tech.name}",
        )
    )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise SlotConflictError("Concurrent booking conflict detected while allocating slot.") from exc

    db.refresh(new_visit)
    db.refresh(sched)
    return new_visit, sched

