# AI Engineering Fast-Track V12 – Member Starter Kit
## W3 – pgvector semantic retrieval implementation

The W3 retrieval implementation is included in `app/`, `scripts/`, `schema.sql` and `evidence/retrieval_report.md`.

### Setup (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Open .env and replace OPENAI_API_KEY with your real key
docker compose up -d db
```

The implementation uses the OpenAI Embeddings API only. It does not install FastEmbed or download a local embedding model. Set `OPENAI_API_KEY` in `.env`; the default model is `text-embedding-3-small` with 1536 dimensions. The API account must have available quota/billing for embedding requests.

### Ingest and run

```powershell
python -m app.ingest
uvicorn app.main:app --reload --port 8000
```

Open `http://127.0.0.1:8000/docs`. Example request:

```powershell
$headers = @{ "X-Allowed-Project" = "ALPHA" }
$body = @{ query = "What is the UAT sign-off date for Project Alpha?"; top_k = 5 } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/search -Headers $headers -ContentType "application/json" -Body $body
```

### Evaluate and test

```powershell
python scripts/evaluate_retrieval.py
pytest -q
```

The evaluation script writes `evidence/retrieval_report.json`. It must be run against the live database and embedding model; do not report a Recall@5 score until this command completes successfully. `X-Allowed-Project` is a training-only stand-in for a trusted server-side authorization decision, not production authentication.

### OpenAI embedding cost tracking and assessment report

Every successful Embeddings API call records its operation (`ingest`, `evaluation`, or `search`), model, API request count, number of input texts, API-reported prompt tokens, estimated USD cost and request ID. Prompt text and API keys are never written to the usage log.

The default standard price for `text-embedding-3-small` is configured as **USD 0.02 per 1 million input tokens**. Set `EMBEDDING_PRICE_PER_1M_TOKENS` in `.env` if the provider price changes or a different model is used. The calculation is:

`estimated_cost_usd = prompt_tokens / 1,000,000 * EMBEDDING_PRICE_PER_1M_TOKENS`

Run a fresh assessment usage window (PowerShell):

```powershell
if (Test-Path evidence/embedding_usage.jsonl) { Remove-Item evidence/embedding_usage.jsonl }
python -m app.ingest
python scripts/evaluate_retrieval.py
python scripts/generate_usage_report.py
```

The report is generated at `evidence/embedding_usage_report.md` and `.json`. API search calls made while the server is running are also logged; rerun the report command to include them. The JSONL log accumulates across runs unless you remove it. The report measures successful OpenAI embedding calls only; it excludes database/hosting/network costs and failed calls that returned no usage data. Compare the estimate with the OpenAI usage dashboard for billed totals.

Official model pricing: https://developers.openai.com/api/docs/models/text-embedding-3-small
