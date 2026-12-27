import json
from pathlib import Path

from app.agents.graph import resume_fixora_workflow, run_fixora_workflow
from app.api.v1.test_cases import execute_all_eight_test_cases
from app.core.config import get_settings
from app.db.models import HumanHandoff, Visit
from app.services.rag import answer_knowledge_query


def test_all_eight_assignment_cases_pass():
    results = execute_all_eight_test_cases()
    assert len(results) == 8
    failures = [r for r in results if r["status"] != "PASS"]
    assert not failures, f"Failed test cases: {failures}"


def test_hindi_detail_extraction_and_hitl_resume(db_session):
    visit = db_session.query(Visit).order_by(Visit.id).nth(1) if False else db_session.query(Visit).order_by(Visit.id).all()[1]
    res = run_fixora_workflow(
        db_session,
        visit_id=visit.id,
        keypad_input="1",
        customer_message="फ्रिज से ठंडी हवा नहीं आ रही है। लैंडमार्क हनुमान मंदिर के पास, दोपहर 12:00-14:00।",
        language="Hindi",
    )
    assert res["calling_outcome"] == "confirmed_dtmf"
    assert res["extracted_details"]["language"] == "Hindi"
    assert res["extracted_details"]["appliance"] == "Refrigerator"
    assert res["extracted_details"]["preferred_time_slot"] == "12:00-14:00"
    assert res["interrupted_for_human"] is False

    # Now test HITL interrupt + resume on ambiguous time
    visit4 = db_session.query(Visit).order_by(Visit.id).all()[3]
    paused = run_fixora_workflow(
        db_session,
        visit_id=visit4.id,
        keypad_input="3",
        customer_message="Come sometime after lunch, maybe. Behind Central Park.",
    )
    assert paused["interrupted_for_human"] is True
    assert paused["handoff_id"] is not None

    resumed = resume_fixora_workflow(
        db_session,
        thread_id=paused["thread_id"],
        resolution_notes="Customer confirmed 16:00-18:00 over follow-up call.",
        approved_slot_id="16:00-18:00",
        approved_status="rescheduled",
        resolved_by="admin@fixora.demo",
    )
    assert resumed["status"] == "resolved"
    assert resumed["resumed_via"] == "langgraph_checkpointer"

    handoff = db_session.query(HumanHandoff).filter(HumanHandoff.id == paused["handoff_id"]).first()
    assert handoff.status == "resolved"


def test_rag_knowledge_base_distinguishes_known_hours_from_unknown_repair_cost(db_session):
    hours_ans = answer_knowledge_query(db_session, "What are your business operating hours?")
    assert hours_ans["answered"] is True
    assert hours_ans["escalate_to_human"] is False
    assert "9:00 AM" in hours_ans["answer"]

    cost_ans = answer_knowledge_query(db_session, "How much will the repair cost?")
    assert cost_ans["answered"] is False
    assert cost_ans["escalate_to_human"] is True
    assert "199" in cost_ans["answer"]


def test_training_examples_jsonl_has_exactly_10_valid_records():
    jsonl_path = Path(__file__).resolve().parents[2] / "data" / "training_examples.jsonl"
    assert jsonl_path.exists()
    lines = [ln.strip() for ln in jsonl_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 10
    parsed = [json.loads(ln) for ln in lines]
    languages = {item["language"] for item in parsed}
    assert languages == {"English", "Hindi"}
    for item in parsed:
        assert "input" in item and "expected_output" in item
        assert "appliance" in item["expected_output"]
        assert "human_handoff_required" in item["expected_output"]


def test_api_dashboard_and_test_cases_endpoint(client):
    settings = get_settings()
    login = client.post(
        "/api/v1/auth/login",
        json={"email": settings.DEMO_ADMIN_EMAIL, "password": settings.DEMO_ADMIN_PASSWORD},
    )
    assert login.status_code == 200

    dash = client.get("/api/v1/dashboard/summary")
    assert dash.status_code == 200
    d = dash.json()
    assert d["total_visits"] == 10
    assert d["available_technicians"] == 3
    assert d["waiting_list_customers"] == 4

    tc = client.post("/api/v1/test-cases/run")
    assert tc.status_code == 200
    assert tc.json()["passed"] == 8
    assert tc.json()["failed"] == 0


def test_call_detail_returns_exact_call_transcript_and_resume_rejects_full_slot(client):
    settings = get_settings()
    client.post(
        "/api/v1/auth/login",
        json={"email": settings.DEMO_ADMIN_EMAIL, "password": settings.DEMO_ADMIN_PASSWORD},
    )

    # Simulate two distinct calls on Visit #2: first wrong_key, second valid confirm with "2pm to 4pm"
    c1 = client.post("/api/v1/calls/simulate", json={"visit_id": 2, "keypad_input": "7"}).json()
    c2 = client.post(
        "/api/v1/calls/simulate",
        json={
            "visit_id": 2,
            "keypad_input": "3",
            "customer_message": "Please move to 4pm to 6pm, near Hanuman Mandir",
        },
    ).json()
    assert c2["extracted_details"]["preferred_time_slot"] == "16:00-18:00"

    detail1 = client.get(f"/api/v1/calls/{c1['call_response_id']}").json()
    detail2 = client.get(f"/api/v1/calls/{c2['call_response_id']}").json()
    assert detail1["transcript"]["thread_id"] == c1["thread_id"]
    assert detail2["transcript"]["thread_id"] == c2["thread_id"]

    # Pause Visit #4 on ambiguous time, then try resuming into West Delhi's occupied 12:00-14:00 -> 409
    paused = client.post(
        "/api/v1/calls/simulate",
        json={
            "visit_id": 4,
            "keypad_input": "3",
            "customer_message": "Come sometime after lunch, maybe. Behind Central Park.",
        },
    ).json()
    assert paused["interrupted_for_human"] is True

    conflict_resume = client.post(
        f"/api/v1/agents/{paused['thread_id']}/resume",
        json={
            "resolution_notes": "Attempt occupied slot",
            "approved_status": "rescheduled",
            "approved_slot_id": "12:00-14:00",
        },
    )
    assert conflict_resume.status_code == 409


