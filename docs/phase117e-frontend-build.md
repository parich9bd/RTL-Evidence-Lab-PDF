# Phase 11.7e: frontend production build

**Local frontend build checkpoint verified; hosted release remains blocked.** CI verification is still outstanding. Hosted mode and all other release gates remain unchanged. This work does not establish production readiness or provenance.

## Supported command

From `frontend`, run `npm ci` followed by `npm run build`. The `build` script uses `next build --webpack`, Next.js's bundled webpack. Local and CI builds should invoke this same script, without overriding its bundler. Next.js 16 defaults to Turbopack; its [CLI documentation](https://nextjs.org/docs/app/api-reference/cli/next) explicitly supports `--webpack`. Development and E2E scripts are unchanged. Builds warn that `metadataBase` is unset.

## Investigation and evidence

At base `f2ecfc1`, on macOS ARM64, Node 24.12.0, npm 11.6.2 and Next 16.5.3, a clean install (`npm ci --no-audit --prefer-offline --fetch-retries=1 --fetch-timeout=15000`) exited 0. A bounded clean Turbopack build with a separate output directory and temporary directory exited 1: the error traced `app/globals.css` through `PostCssTransformedAsset` and `evaluate_webpack_loader` to creation of a process and an internal port bind returning `EPERM`. Independent Node TCP bind probes on IPv4 and IPv6 loopback and wildcard addresses all returned `EPERM` in this sandbox. This supports a sandbox socket restriction as the immediate cause here; it does not identify the precise policy or establish the cause of failures in other environments.

A second isolated project copy with its own clean `npm ci`, temporary directory and Next's documented `experimental.turbopackFileSystemCacheForBuild: false` setting reproduced the same error (exit 1). Disabling the build cache does not resolve it. No sandbox restrictions were bypassed and no application networking was changed. The previous phase reported a different environment in which loopback binding succeeded but Turbopack still failed; its underlying cause remains unresolved.

Lint and typecheck each exited 0. Two sequential webpack builds with separate clean output directories each exited 0. They generated static routes and both emitted the existing `metadataBase` warning. Next modified generated TypeScript references for the temporary output directories; those generated changes were restored afterwards. These results demonstrate builds on this host, not byte-for-byte reproducibility or verification in CI.

Two sequential clean E2E attempts in the Codex sandbox each exited 1 before tests started: Uvicorn could not bind `127.0.0.1:18000` (`EPERM`). Playwright reported server startup failure and Uvicorn logged application shutdown; the launcher retained both private run directories as designed. Process-table inspection was denied in this sandbox, and port-free checks also require a permitted bind, so complete process cleanup for these attempts could not be verified. Inspect and remove these retained synthetic directories only after checking test processes on a host that permits inspection:

- `/private/var/folders/k1/nxccsgr530g9g2j_5ptgztkm0000gn/T/rtl-e2e-1uIuRb`
- `/private/var/folders/k1/nxccsgr530g9g2j_5ptgztkm0000gn/T/rtl-e2e-gq0ZfO`

The owner subsequently reported terminal evidence from two full runs directly on her Mac using `timeout 300s npm run test:e2e -- --reporter=line`: both completed successfully with 36 passed using five workers, in 20.9s and 19.3s respectively; the second explicitly returned exit 0. She reported that both private test directories were removed, `lsof` showed no listeners on ports 13000 or 18000 after the second run, and `ps`/`pgrep` found no matching remaining test processes. These are owner-provided results, not tests run by this Codex session; an explicit exit code for the first run was not provided.

Repeat the supported build and checks in the intended CI environment. Keep the existing release gates open and hosted mode disabled.
