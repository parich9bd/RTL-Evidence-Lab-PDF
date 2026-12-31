# Phase 11.6a dependency and release gate audit

**PRELIMINARY AND INCOMPLETE — Decision: BLOCKED.** Assessment on 2026-12-31 UTC of commit `88dc7367fd1022f6d67d18d774d83dc00b5c93b1`; synthetic data only. Results are point-in-time findings, not proof of security. Hosted startup remains disabled in `api/main.py`.

The frontend findings below are historical. See [Phase 11.6b-1](phase116b1-frontend-remediation.md) for the subsequent npm remediation, verification and remaining provenance limitation. Python and other release gaps remain open.

## Scope and provenance

- Backend: `requirements-web-lock.txt` (SHA-256 `378b66dde5a72ca9c87634ebbd1b35aa6079420c62f4c39454c48f5405d50e12`), 31 pinned entries. `requirements.txt` is included by `requirements-web.txt`; the web lock is the audit input. `requirements-phase07-lock.txt` adds six ML packages; its audit returned the same findings, with the coverage gap below. The worker's `sandbox/pdf/requirements.txt` pins eight packages also present in the web lock; its OS packages and native libraries were not audited.
- Frontend: `frontend/package-lock.json` (SHA-256 `86cffa4f7aa68e1e9a48462aee05afcac0bb4e7c7c4644fcec06c25fba00303f`), lockfile v3. Direct runtime dependencies: Next 15.5.31, React/React DOM 19.1.0, pdfjs-dist 4.10.38. The audit reports 421 total dependencies including development, optional and peer entries. Consult the lock for exact resolved versions and registry integrity fields.
- Worker base: `python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f`. Local `docker image inspect` returned the same repository digest. A digest pins content but does not establish publisher identity, image freshness, platform-specific image provenance or OS vulnerability status. Those checks remain open. Python pins lack artifact hashes; independent artifact provenance verification is incomplete. npm integrity metadata is present but this audit did not independently verify every installed artifact or publisher.

## Advisory checks

`npm audit --json` (npm 11.6.2) queried the official npm registry with authorised networking. Exit 1: three affected dependency nodes (two high, one moderate), not three distinct advisories. A sandboxed attempt failed DNS and is not a clean result. `npm update tar --ignore-scripts --no-audit` made no changes: the current `@tailwindcss/oxide` requires tar `^7.4.3`, while advisories below require a version outside that range. The audit suggests a major Next upgrade for its pinned PostCSS; avoid overriding a framework internal dependency without compatibility evidence. No blanket fix was applied. All findings remain release blockers until remediated and re-audited.

| Package / installed version | Advisory | Severity | Affected range reported by npm |
| --- | --- | --- | --- |
| postcss 8.4.31 (Next) | [GHSA-qx2v-qp2m-jg93](https://github.com/advisories/GHSA-qx2v-qp2m-jg93) | moderate | `<8.5.10` |
| postcss 8.4.31 (Next) | [GHSA-6g55-p6wh-862q](https://github.com/advisories/GHSA-6g55-p6wh-862q) | high | `<=8.5.11` |
| postcss 8.4.31 (Next) | [GHSA-fxqj-rqcc-2cmp](https://github.com/advisories/GHSA-fxqj-rqcc-2cmp) | moderate | `<=8.5.22` |
| postcss 8.4.31 (Next) | [GHSA-r28c-9q8g-f849](https://github.com/advisories/GHSA-r28c-9q8g-f849) | high | `<=8.5.17` |
| tar 7.5.24 (development) | [GHSA-25mm-r35j-6hgm](https://github.com/advisories/GHSA-25mm-r35j-6hgm) | high | `>=7.5.22 <8.0.0` |
| tar 7.5.24 (development) | [GHSA-mhqm-9wj8-w7r4](https://github.com/advisories/GHSA-mhqm-9wj8-w7r4) | high | `<8.0.0` |
| tar 7.5.24 (development) | [GHSA-jmj2-9c5q-vw73](https://github.com/advisories/GHSA-jmj2-9c5q-vw73) | high | `>=7.5.5 <8.0.0` |
| tar 7.5.24 (development) | [GHSA-hqgx-p3r3-2cfg](https://github.com/advisories/GHSA-hqgx-p3r3-2cfg) | high | `<8.0.0` |
| tar 7.5.24 (development) | [GHSA-gvrf-jx37-rjv5](https://github.com/advisories/GHSA-gvrf-jx37-rjv5) | high | `<8.0.0` |
| tar 7.5.24 (development) | [GHSA-6wwr-g865-f46r](https://github.com/advisories/GHSA-6wwr-g865-f46r) | high | `>=7.5.22 <8.0.0` |
| tar 7.5.24 (development) | [GHSA-4pf9-5fpx-xmr6](https://github.com/advisories/GHSA-4pf9-5fpx-xmr6) | high | `>=7.5.5 <8.0.0` |
| tar 7.5.24 (development) | [GHSA-3wwj-8j6r-q339](https://github.com/advisories/GHSA-3wwj-8j6r-q339) | high | `>=7.5.5 <8.0.0` |
| tar 7.5.24 (development) | [GHSA-98v3-7xjr-fg83](https://github.com/advisories/GHSA-98v3-7xjr-fg83) | high | `>=7.5.22 <8.0.0` |
| tar 7.5.24 (development) | [GHSA-wpwg-r92p-fjjh](https://github.com/advisories/GHSA-wpwg-r92p-fjjh) | high | `<8.0.0` |
| tar 7.5.24 (development) | [GHSA-rgjp-p5j7-w36x](https://github.com/advisories/GHSA-rgjp-p5j7-w36x) | high | `>=7.5.0 <8.0.0` |
| tar 7.5.24 (development) | [GHSA-qv2w-fc3h-pm27](https://github.com/advisories/GHSA-qv2w-fc3h-pm27) | high | `<8.0.0` |
| tar 7.5.24 (development) | [GHSA-p96f-8xj2-g85p](https://github.com/advisories/GHSA-p96f-8xj2-g85p) | moderate | `>=7.0.0 <8.0.0` |
| tar 7.5.24 (development) | [GHSA-mpg7-vg3p-wc3m](https://github.com/advisories/GHSA-mpg7-vg3p-wc3m) | high | `<8.0.0` |
| tar 7.5.24 (development) | [GHSA-ffhw-4r4q-5cwv](https://github.com/advisories/GHSA-ffhw-4r4q-5cwv) | high | `<8.0.0` |
| tar 7.5.24 (development) | [GHSA-7c32-79xj-j3jp](https://github.com/advisories/GHSA-7c32-79xj-j3jp) | high | `<8.0.2` |
| tar 7.5.24 (development) | [GHSA-72fp-85cc-g945](https://github.com/advisories/GHSA-72fp-85cc-g945) | high | `>=7.5.22 <8.0.0` |
| tar 7.5.24 (development) | [GHSA-xm6h-2993-3ch9](https://github.com/advisories/GHSA-xm6h-2993-3ch9) | high | `<8.0.0` |
| tar 7.5.24 (development) | [GHSA-9hmx-4f52-v64x](https://github.com/advisories/GHSA-9hmx-4f52-v64x) | high | `<8.0.0` |
| tar 7.5.24 (development) | [GHSA-5qxq-cgm8-6j7r](https://github.com/advisories/GHSA-5qxq-cgm8-6j7r) | high | `<8.0.0` |
| tar 7.5.24 (development) | [GHSA-343g-5v7x-x325](https://github.com/advisories/GHSA-343g-5v7x-x325) | high | `<8.0.0` |
| tar 7.5.24 (development) | [GHSA-9239-v992-p74f](https://github.com/advisories/GHSA-9239-v992-p74f) | high | `<8.0.0` |
| tar 7.5.24 (development) | [GHSA-hjrx-998g-jwmr](https://github.com/advisories/GHSA-hjrx-998g-jwmr) | low | `<8.1.1` |
| tar 7.5.24 (development) | [GHSA-9pfw-68pj-348w](https://github.com/advisories/GHSA-9pfw-68pj-348w) | low | `<=8.1.2` |
| tar 7.5.24 (development) | [GHSA-2h56-6pjq-xv8m](https://github.com/advisories/GHSA-2h56-6pjq-xv8m) | low | `<=8.1.5` |
| tar 7.5.24 (development) | [GHSA-5vw7-xqq4-x9hg](https://github.com/advisories/GHSA-5vw7-xqq4-x9hg) | moderate | `>=7.0.0 <8.1.4` |
| tar 7.5.24 (development) | [GHSA-5mp5-f8vr-fwgg](https://github.com/advisories/GHSA-5mp5-f8vr-fwgg) | moderate | `<=8.0.3` |
| tar 7.5.24 (development) | [GHSA-qm2x-gh7j-rqqf](https://github.com/advisories/GHSA-qm2x-gh7j-rqqf) | moderate | `<=8.0.2` |
| tar 7.5.24 (development) | [GHSA-8282-h5g3-523j](https://github.com/advisories/GHSA-8282-h5g3-523j) | moderate | `<=8.0.4` |
| tar 7.5.24 (development) | [GHSA-844h-fxvq-x544](https://github.com/advisories/GHSA-844h-fxvq-x544) | moderate | `<=8.0.4` |
| tar 7.5.24 (development) | [GHSA-p4w4-63wp-74wq](https://github.com/advisories/GHSA-p4w4-63wp-74wq) | moderate | `<=8.0.4` |
| tar 7.5.24 (development) | [GHSA-fv35-hr65-fh5c](https://github.com/advisories/GHSA-fv35-hr65-fh5c) | moderate | `>=6.1.9 <8.0.0` |
| tar 7.5.24 (development) | [GHSA-q375-c72j-q2hj](https://github.com/advisories/GHSA-q375-c72j-q2hj) | low | `<=8.2.0` |

PostCSS is used by Next's build/runtime dependency tree; exposure to attacker-controlled CSS or source maps has not been established. Tar is a development dependency through Tailwind oxide; this repository search did not establish a production request path to tar extraction. Neither observation establishes non-exploitability.

`pip-audit 2.10.1 --no-deps -r requirements-web-lock.txt -f json` queried PyPI's advisory service with authorised networking, exit 1. It reported 15 records in two packages; repeated IDs in its response are deduplicated below. The tool was installed from PyPI into a temporary isolated environment. Its wheel SHA-256 `99ef3f600a317c1945f1e89e227ef26e1c2d618429b8bd3fa6f4f7c440c4611a` matches PyPI release metadata. Installed files and tool dependency artifacts were not independently verified; treat this result as preliminary and repeat with fully verified tooling. The report omitted `packaging==26.4` from both locks; even a separate single-package invocation returned an empty dependency list, so its coverage remains unverified despite that command’s clean message. The JSON service output did not supply severity or complete affected version ranges: severity is **unverified** below, and the listed installed version is confirmed affected by the report. No claim is made for other versions.

| Package / affected installed version | Advisory and aliases | First reported fix | Severity |
| --- | --- | --- | --- |
| starlette 0.46.2 | PYSEC-2026-1941 (CVE-2025-54121, GHSA-2c2j-9gv5-cj73) | 0.47.2 | unverified |
| starlette 0.46.2 | PYSEC-2026-1942 (CVE-2025-62727, GHSA-7f5h-v6xp-fcq8) | 0.49.1 | unverified |
| starlette 0.46.2 | PYSEC-2026-161 (GHSA-86qp-5c8j-p5mr, CVE-2026-48710, X41-2026-002) | 1.0.1 | unverified |
| starlette 0.46.2 | PYSEC-2026-2281 (GHSA-wqp7-x3pw-xc5r, CVE-2026-48818) | 1.1.0 | unverified |
| starlette 0.46.2 | PYSEC-2026-2280 (CVE-2026-48817, GHSA-x746-7m8f-x49c) | 1.1.0 | unverified |
| starlette 0.46.2 | PYSEC-2026-249 (CVE-2026-54283, GHSA-82w8-qh3p-5jfq) | 1.3.1 | unverified |
| starlette 0.46.2 | PYSEC-2026-248 (CVE-2026-54282, GHSA-jp82-jpqv-5vv3) | 1.3.0 | unverified |
| pillow 13.0.0 | CVE-2026-137940 (GHSA-rr9w-vmjp-9cg9) | none reported | unverified |

FastAPI 0.115.12 requires Starlette `>=0.40.0,<0.47.0`; every reported Starlette fix is outside that constraint. An upgrade requires assessing FastAPI compatibility and the API contracts. The application uses `request.url.path` in middleware (`api/main.py`), relevant to the Host URL reconstruction advisory; exploitability is not established. A search of `api` and `src` found no direct `FileResponse`, `StaticFiles`, `UploadFile`, `request.form()`, `HTTPEndpoint` or `ImageMath` use, but does not prove indirect paths unreachable. Pillow's advisory reports no fix. Do not waive these based on a text search.

## Mandatory release checklist

- [x] Local hosted mode is refused at startup. This is not a substitute for deployment controls.
- [x] Synthetic isolated backup and restore, session revocation and local recovery have prior test evidence; see [backup guide](phase115b-backup.md).
- [ ] Backup capacity: encrypted package limit cannot cover configured budgets; live database is unbounded. [Capacity gate](phase115b-backup.md#phase-115b-2b-capacity-readiness-gate) fails closed.
- [ ] Verify broker/worker privilege boundary and isolation on the actual target Linux host, including independent security review.
- [ ] Protect live storage and staging with encryption and verified key custody; define retention, secure deletion, scheduled backups, monitoring and recovery operations.
- [ ] Implement and verify HTTPS and public authentication, identity verification and account recovery with abuse controls.
- [ ] Resolve dependency findings, audit all supported locks and image OS/native packages with verified tooling, and verify artifact and image provenance.
- [ ] Complete an independent security review and a production-style restore drill on the target environment.

Every mandatory gate must pass before production; unresolved or unavailable evidence is a failure, not a pass. No hosted deployment, real private data or changes to live limits are authorised by this assessment.

## Regression evidence

On 2026-12-31, sequential synthetic runs on macOS ARM64 with local sockets: focused backend **118 passed, 0 failed, 0 skipped**; full backend **350 passed, 0 failed, 30 skipped** (six Linux boundary, six Docker broker, one Linux root integration, ten opt-in Docker probes, six opt-in image tests, one missing Tesseract language data). Both emitted three deprecation warnings. Frontend lint, typecheck and production build each passed; the build warned that `metadataBase` is unset.

The initial browser run produced **35 passed, 1 failed, 0 skipped**; `/tmp` is a symlink on this host and the test's database parent was refused by the existing no-symlink storage check. A single-test rerun reproduced the failure. A working-tree harness change uses the resolved system temporary directory; it is not included in this documentation checkpoint. The full rerun reported **36 passed, 0 failed, 0 skipped**, including the previously failing document flow. Playwright did not exit after reporting the test results; it was interrupted during teardown and exited 130, so clean suite shutdown remains unverified. Screenshot files generated by the tests were restored to their baseline. These runs do not establish the target Linux isolation boundary or production readiness.

Phase 11.6a-1 follow-up: with `PLAYWRIGHT_CHROME=1` and a private, canonical temporary `RTL_DOCUMENT_DIR`, the single document test exited 0 (1 passed). A full run printed 36 passing cases but remained alive until its 180-second limit; the runner was terminated with SIGTERM (subprocess return code -15). A further full diagnostic run again reached 36 passing cases; Playwright debug output showed workers stuck in browser fixture teardown. Uvicorn and Next.js remained alive because runner teardown had not reached their cleanup. The test servers were stopped after each interrupted run. This does not establish why browser teardown hangs or a verified fix. Two sequential successful full browser runs are still required. The uncommitted database-path change alone also defaults documents to a shared temporary-root directory; a private per-run directory for both database and documents, with lifecycle cleanup and the existing symlink checks intact, remains required before that change is committed.

The focused command `.venv313/bin/python -m pytest -q tests/test_accounts.py tests/test_documents.py tests/test_pdf_process.py` exited 0: 48 passed, three deprecation warnings. `npm run lint`, `npm run typecheck` and `npm run build` each exited 0 in `frontend`; the build warned that `metadataBase` is unset. These follow-up results do not replace the blocked browser gate.
