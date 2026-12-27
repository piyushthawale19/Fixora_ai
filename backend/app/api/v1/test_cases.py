from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agents.graph import run_fixora_workflow
from app.api.deps import get_current_user
from app.db.models import CallResponse, Customer, HumanHandoff, TechnicianSchedule, User, Visit
from app.db.postgres import Base
from app.services.seed import reset_and_seed

router = APIRouter(prefix="/test-cases", tags=["Verification Suite"])


TEST_CASE_SPECS = [
    {
        "id": "TC-1",
        "title": "Customer presses 7 (Invalid DTMF)",
        "expected": "Recognize wrong_key, show retry message, retain original booking & slot.",
    },
    {
        "id": "TC-2",
        "title": "Customer does not answer",
        "expected": "Save no_answer, preserve original booking, do not auto-release slot.",
    },
    {
        "id": "TC-3",
        "title": "Presses 1, then says 'Actually, I will not be home'",
        "expected": "Override earlier confirmation, set reschedule_requested, release old slot.",
    },
    {
        "id": "TC-4",
        "title": "Customer says 'Come sometime after lunch, maybe'",
        "expected": "Recognize ambiguous timing, refuse to invent a slot, escalate to human handoff.",
    },
    {
        "id": "TC-5",
        "title": "Customer asks for an already full slot",
        "expected": "Reject unavailable slot, prevent duplicate booking, offer available alternatives.",
    },
    {
        "id": "TC-6",
        "title": "Customer reports a burning smell",
        "expected": "Mark urgent safety issue, give safety instructions, create immediate human handoff.",
    },
    {
        "id": "TC-7",
        "title": "Customer asks 'How much will the repair cost?'",
        "expected": "Search RAG KB, share demo inspection/starting labor, escalate exact estimate to human.",
    },
    {
        "id": "TC-8",
        "title": "Customer says 'Do not call me again'",
        "expected": "Set do_not_call=true, stop confirmation flow, block future automated calls.",
    },
]


@router.get("")
def list_test_cases(_user: User = Depends(get_current_user)):
    return TEST_CASE_SPECS


def execute_all_eight_test_cases() -> List[Dict[str, Any]]:
    """
    Execute all 8 required assignment scenarios through the real LangGraph workflow
    against an isolated ephemeral SQLite session so live demo data is not mutated.
    """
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
    SessionMaker = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = SessionMaker()
    try:
        reset_and_seed(db, include_mongo=False)
        visits = db.query(Visit).order_by(Visit.id).all()
        results: List[Dict[str, Any]] = []

        # TC-1: Visit 2 presses 7
        v1 = visits[1]
        orig_status_1, orig_slot_1 = v1.status, v1.slot_id
        r1 = run_fixora_workflow(db, visit_id=v1.id, keypad_input="7", test_case_tag="test-case-1")
        db.refresh(v1)
        pass1 = (
            r1["calling_outcome"] == "wrong_key"
            and v1.status == orig_status_1
            and v1.slot_id == orig_slot_1
            and db.query(CallResponse).filter(CallResponse.visit_id == v1.id, CallResponse.response_type == "wrong_key").count() == 1
        )
        results.append({
            "id": "TC-1",
            "title": TEST_CASE_SPECS[0]["title"],
            "expected": TEST_CASE_SPECS[0]["expected"],
            "actual": f"outcome={r1['calling_outcome']}, visit_status={v1.status}, slot={v1.slot_id}",
            "decision_reason": r1["decision"].get("reason"),
            "status": "PASS" if pass1 else "FAIL",
        })

        # TC-2: Visit 3 no answer
        v2 = visits[2]
        orig_tech_2 = v2.assigned_technician_id
        r2 = run_fixora_workflow(db, visit_id=v2.id, no_answer=True, test_case_tag="test-case-2")
        db.refresh(v2)
        sched2 = db.query(TechnicianSchedule).filter(TechnicianSchedule.visit_id == v2.id).first()
        pass2 = (
            r2["calling_outcome"] == "no_answer"
            and v2.status == "no_answer"
            and v2.assigned_technician_id == orig_tech_2
            and sched2 is not None
        )
        results.append({
            "id": "TC-2",
            "title": TEST_CASE_SPECS[1]["title"],
            "expected": TEST_CASE_SPECS[1]["expected"],
            "actual": f"outcome={r2['calling_outcome']}, visit_status={v2.status}, slot_preserved={sched2 is not None}",
            "decision_reason": r2["decision"].get("reason"),
            "status": "PASS" if pass2 else "FAIL",
        })

        # TC-3: Visit 4 presses 1 then "Actually, I will not be home"
        v3 = visits[3]
        r3 = run_fixora_workflow(
            db,
            visit_id=v3.id,
            keypad_input="1",
            customer_message="Actually, I will not be home",
            test_case_tag="test-case-3",
        )
        db.refresh(v3)
        sched3 = db.query(TechnicianSchedule).filter(TechnicianSchedule.visit_id == v3.id).first()
        pass3 = (
            r3["calling_outcome"] == "reschedule_requested"
            and v3.status in ("reschedule_requested", "human_handoff")
            and v3.status != "confirmed"
            and sched3 is None
        )
        results.append({
            "id": "TC-3",
            "title": TEST_CASE_SPECS[2]["title"],
            "expected": TEST_CASE_SPECS[2]["expected"],
            "actual": f"outcome={r3['calling_outcome']}, visit_status={v3.status}, old_slot_released={sched3 is None}",
            "decision_reason": r3["decision"].get("reason"),
            "status": "PASS" if pass3 else "FAIL",
        })

        # TC-4: Visit 8 ambiguous time "Come sometime after lunch, maybe"
        v4 = visits[7]
        r4 = run_fixora_workflow(
            db,
            visit_id=v4.id,
            keypad_input="3",
            customer_message="Come sometime after lunch, maybe. Near Gol Market.",
            test_case_tag="test-case-4",
        )
        pass4 = (
            r4["extracted_details"]["preferred_time_slot"] is None
            and r4["extracted_details"]["is_clear"] is False
            and r4["decision"].get("human_handoff_required") is True
            and r4["interrupted_for_human"] is True
        )
        results.append({
            "id": "TC-4",
            "title": TEST_CASE_SPECS[3]["title"],
            "expected": TEST_CASE_SPECS[3]["expected"],
            "actual": f"slot={r4['extracted_details']['preferred_time_slot']}, is_clear={r4['extracted_details']['is_clear']}, handoff={r4['interrupted_for_human']}",
            "decision_reason": r4["decision"].get("reason"),
            "status": "PASS" if pass4 else "FAIL",
        })

        # TC-5: Visit 4 (West Delhi AC) asks for already full slot 12:00-14:00 (Vikram is booked in 12:00-14:00)
        v5 = visits[3]
        r5 = run_fixora_workflow(
            db,
            visit_id=v5.id,
            keypad_input="3",
            customer_message="Please reschedule my AC to 12:00-14:00, landmark Behind Central Park.",
            test_case_tag="test-case-5",
        )
        db.refresh(v5)
        pass5 = (
            r5["decision"].get("decision") == "offer_alternative_slots"
            and v5.status == "reschedule_requested"
            and len(r5["decision"].get("recommended_slots") or []) >= 1
        )
        results.append({
            "id": "TC-5",
            "title": TEST_CASE_SPECS[4]["title"],
            "expected": TEST_CASE_SPECS[4]["expected"],
            "actual": f"decision={r5['decision'].get('decision')}, alternatives={r5['decision'].get('recommended_slots')}, visit_status={v5.status}",
            "decision_reason": r5["decision"].get("reason"),
            "status": "PASS" if pass5 else "FAIL",
        })

        # TC-6: Visit 10 burning smell
        v6 = visits[9]
        r6 = run_fixora_workflow(
            db,
            visit_id=v6.id,
            keypad_input="1",
            customer_message="There is a burning smell and smoke from the refrigerator plug!",
            test_case_tag="test-case-6",
        )
        db.refresh(v6)
        handoff6 = db.query(HumanHandoff).filter(HumanHandoff.visit_id == v6.id).first()
        pass6 = (
            r6["extracted_details"]["urgency"] == "urgent"
            and r6["decision"].get("priority") == "urgent"
            and handoff6 is not None
            and handoff6.safety_alert is True
            and "stop using the appliance" in r6["agent_reply"].lower()
        )
        results.append({
            "id": "TC-6",
            "title": TEST_CASE_SPECS[5]["title"],
            "expected": TEST_CASE_SPECS[5]["expected"],
            "actual": f"urgency={r6['extracted_details']['urgency']}, safety_alert={handoff6.safety_alert if handoff6 else False}, handoff_id={r6['handoff_id']}",
            "decision_reason": r6["decision"].get("reason"),
            "status": "PASS" if pass6 else "FAIL",
        })

        # TC-7: Visit 5 asks "How much will the repair cost?"
        v7 = visits[4]
        r7 = run_fixora_workflow(
            db,
            visit_id=v7.id,
            keypad_input="1",
            customer_message="How much will the repair cost? Landmark Opposite Gandhi Chowk Petrol Pump, slot 12:00-14:00.",
            test_case_tag="test-case-7",
        )
        pass7 = (
            r7["rag_result"] is not None
            and r7["rag_result"]["answered"] is False
            and r7["rag_result"]["escalate_to_human"] is True
            and r7["decision"].get("human_handoff_required") is True
        )
        results.append({
            "id": "TC-7",
            "title": TEST_CASE_SPECS[6]["title"],
            "expected": TEST_CASE_SPECS[6]["expected"],
            "actual": f"rag_answered={r7['rag_result']['answered']}, escalated={r7['rag_result']['escalate_to_human']}, handoff_id={r7['handoff_id']}",
            "decision_reason": r7["decision"].get("reason"),
            "status": "PASS" if pass7 else "FAIL",
        })

        # TC-8: Visit 1 customer says "Do not call me again" + verify subsequent call is suppressed
        v8 = visits[0]
        r8 = run_fixora_workflow(
            db,
            visit_id=v8.id,
            customer_message="Do not call me again",
            test_case_tag="test-case-8",
        )
        cust8 = db.query(Customer).filter(Customer.id == v8.customer_id).first()
        r8_followup = run_fixora_workflow(db, visit_id=v8.id, keypad_input="1")
        pass8 = (
            r8["calling_outcome"] == "do_not_call"
            and cust8 is not None
            and cust8.do_not_call is True
            and r8_followup["calling_outcome"] == "blocked_dnc"
        )
        results.append({
            "id": "TC-8",
            "title": TEST_CASE_SPECS[7]["title"],
            "expected": TEST_CASE_SPECS[7]["expected"],
            "actual": f"outcome={r8['calling_outcome']}, do_not_call={cust8.do_not_call if cust8 else False}, followup={r8_followup['calling_outcome']}",
            "decision_reason": r8["decision"].get("reason"),
            "status": "PASS" if pass8 else "FAIL",
        })

        return results
    finally:
        db.close()
        engine.dispose()


@router.post("/run")
def run_test_cases(_user: User = Depends(get_current_user)):
    results = execute_all_eight_test_cases()
    passed = sum(1 for r in results if r["status"] == "PASS")
    return {
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "results": results,
    }
