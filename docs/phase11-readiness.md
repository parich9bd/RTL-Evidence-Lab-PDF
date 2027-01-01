# Phase 11 readiness

**Release decision: blocked.** This is a work-in-progress assessment, not a production security review. The current system remains a loopback-only synthetic demonstration. Do not deploy it publicly or process private documents with it.

## Release gates

| Gate | Status and remaining work |
| --- | --- |
| Repository showcase | Synthetic EN/FA account, My Documents and resumed workspace screenshots and review walkthrough are available. |
| Accounts | Local-only accounts implemented; hosted invite or verified-email registration, secure deployment configuration and independent security review remain outstanding. |
| Private documents | Local-only storage API and UI implemented; consent, retention policy, crash recovery, backups and independent security review remain outstanding. |
| Untrusted PDF isolation | Blocked. PDF parsing runs in a bounded local subprocess, which is not a security sandbox. A Linux container adapter and actual isolation verification are still required; see [Phase 11.3a-2](phase113a2-pdf-sandbox.md). |
| Hosted configuration | Not implemented: same-origin routing, secure defaults, TLS, secrets, resource limits, backups and restore test. |
| Dependency audit | Blocked: the targeted frontend npm audit now reports zero advisories, but npm signature/provenance verification failed, ESLint is unsupported, and Pillow remains affected without a reported fix, and Python artifact, worker image and OS/native coverage gaps remain. See [Phase 11.6b-2](phase116b2-python-remediation.md), [Phase 11.6b-1](phase116b1-frontend-remediation.md) and [Phase 11.6a](phase116a-dependency-audit.md). |
| Verification | Local account and existing demo suites have run as described below. Hosted isolation, accessibility and production-configuration release checks remain outstanding. Historical v0.1 results are recorded in [the release checklist](phase093-release.md). |

Before release, implement and independently verify each missing control, audit current dependencies with network access, document any residual risks, and run the complete release gate suite against a clean production-style setup using synthetic data. Imported approvals must continue to require explicit re-confirmation; neither a stored session nor an export proves reviewer identity.

## Phase 11.1 local account foundation

Local-only SQLite schema v1, scrypt password hashes, expiring revocable server-side sessions, origin checks, bounded attempts and bilingual account navigation have been added. Registration is local only and does not verify email. Hosted mode deliberately fails startup; HTTPS cookies, verified email or secure invitations, deployment configuration and independent security review remain release blockers. At Phase 11.1 local account sessions did not protect or persist documents. No billing or hosted deployment was implemented.

Validation: Python suite 168 passed, 1 skipped (OCR language data); lint, typecheck and production build passed. The full Playwright suite passed (35 tests) with loopback networking enabled. The account flow passed in EN/FA at desktop and mobile viewport sizes, including signup, logout and login; screenshots are saved in `docs/screenshots/phase11-account-*`. Sandbox execution cannot bind loopback sockets; the suites require local networking permission. Dependency audit remains incomplete: previous npm registry resolution failed and pip-audit was unavailable; no new Python or npm dependencies were introduced.

## Phase 11.2a local document backend

Schema v2 and authenticated local document endpoints store PDFs in a private directory alongside the account database by default (`RTL_DOCUMENT_DIR` overrides it). Each operation checks the active account and allowed Origin; files have generated names, a 10 MiB and 30-page limit, and SHA-256 is checked on download. Sessions are limited to 2 MiB and must match the source hash and page count. Returned approvals are historical and require re-review. Session records remain untrusted: the existing client restore code must validate glyphs against freshly extracted evidence. Phase 11.2b connects the API to My Documents; guests cannot save documents. Hosted mode remains disabled.

This is not production-ready private document handling. PDF parsing is not isolated; the local machine's user and administrators can access its files. There is no quota, retention policy, encryption at rest, backup or crash-recovery reconciliation across SQLite and filesystem operations. A crash between file and database updates can leave an orphan file or missing file. Consent and production safeguards remain outstanding; the release decision remains blocked.


## Phase 11.2b local My Documents

Signed-in users can upload, search, rename, download, resume and delete local documents. Saving an evidence review is explicit; resuming checks the PDF hash, page count and freshly extracted glyph evidence, and earlier approvals require reconfirmation. Extraction-mode reviews are not persisted. Guest use and portable session files remain available. Document API responses use no-store; logout and account changes clear the private workspace. Filename metadata is sent as UTF-8 percent encoding in `X-Filename-Encoded` and is never a storage path. The expired-session browser scenario simulates a 401; backend tests separately exercise actual expired sessions.

The application remains loopback-only and unsuitable for production or private material: PDF parsing is not isolated, local storage is not encrypted, and storage quotas, retention policy, backups, crash reconciliation, consent and independent security review remain release blockers. Hosted mode remains disabled.

Validation: Python tests 176 passed and 1 skipped; Playwright 36 passed with installed Chrome and loopback services. Lint and typecheck passed. Screenshots use synthetic PDFs and automated review decisions.

## Phase 11.5a-2 local document quotas

Account and global document count and PDF byte quotas are enforced under a SQLite write lock across cooperating processes; stored file bytes and digests are verified before counting. Defaults are 100 documents and 100 MiB per account, and 1,000 documents and 1 GiB globally. See [Phase 11.5a-2](phase115a2-quotas.md) for configuration, test evidence, performance and recovery limitations. The global quota is not a filesystem disk quota. Crash reconciliation, private-document safeguards and the other release gates remain outstanding; the release decision is still blocked.

## Phase 11.5a-3a upload intent (local only)

Upload intents, pending quota reservations and explicit upload-only recovery are implemented for cooperating processes using the same trusted local database and directory. See [the protocol and recovery command](phase115a3-reconciliation.md). Ambiguous or corrupt artifacts remain blocked for operator investigation. Process interruption tests do not establish power-loss durability. Explicit delete reconciliation is also available; see the same protocol. Target-host security review, backups and the other release gates remain outstanding; the release decision remains blocked.


## Phase 11.5b-1b isolated synthetic restore

An operator-only restore into a new private destination has been exercised with synthetic multi-account data; see [the backup and restore guide](phase115b-backup.md) for commands, evidence and limitations. Restored login sessions are revoked and password hashes disabled, and the application has no supported account recovery flow. Approval history still requires reconfirmation. Encryption, retention, supported account recovery, target-host durability, independent review and a production restore drill remain release gates. Hosted mode remains disabled and the release decision remains blocked.

## Phase 11.5b-1c local recovery

A trusted local operator can recover one explicitly disabled account after independent identity verification; see [the exact procedure and trust assumptions](phase115b-backup.md#phase-115b-1c-local-operator-assisted-account-recovery). This is not a public reset flow. Public identity verification and recovery, abuse controls, security review, encryption, retention, target-host durability and a production restore drill remain release gates. Hosted mode remains disabled.

## Phase 11.5b-2a encrypted local packages

Opt-in encrypted packages for verified synthetic snapshots are available; see [key custody, commands and staging limitations](phase115b-backup.md#phase-115b-2a-encrypted-local-packages). Plaintext snapshots and temporary staging remain sensitive. Live-storage encryption, target-host key management and durability, independent review and a production restore drill remain release gates.

### Phase 11.5b-2b backup capacity

The operator command `python -m api.backup_capacity` fails closed and blocks production readiness: the existing 64 MiB encrypted package cannot cover the configured PDF budget and snapshot database/manifest limits. The live database is not bounded by the PDF quota. See [capacity readiness and staging risks](phase115b-backup.md#phase-115b-2b-capacity-readiness-gate). Hosted mode remains disabled.

## Phase 11.7b isolated Linux staging proposal

Opt-in systemd units, a basic host acceptance script and operational prerequisites are described in [the staging guide](phase117b-linux-staging.md). They have not been deployed or verified on an actual target host. The units preserve loopback-only operation and hosted mode remains disabled. The existing Linux container harness uses a mock Docker endpoint and is not target-host or real-daemon evidence. Target systemd identities, real Docker denial and worker end-to-end, cancellation and crash recovery, encrypted storage, capacity and restore drills remain open. The encrypted backup capacity gate, unresolved CVEs and provenance gates remain blocked.
