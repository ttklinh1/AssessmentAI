# Staging runbook

1. Provision a Linux host with Docker Engine + Compose and firewall rules.
2. Install the repository under `STAGING_APP_DIR`; create `.env` with production secrets and private upstream URLs.
3. Configure DNS and a TLS reverse proxy. Do not expose port 8002 directly to the internet.
4. Configure GitHub `staging` secrets documented in README.
5. Push to `main`; CI runs tests, dependency scan, image publish and remote Compose update.
6. Verify `GET /health`, authenticated report access, project denial, PM approval and audit history.
7. Export redacted `evidence/*.jsonl` traces and attach CI run URL / security scan report to submission.

Rollback: set `ASSESSMENTAI_IMAGE` to the previous immutable GHCR commit tag and run `docker compose pull api && docker compose up -d --no-build`.
