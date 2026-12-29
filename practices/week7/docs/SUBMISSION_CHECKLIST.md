# Week 7 submission checklist

- [ ] Push integrated source to GitHub.
- [ ] Configure GitHub `staging` environment and required SSH/GHCR secrets.
- [ ] Provision staging host, Docker Compose, TLS reverse proxy and firewall.
- [ ] Configure production `.env` (auth secret, database password, reviewer mapping, OpenAI key, private upstream URLs).
- [ ] Confirm GitHub Actions lint, full Week 6 functional tests, all Week 7 security tests, pip-audit and Docker build.
- [ ] Confirm staging deploy job and `/health` smoke test.
- [ ] Run a real report workflow against private Week 4/5 services.
- [ ] Verify cross-project denial and PM approval behavior with real short-lived tokens.
- [ ] Export and inspect redacted traces, token/cost ledger and PostgreSQL audit.
- [ ] Attach staging URL, pipeline URL, security scan output and sanitized logs to submission.

Do not mark the staging URL, pipeline, dependency scan or critical-finding status complete until each has been verified in the actual environment.
