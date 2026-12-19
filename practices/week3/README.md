## W3 – pgvector semantic retrieval implementation

The W3 retrieval implementation is included in `app/`, `scripts/`, `schema.sql` and `evidence/retrieval_report.md`.

### Setup (Windows 11 + WSL2 + Ubuntu)

This project uses Docker Engine directly inside Ubuntu WSL2. Docker Desktop and Docker Compose are not required.

#### 1. Open Ubuntu terminal

Open Ubuntu from the Windows Start Menu or run:

```powershell
wsl
```

Verify WSL:

```powershell
wsl -l -v
```

Ensure Ubuntu is running with WSL version 2.

#### 2. Install Docker Engine

Follow the official installation guide:

https://docs.docker.com/engine/install/ubuntu/

Start Docker Engine:

```bash
sudo systemctl enable docker
sudo systemctl start docker
```

Allow your Ubuntu user to execute Docker commands without `sudo`:

```bash
sudo usermod -aG docker $USER
newgrp docker
```

Verify:

```bash
docker --version
docker run hello-world
```

#### 3. Navigate to the project

If your project is stored on the Windows C: drive:

```bash
cd /mnt/c/Users/<WINDOWS_USERNAME>/<PROJECT_FOLDER>
```

Example:

```bash
cd /mnt/c/Users/ttklinh/AssessmentAI/practices/week3
```

#### 4. Set up Python environment

Install Python virtual environment support:

```bash
sudo apt update
sudo apt install -y python3-venv python3-pip
```

Create and activate the virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Create the environment configuration:

```bash
cp .env.example .env
```

Configure `.env`:

```env
OPENAI_API_KEY=your_real_api_key
DATABASE_URL=postgresql://training:training@127.0.0.1:5432/aibootcamp
```

Replace the API key with your actual key. Ensure the database password matches the Docker container configuration.

### PostgreSQL and pgvector setup

#### 5. Pull the pgvector Docker image

```bash
docker pull pgvector/pgvector:pg16
```

#### 6. Create and start PostgreSQL container

```bash
docker run -d \
  --name w3-pgvector \
  --restart unless-stopped \
  -e POSTGRES_DB=aibootcamp \
  -e POSTGRES_USER=training \
  -e POSTGRES_PASSWORD=training \
  -p 5432:5432 \
  -v w3_pgdata:/var/lib/postgresql/data \
  pgvector/pgvector:pg16
```

Configuration:

| Parameter | Value |
|---|---|
| Container name | `w3-pgvector` |
| Database | `aibootcamp` |
| Username | `training` |
| Password | `training` |
| Port | `5432` |
| Docker volume | `w3_pgdata` |
| Image | `pgvector/pgvector:pg16` |

#### 7. Verify PostgreSQL

Check the running container:

```bash
docker ps
```

Check container logs:

```bash
docker logs w3-pgvector
```

Check PostgreSQL readiness:

```bash
docker exec w3-pgvector \
  pg_isready -U training -d aibootcamp
```

Connect to PostgreSQL:

```bash
docker exec -it w3-pgvector \
  psql -U training -d aibootcamp
```

Enable pgvector:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

Verify:

```sql
SELECT extname, extversion
FROM pg_extension
WHERE extname = 'vector';
```

Exit:

```sql
\q
```

### Embedding configuration

The implementation uses the OpenAI Embeddings API only. It does not install FastEmbed or download a local embedding model.

- Provider: OpenAI
- Default model: `text-embedding-3-small`
- Embedding dimensions: `1536`
- API requirement: available quota/billing for embedding requests

### Ingest and run

Ensure PostgreSQL is running:

```bash
docker start w3-pgvector
```

Activate the Python virtual environment:

```bash
source .venv/bin/activate
```

Ingest documents and generate embeddings:

```bash
python -m app.ingest
```

Start FastAPI:

```bash
uvicorn app.main:app --reload --port 8000
```

Open API documentation:

http://127.0.0.1:8000/docs

Example request using Windows PowerShell:

```powershell
$headers = @{ "X-Allowed-Project" = "ALPHA" }
$body = @{ query = "What is the UAT sign-off date for Project Alpha?"; top_k = 5 } | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8000/search `
  -Headers $headers `
  -ContentType "application/json" `
  -Body $body
```

### Evaluate and test

Run retrieval evaluation:

```bash
python scripts/evaluate_retrieval.py
```

Run automated tests:

```bash
pytest -q
```

The evaluation script writes `evidence/retrieval_report.json`.

It must be run against the live database and embedding model. Do not report a Recall@5 score until this command completes successfully.

`X-Allowed-Project` is a training-only stand-in for a trusted server-side authorization decision, not production authentication.

### OpenAI embedding cost tracking and assessment report

Every successful Embeddings API call records:

- Operation (`ingest`, `evaluation`, or `search`)
- Model
- API request count
- Number of input texts
- API-reported prompt tokens
- Estimated USD cost
- Request ID

Prompt text and API keys are never written to the usage log.

The default standard price for `text-embedding-3-small` is USD 0.02 per 1 million tokens.

Set `EMBEDDING_PRICE_PER_1M_TOKENS` in `.env` if the provider price changes or a different model is used.

Calculation:

```text
estimated_cost_usd =
    prompt_tokens / 1,000,000 * EMBEDDING_PRICE_PER_1M_TOKENS
```

#### Generate a fresh assessment usage report

Run in Ubuntu:

```bash
rm -f evidence/embedding_usage.jsonl

python -m app.ingest

python scripts/evaluate_retrieval.py

python scripts/generate_usage_report.py
```

Reports:

- `evidence/embedding_usage_report.md`
- `evidence/embedding_usage_report.json`

API search calls made while the server is running are also logged. Rerun the report command to include them.

The JSONL log accumulates across runs unless you remove it.

The report measures successful OpenAI embedding calls only. It excludes database, hosting and network costs, as well as failed calls that returned no usage data.

Compare the estimate with the OpenAI usage dashboard for billed totals.

Official model pricing:

https://developers.openai.com/api/docs/models/text-embedding-3-small

### Useful Docker commands

| Command | Description |
|---|---|
| `docker ps` | List running containers |
| `docker ps -a` | List all containers |
| `docker start w3-pgvector` | Start PostgreSQL |
| `docker stop w3-pgvector` | Stop PostgreSQL |
| `docker restart w3-pgvector` | Restart PostgreSQL |
| `docker logs w3-pgvector` | View database logs |
| `docker exec -it w3-pgvector bash` | Open container shell |
| `docker volume ls` | List Docker volumes |

**Important:** PostgreSQL data is persisted in `w3_pgdata`. Removing the container does not automatically delete the volume. Avoid `docker volume rm w3_pgdata` unless you intentionally want to delete your database data.