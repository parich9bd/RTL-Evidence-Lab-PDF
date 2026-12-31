# Phase 11.6a-2 lifecycle diagnostic checkpoint

Status: blocked; no lifecycle fix or safe per-run storage implementation has been verified. Branch `feature/production-workspace` started at `93f99f06194aad4a4c49dd98d7810812f69be588`. The pre-existing `frontend/playwright.config.ts` change and untracked PDF were present before this work and must be preserved. Do not commit that config by itself: its database parent is the shared temporary root and the default document path would be shared too.

## Reproduction (macOS, installed Chrome 159.0.8154.113, Playwright 1.55.1)

The local sandbox denied loopback binds, so the following browser commands ran outside it, from `frontend`. Each explicit document directory was created as a private directory under canonical `/private/tmp` using `mktemp -d`; it has not been deleted. The existing config separately selects the account database path. The bundled Playwright Chromium executable was absent, so Chrome was selected with the existing environment option.

- `timeout 180s env PLAYWRIGHT_CHROME=1 DEBUG=pw:test npx playwright test accounts.spec.ts --workers=1 --reporter=line`: exit 0, one passed; browser fixture teardown completed. The account-only test did not upload documents.
- `timeout 300s env PLAYWRIGHT_CHROME=1 RTL_DOCUMENT_DIR=/private/tmp/rtl-116a2-baseline.omq21d/documents DEBUG=pw:test npx playwright test --workers=1 --reporter=line`: exit 0, 36 passed, browser fixture teardown completed.
- `timeout 300s env PLAYWRIGHT_CHROME=1 RTL_DOCUMENT_DIR=/private/tmp/rtl-116a2-baseline.wFHfQy/documents DEBUG=pw:test npx playwright test --reporter=line`: exit 124. Five workers executed the suite; three stalled in browser fixture teardown. The timeout left three orphan workers and both servers; they were individually sent SIGTERM, with a second SIGTERM needed for the workers.
- `timeout 120s env PLAYWRIGHT_CHROME=1 RTL_DOCUMENT_DIR=/private/tmp/rtl-116a2-group.fmSmdi/documents DEBUG=pw:test,pw:browser npx playwright test documents.spec.ts review-gating.spec.ts --reporter=line`: exit 0, two passed.
- `timeout 120s env PLAYWRIGHT_CHROME=1 RTL_DOCUMENT_DIR=/private/tmp/rtl-116a2-subset.RMwljV/documents DEBUG=pw:test,pw:browser npx playwright test session.spec.ts workspace.spec.ts evidence.spec.ts --reporter=line`: exit 0, nine passed.
- A further full concurrent browser-debug run reached browser teardown and timed out; its captured process exit status was lost when the command session became unavailable. Its orphan servers were stopped. Log: `/private/tmp/rtl-116a2-browser.log`.

The further full concurrent command `timeout 150s env PLAYWRIGHT_CHROME=1 RTL_DOCUMENT_DIR=/private/tmp/rtl-116a2-fds.Dqa0PT/documents DEBUG=pw:test,pw:browser npx playwright test --reporter=line` exited 124. After the timeout, its two orphan workers and both servers were stopped with SIGTERM (a second SIGTERM was needed for the workers). A final process and listener check found no test workers, servers, or listeners on ports 13000 and 18000.

During that run (`/private/tmp/rtl-116a2-fds.log`), Chrome parents 31305 and 31306 exited but their Playwright workers 31299 and 31302 remained in `browser` teardown. `pw:browser` reported `gracefully close start`, followed 30 seconds later by `kill ESRCH`, without a process-close message. During the stall, `lsof -nP -p 31299,31302` followed by `lsof -nP -U` showed worker stdout/stderr socket peers held by Google Updater (`--wake-all`, `--wake`, and updater crash handlers) and Chrome crash handlers. In particular worker 31299 fd 17 and 19 had peers held by updater PIDs 31597 and 31602 and crash-handler PID 31311; worker 31302 fd 17 and 19 had peers held by updater PIDs 31596 and 31603 and crash-handler PID 31317. PIDs are historical and must not be reused for cleanup. This explains why Node's child-process close can remain pending after the browser parent exits; it does not yet establish a safe, portable remedy. Do not kill unrelated updater processes or mask the hang with force exits.

Logs from these runs are in `/private/tmp/rtl-116a2-{accounts-chrome,single,concurrent,group,subset,browser,fds}.log`; they are temporary and may be removed by the OS. The single-worker and group successes do not meet the requirement for two sequential full concurrent successful runs.

## Other checks

- `npm run lint && npm run typecheck` in `frontend`: exit 0.
- `npm run build` in `frontend`: exit 0; Next.js warned that `metadataBase` is unset.
- `.venv313/bin/python -m pytest -q tests/test_accounts.py tests/test_documents.py tests/test_upload_recovery.py tests/test_delete_recovery.py`: exit 0, 73 passed, three deprecation warnings.

Next: implement and verify private canonical per-run database **and** document paths with cleanup only after all test processes exit; preserve production symlink protections. Investigate a test-scoped browser launch strategy that prevents unrelated updater processes from inheriting Playwright's browser output sockets while retaining useful browser diagnostics. Verify teardown and server cleanup, then run the complete suite twice sequentially under finite timeouts before committing or pushing.
