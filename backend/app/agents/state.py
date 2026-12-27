from typing import Any, Dict, List, Optional, TypedDict


class FixoraAgentState(TypedDict, total=False):
    # Input / booking context
    thread_id: str
    visit_id: int
    customer_id: int
    customer_name: str
    customer_language: str
    service_area: str
    appliance: str
    existing_problem: str
    existing_landmark: str
    service_date: str
    existing_slot_id: str
    existing_status: str
    assigned_technician_id: Optional[int]
    do_not_call: bool

    # Simulation input
    keypad_input: Optional[str]
    customer_message: Optional[str]
    no_answer: bool
    requested_language: Optional[str]
    test_case_tag: Optional[str]

    # Agent outputs
    calling_outcome: str
    agent_reply: str
    transcript_messages: List[Dict[str, Any]]
    extracted_details: Optional[Dict[str, Any]]
    rag_result: Optional[Dict[str, Any]]
    decision: Dict[str, Any]

    # Persistence & HITL
    call_response_id: Optional[int]
    handoff_id: Optional[int]
    mongo_transcript_id: Optional[str]
    interrupted_for_human: bool
    human_resolution: Optional[Dict[str, Any]]
    execution_trace: List[Dict[str, Any]]

