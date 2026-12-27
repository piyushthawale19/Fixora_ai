# Fixora — Final Submission & QA Report

## Project
Fixora — AI-Powered Repair Operations Platform

## LangSmith Project
`fixora-repair-ops` (`https://aws.api.smith.langchain.com`)

---

## LangSmith Configuration & Verification Status

- **LangSmith SDK**: Installed (`langsmith==0.5.0`)
- **Cloud Status**: `Cloud Connected` (`LANGSMITH_TRACING=true`, `LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com`, `LANGSMITH_PROJECT=fixora-repair-ops`, `LANGSMITH_AGENT_ID=fixora-repair-ops`, `LANGSMITH_AGENT_ENVIRONMENT=local`)
- **API Key**: Configured securely in `backend/.env` (excluded from Git and frontend)

---

## Trace 1: Successful Execution
- **Test Execution ID**: `success-f569d8b1c7`
- **Actual Run ID**: `f1602589-a568-4375-8c59-9f70d77eec65`
- **Actual Trace ID**: `01a2b87b-083a-70e0-82c5-a6998c3c09c4`
- **Actual Trace URL**: https://smith.langchain.com/public/c14bd530-b220-489a-a938-4117f24007e0/r
- **Actual Status**: `success` (`cloud_verified=true`, `is_public=true`)
- **Executed Agents**: `load_booking`, `calling_agent`, `detail_agent`, `rag_lookup`, `decision_agent`
- **Short Execution Summary**: Customer confirmed tomorrow's washing machine visit (`"Yes, I confirm tomorrow's washing machine repair visit. The machine is not draining water. My landmark is City Mall. I prefer 2 PM to 4 PM."`). Calling Agent confirmed DTMF `1`, Detail Agent extracted structured JSON (`14:00-16:00`, `City Mall`), Decision Agent validated slot availability with zero duplicate bookings.

---

## Trace 2: Failed Execution (Controlled Failure)
- **Test Execution ID**: `failure-a8121ec7da`
- **Actual Run ID**: `29287a25-8e61-4832-ade1-94014f3512e0`
- **Actual Trace ID**: `01a2b87b-33d5-78f3-b75b-64f081ab3a3c`
- **Actual Trace URL**: https://smith.langchain.com/public/1e64a0b5-dac1-46d0-84c9-73921bd21ae4/r
- **Actual Error Status**: `failed` (`cloud_verified=true`, `is_public=true`)
- **Failed Node**: `controlled_failure_node`
- **Error Summary**: `ControlledTraceTestError: Controlled test failure: simulated downstream booking validation exception in Decision node. (failed_node=controlled_failure_node)`

---

## Trace 3: Human Handoff
- **Test Execution ID**: `handoff-0e8d381ff7`
- **Actual Run ID**: `655ad42b-6851-4b26-b6d4-f5f59aba5143`
- **Actual Trace ID**: `01a2b87b-462e-7191-9aeb-17d38b870884`
- **Actual Trace URL**: https://smith.langchain.com/public/e01715ff-0ac1-4a36-8dec-143329815e14/r
- **Actual Handoff Status**: `handoff` (`cloud_verified=true`, `is_public=true`)
- **Handoff Reason**: Customer reported `"My washing machine is producing a burning smell."` Detail Agent flagged `urgency="urgent"`, Decision Agent escalated to human safety review with cautious safety instructions.

---

## Eight Assignment Test Cases — QA Results (`8 / 8 PASSED`)

Executed via `backend/app/api/v1/test_cases.py` (`execute_all_eight_test_cases()`) and `pytest -v`:

| # | Test Case | Expected Behavior | Observed Result | Status |
|---|---|---|---|---|
| 1 | Customer presses `7` | Recognize `wrong_key`, show retry prompt, retain original booking & slot | `outcome=wrong_key, visit_status=scheduled, slot=12:00-14:00` | PASS |
| 2 | Customer does not answer | Save `no_answer`, preserve booking, do not auto-release slot | `outcome=no_answer, visit_status=no_answer, slot_preserved=True` | PASS |
| 3 | Presses `1`, then `"Actually, I will not be home"` | Override confirmation, set `reschedule_requested`, release old slot | `outcome=reschedule_requested, visit_status=reschedule_requested, old_slot_released=True` | PASS |
| 4 | `"Come sometime after lunch, maybe"` | Flag ambiguous time, refuse to invent slot, escalate to human | `slot=None, is_clear=False, handoff=True` | PASS |
| 5 | Requests already full slot (`12:00-14:00` West Delhi) | Reject unavailable slot, prevent duplicate booking, offer alternatives | `decision=offer_alternative_slots, alternatives=['10:00-12:00', '16:00-18:00']` | PASS |
| 6 | Reports burning smell | Mark urgent safety issue, give safety instructions, create handoff | `urgency=urgent, safety_alert=True` | PASS |
| 7 | Asks `"How much will the repair cost?"` | Search RAG KB, share demo rates, escalate exact estimate to human | `rag_answered=False, escalated=True` | PASS |
| 8 | Says `"Do not call me again"` | Set `do_not_call=true`, stop flow, suppress future calls | `outcome=do_not_call, do_not_call=True, followup=blocked_dnc` | PASS |

---

## Copy-Ready Email Submission Section

```text
LangSmith Execution Traces:

1. Successful Execution:
https://smith.langchain.com/public/c14bd530-b220-489a-a938-4117f24007e0/r

2. Failed Execution:
https://smith.langchain.com/public/1e64a0b5-dac1-46d0-84c9-73921bd21ae4/r

3. Human Handoff:
https://smith.langchain.com/public/e01715ff-0ac1-4a36-8dec-143329815e14/r

GitHub Repository:
Not configured (no git remote present in local workspace)

Live Application:
Local instance at http://127.0.0.1:3000 (Trace Center: http://127.0.0.1:3000/dashboard/observability/langsmith)

Demo Video:
Not yet recorded (3-minute checklist provided in README.md Section 25)
```
