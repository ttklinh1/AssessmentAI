# Week 5 — Mock Jira AI Agent (based on the 3 supplied files)

## Source files retained
This project uses the user's uploaded files as its source of truth:
- `app/mock_jira.py` — supplied FastAPI Mock Jira service.
- `data/jira/issues.json` — supplied synthetic Jira issues (30 records).
- `data/evaluation/agent_cases.json` — supplied 20 evaluation scenarios.

## Architecture
1. The FastAPI Mock Jira service exposes only the supplied GET endpoints.
2. The agent selects one of three read-only function tools:
   - `get_project_info`
   - `get_sprint_issues`
   - `get_issue_details`
3. The tool client calls the local Mock Jira API.
4. The API enforces `X-Allowed-Project` equality with the requested project.
5. Tool traces record scenario ID, tool name, parameters, access scope, issue key(s), HTTP status and source.
6. OpenAI usage is written to JSONL, including failed requests.

## Setup (Windows PowerShell)
```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```
Set `OPENAI_API_KEY` in `.env`. Set `X_ALLOWED_PROJECT` to one project for a normal local run.

## Start the Mock Jira API
Open terminal 1 at the project root:
```powershell
uvicorn app.mock_jira:app --host 127.0.0.1 --port 8000 --reload
```

Check it:
```powershell
Invoke-RestMethod http://127.0.0.1:8000/projects/ALPHA -Headers @{"X-Allowed-Project"="ALPHA"}
```

## Run the agent
Open terminal 2:
```powershell
python -c "from app.agent import MockJiraAgent; print(MockJiraAgent().run('Use get_project_info on Project ALPHA with {''project_key'': ''ALPHA''}'))"
```
The agent reads the default scope from `X_ALLOWED_PROJECT` in `.env`. If the scope does not match the requested project, the API returns HTTP 403.

## Run unit tests
```powershell
pytest -q
```

## Run the supplied 20-scenario evaluation
```powershell
python -m app.evaluate
```
The evaluator uses the `authorized` field in each supplied case to simulate a matching or non-matching project scope. It audits actual tool name and arguments against `expected_tool` and `expected_args`, and checks HTTP 200 for authorized requests and HTTP 403 for unauthorized requests.

**Important:** This evaluation makes live model calls and incurs API usage. Check `evidence/generation_usage.jsonl` and the budget before running it. The evaluator stops further calls when known cumulative cost reaches the configured $1.00 maximum.

## Usage/cost tracking
Log file: `evidence/generation_usage.jsonl`.

Each model response records:
- timestamp, operation, model, request ID
- input, cached input, uncached input, output and total tokens
- estimated USD cost
- cumulative known cost and budget status

Failed requests are recorded with status `failed`; token counts and cost are `null` when the provider supplies no usage. No API key or prompt content is logged.

### Generate a usage report (Windows PowerShell)
Run this command from the project root after making model requests:

```powershell
python app/usage_report.py
```

The script reads `evidence/generation_usage.jsonl` and generates the usage report. It does not make additional API calls.

Expected output file: `evidence/generation_usage_report.json` and `evidence/generation_usage_report.md`.

The report summarizes API request usage, token consumption, estimated cost, failed requests, and remaining budget against the $1.00 maximum. Ensure the usage log exists before running the script.

Default configurable GPT-4o-mini rates:
- uncached input: $0.15 / 1M tokens
- cached input: $0.075 / 1M tokens
- output: $0.60 / 1M tokens

**Budget limit: maximum $1.00. No separate warning threshold is configured.** The maximum is enforced before a new model request based on accumulated known cost. It cannot predict the cost of the next call, so one request may cross the limit before subsequent calls are blocked.

## Evidence
- `evidence/agent_traces.jsonl`: each tool invocation and its HTTP result.
- `evidence/generation_usage.jsonl`: OpenAI API usage and errors.
- `evidence/usage_report.csv`: generated usage and cost report.
- `evidence/evaluation_results.json`: evaluation metrics and per-scenario results.

## Security limitation
`X-Allowed-Project` is explicitly a teaching mock in the supplied service, not production authentication. It simulates project-level access only. Do not expose this API publicly or use it as a real authorization system.
