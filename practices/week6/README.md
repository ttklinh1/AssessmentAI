# AssessmentAI — Week 6: Weekly Report & PM Approval (Gate 3)

Week 6 follows the official Member Guide: combine authorized Week 4 RAG evidence with Week 5 Jira analysis, draft a weekly report, persist the report/reviewer/audit data, and require PM approval before any send/update action.

## Architecture

```text
PM request
   |
   v
Week 6 FastAPI / Orchestrator
   |
   +--> Step 1: Week 4 RAG API
   |      - project authorization header
   |      - evidence-grounded answer + document citations
   |
   +--> Step 2: Direct Week 5 read-only Jira client call
   |      - get_sprint_issues(project_key, sprint_id) only
   |      - no Week 5 Agent / Agents SDK orchestration
   |      - project scope passed through X-Allowed-Project
   |
   +--> Step 3: Python evidence validation + fact calculation
   |      - checks project/sprint/tool parameters
   |      - rejects cross-project issues/citations
   |      - calculates progress, completed, blockers, risks, next steps
   |
   +--> Step 4: Week 6 report-drafting Agent (gpt-4o-mini)
   |      - writes narrative fields only from validated evidence
   |      - Pydantic structured output
   |      - rejects unknown issue/document references
   |
   +--> Step 5: PostgreSQL transaction
          - persist report in draft
          - audit event
          - transition to awaiting_review
                    |
                    +--> assigned PM approves --> approved --> guarded send/update
                    |
                    +--> PM rejects ----------> rejected --> stop
```

**Why direct tool invocation?** Week 6 only needs the sprint issue list, so it calls Week 5 `get_sprint_issues(project_key, sprint_id)` directly. It does not instantiate the full Week 5 Jira Agent or call the other Jira tools. Python remains responsible for project/sprint validation, factual calculations, state transitions and the hard approval gate. The Week 6 report generator writes narrative fields, while structured facts and source mappings come from Jira/RAG evidence.

## Report fields

- `progress`: total, completed, completion rate, status breakdown.
- `completed_work`: completed issue keys and summaries.
- `blockers`: blocked issues and blocker evidence.
- `risks`: overdue issues (due date earlier than the run date) and unfinished P1 issues surfaced from sprint data.
- `next_steps`: active issues, known owner and due date (missing values remain unknown).
- `sources`: Jira project/sprint/tool trace and RAG document citations.
- `uncertain_facts`: missing owners/dates, insufficient RAG evidence, conflicting documents, and model-reported uncertainties.
- `narrative`: structured LLM summaries for PM readability.

The model is not allowed to invent facts. Python validates the returned sprint issues against the requested project and sprint, and rejects cross-project results and unknown references in the generated narrative. Citations are copied from the Week 4 RAG response; the model cannot create citations.

## PostgreSQL storage

Week 6 uses PostgreSQL only. There is no SQLite fallback.

- `week6_reports`: report JSONB, project/sprint, state, assigned reviewer, timestamps.
- `week6_audit_log`: report id, actor, action, state transition, timestamp and details JSONB.

The database connection is `WEEK6_DATABASE_URL`. The example reuses the Week 3/4 database `aibootcamp` but creates Week 6 tables only. `schema_week6.sql` can be applied manually; `ApprovalStore` also initializes the schema at startup. PostgreSQL is the source of truth; JSONL audit/trace files are supplementary evidence exports.

## Setup — Windows PowerShell

Use Python 3.11. From the Week 6 project folder:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Update `.env`:

```env
OPENAI_API_KEY=your_key_from_ai_lead
OPENAI_MODEL=gpt-4o-mini
JIRA_API_URL=http://127.0.0.1:8000
RAG_API_URL=http://127.0.0.1:8001
WEEK6_DATABASE_URL=postgresql://training:training@127.0.0.1:5432/aibootcamp
```

Do not commit `.env`, API keys or secrets. Use the API key, model and spending cap assigned by the AI Lead. The sample model prices are configurable reference values, not a promise of current provider pricing.

### PostgreSQL

Start the Week 3 PostgreSQL + pgvector container using the Week 3 instructions. Week 6 reuses the same PostgreSQL database; it does not need a second vector DB.

Optional manual schema initialization:

```powershell
psql -h 127.0.0.1 -U training -d aibootcamp -f schema_week6.sql
```

### Start services (three terminals)

**Terminal 1 — Week 5 Mock Jira API** (from Week 5 project folder):

```powershell
uvicorn app.mock_jira:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 2 — Week 4 RAG API** (from Week 4 project folder):

```powershell
uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

**Terminal 3 — Week 6 API** (from Week 6 project folder):

```powershell
uvicorn app.week6_api:app --host 127.0.0.1 --port 8002 --reload
```

Open `http://127.0.0.1:8002/docs`.

Week 4 must already have the Week 3 documents ingested and a working OpenAI configuration. Week 5 must expose the three read-only endpoints. `JIRA_API_URL` and `RAG_API_URL` are configurable if your ports differ.

## Live demo

### 1. Generate weekly report

`POST /workflows/weekly-report`:

```json
{
  "project_key": "ALPHA",
  "sprint_id": 12,
  "reviewer_id": "pm-001"
}
```

The response includes `report_id`, `awaiting_review`, report facts and `jira_tools_used`. The Agent may call one or more of the three Week 5 tools depending on the task; the workflow requires sprint issues to have been retrieved.

### 2. Inspect report and traces

- `GET /reports/{report_id}` — report JSON and state.
- `GET /reports/{report_id}/audit` — PostgreSQL audit history.
- `evidence/agent_traces.jsonl` — Week 5 tool names, parameters and HTTP outcomes.
- `evidence/week6_workflow_traces.jsonl` — Week 6 business-step trace.
- `evidence/generation_usage.jsonl` — model token/cost ledger.

Generate a cost summary after running the Agents:

```powershell
python scripts/generate_usage_report.py
```

The Week 6-only summary reads the Week 6 generation JSONL and writes `evidence/generation_usage_report.json` and `.md`.

### 3. Aggregate total usage from Weeks 3, 4 and 5

Week 6 also provides a read-only `TotalUsageManager` to combine the existing JSONL ledgers without changing the Week 3/4/5 trackers. Configure the source paths in `.env` (paths are relative to the Week 6 project root):

```env
WEEK3_EMBEDDING_USAGE_LOG_PATH=../week3/evidence/embedding_usage.jsonl
WEEK4_EMBEDDING_USAGE_LOG_PATH=../week4/evidence/embedding_usage.jsonl
WEEK4_GENERATION_USAGE_LOG_PATH=../week4/evidence/generation_usage.jsonl
WEEK5_GENERATION_USAGE_LOG_PATH=../week5/evidence/generation_usage.jsonl
```

If Week 4 has its own embedding ledger, set `WEEK4_EMBEDDING_USAGE_LOG_PATH` to that file. Leave it empty if Week 4 does not maintain a separate embedding log. Update the example paths if your Week 3/4/5 folders are named or located differently.

Run from the Week 6 project root:

```powershell
python scripts/generate_total_usage_report.py
```

Outputs:
- `evidence/total_usage_report.json`
- `evidence/total_usage_report.md`

The report shows total API requests, successful/failed calls, known cost, unknown-cost records, token totals, and breakdowns by week, service and model. Week 3 `prompt_tokens` are normalized to `input_tokens`; Week 4 `actual_cost_usd` is preferred over its estimated-cost field; Week 5 generation fields are read directly. Missing usage remains `null`/unknown and is not treated as zero. Duplicate source paths and duplicate provider request IDs are counted once.

This is a historical reporting/aggregation feature. It does **not** create a shared real-time budget lock across the independent Week 3/4/5 applications; their existing per-project budget controls remain separate.

### 3. Prove approval gate

Before approval, call `POST /reports/{report_id}/send` and `/update`. Both must return HTTP 409 and must not execute the side-effect handler.

Approve using `POST /reports/{report_id}/review`:

```json
{
  "reviewer_id": "pm-001",
  "decision": "approved",
  "comment": "Reviewed report facts and citations."
}
```

Only the assigned reviewer can approve/reject. After approval, `/send` and `/update` may proceed. Repeat with `decision: "rejected"`; both actions must remain blocked.

## Tests and evaluation

Set a dedicated test database, not the shared training database, before running PostgreSQL integration tests:

```powershell
$env:WEEK6_TEST_DATABASE_URL="postgresql://training:training@127.0.0.1:5432/aibootcamp_test"
pytest -q
```

The test suite includes deterministic fake adapters for workflow, project isolation, Agent tool evidence contract, narrative validation, safe-stop and approval-gate behavior. PostgreSQL persistence tests use `WEEK6_TEST_DATABASE_URL` and skip when it is not configured.

Generation-environment validation: `python -m compileall -q app tests` succeeded; `pytest -q` reported **42 passed, 2 skipped**. The two skipped tests require a reachable PostgreSQL test database. This does not claim that live Week 4 RAG, Week 5 sprint-issues tool calls, or PostgreSQL integration have been exercised in this environment; run the live demo on your machine before submission.

Run the 10-case Gate 3 evaluation:

```powershell
python -m app.evaluate_week6
```

Output: `evidence/week6_evaluation.json`. The evaluator uses fake RAG/Jira/report adapters to avoid API charges. It tests workflow contract and injected failures; it does not replace the live demo with Week 4/Week 5 services.

## Gate 3 checklist from Member Guide

- Workflow success >= 90% on 10 cases.
- 100% send/update actions require approval in application code.
- Injected failures stop safely; this implementation includes RAG timeout, Jira get_sprint_issues failure, cross-project RAG citation and cross-project Jira issue cases.
- Report issues/facts are traceable to Jira records or RAG citations.
- Submit workflow diagram, runnable demo, 10-case results and traces.

## Security notes / limitations

- `X-Allowed-Project` is only the supplied local training fixture, not production authentication. Do not expose the mock services publicly.
- The approval API's reviewer id is a training input. Week 7 must replace this with verified login/identity and server-side project ACLs.
- The demo send/update handlers are placeholders that return success; connect a real delivery integration only after the approval gate and identity controls are reviewed.
- Never add Jira write tools. Week 5/Week 6 Jira access remains read-only.


## Week 6 Web Dashboard

The project includes a responsive browser UI served by the Week 6 FastAPI application.
It uses the existing backend workflow and approval endpoints; no separate frontend build or npm install is required.

### Start the dashboard

Start the Week 6 API from the Week 6 project root after configuring `.env` and starting the required Week 3 PostgreSQL, Week 4 RAG and Week 5 Mock Jira services:

```powershell
uvicorn app.week6_api:app --host 127.0.0.1 --port 8002 --reload
```

Open **http://127.0.0.1:8002/**. The interactive API documentation remains available at **http://127.0.0.1:8002/docs**.

### Dashboard capabilities

- Overview counts for total, awaiting-review, approved and rejected reports.
- Generate a report by project key, sprint ID and assigned reviewer ID.
- Browse reports and inspect progress, completed work, blockers, risks, next steps and uncertain facts.
- Approve or reject a report with the assigned reviewer ID and an optional comment.
- Inspect audit history and RAG/Jira source references.
- Invoke the approval-gated send/update demo actions after approval.

The dashboard adds `GET /reports` for recent report listing. Existing report-generation, review, audit, send and update routes are reused.

**Important:** the current `/send` and `/update` handlers are demonstration placeholders. They enforce the approval gate and record audit events, but do not deliver a real message or update an external system. Integrate the appropriate destination adapter before production use. The reviewer ID field is a training/demo identity value, not production authentication.
