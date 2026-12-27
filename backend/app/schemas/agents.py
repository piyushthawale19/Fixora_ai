from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ExtractedCustomerDetails(BaseModel):
    appliance: str
    problem: str
    address_landmark: Optional[str] = None
    preferred_date: str
    preferred_time_slot: Optional[str] = None
    language: str = "English"
    is_clear: bool = True
    urgency: str = "normal"  # normal | high | urgent
    missing_fields: List[str] = Field(default_factory=list)
    human_handoff_required: bool = False
    intent: str = "confirm"  # confirm | cancel | reschedule | clarification_needed | urgent_safety_handoff | do_not_call | pricing_inquiry


class AgentDecisionOutput(BaseModel):
    decision: str
    reason: str
    priority: str = "normal"
    human_handoff_required: bool = False
    recommended_slots: List[str] = Field(default_factory=list)
    allocated_waiting_list_id: Optional[int] = None


class AgentRunRequest(BaseModel):
    visit_id: int
    keypad_input: Optional[str] = None
    customer_message: Optional[str] = None
    no_answer: bool = False
    language: Optional[str] = None
    test_case_tag: Optional[str] = None


class AgentResumeRequest(BaseModel):
    resolution_notes: str = Field(min_length=2, max_length=1000)
    approved_slot_id: Optional[str] = None
    approved_status: str = Field(default="confirmed", pattern="^(confirmed|rescheduled|cancelled)$")


class CustomerDetailsSubmitRequest(BaseModel):
    customer_message: str = Field(min_length=2, max_length=1000)
    language: str = Field(default="English", pattern="^(English|Hindi)$")


class AgentWorkflowRunResult(BaseModel):
    thread_id: str
    visit_id: int
    call_response_id: Optional[int] = None
    handoff_id: Optional[int] = None
    calling_outcome: str
    agent_reply: str
    extracted_details: Optional[ExtractedCustomerDetails] = None
    rag_result: Optional[Dict[str, Any]] = None
    decision: AgentDecisionOutput
    execution_trace: List[Dict[str, Any]] = Field(default_factory=list)
    interrupted_for_human: bool = False
    langsmith_project: Optional[str] = None
    langsmith_enabled: bool = False

