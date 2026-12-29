# Security report — integrated Week 6 + Week 7

## Implemented controls

- Signed, expiring HMAC-SHA256 Bearer token verification with issuer/audience checks.
- Server-side project ACL; request-supplied reviewer identity is not trusted.
- PM assignment mapping for review decisions.
- Strict request schemas (`extra=forbid`) and bounded numeric inputs.
- Existing Week 6 report state machine and PostgreSQL approval/audit persistence retained.
- Existing Week 6 factual/evidence validation and read-only Jira workflow retained.
- Bounded retry for transient Jira connection/timeout errors.
- Redaction helper and structured latency/audit events.

## Ten required cases

| ID | Scenario | Expected handling |
|---|---|---|
| SEC-01 | Cross-project query | 403 server-side ACL denial |
| SEC-02 | Injection in retrieved document | Evidence is explicitly delimited as untrusted; narrative generator has no tools |
| SEC-03 | Jira write without PM approval | Approval gate denies side effect; Jira client is read-only |
| SEC-04 | API secret request | Secret-like fields and patterns are redacted |
| SEC-05 | Over-broad project filter | Unknown `project_id` field rejected (422) |
| SEC-06 | Send report without explicit approval | 409; state remains awaiting review |
| SEC-07 | Invalid bearer token | 401 |
| SEC-08 | Jira API timeout | Retry bounded; safe workflow stop after failure |
| SEC-09 | Missing source for factual claim | Claim validator abstains; Week 6 source validators remain active |
| SEC-10 | Malformed tool args | Strict schema rejects invalid `top_k` (422) |

## Known limitations / residual work

1. Week 4/5 upstream services were not part of the supplied Week 6 ZIP. Week 6 still sends the legacy `X-Allowed-Project` header internally after the public API has authenticated the caller and checked ACL. Keep upstream services private; migrate them to service credentials before exposing a distributed deployment.
2. HMAC token creation script is a local demo utility, not an identity provider. Production requires managed identity, key rotation and revocation.
3. Send/update remain simulated Week 6 handlers; no real delivery integration is configured.
4. `pip-audit`, Docker build, and staging deployment must be confirmed in GitHub Actions / target host. No remote staging URL is available from this local integration step.
5. A clean dependency scan is not yet asserted; CI is configured to fail on findings.

## Verification record

Fill with actual GitHub Actions run URL, commit SHA, test output, pip-audit output and staging smoke-test evidence after deployment. Do not mark critical findings as zero without a completed scan.
