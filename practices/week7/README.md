# AssessmentAI — Integrated Week 6 + Week 7

This package keeps the actual Week 6 implementation (RAG → Jira sprint evidence → Python validation → narrative generation → PostgreSQL report + PM approval) and adds the Week 7 security boundary, observability, CI and staging deployment.

## What is integrated

- Preserved Week 6 `WeeklyReportWorkflow`, `ApprovalStore`, report generation, evidence validation, usage tracking, evaluation datasets, and browser dashboard.
- Public Week 6 API now requires signed HMAC-SHA256 Bearer tokens. Project access is checked on the server; reviewer identity is configured server-side and cannot be supplied by the caller.
- Report read/list/audit/send/update endpoints enforce project ACL. Only the mapped PM can approve/reject.
- Strict Pydantic request schemas reject unknown fields and invalid `top_k`/project keys.
- Jira HTTP client has bounded transient retry. Existing Week 6 approval gate remains the side-effect boundary.
- Redacted request latency and audit/usage hooks are included. Week 6 token/cost ledgers remain intact.
- CI runs Week 6 functional tests, Week 7 ten-case security tests, dependency audit and Docker build; main-branch workflow can publish and deploy staging.

## Important service-boundary limitation

The Week 6 RAG and Jira clients still send `X-Allowed-Project` to the separate Week 4/5 services because those upstream source repositories are not included in `week6.zip`. This header is no longer accepted as public authentication by the integrated Week 6 API; the Week 6 API validates the Bearer token and project ACL first, then scopes its internal downstream calls. Keep Week 4/5 services private and inaccessible from the public network. To remove the legacy header end-to-end, Week 4 and Week 5 services must also be updated to verify a service credential or propagated signed identity. Do not expose those services publicly as-is.

The current `/send` and `/update` handlers remain Week 6 demo handlers (they return a simulated result after approval); no real outbound delivery integration is configured. Jira access in the supplied Week 6 implementation is read-only.

## Local setup (PowerShell)

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Generate secrets and edit `.env`:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Set `WEEK6_AUTH_SECRET` to the generated value, a strong `POSTGRES_PASSWORD`, and `WEEK7_PROJECT_REVIEWERS_JSON` mapping project keys to the exact PM `sub` identity. Example: `{"ALPHA":"pm-alpha"}`.

## Run with Docker Compose

```powershell
docker compose config
docker compose build
docker compose up -d
docker compose ps
```

API: `http://localhost:8002`; health: `http://localhost:8002/health`; dashboard: `http://localhost:8002/`.

The Compose API can reach host-run Week 4/5 services using `host.docker.internal` defaults. If they are also containerized, put them on the same private Docker network and set `RAG_API_URL` / `JIRA_API_URL` to their service names. The API requires OpenAI credentials for live narrative generation. The DB volume persists; `docker compose down -v` deletes it.

## Create a short-lived local token

Configure `.env` first, then:

```powershell
$env:DEMO_USER_ID="pm-alpha"
$env:DEMO_ROLE="pm"
$env:DEMO_PROJECTS="ALPHA"
python scripts/create_demo_token.py
```

Paste the resulting token into the dashboard's Bearer token field. Tokens are held in browser `sessionStorage` for the current session. The script is for local development only; production should use a managed identity provider and token issuance service. Do not commit generated tokens.

## API examples

```bash
curl -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"project_key":"ALPHA","sprint_id":12,"top_k":5}' \
  http://localhost:8002/workflows/weekly-report
```

Review request (caller identity comes from the verified token, not JSON):

```json
{"decision":"approved","comment":"Reviewed evidence and citations."}
```

## Tests and CI

```powershell
$env:WEEK6_TEST_DATABASE_URL="postgresql://training:training@127.0.0.1:5432/aibootcamp_test"
pytest -q
python scripts/run_eval.py
python -m app.evaluate_week6
```

The ten supplied cases are in `data/evaluation/security_cases.json`; each has a corresponding executable payload test in `tests/security/test_security_case_payloads.py`. CI provisions PostgreSQL and runs Week 6 tests plus these security cases. The Week 6 test suite still includes deterministic fakes; the PostgreSQL state-transition integration test uses the CI test database.

## GitHub staging configuration

Configure a GitHub `staging` environment and repository/environment secrets:

- `STAGING_HOST`, `STAGING_USER`, `STAGING_SSH_KEY`, `STAGING_APP_DIR`
- `GHCR_USER`, `GHCR_TOKEN`

The staging host needs Docker Engine and Compose. Put a production `.env` in `STAGING_APP_DIR` with `POSTGRES_PASSWORD`, `WEEK6_AUTH_SECRET`, `WEEK7_PROJECT_REVIEWERS_JSON`, OpenAI key and private Week 4/5 service URLs. Configure TLS/authenticated reverse proxy and firewall before public exposure. CI deploys the immutable commit-SHA image on pushes to `main`; it does not provision a host, DNS or TLS.

## Submission evidence

- Staging URL: fill after real deployment.
- Pipeline URL: fill after GitHub Actions runs.
- Sanitized traces: `evidence/` JSONL exports; inspect/redact before sharing.
- Security report: `docs/SECURITY_REPORT.md`.
- Security cases: 10/10 automated tests required.

No staging URL or green remote pipeline can be claimed until the repository is pushed and the GitHub environment/server secrets are configured.
