from datetime import date, datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.postgres import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(40), nullable=False, default="admin")
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class TokenBlocklist(Base):
    __tablename__ = "token_blocklist"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jti: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    language: Mapped[str] = mapped_column(String(32), nullable=False, default="English")
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    service_area: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    do_not_call: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    visits: Mapped[List["Visit"]] = relationship("Visit", back_populates="customer")
    waiting_entries: Mapped[List["WaitingList"]] = relationship("WaitingList", back_populates="customer")


class Technician(Base):
    __tablename__ = "technicians"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    service_area: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    supported_appliances: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    visits: Mapped[List["Visit"]] = relationship("Visit", back_populates="technician")
    schedules: Mapped[List["TechnicianSchedule"]] = relationship("TechnicianSchedule", back_populates="technician")


class Visit(Base):
    __tablename__ = "visits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    appliance: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    problem: Mapped[str] = mapped_column(Text, nullable=False)
    address_landmark: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    service_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    slot_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="scheduled", index=True)
    assigned_technician_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("technicians.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    call_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_call_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    customer: Mapped["Customer"] = relationship("Customer", back_populates="visits")
    technician: Mapped[Optional["Technician"]] = relationship("Technician", back_populates="visits")
    call_responses: Mapped[List["CallResponse"]] = relationship("CallResponse", back_populates="visit")
    schedule_entry: Mapped[Optional["TechnicianSchedule"]] = relationship(
        "TechnicianSchedule", back_populates="visit", uselist=False
    )
    events: Mapped[List["BookingEvent"]] = relationship("BookingEvent", back_populates="visit")
    handoffs: Mapped[List["HumanHandoff"]] = relationship("HumanHandoff", back_populates="visit")


class WaitingList(Base):
    __tablename__ = "waiting_list"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    appliance: Mapped[str] = mapped_column(String(80), nullable=False)
    service_area: Mapped[str] = mapped_column(String(80), nullable=False)
    preferred_date: Mapped[date] = mapped_column(Date, nullable=False)
    preferred_slot: Mapped[str] = mapped_column(String(32), nullable=False)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="normal", index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="waiting", index=True)
    allocated_visit_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("visits.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    customer: Mapped["Customer"] = relationship("Customer", back_populates="waiting_entries")


class CallResponse(Base):
    __tablename__ = "call_responses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    visit_id: Mapped[int] = mapped_column(ForeignKey("visits.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    response_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    keypad_input: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    response_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    call_status: Mapped[str] = mapped_column(String(40), nullable=False, default="completed")
    agent_decision: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    decision_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    handoff_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    mongo_transcript_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    visit: Mapped["Visit"] = relationship("Visit", back_populates="call_responses")
    customer: Mapped["Customer"] = relationship("Customer")


class TechnicianSchedule(Base):
    """
    Enforces database-level prevention of double-booking:
    1) UNIQUE (technician_id, service_date, slot_id) guarantees a technician never holds two visits in the same slot.
    2) UNIQUE (visit_id) guarantees a visit is never allocated twice simultaneously.
    """

    __tablename__ = "technician_schedule"
    __table_args__ = (
        UniqueConstraint("technician_id", "service_date", "slot_id", name="uq_technician_date_slot"),
        UniqueConstraint("visit_id", name="uq_schedule_visit"),
        Index("ix_tech_sched_date_slot", "service_date", "slot_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    technician_id: Mapped[int] = mapped_column(
        ForeignKey("technicians.id", ondelete="CASCADE"), nullable=False, index=True
    )
    visit_id: Mapped[int] = mapped_column(
        ForeignKey("visits.id", ondelete="CASCADE"), nullable=False, index=True
    )
    service_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    slot_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="booked")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    technician: Mapped["Technician"] = relationship("Technician", back_populates="schedules")
    visit: Mapped["Visit"] = relationship("Visit", back_populates="schedule_entry")


class BookingEvent(Base):
    __tablename__ = "booking_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    visit_id: Mapped[int] = mapped_column(ForeignKey("visits.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    previous_status: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    new_status: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    previous_slot_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    new_slot_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    technician_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    actor: Mapped[str] = mapped_column(String(80), nullable=False, default="system")
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    visit: Mapped["Visit"] = relationship("Visit", back_populates="events")


class HumanHandoff(Base):
    __tablename__ = "human_handoffs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    visit_id: Mapped[int] = mapped_column(ForeignKey("visits.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    thread_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="normal", index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    safety_alert: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open", index=True)
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resolved_by: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    visit: Mapped["Visit"] = relationship("Visit", back_populates="handoffs")
    customer: Mapped["Customer"] = relationship("Customer")


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, default="faq", index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_demo_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class AppSetting(Base):
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class LangSmithTraceRecord(Base):
    __tablename__ = "langsmith_trace_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    test_execution_id: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    trace_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    run_id: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    project_name: Mapped[str] = mapped_column(String(120), nullable=False, default="fixora-repair-ops")
    scenario: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    executed_agents: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    execution_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    trace_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="local_simulation", index=True)
    cloud_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    share_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


