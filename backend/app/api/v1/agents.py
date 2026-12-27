from fastapi import APIRouter, Depends, HTTPException
from pymongo import DESCENDING
from sqlalchemy.orm import Session

from app.agents.graph import resume_fixora_workflow, run_fixora_workflow
from app.agents.llm_provider import configure_langsmith_env, get_chat_model
from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.models import CallResponse, HumanHandoff, User, Visit
from app.db.mongo import mongo_store, serialize_mongo_doc
from app.db.postgres import get_db
from app.schemas.agents import AgentResumeRequest, AgentRunRequest
from app.services.scheduling import SlotConflictError

router = APIRouter(prefix="/agents", tags=["AI Agents"])


@router.post("/run")
def run_agent_workflow(
    payload: AgentRunRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    visit = db.query(Visit).filter(Visit.id == payload.visit_id).first()
    if visit is None:
        raise HTTPException(status_code=404, detail="Visit not found")

    return run_fixora_workflow(
        db=db,
        visit_id=payload.visit_id,
        keypad_input=payload.keypad_input,
        customer_message=payload.customer_message,
        no_answer=payload.no_answer,
        language=payload.language,
        test_case_tag=payload.test_case_tag,
    )


@router.post("/{run_id}/resume")
def resume_agent_workflow(
    run_id: str,
    payload: AgentResumeRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        return resume_fixora_workflow(
            db=db,
            thread_id=run_id,
            resolution_notes=payload.resolution_notes,
            approved_slot_id=payload.approved_slot_id,
            approved_status=payload.approved_status,
            resolved_by=user.email,
        )
    except SlotConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/overview")
def get_agents_overview(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    settings = get_settings()
    _model, model_label = get_chat_model()
    langsmith_enabled = configure_langsmith_env()

    recent_logs = [
        serialize_mongo_doc(d)
        for d in mongo_store.agent_decision_logs.find().sort("created_at", DESCENDING).limit(20)
    ]
    total_calls = db.query(CallResponse).count()
    escalated_calls = db.query(CallResponse).filter(CallResponse.handoff_required.is_(True)).count()
    open_handoffs = db.query(HumanHandoff).filter(HumanHandoff.status != "resolved").count()

    agents = [
        {
            "id": "calling_agent",
            "name": "Calling Agent",
            "role": "Simulated IVR, DTMF capture, Do-Not-Call & intent override",
            "status": "active",
            "executions": total_calls,
            "escalations": 0,
            "model_adapter": "Deterministic IVR + LangGraph Node",
        },
        {
            "id": "detail_agent",
            "name": "Detail Agent",
            "role": "Bilingual (EN/HI) structured Pydantic JSON extraction & safety detection",
            "status": "active",
            "executions": mongo_store.extracted_customer_details.count_documents({}),
            "escalations": sum(
                1 for log in recent_logs if (log or {}).get("decision") == "human_handoff"
            ),
            "model_adapter": model_label,
        },
        {
            "id": "decision_agent",
            "name": "Decision Agent",
            "role": "Schedule validation, RAG fallback, slot release & human handoff routing",
            "status": "active",
            "executions": mongo_store.agent_decision_logs.count_documents({}),
            "escalations": escalated_calls,
            "model_adapter": f"Deterministic Rules + {model_label}",
        },
    ]

    return {
        "agents": agents,
        "open_handoffs": open_handoffs,
        "mongo_mode": mongo_store.mode,
        "langsmith": {
            "enabled": langsmith_enabled,
            "project": settings.LANGSMITH_PROJECT,
            "endpoint": settings.LANGSMITH_ENDPOINT,
            "note": (
                "Live LangSmith tracing active."
                if langsmith_enabled
                else "LANGSMITH_TRACING is disabled or LANGSMITH_API_KEY is not set; local execution traces are recorded in MongoDB."
            ),
        },
        "recent_executions": recent_logs,
        "workflow_nodes": [
            "START",
            "load_booking",
            "calling_agent",
            "save_call_response",
            "detail_agent",
            "rag_lookup",
            "decision_agent",
            "human_handoff_interrupt",
            "schedule_update",
            "persist_final",
            "END",
        ],
    }

