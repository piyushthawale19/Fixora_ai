from datetime import datetime, timezone
import time
from typing import Any, Dict, List, Optional
import uuid

from langchain_core.tracers.langchain import wait_for_all_tracers
from langgraph.graph import END, START, StateGraph
from langsmith import Client, traceable
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.agents.calling_agent import run_calling_agent
from app.agents.detail_agent import run_detail_agent
from app.agents.graph import _build_graph
from app.agents.llm_provider import configure_langsmith_env
from app.agents.state import FixoraAgentState
from app.core.config import get_settings
from app.db.models import Base, LangSmithTraceRecord, Visit
from app.services.seed import reset_and_seed


class ControlledTraceTestError(RuntimeError):
    """Controlled exception raised inside the failure test workflow node."""


def _create_isolated_demo_session() -> tuple[Any, Session]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _fk(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=engine)
    SessionLocalTest = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    test_db = SessionLocalTest()
    reset_and_seed(test_db, include_mongo=False)
    return engine, test_db


def _build_controlled_failure_graph():
    """Real LangGraph StateGraph that executes Calling + Detail nodes then raises a controlled error."""

    def load_mock_visit(state: FixoraAgentState) -> Dict[str, Any]:
        trace = list(state.get("execution_trace") or [])
        trace.append({"agent": "load_booking", "timestamp": datetime.now(timezone.utc).isoformat()})
        return {
            "customer_id": 999,
            "customer_name": "Mock Test Customer",
            "customer_language": "English",
            "service_area": "South Delhi",
            "appliance": "Washing Machine",
            "existing_problem": "Spin cycle check",
            "existing_landmark": "City Mall",
            "service_date": "2026-12-28",
            "existing_slot_id": "14:00-16:00",
            "existing_status": "scheduled",
            "do_not_call": False,
            "execution_trace": trace,
        }

    def controlled_failure_node(_state: FixoraAgentState) -> Dict[str, Any]:
        raise ControlledTraceTestError(
            "Controlled test failure: simulated downstream booking validation exception in Decision node."
        )

    builder = StateGraph(FixoraAgentState)
    builder.add_node("load_booking", load_mock_visit)
    builder.add_node("calling_agent", run_calling_agent)
    builder.add_node("detail_agent", run_detail_agent)
    builder.add_node("controlled_failure_node", controlled_failure_node)

    builder.add_edge(START, "load_booking")
    builder.add_edge("load_booking", "calling_agent")
    builder.add_edge("calling_agent", "detail_agent")
    builder.add_edge("detail_agent", "controlled_failure_node")
    builder.add_edge("controlled_failure_node", END)
    return builder.compile()


def get_langsmith_status() -> Dict[str, Any]:
    settings = get_settings()
    enabled = configure_langsmith_env()
    has_key = bool(settings.LANGSMITH_API_KEY and settings.LANGSMITH_API_KEY.strip())
    connected = False
    reason = None

    if not has_key:
        reason = "LANGSMITH_API_KEY is missing. Add LANGSMITH_TRACING=true and LANGSMITH_API_KEY to .env and restart the backend."
    elif not enabled:
        reason = "LANGSMITH_TRACING is set to false. Set LANGSMITH_TRACING=true in .env and restart the backend."
    else:
        try:
            client = Client(
                api_url=settings.LANGSMITH_ENDPOINT,
                api_key=settings.LANGSMITH_API_KEY.strip(),
            )
            list(client.list_projects(limit=1))
            connected = True
        except Exception as exc:
            err_msg = str(exc)
            if "401" in err_msg or "403" in err_msg or "Unauthorized" in err_msg:
                reason = "LangSmith authentication failed (invalid LANGSMITH_API_KEY or insufficient permissions)."
            else:
                reason = f"LangSmith network/API check failed ({type(exc).__name__})."

    return {
        "cloud_status": "Cloud Connected" if connected else "Cloud Disconnected",
        "tracing_enabled": enabled,
        "api_key_configured": has_key,
        "connected": connected,
        "project_name": settings.LANGSMITH_PROJECT,
        "endpoint": settings.LANGSMITH_ENDPOINT,
        "reason": reason,
    }


def _sync_and_share_langsmith_run(
    run_id: str,
    auto_share: bool = True,
) -> Dict[str, Any]:
    """Wait for LangSmith ingestion, verify the actual run, and optionally create/reuse a share URL."""
    settings = get_settings()
    if not (settings.LANGSMITH_TRACING and settings.LANGSMITH_API_KEY and settings.LANGSMITH_API_KEY.strip()):
        msg = (
            "Local simulation only — LANGSMITH_TRACING is false."
            if (settings.LANGSMITH_API_KEY and settings.LANGSMITH_API_KEY.strip())
            else "Local simulation only — LANGSMITH_API_KEY is not configured."
        )
        return {
            "verified": False,
            "trace_mode": "local_simulation",
            "trace_id": None,
            "share_url": None,
            "is_public": False,
            "verified_at": None,
            "note": msg,
        }

    wait_for_all_tracers()
    client = Client(
        api_url=settings.LANGSMITH_ENDPOINT,
        api_key=settings.LANGSMITH_API_KEY.strip(),
    )

    run_obj = None
    for _ in range(8):
        try:
            run_obj = client.read_run(run_id)
            break
        except Exception:
            time.sleep(1.0)

    if run_obj is None:
        return {
            "verified": False,
            "trace_mode": "cloud_pending",
            "trace_id": None,
            "share_url": None,
            "is_public": False,
            "verified_at": None,
            "note": f"Trace {run_id} submitted; awaiting LangSmith cloud ingestion.",
        }

    share_url: Optional[str] = None
    is_public = False
    share_note: Optional[str] = None
    trace_mode = "cloud_verified"

    if auto_share:
        try:
            if client.run_is_shared(run_id):
                share_url = client.read_run_shared_link(run_id)
            else:
                share_url = client.share_run(run_id)
            is_public = bool(share_url)
            if not is_public:
                trace_mode = "sharing_failed"
                share_note = "LangSmith share_run returned empty URL."
        except Exception as exc:
            trace_mode = "sharing_failed"
            share_note = f"Sharing failed ({type(exc).__name__}): {exc}"

    return {
        "verified": True,
        "trace_mode": trace_mode,
        "trace_id": str(getattr(run_obj, "trace_id", run_id)),
        "share_url": share_url,
        "is_public": is_public,
        "verified_at": datetime.now(timezone.utc),
        "note": share_note,
    }


def _save_trace_record(
    db: Session,
    *,
    test_execution_id: str,
    run_id: str,
    trace_id: Optional[str],
    scenario: str,
    executed_agents: List[str],
    execution_status: str,
    trace_mode: str,
    cloud_verified: bool,
    share_url: Optional[str],
    is_public: bool,
    verified_at: Optional[datetime],
    error_summary: Optional[str],
) -> LangSmithTraceRecord:
    settings = get_settings()
    existing = (
        db.query(LangSmithTraceRecord)
        .filter(LangSmithTraceRecord.test_execution_id == test_execution_id)
        .first()
    )
    if existing is not None:
        return existing

    record = LangSmithTraceRecord(
        test_execution_id=test_execution_id,
        trace_id=trace_id or run_id,
        run_id=run_id,
        project_name=settings.LANGSMITH_PROJECT,
        scenario=scenario,
        executed_agents=executed_agents,
        execution_status=execution_status,
        trace_mode=trace_mode,
        cloud_verified=cloud_verified,
        share_url=share_url,
        is_public=is_public,
        verified_at=verified_at,
        error_summary=error_summary,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def run_success_trace_test(db: Session, test_execution_id: Optional[str] = None) -> LangSmithTraceRecord:
    """TRACE A: Successful appointment confirmation through the full Fixora LangGraph workflow."""
    configure_langsmith_env()
    exec_id = test_execution_id or f"success-{uuid.uuid4().hex[:10]}"
    existing = db.query(LangSmithTraceRecord).filter(LangSmithTraceRecord.test_execution_id == exec_id).first()
    if existing:
        return existing

    run_uuid = uuid.uuid4()
    run_id = str(run_uuid)
    tags = ["fixora", "successful-execution", "calling-agent", "detail-agent", "decision-agent"]
    settings = get_settings()
    metadata = {
        "application": "fixora",
        "environment": "demo",
        "assignment": "voice-ai-agent",
        "agent_id": settings.LANGSMITH_AGENT_ID,
        "agent_environment": settings.LANGSMITH_AGENT_ENVIRONMENT,
        "test_run": True,
        "test_case": "successful_confirmation",
        "test_execution_id": exec_id,
    }

    engine, test_db = _create_isolated_demo_session()
    executed_agents: List[str] = []
    try:
        visit = test_db.query(Visit).order_by(Visit.id).all()[1]
        graph = _build_graph(test_db)

        @traceable(name="fixora_trace_a_successful_confirmation", tags=tags, metadata=metadata)
        def _invoke():
            return graph.invoke(
                {
                    "thread_id": f"trace-test-{exec_id}",
                    "visit_id": visit.id,
                    "keypad_input": "1",
                    "customer_message": (
                        "Yes, I confirm tomorrow's washing machine repair visit. "
                        "The machine is not draining water. My landmark is City Mall. "
                        "I prefer 2 PM to 4 PM."
                    ),
                    "no_answer": False,
                    "requested_language": "English",
                    "test_case_tag": "successful-execution",
                    "execution_trace": [],
                },
                config={
                    "run_id": run_uuid,
                    "run_name": f"fixora-success-{exec_id}",
                    "tags": tags,
                    "metadata": metadata,
                    "configurable": {"thread_id": f"trace-test-{exec_id}"},
                },
            )

        res = _invoke()
        executed_agents = [str(step.get("agent")) for step in (res.get("execution_trace") or []) if step.get("agent")]
    finally:
        test_db.close()
        engine.dispose()

    ls_info = _sync_and_share_langsmith_run(run_id, auto_share=True)
    return _save_trace_record(
        db,
        test_execution_id=exec_id,
        run_id=run_id,
        trace_id=ls_info["trace_id"],
        scenario="Trace A: Successful Execution",
        executed_agents=executed_agents or ["load_booking", "calling_agent", "detail_agent", "decision_agent"],
        execution_status="success",
        trace_mode=ls_info["trace_mode"],
        cloud_verified=ls_info["verified"],
        share_url=ls_info["share_url"],
        is_public=ls_info["is_public"],
        verified_at=ls_info["verified_at"],
        error_summary=ls_info["note"],
    )


def run_failure_trace_test(db: Session, test_execution_id: Optional[str] = None) -> LangSmithTraceRecord:
    """TRACE B: Controlled failure execution raising an actual exception inside a LangGraph node."""
    configure_langsmith_env()
    exec_id = test_execution_id or f"failure-{uuid.uuid4().hex[:10]}"
    existing = db.query(LangSmithTraceRecord).filter(LangSmithTraceRecord.test_execution_id == exec_id).first()
    if existing:
        return existing

    run_uuid = uuid.uuid4()
    run_id = str(run_uuid)
    tags = ["fixora", "failed-execution", "controlled-test-failure"]
    metadata = {
        "application": "fixora",
        "environment": "demo",
        "assignment": "voice-ai-agent",
        "test_run": True,
        "test_case": "controlled_failure",
        "test_execution_id": exec_id,
    }

    graph = _build_controlled_failure_graph()
    error_summary = ""

    @traceable(name="fixora_trace_b_controlled_failure", tags=tags, metadata=metadata)
    def _invoke():
        return graph.invoke(
            {
                "thread_id": f"trace-test-{exec_id}",
                "visit_id": 999,
                "keypad_input": "1",
                "customer_message": "My washing machine is not spinning, near City Mall, 14:00-16:00.",
                "no_answer": False,
                "execution_trace": [],
            },
            config={
                "run_id": run_uuid,
                "run_name": f"fixora-failure-{exec_id}",
                "tags": tags,
                "metadata": metadata,
            },
        )

    try:
        _invoke()
    except ControlledTraceTestError as exc:
        error_summary = f"{type(exc).__name__}: {exc} (failed_node=controlled_failure_node)"
    except Exception as exc:
        error_summary = f"{type(exc).__name__}: {exc}"

    ls_info = _sync_and_share_langsmith_run(run_id, auto_share=True)
    if ls_info["note"]:
        error_summary = f"{error_summary} | {ls_info['note']}"

    return _save_trace_record(
        db,
        test_execution_id=exec_id,
        run_id=run_id,
        trace_id=ls_info["trace_id"],
        scenario="Trace B: Controlled Failure",
        executed_agents=["load_booking", "calling_agent", "detail_agent", "controlled_failure_node"],
        execution_status="failed",
        trace_mode=ls_info["trace_mode"],
        cloud_verified=ls_info["verified"],
        share_url=ls_info["share_url"],
        is_public=ls_info["is_public"],
        verified_at=ls_info["verified_at"],
        error_summary=error_summary,
    )


def run_handoff_trace_test(db: Session, test_execution_id: Optional[str] = None) -> LangSmithTraceRecord:
    """TRACE C: Human handoff execution for urgent safety report ('burning smell')."""
    configure_langsmith_env()
    exec_id = test_execution_id or f"handoff-{uuid.uuid4().hex[:10]}"
    existing = db.query(LangSmithTraceRecord).filter(LangSmithTraceRecord.test_execution_id == exec_id).first()
    if existing:
        return existing

    run_uuid = uuid.uuid4()
    run_id = str(run_uuid)
    tags = ["fixora", "human-handoff", "urgent-case", "decision-agent"]
    metadata = {
        "application": "fixora",
        "environment": "demo",
        "assignment": "voice-ai-agent",
        "test_run": True,
        "test_case": "urgent_human_handoff",
        "test_execution_id": exec_id,
    }

    engine, test_db = _create_isolated_demo_session()
    executed_agents: List[str] = []
    decision_reason = ""
    try:
        visit = test_db.query(Visit).order_by(Visit.id).all()[0]
        graph = _build_graph(test_db)

        @traceable(name="fixora_trace_c_human_handoff", tags=tags, metadata=metadata)
        def _invoke():
            return graph.invoke(
                {
                    "thread_id": f"trace-test-{exec_id}",
                    "visit_id": visit.id,
                    "keypad_input": "1",
                    "customer_message": "My washing machine is producing a burning smell.",
                    "no_answer": False,
                    "requested_language": "English",
                    "test_case_tag": "human-handoff",
                    "execution_trace": [],
                },
                config={
                    "run_id": run_uuid,
                    "run_name": f"fixora-handoff-{exec_id}",
                    "tags": tags,
                    "metadata": metadata,
                    "configurable": {"thread_id": f"trace-test-{exec_id}"},
                },
            )

        res = _invoke()
        executed_agents = [str(step.get("agent")) for step in (res.get("execution_trace") or []) if step.get("agent")]
        decision_reason = (res.get("decision") or {}).get("reason") or ""
    finally:
        test_db.close()
        engine.dispose()

    ls_info = _sync_and_share_langsmith_run(run_id, auto_share=True)
    return _save_trace_record(
        db,
        test_execution_id=exec_id,
        run_id=run_id,
        trace_id=ls_info["trace_id"],
        scenario="Trace C: Human Handoff",
        executed_agents=executed_agents or ["load_booking", "calling_agent", "detail_agent", "decision_agent"],
        execution_status="handoff",
        trace_mode=ls_info["trace_mode"],
        cloud_verified=ls_info["verified"],
        share_url=ls_info["share_url"],
        is_public=ls_info["is_public"],
        verified_at=ls_info["verified_at"],
        error_summary=ls_info["note"] or decision_reason,
    )


def run_all_trace_tests(db: Session) -> List[LangSmithTraceRecord]:
    return [
        run_success_trace_test(db),
        run_failure_trace_test(db),
        run_handoff_trace_test(db),
    ]


def refresh_trace_record(db: Session, run_id: str) -> LangSmithTraceRecord:
    record = db.query(LangSmithTraceRecord).filter(LangSmithTraceRecord.run_id == run_id).first()
    if record is None:
        raise ValueError(f"Trace record '{run_id}' not found.")
    ls_info = _sync_and_share_langsmith_run(run_id, auto_share=not record.is_public)
    record.trace_mode = ls_info["trace_mode"]
    record.cloud_verified = ls_info["verified"]
    if ls_info["verified"]:
        record.trace_id = ls_info["trace_id"]
        record.verified_at = ls_info["verified_at"]
        if ls_info["share_url"]:
            record.share_url = ls_info["share_url"]
            record.is_public = ls_info["is_public"]
    db.commit()
    db.refresh(record)
    return record


def share_trace_record(db: Session, run_id: str) -> LangSmithTraceRecord:
    record = db.query(LangSmithTraceRecord).filter(LangSmithTraceRecord.run_id == run_id).first()
    if record is None:
        raise ValueError(f"Trace record '{run_id}' not found.")

    if record.share_url and record.is_public:
        return record

    settings = get_settings()
    if not (settings.LANGSMITH_TRACING and settings.LANGSMITH_API_KEY):
        raise PermissionError("LANGSMITH_API_KEY is not configured in the backend environment.")

    client = Client(
        api_url=settings.LANGSMITH_ENDPOINT,
        api_key=settings.LANGSMITH_API_KEY,
    )
    if client.run_is_shared(run_id):
        url = client.read_run_shared_link(run_id)
    else:
        url = client.share_run(run_id)
    record.share_url = url
    record.is_public = bool(url)
    record.verified_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(record)
    return record


def unshare_trace_record(db: Session, run_id: str) -> LangSmithTraceRecord:
    record = db.query(LangSmithTraceRecord).filter(LangSmithTraceRecord.run_id == run_id).first()
    if record is None:
        raise ValueError(f"Trace record '{run_id}' not found.")

    settings = get_settings()
    if settings.LANGSMITH_TRACING and settings.LANGSMITH_API_KEY and record.is_public:
        client = Client(
            api_url=settings.LANGSMITH_ENDPOINT,
            api_key=settings.LANGSMITH_API_KEY,
        )
        client.unshare_run(run_id)

    record.share_url = None
    record.is_public = False
    db.commit()
    db.refresh(record)
    return record

