# Phase 11.6a-3 browser harness

The browser harness defaults to Playwright's matching Chromium headless shell. On the verified macOS arm64 machine, `frontend/node_modules/playwright-core/browsers.json` specifies revision 1193 and Chromium 140.0.7339.186; `/Users/alfa/Library/Caches/ms-playwright/chromium_headless_shell-1193/chrome-mac/headless_shell --version` returned `Chromium 140.0.7339.186`. The official command `npx playwright install chromium --only-shell` exited 0 after initial mirror timeouts. It installed the matching shell and Playwright FFmpeg revision 1011. No dependency version was changed.

`npm run test:e2e` runs the launcher, which creates a fresh mode-0700 directory under the canonical system temporary root with separate mode-0700 `database` and `documents` children. The API gets `RTL_ACCOUNT_DB` and `RTL_DOCUMENT_DIR` inside that directory. The production storage validation remains unchanged. On successful Playwright exit the launcher verifies the directory identity and that test ports 13000 and 18000 are free, then removes its own run directory. A failed or interrupted run retains its directory; inspect test processes and the reported path before manually removing it. Direct `npx playwright test` is not supported: it cannot supply the launcher's per-run storage. Pass Playwright arguments through `npm run test:e2e -- ...`.

## Verification

From `frontend`, the following runs were sequential, with no worker override, and both exited 0:

1. `timeout 300s npm run test:e2e -- --reporter=line > /private/tmp/rtl-116a3-full-1.log 2>&1` — 36 passed, five workers, Playwright reported 29.3 seconds. Private path `/private/var/folders/k1/nxccsgr530g9g2j_5ptgztkm0000gn/T/rtl-e2e-hnNcRv` was removed after the run.
2. `timeout 300s npm run test:e2e -- --reporter=line > /private/tmp/rtl-116a3-full-2.log 2>&1` — 36 passed, five workers, Playwright reported 25.0 seconds. Private path `/private/var/folders/k1/nxccsgr530g9g2j_5ptgztkm0000gn/T/rtl-e2e-EVNTXy` was removed after the run.

These paths are historical examples, not cleanup targets. After each run, process and listener inspection found no test workers, test browsers, test servers, or listeners on ports 13000 and 18000. Temporary logs may be removed by the OS.

Additional commands:

- `node --test scripts/run-e2e.test.mjs` — exit 0, three tests passed: successful cleanup leaves a neighbouring directory untouched, failure retains canonical private data directories, and an occupied port prevents cleanup.
- `npm run lint` and `npm run typecheck` — each exit 0.
- `NEXT_DIST_DIR=.next-build npm run build` — exit 0; Next.js warned that `metadataBase` is unset.
- From the repository root, `.venv313/bin/python -m pytest -q tests/test_accounts.py tests/test_documents.py tests/test_upload_recovery.py tests/test_delete_recovery.py` — exit 0, 73 passed, three deprecation warnings.
- `timeout 120s env PLAYWRIGHT_CHROME=1 npm run test:e2e -- documents.spec.ts --workers=1 --reporter=line` — exit 0, one passed, before the final separate database subdirectory refinement.

System Chrome remains available with `PLAYWRIGHT_CHROME=1`. The concurrent system-Chrome shutdown problem documented in [the previous checkpoint](phase116a-2-lifecycle-checkpoint.md) is not resolved by this change; Chromium is the verified concurrency target. Do not terminate unrelated user browser or updater processes. The launcher deliberately retains data when a run fails or is interrupted because detached test processes may still exist; it does not claim to recover from an externally forced shutdown.
