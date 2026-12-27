from app.core.config import get_settings
from app.db.models import LangSmithTraceRecord


def test_observability_endpoints_require_auth(client):
    assert client.get("/api/v1/observability/status").status_code == 401
    assert client.get("/api/v1/observability/traces").status_code == 401
    assert client.post("/api/v1/observability/run-all-tests").status_code == 401


def test_run_all_trace_tests_and_idempotency(client, db_session):
    settings = get_settings()
    login = client.post(
        "/api/v1/auth/login",
        json={"email": settings.DEMO_ADMIN_EMAIL, "password": settings.DEMO_ADMIN_PASSWORD},
    )
    assert login.status_code == 200

    status_res = client.get("/api/v1/observability/status")
    assert status_res.status_code == 200
    status_body = status_res.json()
    assert status_body["project_name"] == "fixora-repair-ops"
    assert status_body["cloud_status"] == "Cloud Disconnected"
    assert "api_key" not in status_body

    run_res = client.post("/api/v1/observability/run-all-tests")
    assert run_res.status_code == 200
    payload = run_res.json()
    assert payload["executed"] == 3

    traces = payload["traces"]
    statuses = {t["execution_status"] for t in traces}
    assert statuses == {"success", "failed", "handoff"}

    failure_trace = next(t for t in traces if t["execution_status"] == "failed")
    assert "ControlledTraceTestError" in (failure_trace["error_summary"] or "")
    assert "controlled_failure_node" in failure_trace["executed_agents"]

    # Idempotency on same test_execution_id
    idem_1 = client.post(
        "/api/v1/observability/run-success-test",
        json={"test_execution_id": "fixed-idem-key-1"},
    )
    idem_2 = client.post(
        "/api/v1/observability/run-success-test",
        json={"test_execution_id": "fixed-idem-key-1"},
    )
    assert idem_1.status_code == 200
    assert idem_2.status_code == 200
    assert idem_1.json()["run_id"] == idem_2.json()["run_id"]
    assert (
        db_session.query(LangSmithTraceRecord)
        .filter(LangSmithTraceRecord.test_execution_id == "fixed-idem-key-1")
        .count()
        == 1
    )

    list_res = client.get("/api/v1/observability/traces")
    assert list_res.status_code == 200
    summary = list_res.json()["summary"]
    assert summary["total"] == 4
    assert summary["local_executions"] == 4
    assert summary["cloud_traces"] == 0
    assert summary["shared"] == 0

