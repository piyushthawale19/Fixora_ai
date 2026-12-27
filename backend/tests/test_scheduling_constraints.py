import pytest
from sqlalchemy.exc import IntegrityError

from app.db.models import Technician, TechnicianSchedule, Visit, WaitingList
from app.services.scheduling import (
    SlotConflictError,
    allocate_waiting_list_entry,
    assign_technician_slot,
    release_visit_slot,
)


def test_db_unique_constraint_prevents_double_booking(db_session):
    visits = db_session.query(Visit).order_by(Visit.id).all()
    assert len(visits) == 10

    # Visit 1 is booked to Rajesh in 10:00-12:00. Trying to insert Visit 2 into the same slot MUST fail at DB level.
    visit1 = visits[0]
    visit2 = visits[1]

    # Remove visit2's existing schedule first so only (technician_id, service_date, slot_id) conflicts
    existing_v2_sched = db_session.query(TechnicianSchedule).filter(TechnicianSchedule.visit_id == visit2.id).first()
    db_session.delete(existing_v2_sched)
    db_session.flush()

    duplicate = TechnicianSchedule(
        technician_id=visit1.assigned_technician_id,
        visit_id=visit2.id,
        service_date=visit1.service_date,
        slot_id=visit1.slot_id,
        status="booked",
    )
    db_session.add(duplicate)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_assign_slot_rejects_conflict_and_waitlist_allocates_compatible_open_slot(db_session):
    visits = db_session.query(Visit).order_by(Visit.id).all()
    tech_rajesh = db_session.query(Technician).filter(Technician.name == "Rajesh Sharma").first()
    assert tech_rajesh is not None

    # Trying to assign Visit 2 into Visit 1's occupied 10:00-12:00 slot raises SlotConflictError
    with pytest.raises(SlotConflictError):
        assign_technician_slot(
            db_session,
            visit=visits[1],
            technician_id=tech_rajesh.id,
            service_date=visits[0].service_date,
            slot_id="10:00-12:00",
        )

    # Waiting list #1 (Neha Kapoor: Washing Machine, South Delhi, 16:00-18:00) fits Rajesh's free 16:00-18:00 slot
    wait_entries = db_session.query(WaitingList).order_by(WaitingList.id).all()
    assert len(wait_entries) == 4
    neha_wait = wait_entries[0]

    new_visit, sched = allocate_waiting_list_entry(db_session, waiting_entry=neha_wait)
    assert neha_wait.status == "allocated"
    assert neha_wait.allocated_visit_id == new_visit.id
    assert sched.technician_id == tech_rajesh.id
    assert sched.slot_id == "16:00-18:00"

    # Waiting list #3 (Farhan Ali: Refrigerator, West Delhi, 14:00-16:00) is blocked until West Delhi 14:00-16:00 is released
    farhan_wait = wait_entries[2]
    with pytest.raises(SlotConflictError):
        allocate_waiting_list_entry(db_session, waiting_entry=farhan_wait)

    # Release Visit 6 (West Delhi 14:00-16:00), then Farhan allocates cleanly!
    visit6 = visits[5]
    release_visit_slot(db_session, visit6, new_status="cancelled", reason="Released for test")
    new_visit_farhan, sched_farhan = allocate_waiting_list_entry(db_session, waiting_entry=farhan_wait)
    assert farhan_wait.status == "allocated"
    assert sched_farhan.slot_id == "14:00-16:00"
    assert new_visit_farhan.status == "confirmed"

