# AssessmentAI — Week 7

**AI-Powered Assessment Platform | Docker | CI/CD | Security Evaluation**

## 1. Project Overview

AssessmentAI is an AI-powered assessment application designed to support assessment workflows, report generation, and retrieval-augmented generation (RAG).

Week 7 focuses on preparing the application for reproducible staging deployment, automated quality checks, and security evaluation.

### Main objectives

- Run the application using Docker Compose.
- Separate application and RAG services.
- Configure environment variables and secrets securely.
- Run automated security evaluations.
- Validate code quality through GitHub Actions.
- Enable developers to reproduce the deployment environment.

## 2. Architecture

The application uses a Docker-based architecture.

```text
                 Developer / User
                        |
                        v
                  Web Interface
                        |
                        v
                  API Service
                        |
               +--------+--------+
               |                 |
               v                 v
          PostgreSQL         RAG Service
                                  |
                                  v
                           OpenAI API
```

Main components:

| Component | Responsibility |
|---|---|
| API | Application endpoints and business logic |
| RAG | Retrieval-augmented generation |
| PostgreSQL | Persistent application data |
| Docker Compose | Container orchestration |
| GitHub Actions | Automated CI checks |
| Security Evaluation | Automated security testing |

The exact service configuration is defined in `docker-compose.yml`.

## 3. Prerequisites

Install the following software before deployment:

- Git
- Docker Desktop
- Docker Compose v2
- Python 3.11 or the version specified by the project configuration
- A GitHub account with repository access

For Windows users:

1. Install Docker Desktop.
2. Enable the WSL 2 backend if required.
3. Start Docker Desktop.
4. Verify Docker is running.

Verify installation:

```powershell
git --version
docker --version
docker compose version
python --version
```

## 4. Clone the Repository

Clone the project:

```powershell
git clone <YOUR_GITHUB_REPOSITORY_URL>
```

Navigate to the Week 7 project:

```powershell
cd AssessmentAI/practices/week7
```

Check the repository:

```powershell
git status
```

## 5. Environment Configuration
### Generate Secrets and Create a Demo Token

Before starting the application, generate a secure secret and add it to your local `.env` file.

**1. Generate a secret**

Run this command in PowerShell:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copy the generated value.

**2. Update `.env`**

Open your `.env` file and set the appropriate secret variable to the generated value. For example:

```env
SECRET_KEY=paste-your-generated-secret-here
```

If the project uses a different variable name, use the name expected by its authentication configuration.

**3. Create a demo token**

From the `practices/week7` directory, run:

```powershell
python scripts/create_demo_token.py
```

Follow the script's output or prompts to obtain the demo token.

**4. Use the token**

For protected API requests, include the token in the HTTP Authorization header:

```text
Authorization: Bearer YOUR_DEMO_TOKEN
```

**Security notes:**
- Never commit `.env` or share generated secrets.
- Keep real production secrets separate from demo credentials.
- Do not use demo tokens for production authentication.

The application may require API credentials, database configuration, and security settings.

Check the environment template:

```powershell
Get-ChildItem -Force
```

If `.env.example` exists:

```powershell
Copy-Item .env.example .env
```

Otherwise, obtain the required variable names from `docker-compose.yml` and the application configuration before creating `.env`.

Configure the required values using credentials supplied securely by the project administrator.

Typical configuration categories include:

- Database connection
- OpenAI API credentials
- Application secret key
- Authentication configuration
- Service URLs

**Security requirements:**

- Never commit `.env`.
- Never publish API keys.
- Never share production credentials in GitHub issues.
- Use separate credentials for development and staging.
- Rotate credentials immediately if exposed.

Verify Git ignores secret files:

```powershell
git check-ignore .env
```

Do not proceed with deployment until required environment variables are configured.

## 6. Deploy Using Docker Compose

Make sure Docker Desktop is running.

Navigate to:

```powershell
cd AssessmentAI/practices/week7
```

Validate Docker Compose configuration:

```powershell
docker compose config
```

List configured services:

```powershell
docker compose config --services
```

Build the application:

```powershell
docker compose build
```

Start all services:

```powershell
docker compose up -d
```

Check running containers:

```powershell
docker compose ps
```

View application logs:

```powershell
docker compose logs --tail=100
```

View individual service logs:

```powershell
docker compose logs --tail=100 api
docker compose logs --tail=100 rag
```

## 7. Verify Deployment

Check the application health endpoint.

For the API, use the published port configured in `docker-compose.yml`.

Example:

```powershell
Invoke-RestMethod http://localhost:8002/health
```

Check the API documentation:

```text
http://localhost:8002/docs
```

Check the RAG service health from within its container:

```powershell
docker compose exec rag python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8001/health').read().decode())"
```

Expected results:

- Containers are running.
- API responds successfully.
- RAG service responds successfully.
- Database connectivity works.
- No unexpected application errors appear in logs.

Adjust the example API port if your Compose configuration publishes a different port.

## 8. Run Security Evaluation

The project includes an automated security evaluation script.

Run:

```powershell
python scripts/run_eval.py
```

The evaluation should complete successfully before changes are considered ready for staging.

Check code quality:

```powershell
ruff check .
```

Check Git changes:

```powershell
git diff --check
git status
```

Review the results before committing.

## 9. CI/CD — GitHub Actions

The repository includes a GitHub Actions workflow for automated quality and security checks.

Workflow location:

```text
.github/workflows/ci.yml
```

The intended development workflow is:

1. Developer changes code.
2. Developer runs local tests.
3. Developer commits changes.
4. Developer pushes to GitHub.
5. GitHub Actions executes the configured checks.
6. Developer reviews the workflow results.

Check workflow status:

GitHub Repository → Actions → Latest Workflow Run.

A successful workflow should display a green check mark.

Do not merge or deploy changes when required CI checks fail.

## 10. Staging Deployment

Staging is used to validate application changes before production deployment.

For the local Docker Desktop deployment:

```powershell
docker compose build
docker compose up -d
docker compose ps
```

Verify application health:

```powershell
Invoke-RestMethod http://localhost:8002/health
```

If a Cloudflare Tunnel is configured, use its current public URL to access the application remotely.

Important:

- Keep Docker Desktop running.
- Keep the tunnel process running.
- Do not expose database ports unnecessarily.
- Do not expose internal service credentials.
- Verify authorization and security behavior after deployment.

A Cloudflare Quick Tunnel URL may change when the tunnel is restarted.

## 11. Updating the Application

When a developer makes changes:

```powershell
git checkout week7
git pull origin week7
```

After making code changes:

```powershell
python scripts/run_eval.py
ruff check .
git diff --check
```

Commit and push:

```powershell
git add .
git commit -m "Describe your changes"
git push origin week7
```

After the required CI checks pass, rebuild the staging deployment:

```powershell
docker compose build
docker compose up -d
```

Verify:

```powershell
docker compose ps
docker compose logs --tail=100
```

Then test the staging application.

## 12. Troubleshooting

### Docker containers are not running

```powershell
docker compose ps -a
docker compose logs --tail=150
```

Check that Docker Desktop is running.

### API returns HTTP 500

```powershell
docker compose logs --tail=200 api
```

Check database connectivity, environment variables, and application configuration.

### RAG service is unavailable

```powershell
docker compose logs --tail=200 rag
```

Check API credentials, service connectivity, and RAG configuration.

### Database connection errors

Verify:

- Database container status.
- Database hostname.
- Database port.
- Database credentials.
- Environment variable configuration.

Within Docker Compose, services should normally communicate using their Compose service names rather than assuming host machine networking.

### Rebuild after code changes

```powershell
docker compose down
docker compose build --no-cache
docker compose up -d
```

Use `docker compose down` carefully. Do not add `-v` unless you intentionally want to delete associated volumes and persistent data.

## 13. Security Guidelines

All developers must follow these requirements:

1. Keep authentication and authorization checks on the backend.
2. Never trust frontend visibility as an authorization mechanism.
3. Validate user input on the server.
4. Protect sensitive environment variables.
5. Do not expose database credentials.
6. Run security evaluations before deployment.
7. Review changes before merging.
8. Keep dependencies updated.
9. Preserve security tests when modifying application behavior.

Removing a frontend action must never remove its corresponding backend security protection.

## 14. Useful Commands

| Task | Command |
|---|---|
| Start services | `docker compose up -d` |
| Stop services | `docker compose stop` |
| Build images | `docker compose build` |
| Check containers | `docker compose ps` |
| View logs | `docker compose logs -f` |
| Restart services | `docker compose restart` |
| Run evaluation | `python scripts/run_eval.py` |
| Check lint | `ruff check .` |
| Check Git | `git status` |

## 15. Project Contribution

New developers should:

1. Clone the repository.
2. Configure their local environment.
3. Run the application using Docker Compose.
4. Run security evaluations.
5. Create a separate branch for new features.
6. Submit changes through a pull request.
7. Wait for CI checks to pass.
8. Verify changes in staging.

---

**AssessmentAI — Week 7**

*Reproducible deployment. Automated security evaluation. Reliable staging workflow.*