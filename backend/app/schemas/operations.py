from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


STANDARD_SLOTS = ["10:00-12:00", "12:00-14:00", "14:00-16:00", "16:00-18:00"]


def mask_phone(phone: str) -> str:
    digits = "".join(c for c in phone if c.isdigit())
    if len(digits) <= 4:
        return "****"
    return f"{phone[:3]} •••• {digits[-4:]}"


class CustomerOut(BaseModel):
    id: int
    name: str
    phone_masked: str
    language: str
    address: str
    service_area: str
    do_not_call: bool
    created_at: datetime


class CustomerUpdate(BaseModel):
    language: Optional[str] = Field(default=None, pattern="^(English|Hindi)$")
    address: Optional[str] = Field(default=None, max_length=255)
    do_not_call: Optional[bool] = None


class TechnicianOut(BaseModel):
    id: int
    name: str
    phone_masked: str
    service_area: str
    supported_appliances: List[str]
    active: bool
    assigned_count: int = 0
    available_slots: List[str] = Field(default_factory=list)


class VisitOut(BaseModel):
    id: int
    customer_id: int
    customer_name: str
    customer_phone_masked: str
    customer_language: str
    customer_do_not_call: bool
    service_area: str
    appliance: str
    problem: str
    address_landmark: str
    service_date: date
    slot_id: str
    status: str
    assigned_technician_id: Optional[int]
    assigned_technician_name: Optional[str] = None
    call_attempts: int
    last_call_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class VisitUpdate(BaseModel):
    problem: Optional[str] = Field(default=None, max_length=500)
    address_landmark: Optional[str] = Field(default=None, max_length=255)
    service_date: Optional[date] = None
    slot_id: Optional[str] = None
    status: Optional[str] = None


class CallSimulationRequest(BaseModel):
    visit_id: int
    keypad_input: Optional[str] = Field(default=None, max_length=8)
    customer_message: Optional[str] = Field(default=None, max_length=1000)
    no_answer: bool = False
    language: Optional[str] = Field(default=None, pattern="^(English|Hindi)$")
    tag: Optional[str] = None


class CampaignStartRequest(BaseModel):
    service_date: Optional[date] = None
    visit_ids: Optional[List[int]] = None


class CallResponseOut(BaseModel):
    id: int
    visit_id: int
    customer_id: int
    customer_name: str
    customer_phone_masked: str
    appliance: str
    service_date: date
    slot_id: str
    response_type: str
    keypad_input: Optional[str]
    response_text: Optional[str]
    call_status: str
    agent_decision: Optional[str]
    decision_reason: Optional[str]
    handoff_required: bool
    mongo_transcript_id: Optional[str]
    created_at: datetime


class CallDetailOut(BaseModel):
    call: CallResponseOut
    transcript: Optional[Dict[str, Any]] = None
    extracted_details: Optional[Dict[str, Any]] = None
    decision_log: Optional[Dict[str, Any]] = None


class ScheduleSlotOut(BaseModel):
    slot_id: str
    technician_id: int
    technician_name: str
    service_area: str
    service_date: date
    is_booked: bool
    visit_id: Optional[int] = None
    customer_name: Optional[str] = None
    appliance: Optional[str] = None
    address_landmark: Optional[str] = None
    visit_status: Optional[str] = None


class ScheduleAllocateRequest(BaseModel):
    visit_id: int
    technician_id: int
    service_date: date
    slot_id: str


class WaitingListOut(BaseModel):
    id: int
    customer_id: int
    customer_name: str
    customer_phone_masked: str
    appliance: str
    service_area: str
    preferred_date: date
    preferred_slot: str
    priority: str
    status: str
    allocated_visit_id: Optional[int]
    created_at: datetime


class WaitingListAllocateRequest(BaseModel):
    waiting_list_id: int
    technician_id: Optional[int] = None
    slot_id: Optional[str] = None
    service_date: Optional[date] = None


class HumanHandoffOut(BaseModel):
    id: int
    visit_id: int
    customer_id: int
    customer_name: str
    appliance: str
    slot_id: str
    service_date: date
    thread_id: Optional[str]
    priority: str
    reason: str
    safety_alert: bool
    status: str
    resolution_notes: Optional[str]
    resolved_by: Optional[str]
    resolved_at: Optional[datetime]
    created_at: datetime


class HandoffResolveRequest(BaseModel):
    resolution_notes: str = Field(min_length=3, max_length=1000)
    new_visit_status: Optional[str] = Field(
        default="confirmed",
        pattern="^(confirmed|rescheduled|cancelled|completed|human_handoff)$",
    )
    new_slot_id: Optional[str] = None


class KnowledgeDocCreate(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    category: str = Field(pattern="^(faq|price_list)$")
    content: str = Field(min_length=5, max_length=2000)
    is_demo_only: bool = True


class KnowledgeDocUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=160)
    category: Optional[str] = Field(default=None, pattern="^(faq|price_list)$")
    content: Optional[str] = Field(default=None, min_length=5, max_length=2000)


class KnowledgeDocOut(BaseModel):
    id: int
    title: str
    category: str
    content: str
    is_demo_only: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RagQueryRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)


class RagQueryResponse(BaseModel):
    question: str
    answered: bool
    answer: str
    confidence: float
    escalate_to_human: bool
    escalation_reason: Optional[str] = None
    sources: List[Dict[str, Any]] = Field(default_factory=list)


class SettingsOut(BaseModel):
    business_name: str
    operating_hours: str
    timezone: str
    service_date: date
    fixed_demo_date: Optional[str]
    default_language: str
    notifications_enabled: bool
    llm_provider: str
    llm_mode_description: str
    langsmith_enabled: bool
    langsmith_project: str
    mongo_mode: str
    admin_name: str
    admin_email: str


class SettingsUpdateRequest(BaseModel):
    business_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    operating_hours: Optional[str] = Field(default=None, min_length=4, max_length=120)
    default_language: Optional[str] = Field(default=None, pattern="^(English|Hindi)$")
    notifications_enabled: Optional[bool] = None


class DashboardSummaryOut(BaseModel):
    service_date: date
    timezone: str
    total_visits: int
    confirmed_visits: int
    pending_confirmations: int
    cancellation_requests: int
    rescheduling_requests: int
    no_answer_calls: int
    available_technicians: int
    waiting_list_customers: int
    urgent_cases: int
    human_handoffs: int
    status_distribution: List[Dict[str, Any]]
    technician_summary: List[TechnicianOut]
    recent_calls: List[CallResponseOut]
    alerts: List[Dict[str, Any]]

