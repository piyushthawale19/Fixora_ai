# Fixora — AI-Powered Repair Operations

Fixora is a full-stack home appliance repair operations management platform demonstrating how a stateful multi-agent system (**LangGraph + LangChain + RAG + LangSmith**) automates outbound confirmation calls, bilingual (English & Hindi) detail collection, deterministic technician scheduling, waiting-list slot allocation, and human-in-the-loop safety escalations.

> **Demo Scope Notice**: All customer records, phone numbers (masked in UI), simulated voice/DTMF calls, and FAQ price-list figures (`₹199` inspection visit, starting labor rates) are **demo-only sample data**. No real outbound calls are placed.

---

## 1. Project Overview

Fixora manages tomorrow's scheduled home appliance repair operations across:
- **10 tomorrow customer visits** (English & Hindi examples).
- **3 active technicians** across South Delhi, West Delhi, and Central Delhi.
- **4 waiting-list customers** eligible for compatible released slots.
- **3 LangGraph-connected AI agents** (`Calling Agent`, `Detail Agent`, `Decision Agent`) with **LangChain RAG** and **Human Handoff** (`interrupt` / `Command(resume=...)`).

---

## 2. Features

- **Protected Admin Authentication**: bcrypt password hashing (per-password random salt), HS256 JWT tokens stored in `HttpOnly` SameSite cookies, logout token blocklist, and rate-limited login.
- **Operational Dashboard**: Live backend KPIs (10 visits, confirmed, pending, cancelled, rescheduling, no-answer, 3 technicians, 4 waiting-list customers, urgent cases, human handoffs), status distribution chart, technician availability, and active alerts.
- **Simulated Calling Campaign & Interactive Phone Simulator**: Simulate DTMF `1` (confirm), `2` (cancel), `3` (reschedule), invalid keys (`7`), `no_answer`, and `"Do not call me again"` opt-outs, plus English/Hindi text & optional Web Speech API voice input.
- **Bilingual Detail Extraction**: Pydantic-validated structured JSON extraction in English and Hindi (`appliance`, `problem`, `address_landmark`, `preferred_date`, `preferred_time_slot`, `is_clear`, `urgency`, `missing_fields`, `human_handoff_required`).
- **Conflict-Free Technician Scheduling**: PostgreSQL database-level `UNIQUE (technician_id, service_date, slot_id)` and `UNIQUE (visit_id)` constraints + row-level locking prevent double-booking under any race condition.
- **Waiting-List Allocation**: Allocates released or open slots only after verifying area match, appliance skill match, preferred slot, and availability.
- **RAG Knowledge Base**: LangChain `BaseRetriever` + `RecursiveCharacterTextSplitter` over FAQ and demo-only price-list documents with strict anti-hallucination gating (never invents exact repair estimates; escalates to human review).
- **AI Monitoring & 8 Assignment Test Cases**: Inspect agent executions, resolve & resume paused LangGraph threads, and execute all 8 assignment test cases live from the UI.

---

## 3. Architecture

```text
Next.js 15 App Router (Light SaaS UI, TanStack Query, Zod, Lucide)
        │  HttpOnly JWT Cookie (/api/v1/* proxy)
        ▼
FastAPI Backend (Auth, Validation, Scheduling Engine, REST APIs)
        │
        ├──► LangGraph StateGraph (MemorySaver HITL interrupt/resume)
        │       ├─► 1. Calling Agent (DTMF 1/2/3/7, No Answer, DNC, Override)
        │       ├─► 2. Detail Agent (EN/HI Pydantic JSON + Safety + Ambiguity)
        │       ├─► 3. LangChain RAG Lookup (FAQ + Demo Price List)
        │       └─► 4. Decision Agent (Deterministic Slot/Waitlist/Handoff Rules)
        │
        ├──► PostgreSQL (ACID operational tables & UNIQUE slot constraints)
        ├──► MongoDB (call_transcripts, extracted_customer_details, agent_decision_logs)
        └──► LangSmith (traceable graph/agent/RAG runs & tags)
```

For full architecture diagrams, API/webhook contracts, failure handling, and security design, see:
- [Architecture & Integration Design](docs/architecture-integration-design.md)
- [LangGraph Agent Workflow Diagram (SVG)](docs/agent-workflow.svg) · [Mermaid](docs/agent-workflow.mmd)
- [System Integration Architecture Diagram (SVG)](docs/integration-architecture.svg) · [Mermaid](docs/integration-architecture.mmd)
- [Final Submission & QA Report](docs/SUBMISSION_REPORT.md)

---

## 4. Technology Stack

- **Frontend**: Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS v4, TanStack Query v5, Zod, Lucide React.
- **Backend**: Python 3.13, FastAPI `0.124.4`, Pydantic `2.12.5`, SQLAlchemy `2.0.36`, Alembic `1.14.0`, PyMongo `4.15.5`, PyJWT `2.11.0`, bcrypt `4.2.1`.
- **AI & Observability**: LangGraph `1.0.5`, LangChain `1.2.0`, `langchain-core 1.2.4`, `langchain-text-splitters 1.1.0`, LangSmith `0.5.0`.
- **Databases**: PostgreSQL 16 (structured operational data), MongoDB 7/8 (unstructured transcripts & AI decision logs).

---

## 5. Folder Structure

```text
.
├── docker-compose.yml              # PostgreSQL 16 + MongoDB 7 services
├── .env.example                    # Documented environment template
├── data/
│   ├── training_examples.jsonl     # Exactly 10 EN/HI JSONL fine-tuning examples
│   └── knowledge_base.json         # Seed FAQ + demo-only price list
├── backend/
│   ├── requirements.txt            # Pinned Python dependencies
│   ├── alembic.ini
│   ├── alembic/versions/001_initial_schema.py
│   ├── seed.py                     # CLI seed & reset script
│   ├── app/
│   │   ├── main.py                 # FastAPI app & lifespan
│   │   ├── core/                   # config, bcrypt/JWT security, rate limiter
│   │   ├── db/                     # PostgreSQL models & MongoDB store
│   │   ├── schemas/                # Pydantic v2 schemas
│   │   ├── services/               # seed, transactional scheduling, LangChain RAG
│   │   ├── agents/                 # LangGraph StateGraph + 3 agents + LLM adapter
│   │   └── api/v1/                 # REST API routers
│   └── tests/                      # Pytest suite (auth, DB constraints, 8 test cases)
└── frontend/
    └── src/
        ├── app/login/              # Fixora login page
        ├── app/(dashboard)/        # 11 authenticated operational pages
        ├── components/             # Logo, AppShell, UI primitives, IntegrationDiagram
        └── lib/                    # API client & TypeScript interfaces
```

---

## 6. Prerequisites

- Python 3.11+ (tested on Python 3.13.5)
- Node.js 20+ & npm (tested on Node 26.13.0)
- Docker Desktop (for PostgreSQL & MongoDB) **or** local PostgreSQL 16 + MongoDB 7/8 installations

---

## 7. Environment Variable Setup

Copy `.env.example` to `.env` in the repository root (and optionally `backend/.env`):

```powershell
Copy-Item .env.example .env
```

Key variables:
- `APP_TIMEZONE=Asia/Kolkata`
- `FIXED_DEMO_DATE=` (leave empty to compute tomorrow dynamically in `Asia/Kolkata`, or set e.g. `2026-12-27` for repeatable demos)
- `JWT_SECRET_KEY=` (set a strong 32+ character secret)
- `DATABASE_URL=postgresql+psycopg2://fixora:fixora_dev_password@localhost:5432/fixora_ops`
- `MONGODB_URI=mongodb://localhost:27017`
- `MONGODB_DB_NAME=fixora_ai`
- `LLM_PROVIDER=mock` (`mock`, `ollama`, or `openai`)
- `LANGSMITH_TRACING=false` (set `true` with `LANGSMITH_API_KEY` to capture cloud traces)

---

## 8. PostgreSQL Setup

Start PostgreSQL via Docker Compose:

```powershell
docker compose up -d postgres
```

---

## 9. MongoDB Setup

Start MongoDB via Docker Compose (or use your local MongoDB Windows service on port `27017`):

```powershell
docker compose up -d mongodb
```

---

## 10. Database Migrations

Run Alembic migrations from `backend/`:

```powershell
cd backend
alembic upgrade head
```

---

## 11. Seed Data Instructions

Reset and populate deterministic demo data (1 admin, 3 technicians, 10 visits, 4 waiting-list customers, 10 KB docs, initial logs):

```powershell
cd backend
python seed.py
```

---

## 12. Backend Installation

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---

## 13. Frontend Installation

```powershell
cd frontend
npm install
```

---

## 14. Running the Application

Start FastAPI backend (port `8000`):

```powershell
cd backend
uvicorn app.main:app --reload --port 8000
```

Start Next.js frontend (port `3000`):

```powershell
cd frontend
npm run dev
```

Open `http://localhost:3000` in your browser.

---

## 15. Authentication Details for the Demo

The seed command creates the demo administrator account configured in `.env` (`DEMO_ADMIN_EMAIL` / `DEMO_ADMIN_PASSWORD`).
- Default `.env.example` values: `admin@fixora.demo` / `FixoraDemo@2026`
- Passwords are hashed with `bcrypt` (`rounds=12`) and never exposed in frontend source code.
- Sessions use signed HS256 JWTs inside `HttpOnly`, `SameSite=Lax` cookies, with server-side revocation on logout (`token_blocklist`).

---

## 16. LangGraph Flow Explanation

`backend/app/agents/graph.py` builds a single connected `StateGraph(FixoraAgentState)` compiled with `MemorySaver`:

1. `load_booking` loads the visit, customer, and current slot from PostgreSQL.
2. `calling_agent` evaluates DNC suppression, `no_answer`, invalid DTMF keys, cancellations, and the override rule (e.g., DTMF `1` followed by `"Actually, I will not be home"` switches to `reschedule_requested`).
3. `save_call_response` increments call attempts.
4. Conditional edge `route_after_call`:
   - `no_answer` / `wrong_key` / `do_not_call` / `blocked_dnc` -> `non_detail_decision` -> `schedule_update` -> `persist_final` -> `END`.
   - `cancelled` -> `decision_agent`.
   - `confirmed_dtmf` / `reschedule_requested` -> `detail_agent` -> `rag_lookup` -> `decision_agent`.
5. `decision_agent` applies deterministic slot availability, waiting-list matching, safety priority, and RAG escalation rules.
6. Conditional edge `route_after_decision`:
   - If `human_handoff_required=True`, enters `human_handoff_interrupt`, persists the `human_handoffs` row + MongoDB audit, and pauses via LangGraph `interrupt(...)` until resumed through `POST /api/v1/agents/{run_id}/resume` or `POST /api/v1/handoffs/{id}/resolve`.
   - Otherwise proceeds directly to `schedule_update` -> `persist_final` -> `END`.

---

## 17. LangChain and RAG Explanation

`backend/app/services/rag.py` loads `knowledge_documents` from PostgreSQL, chunks them with `RecursiveCharacterTextSplitter`, embeds chunks via `DeterministicLocalEmbeddings` (or `OpenAIEmbeddings` / `OllamaEmbeddings` when configured), and retrieves top matches using `FixoraKnowledgeRetriever(BaseRetriever)`.
- Known policy & demo-only starting rates (`₹199` inspection visit, `₹399+` washing machine, `₹499+` refrigerator, `₹599+` AC) are returned with citations.
- Questions asking for exact undiagnosed repair costs (`"How much will the repair cost?"`) return `answered=False`, `escalate_to_human=True`, share the known demo visit fee, state that exact pricing requires physical inspection, and trigger a human handoff.

---

## 18. Database Schema

**PostgreSQL tables** (`backend/app/db/models.py`):
- `users`, `token_blocklist`
- `customers` (`id`, `name`, `phone`, `language`, `address`, `service_area`, `do_not_call`, `created_at`)
- `technicians` (`id`, `name`, `phone`, `service_area`, `supported_appliances`, `active`, `created_at`)
- `visits` (`id`, `customer_id`, `appliance`, `problem`, `address_landmark`, `service_date`, `slot_id`, `status`, `assigned_technician_id`, `call_attempts`, `last_call_at`, `created_at`, `updated_at`)
- `waiting_list` (`id`, `customer_id`, `appliance`, `service_area`, `preferred_date`, `preferred_slot`, `priority`, `status`, `allocated_visit_id`, `created_at`)
- `call_responses` (`id`, `visit_id`, `customer_id`, `response_type`, `keypad_input`, `response_text`, `call_status`, `agent_decision`, `decision_reason`, `handoff_required`, `mongo_transcript_id`, `created_at`)
- `technician_schedule` (`id`, `technician_id`, `visit_id`, `service_date`, `slot_id`, `status`, `created_at`) with `UNIQUE (technician_id, service_date, slot_id)` and `UNIQUE (visit_id)`
- `booking_events`, `human_handoffs`, `knowledge_documents`, `app_settings`

**MongoDB collections** (`backend/app/db/mongo.py`):
- `call_transcripts`
- `extracted_customer_details`
- `agent_decision_logs`

---

## 19. SQL Query for Tomorrow's Schedule by Technician

```sql
SELECT
    t.name AS technician_name,
    t.service_area,
    ts.service_date,
    ts.slot_id,
    c.name AS customer_name,
    v.appliance,
    v.address_landmark,
    v.status AS visit_status
FROM technician_schedule ts
JOIN technicians t ON t.id = ts.technician_id
JOIN visits v ON v.id = ts.visit_id
JOIN customers c ON c.id = v.customer_id
WHERE ts.service_date = (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Kolkata')::date + INTERVAL '1 day'
ORDER BY t.name, ts.slot_id;
```

---

## 20. MongoDB Saved Document & Human-Handoff Query

Example saved document in `agent_decision_logs`:

```json
{
  "_id": "676d3f12a8c4e12b3490ab12",
  "visit_id": 9,
  "customer_id": 9,
  "thread_id": "visit-9-a4c18e2b",
  "agent_chain": ["load_booking", "calling_agent", "detail_agent", "rag_lookup", "decision_agent"],
  "decision": "human_handoff",
  "reason": "Customer reported a burning smell or electrical/fire hazard, requiring urgent human safety review.",
  "priority": "urgent",
  "human_handoff_required": true,
  "handoff": {
    "required": true,
    "status": "open"
  },
  "test_case_tag": "test-case-6",
  "created_at": "2026-12-26T15:00:00Z"
}
```

Query to find all cases requiring human review:

```javascript
db.agent_decision_logs.find({
  "human_handoff_required": true
}).sort({ "created_at": -1 });
```

---

## 21. PostgreSQL vs MongoDB Rationale

- **PostgreSQL** handles structured operational entities (`customers`, `technicians`, `visits`, `technician_schedule`, `waiting_list`) where foreign keys, ACID transactions, row locking (`SELECT ... FOR UPDATE`), and database-enforced uniqueness constraints (`UNIQUE (technician_id, service_date, slot_id)`) are mandatory to prevent double-booking and lost updates.
- **MongoDB** handles variable-shape AI artifacts (`call_transcripts`, `extracted_customer_details`, `agent_decision_logs`) where multi-turn Hindi/English transcripts, RAG chunk metadata, and agent execution traces evolve naturally without rigid relational schema migrations.

---

## 22. Test Cases and Expected Results

| ID | Scenario | Expected Behavior |
|---|---|---|
| TC-1 | Customer presses `7` | Saved as `wrong_key`, retry message returned, original booking & slot retained. |
| TC-2 | Customer does not answer | Saved as `no_answer`, original booking preserved, slot NOT auto-released. |
| TC-3 | Presses `1`, then `"Actually, I will not be home"` | Overrides DTMF 1, marks `reschedule_requested`, releases old slot. |
| TC-4 | `"Come sometime after lunch, maybe"` | Flags `is_clear=false`, refuses to invent slot, escalates to human handoff. |
| TC-5 | Requests already full slot (`12:00-14:00` West Delhi) | Rejects unavailable slot, prevents duplicate booking, offers open alternatives. |
| TC-6 | Reports burning smell | Marks `urgency=urgent`, gives safety instructions, creates immediate human handoff. |
| TC-7 | Asks `"How much will the repair cost?"` | Retrieves demo visit/labor starting rates via RAG, refuses exact quote, escalates to human. |
| TC-8 | Says `"Do not call me again"` | Sets `customers.do_not_call=true`, responds politely, suppresses future automated calls. |

Run backend test suite:

```powershell
cd backend
pytest -v
```

---

## 23. LangSmith Trace Setup

To capture live cloud traces in LangSmith:
1. Create a LangSmith API key at `https://smith.langchain.com`.
2. Update `.env`:
   ```env
   LANGSMITH_TRACING=true
   LANGSMITH_API_KEY=<your-langsmith-api-key>
   LANGSMITH_PROJECT=fixora-repair-ops
   ```
3. Restart the FastAPI server (`uvicorn app.main:app --reload --port 8000`).
4. **Capture a successful end-to-end trace**: In **Call Simulator**, select Visit #2, press `1`, enter `"Refrigerator not cooling, near Hanuman Mandir, 12:00-14:00"`, and click **Simulate Response**. Inspect trace tagged `calling-agent`, `detail-agent`, `decision-agent` in LangSmith.
5. **Capture a failed/escalated trace**: In **Call Simulator**, select Visit #5, press `1`, enter `"How much will the repair cost?"` (or `"burning smell"`), and click **Simulate Response**. Inspect the escalated trace tagged `rag-lookup` / `human-handoff` in LangSmith.

*(When `LANGSMITH_API_KEY` is not configured, Fixora transparently records full execution traces locally in MongoDB `agent_decision_logs`.)*

---

## 24. Known Limitations

- Telephony calls and DTMF inputs are simulated via REST APIs and the Call Simulator UI rather than live Twilio/Exotel PSTN trunks.
- Default `LLM_PROVIDER=mock` uses a deterministic LangChain `BaseChatModel` adapter and hash-based embeddings so the app works reliably offline without external API keys; switch `LLM_PROVIDER=ollama` or `openai` (with credentials and provider packages installed) for live LLM inference.
- `MemorySaver` stores in-memory LangGraph checkpoints per server process; if the backend restarts mid-interrupt, `/handoffs/{id}/resolve` falls back to database-backed state recovery cleanly.

---

## 25. Three-Minute Demo Recording Checklist

- **0:00–0:25**: Sign in on `/login`, introduce Fixora branding, and review the 10 backend KPIs + technician availability on `/`.
- **0:25–0:55**: Open `/campaign`, click **Start Calling Campaign**, then open `/simulator` and demonstrate DTMF `7` (wrong key) and `1` + `"Actually, I will not be home"`.
- **0:55–1:25**: Switch to `/details` (or Hindi preset in `/simulator`), submit a Hindi repair response, and inspect the extracted Pydantic JSON alongside the original transcript.
- **1:25–1:55**: Open `/schedule` to show zero double-booked slots, then `/waiting-list` to allocate an open/released slot with compatibility verification.
- **1:55–2:25**: Trigger `"burning smell"` or `"How much will the repair cost?"` in `/simulator`, then resolve and resume the paused case in `/agents`.
- **2:25–2:45**: Open `/call-logs` and click **Inspect** to display the MongoDB transcript, extracted JSON, and decision log alongside the PostgreSQL schedule.
- **2:45–3:00**: Show `/agents` (click **Run 8 Assignment Test Cases**), `/integration` architecture diagram, and LangSmith trace configuration.

