# Phase 11 readiness

**Release decision: blocked.** This is a work-in-progress assessment, not a production security review. The current system remains a loopback-only synthetic demonstration. Do not deploy it publicly or process private documents with it.

## Release gates

| Gate | Status and remaining work |
| --- | --- |
| Repository showcase | Updated with existing synthetic EN/FA screenshots, review walkthrough and architecture. Login and private workspace screenshots do not exist. |
| Accounts | Local-only accounts implemented; hosted invite or verified-email registration, secure deployment configuration and independent security review remain outstanding. |
| Private documents | Not implemented: ownership enforcement, consent, document database and migrations, private storage, retention/deletion and resume. |
| Untrusted PDF isolation | Not implemented. PDF parsing currently runs in the API process; existing size and page limits do not provide CPU, memory, execution-time or network isolation. |
| Hosted configuration | Not implemented: same-origin routing, secure defaults, TLS, secrets, resource limits, backups and restore test. |
| Dependency audit | Not completed. In this environment npm audit could not resolve the npm registry, and `pip_audit` is not installed. Existing lockfiles do not establish that dependencies are free of current advisories. |
| Verification | Local account and existing demo suites have run as described below. Hosted isolation, accessibility and production-configuration release checks remain outstanding. Historical v0.1 results are recorded in [the release checklist](phase093-release.md). |

Before release, implement and independently verify each missing control, audit current dependencies with network access, document any residual risks, and run the complete release gate suite against a clean production-style setup using synthetic data. Imported approvals must continue to require explicit re-confirmation; neither a stored session nor an export proves reviewer identity.

## Phase 11.1 local account foundation

Local-only SQLite schema v1, scrypt password hashes, expiring revocable server-side sessions, origin checks, bounded attempts and bilingual account navigation have been added. Registration is local only and does not verify email. Hosted mode deliberately fails startup; HTTPS cookies, verified email or secure invitations, deployment configuration and independent security review remain release blockers. Local account sessions do not protect or persist documents. No billing or hosted deployment was implemented.

Validation: Python suite 168 passed, 1 skipped (OCR language data); lint, typecheck and production build passed. The full Playwright suite passed (35 tests) with loopback networking enabled. The account flow passed in EN/FA at desktop and mobile viewport sizes, including signup, logout and login; screenshots are saved in `docs/screenshots/phase11-account-*`. Sandbox execution cannot bind loopback sockets; the suites require local networking permission. Dependency audit remains incomplete: previous npm registry resolution failed and pip-audit was unavailable; no new Python or npm dependencies were introduced.
