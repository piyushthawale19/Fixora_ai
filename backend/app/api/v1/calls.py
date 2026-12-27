from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo import DESCENDING
from sqlalchemy.orm import Session

from app.agents.graph import run_fixora_workflow
from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.models import CallResponse, User, Visit
from app.db.mongo import mongo_store, serialize_mongo_doc
from app.db.postgres import get_db
from app.schemas.operations import (
    CallDetailOut,
    CallResponseOut,
    CallSimulationRequest,
    CampaignStartRequest,
    mask_phone,
)

router = APIRouter(tags=["Calls & Campaigns"])


def _call_to_out(c: CallResponse) -> CallResponseOut:
    return CallResponseOut(
        id=c.id,
        visit_id=c.visit_id,
        customer_id=c.customer_id,
        customer_name=c.customer.name,
        customer_phone_masked=mask_phone(c.customer.phone),
        appliance=c.visit.appliance,
        service_date=c.visit.service_date,
        slot_id=c.visit.slot_id,
        response_type=c.response_type,
        keypad_input=c.keypad_input,
        response_text=c.response_text,
        call_status=c.call_status,
        agent_decision=c.agent_decision,
        decision_reason=c.decision_reason,
        handoff_required=c.handoff_required,
        mongo_transcript_id=c.mongo_transcript_id,
        created_at=c.created_at,
    )


@router.post("/campaigns/start")
def start_campaign(
    payload: CampaignStartRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """Run deterministic simulated confirmation calls across pending tomorrow visits (respecting Do-Not-Call)."""
    settings = get_settings()
    target_date = payload.service_date or settings.get_service_date()

    q = db.query(Visit).filter(Visit.service_date == target_date)
    if payload.visit_ids:
        q = q.filter(Visit.id.in_(payload.visit_ids))
    else:
        q = q.filter(Visit.status.in_(["scheduled", "no_answer"]))

    visits = q.order_by(Visit.id).all()
    results = []
    for idx, v in enumerate(visits):
        if v.customer.do_not_call:
            res = run_fixora_workflow(db=db, visit_id=v.id, keypad_input=None, customer_message=None)
        elif idx % 4 == 1:
            # Realistic campaign mix: confirm with details
            msg = (
                f"Confirmed, {v.problem}. Landmark {v.address_landmark}. {v.slot_id}"
                if v.customer.language == "English"
                else f"जी हाँ कन्फर्म है, {v.problem}, लैंडमार्क {v.address_landmark}, {v.slot_id}"
            )
            res = run_fixora_workflow(
                db=db, visit_id=v.id, keypad_input="1", customer_message=msg, language=v.customer.language
            )
        elif idx % 4 == 2:
            res = run_fixora_workflow(db=db, visit_id=v.id, no_answer=True)
        else:
            res = run_fixora_workflow(
                db=db,
                visit_id=v.id,
                keypad_input="1",
                customer_message=f"Confirmed for {v.slot_id}, landmark {v.address_landmark}.",
            )
        results.append(
            {
                "visit_id": v.id,
                "customer_name": v.customer.name,
                "calling_outcome": res["calling_outcome"],
                "decision": res["decision"].get("decision"),
                "interrupted_for_human": res["interrupted_for_human"],
            }
        )

    return {"processed": len(results), "service_date": target_date.isoformat(), "results": results}


@router.post("/calls/simulate")
def simulate_call(
    payload: CallSimulationRequest,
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
        test_case_tag=payload.tag,
    )


@router.get("/calls", response_model=List[CallResponseOut])
def list_calls(
    response_type: Optional[str] = Query(default=None),
    handoff_only: bool = Query(default=False),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(CallResponse)
    if response_type:
        q = q.filter(CallResponse.response_type == response_type)
    if handoff_only:
        q = q.filter(CallResponse.handoff_required.is_(True))
    rows = (
        q.order_by(CallResponse.created_at.desc(), CallResponse.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return [_call_to_out(c) for c in rows]


@router.get("/calls/{call_id}", response_model=CallDetailOut)
def get_call_detail(
    call_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    c = db.query(CallResponse).filter(CallResponse.id == call_id).first()
    if c is None:
        raise HTTPException(status_code=404, detail="Call log not found")

    transcript_doc = (
        mongo_store.find_by_id("call_transcripts", c.mongo_transcript_id)
        if c.mongo_transcript_id
        else None
    )
    if transcript_doc is None:
        transcript_doc = mongo_store.call_transcripts.find_one(
            {"visit_id": c.visit_id}, sort=[("created_at", DESCENDING)]
        )

    thread_id = transcript_doc.get("thread_id") if transcript_doc else None
    thread_filter = {"thread_id": thread_id} if thread_id else {"visit_id": c.visit_id}

    extracted_doc = mongo_store.extracted_customer_details.find_one(
        thread_filter, sort=[("created_at", DESCENDING)]
    )
    decision_doc = mongo_store.agent_decision_logs.find_one(
        thread_filter, sort=[("created_at", DESCENDING)]
    )

    return CallDetailOut(
        call=_call_to_out(c),
        transcript=serialize_mongo_doc(transcript_doc),
        extracted_details=serialize_mongo_doc(extracted_doc),
        decision_log=serialize_mongo_doc(decision_doc),
    )

