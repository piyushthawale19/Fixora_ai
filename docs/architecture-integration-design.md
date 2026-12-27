# Fixora — Architecture & Integration Design Documentation

> **Scope & Accuracy Note**: This document reflects the implemented codebase in `backend/` and `frontend/`. Simulated telephony and demo data are explicitly distinguished from planned production integrations (external booking-platform sync and live Twilio/Exotel webhooks).

---

## 1. System Architecture

Fixora is a full-stack home appliance repair operations platform organized into four decoupled layers:

1. **Frontend Layer (`frontend/`)**
   - Built with **Next.js 15 (App Router)**, **React 19**, **TypeScript**, **Tailwind CSS v4**, and **TanStack Query v5**.
   - Communicates with the backend via a same-origin rewrite proxy (`/api/v1/*` in `frontend/next.config.ts`) with `credentials: "include"` in `frontend/src/lib/api.ts`, keeping `HttpOnly` JWT cookies same-origin.
   - Includes 12 authenticated/operational pages including Dashboard (`/`), Call Campaign (`/campaign`), Call Simulator (`/simulator`), Customer Details (`/details`), Technician Schedule (`/schedule`), Waiting List (`/waiting-list`), Call Logs (`/call-logs`), AI Agent Monitoring (`/agents`), LangSmith Trace Center (`/dashboard/observability/langsmith`), Knowledge Base (`/knowledge-base`), Integration Design (`/integration`), and Settings (`/settings`).

2. **Backend API & Auth Layer (`backend/app/main.py`, `backend/app/api/v1/`)**
   - Built with **FastAPI** and **Pydantic v2**.
   - Enforces `bcrypt` password hashing (`backend/app/core/security.py`), HS256 JWT tokens in `HttpOnly` cookies, server-side logout revocation (`token_blocklist`), and sliding-window rate limiting (`backend/app/core/rate_limit.py`).
   - Exposes REST endpoints for bookings, simulated calls, deterministic scheduling, waiting-list allocation, knowledge-base RAG queries, human handoff resolution, and LangSmith trace testing.

3. **AI Orchestration & Observability Layer (`backend/app/agents/`, `backend/app/services/rag.py`, `backend/app/services/trace_test_service.py`)**
   - **LangGraph (`backend/app/agents/graph.py`)**: Compiles a single connected `StateGraph(FixoraAgentState)` backed by `MemorySaver` for stateful routing and human-in-the-loop (`interrupt` / `Command(resume=...)`) pause/resume.
   - **LangChain (`backend/app/agents/llm_provider.py`, `backend/app/services/rag.py`)**: Uses `ChatPromptTemplate`, `BaseChatModel` (`DeterministicFixoraChatModel` offline or `ChatOpenAI`/`ChatOllama` when configured), `RecursiveCharacterTextSplitter`, and `FixoraKnowledgeRetriever(BaseRetriever)`.
   - **Three Agents**:
     - **Calling Agent** (`backend/app/agents/calling_agent.py`): Processes simulated DTMF (`1`/`2`/`3`/invalid), `no_answer`, `do_not_call`, and overrides DTMF `1` when a customer subsequently states they will not be home.
     - **Detail Agent** (`backend/app/agents/detail_agent.py`): Extracts bilingual (English & Hindi) `ExtractedCustomerDetails` JSON, detects urgent safety hazards (`burning smell`, `smoke`, etc.), and flags ambiguous times without inventing slots.
     - **Decision Agent** (`backend/app/agents/decision_agent.py`): Enforces deterministic slot-availability, waitlist-matching, safety, and RAG escalation rules.
   - **LangSmith**: Propagates `LANGSMITH_TRACING`, `LANGSMITH_ENDPOINT` (`https://aws.api.smith.langchain.com`), `LANGSMITH_PROJECT` (`fixora-repair-ops`), `LANGSMITH_AGENT_ID`, and `LANGSMITH_AGENT_ENVIRONMENT` before graph initialization, and verifies/shares cloud runs via `langsmith.Client`.

4. **Dual-Database Persistence Layer (`backend/app/db/`)**
   - **PostgreSQL** (`models.py`, Alembic `001`–`003`): ACID operational tables and database-level slot-uniqueness constraints (with SQLite supported for offline tests/local fallback).
   - **MongoDB** (`mongo.py`): Flexible document storage (`call_transcripts`, `extracted_customer_details`, `agent_decision_logs`), supporting MongoDB Atlas (`mongodb+srv://...`) or local `mongod`.

Diagram: [Integration Architecture (SVG)](./integration-architecture.svg) | [Integration Architecture (Mermaid)](./integration-architecture.mmd)

---

## 2. LangGraph Agent Workflow

The workflow in `backend/app/agents/graph.py` executes inside a single compiled `StateGraph`:

```mermaid
flowchart TD
    START(["START"]) --> LoadBooking["Load Booking (PostgreSQL: visit, customer, slot)"]
    LoadBooking --> CallingAgent["Calling Agent (DTMF 1/2/3/7, DNC, No Answer, Override)"]
    CallingAgent --> SaveResp["Save Call Response (Increment call_attempts)"]
    SaveResp --> RouteCall{"Conditional Routing (route_after_call)"}

    RouteCall -->|"Confirm (DTMF 1)"| DetailAgent["Detail Agent (EN/HI Extraction + Safety + Ambiguity)"]
    RouteCall -->|"Reschedule (DTMF 3 or 'not home' override)"| DetailAgent
    RouteCall -->|"Cancel (DTMF 2)"| ReleaseSlot["Decision Agent: Release Slot"]
    RouteCall -->|"No Answer"| NonDetailNoAns["Non-Detail Decision: Save no_answer (Preserve Slot)"]
    RouteCall -->|"Invalid Key (e.g. 7)"| NonDetailWrong["Non-Detail Decision: Save wrong_key + Retry Prompt"]
    RouteCall -->|"Do Not Call"| NonDetailDNC["Non-Detail Decision: Update customers.do_not_call = true"]

    DetailAgent --> ValidateJSON["Validate Structured JSON (ExtractedCustomerDetails Pydantic)"]
    ValidateJSON --> RAGLookup["RAG Lookup (FixoraKnowledgeRetriever: FAQ & Demo Price List)"]
    RAGLookup --> DecisionAgent["Decision Agent (Safety, Ambiguity, RAG Escalation, Slot Availability)"]

    ReleaseSlot --> ScheduleUpdate["Schedule Update (release_visit_slot)"]
    NonDetailNoAns --> ScheduleUpdate
    NonDetailWrong --> ScheduleUpdate
    NonDetailDNC --> ScheduleUpdate

    DecisionAgent --> RouteDecision{"Conditional Routing (route_after_decision)"}
    RouteDecision -->|"Urgent Burning Smell / Unclear Time / Unknown Cost"| HandoffInterrupt["Human Handoff Interrupt (Save human_handoffs + LangGraph interrupt)"]
    RouteDecision -->|"Valid Confirm / Open Reschedule / Full-Slot Alternatives"| ScheduleUpdate

    HandoffInterrupt -->|"Admin Resume (Command resume)"| ScheduleUpdate
    ScheduleUpdate --> PersistFinal["Save Results (PostgreSQL + MongoDB transcripts & decision_logs)"]
    PersistFinal --> END_NODE(["END"])
```

Standalone files: [agent-workflow.mmd](./agent-workflow.mmd) | [agent-workflow.svg](./agent-workflow.svg)

### Key Scenario Flows
- **Urgent Burning Smell**: `Detail Agent` detects safety keywords (`burning smell`, `smoke`, `sparking`, Hindi equivalents) -> sets `urgency="urgent"`, `human_handoff_required=True` -> `Decision Agent` prioritizes `urgent`, returns immediate safety instructions, creates `HumanHandoff(safety_alert=True)`, and pauses via `interrupt(...)`.
- **Unclear Timing (`"Come sometime after lunch, maybe"`)**: `Detail Agent` refuses to invent a slot (`preferred_time_slot=None`, `is_clear=False`, `intent="clarification_needed"`) -> `Decision Agent` asks for a definite 2-hour window and escalates to `HumanHandoff`.
- **DTMF `1` Overridden by `"Actually, I will not be home"`**: `Calling Agent` overrides DTMF `1` to `reschedule_requested` -> `Decision Agent` releases the old `technician_schedule` slot and offers open alternatives without marking the visit `confirmed`.

---

## 3. Integration Architecture

### A. Implemented REST APIs (`/api/v1`)
All routes below are implemented in `backend/app/api/v1/` and protected by JWT authentication (except `/health` and `/api/v1/auth/login`):

| Domain | Implemented Endpoints |
|---|---|
| **Authentication** | `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me` |
| **Dashboard** | `GET /api/v1/dashboard/summary` |
| **Customers** | `GET /api/v1/customers`, `GET /api/v1/customers/{customer_id}`, `PATCH /api/v1/customers/{customer_id}` |
| **Bookings / Visits** | `GET /api/v1/visits`, `GET /api/v1/visits/{visit_id}`, `PATCH /api/v1/visits/{visit_id}`, `POST /api/v1/visits/{visit_id}/details` |
| **Call Campaign & Simulation** | `POST /api/v1/campaigns/start`, `POST /api/v1/calls/simulate`, `GET /api/v1/calls`, `GET /api/v1/calls/{call_id}` |
| **Schedule & Technicians** | `GET /api/v1/technicians`, `GET /api/v1/schedule`, `POST /api/v1/schedule/allocate` |
| **Waiting List** | `GET /api/v1/waiting-list`, `POST /api/v1/waiting-list/allocate` |
| **Human Handoff** | `GET /api/v1/handoffs`, `POST /api/v1/handoffs/{handoff_id}/resolve` |
| **Agent Execution** | `POST /api/v1/agents/run`, `POST /api/v1/agents/{run_id}/resume`, `GET /api/v1/agents/overview` |
| **Knowledge Base (RAG)** | `GET /api/v1/knowledge-base`, `POST /api/v1/knowledge-base`, `PATCH /api/v1/knowledge-base/{doc_id}`, `POST /api/v1/knowledge-base/query` |
| **Observability & Tests** | `GET /api/v1/observability/status`, `GET /api/v1/observability/traces`, `GET /api/v1/observability/traces/{run_id}`, `POST /api/v1/observability/run-all-tests`, `POST /api/v1/observability/run-success-test`, `POST /api/v1/observability/run-failure-test`, `POST /api/v1/observability/run-handoff-test`, `POST /api/v1/observability/traces/{run_id}/share`, `POST /api/v1/observability/traces/{run_id}/unshare`, `GET /api/v1/test-cases`, `POST /api/v1/test-cases/run` |
| **Settings & Demo** | `GET /api/v1/settings`, `PATCH /api/v1/settings`, `POST /api/v1/demo/reset` |

### B. Telephony Events (Implemented Simulation vs. Planned Webhooks)

| Event | Current Implementation Status | Planned Production Webhook Mapping |
|---|---|---|
| **Call initiated** | **Simulated** via `POST /api/v1/campaigns/start` and `/calls/simulate` (`call_attempts += 1`) | **Planned**: `POST /webhooks/telephony/call-initiated` |
| **Call answered** | **Simulated** in `Calling Agent` delivering initial IVR prompt | **Planned**: `POST /webhooks/telephony/call-answered` |
| **DTMF response received** | **Implemented (Simulated)** via `keypad_input` (`1`, `2`, `3`, invalid keys) | **Planned**: `POST /webhooks/telephony/dtmf` |
| **Call completed** | **Implemented (Simulated)** saving `call_responses` + MongoDB `call_transcripts` | **Planned**: `POST /webhooks/telephony/call-completed` |
| **Call failed / No answer** | **Implemented (Simulated)** via `no_answer=true` preserving booking & slot | **Planned**: `POST /webhooks/telephony/call-failed` |
| **Customer opt-out** | **Implemented (Simulated)** via DNC detection setting `customers.do_not_call=true` | **Planned**: `POST /webhooks/telephony/opt-out` |

### C. Database Architecture

#### PostgreSQL (`backend/app/db/models.py`)
Used for relational, ACID-transactional operational state:
- `users`, `token_blocklist` (authentication & revoked JWT JTIs)
- `customers` (`service_area`, `language`, `do_not_call`)
- `technicians` (`service_area`, `supported_appliances`, `active`)
- `visits` (FK -> `customers.id`, FK -> `technicians.id`, `service_date`, `slot_id`, `status`)
- `waiting_list` (FK -> `customers.id`, `allocated_visit_id` FK -> `visits.id`)
- `call_responses` (FK -> `visits.id`, `customer_id`, `mongo_transcript_id`)
- `technician_schedule` (FK -> `technicians.id`, FK -> `visits.id`)
- `booking_events`, `human_handoffs`, `knowledge_documents`, `app_settings`, `langsmith_trace_records`

#### MongoDB (`backend/app/db/mongo.py`)
Used for variable-shape AI artifacts:
- `call_transcripts`: Multi-turn EN/HI agent & customer messages indexed by `(visit_id, created_at)`.
- `extracted_customer_details`: Raw utterance alongside Pydantic-validated JSON.
- `agent_decision_logs`: Executed node chain, RAG context, decision reason, and `human_handoff_required` flag.

### D. Scheduling Integrity (`backend/app/services/scheduling.py`)
- **Unique Constraints**: `technician_schedule` enforces `UNIQUE (technician_id, service_date, slot_id)` (`uq_technician_date_slot`) and `UNIQUE (visit_id)` (`uq_schedule_visit`).
- **Row Locking & Transactions**: `assign_technician_slot()` uses `SELECT ... FOR UPDATE` on PostgreSQL before inserting/updating `technician_schedule` and catches `IntegrityError` to raise `SlotConflictError` (HTTP `409 Conflict`).
- **Waiting-List Allocation**: `allocate_waiting_list_entry()` verifies `status == "waiting"`, `service_area` match, `supported_appliances` match, and slot availability before atomically creating a `Visit` and `TechnicianSchedule` row.

---

## 4. Failure Handling

| Failure Scenario | Implemented Handling & Fallback Strategy |
|---|---|
| 1. **LangSmith API unavailable** | `trace_test_service.py` catches connection/auth errors, logs `cloud_verified=False` (`cloud_pending` or `local_simulation`), and never blocks booking execution. |
| 2. **LLM provider unavailable** | `get_chat_model()` in `llm_provider.py` falls back to `DeterministicFixoraChatModel`, and `detail_agent.py` catches remote LLM exceptions to preserve deterministic rule extraction. |
| 3. **RAG retrieval failure** | `answer_knowledge_query()` in `rag.py` never fabricates estimates; low-confidence or exact-repair-cost queries return `answered=False`, `escalate_to_human=True`. |
| 4. **PostgreSQL connection failure** | SQLAlchemy `pool_pre_ping=True` validates pooled connections; unhandled errors return sanitized HTTP `500` without leaking stack traces (`main.py`). |
| 5. **MongoDB connection failure** | `mongo.py` uses `serverSelectionTimeoutMS=1500`; if `ALLOW_MEMORY_MONGO_FALLBACK=true` in dev/test it degrades to `InMemoryMongoCollection`, otherwise raises `PyMongoError` cleanly. |
| 6. **Duplicate webhook events** | **Planned** for live telephony webhooks: deduplicate on `X-Idempotency-Key` / provider `EventSid`. Already implemented for trace tests via unique `test_execution_id`. |
| 7. **No customer answer** | `calling_agent.py` + `graph.py` save `no_answer`, increment `call_attempts`, and preserve the existing `technician_schedule` slot without auto-releasing. |
| 8. **Invalid keypad input** | `calling_agent.py` records `wrong_key`, returns a retry prompt, and retains the original booking status and slot. |
| 9. **Technician schedule conflict** | `assign_technician_slot()` and `resume_fixora_workflow()` reject occupied/incompatible slots with `SlotConflictError` (HTTP `409`) and offer available alternatives. |
| 10. **Human handoff failure** | `human_handoff_interrupt()` persists `human_handoffs` and MongoDB audit logs *before* calling `interrupt(...)`; `/handoffs/{id}/resolve` includes database recovery if the in-memory checkpointer restarted. |

---

## 5. Security Architecture

- **Password Hashing**: `bcrypt` with `rounds=12` per-password random salts (`security.py`); password hashes are never returned in API schemas.
- **JWT & Cookies**: Signed `HS256` JWTs stored in `HttpOnly`, `SameSite=Lax` cookies (`COOKIE_SECURE` configurable for HTTPS), with `token_blocklist` revocation on logout and a startup guard rejecting the dev `JWT_SECRET_KEY` when `APP_ENV=production`.
- **Authorization & Rate Limiting**: Protected routes depend on `get_current_user`; observability test/share endpoints require `role == "admin"` and apply `SlidingWindowRateLimiter`.
- **Input Validation & CORS**: Pydantic v2 schemas validate all payloads; CORS restricts origins to `CORS_ORIGINS`.
- **Secret & PII Protection**: `.env` and `backend/.env` are gitignored; `.env.example` contains redacted placeholders; customer phone numbers are masked in API responses (`mask_phone`); public LangSmith traces use isolated mock data only.
- **Future Webhook Security (Planned)**: Real Twilio/Exotel endpoints will validate provider HMAC-SHA256 signatures (e.g., `X-Twilio-Signature`) before processing payloads.

