from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.rate_limit import SlidingWindowRateLimiter
from app.db.models import LangSmithTraceRecord, User
from app.db.postgres import get_db
from app.services.trace_test_service import (
    get_langsmith_status,
    refresh_trace_record,
    run_all_trace_tests,
    run_failure_trace_test,
    run_handoff_trace_test,
    run_success_trace_test,
    share_trace_record,
    unshare_trace_record,
)

router = APIRouter(prefix="/observability", tags=["Observability & LangSmith"])

trace_rate_limiter = SlidingWindowRateLimiter(max_requests=20, window_seconds=60)


class TraceRunBody(BaseModel):
    test_execution_id: Optional[str] = None


def _require_admin(user: User) -> User:
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator role required for trace test execution.",
        )
    return user


def _serialize_record(r: LangSmithTraceRecord) -> dict:
    return {
        "id": r.id,
        "test_execution_id": r.test_execution_id,
        "trace_id": r.trace_id,
        "run_id": r.run_id,
        "project_name": r.project_name,
        "scenario": r.scenario,
        "executed_agents": r.executed_agents or [],
        "execution_status": r.execution_status,
        "trace_mode": r.trace_mode,
        "cloud_verified": r.cloud_verified,
        "share_url": r.share_url,
        "is_public": r.is_public,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "verified_at": r.verified_at.isoformat() if r.verified_at else None,
        "error_summary": r.error_summary,
    }


@router.get("/status")
def observability_status(_user: User = Depends(get_current_user)):
    return get_langsmith_status()


@router.get("/traces")
def list_traces(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    rows = (
        db.query(LangSmithTraceRecord)
        .order_by(LangSmithTraceRecord.created_at.desc(), LangSmithTraceRecord.id.desc())
        .all()
    )
    items = [_serialize_record(r) for r in rows]
    return {
        "summary": {
            "total": len(items),
            "local_executions": sum(1 for i in items if i["trace_mode"] == "local_simulation"),
            "cloud_traces": sum(1 for i in items if i["cloud_verified"]),
            "cloud_success": sum(1 for i in items if i["cloud_verified"] and i["execution_status"] == "success"),
            "cloud_failed": sum(1 for i in items if i["cloud_verified"] and i["execution_status"] == "failed"),
            "cloud_handoff": sum(1 for i in items if i["cloud_verified"] and i["execution_status"] == "handoff"),
            "success": sum(1 for i in items if i["execution_status"] == "success"),
            "failed": sum(1 for i in items if i["execution_status"] == "failed"),
            "handoff": sum(1 for i in items if i["execution_status"] == "handoff"),
            "shared": sum(1 for i in items if i["is_public"] and i["share_url"]),
        },
        "traces": items,
    }


@router.get("/traces/{run_id}")
def get_trace_detail(
    run_id: str,
    refresh: bool = False,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    try:
        if refresh:
            rec = refresh_trace_record(db, run_id)
        else:
            rec = db.query(LangSmithTraceRecord).filter(LangSmithTraceRecord.run_id == run_id).first()
            if rec is None:
                raise ValueError(f"Trace record '{run_id}' not found.")
        return _serialize_record(rec)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/run-all-tests")
def run_all_tests(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)
    trace_rate_limiter.check(request)
    records = run_all_trace_tests(db)
    return {"executed": len(records), "traces": [_serialize_record(r) for r in records]}


@router.post("/run-success-test")
def run_success_test(
    request: Request,
    body: Optional[TraceRunBody] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)
    trace_rate_limiter.check(request)
    rec = run_success_trace_test(db, test_execution_id=body.test_execution_id if body else None)
    return _serialize_record(rec)


@router.post("/run-failure-test")
def run_failure_test(
    request: Request,
    body: Optional[TraceRunBody] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)
    trace_rate_limiter.check(request)
    rec = run_failure_trace_test(db, test_execution_id=body.test_execution_id if body else None)
    return _serialize_record(rec)


@router.post("/run-handoff-test")
def run_handoff_test(
    request: Request,
    body: Optional[TraceRunBody] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)
    trace_rate_limiter.check(request)
    rec = run_handoff_trace_test(db, test_execution_id=body.test_execution_id if body else None)
    return _serialize_record(rec)


@router.post("/traces/{run_id}/share")
def share_trace(
    run_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)
    try:
        rec = share_trace_record(db, run_id)
        return _serialize_record(rec)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/traces/{run_id}/unshare")
def unshare_trace(
    run_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)
    try:
        rec = unshare_trace_record(db, run_id)
        return _serialize_record(rec)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

