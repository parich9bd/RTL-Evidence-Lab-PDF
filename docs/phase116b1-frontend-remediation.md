# Phase 11.6b-1 frontend dependency remediation

**Release remains blocked.** Point-in-time synthetic verification on 2026-12-31, starting at `940d6df`; no Python dependency changes. The preliminary [audit](phase116a-dependency-audit.md) retains the full individual advisory IDs, affected ranges and severity. Its findings are historical, not the current frontend result.

## Audit and changes

With Node 24.12.0 and npm 11.6.2, `npm audit --json > /private/tmp/rtl-116b-audit-before.json` used the official registry and exited 1. It reported three affected nodes (two high, one moderate), 421 total dependencies, representing 37 individual advisories. The initial lock SHA-256 was `86cffa4f7aa68e1e9a48462aee05afcac0bb4e7c7c4644fcec06c25fba00303f`.

| Before path and exposure | Findings | After |
| --- | --- | --- |
| `next@15.5.31 → postcss@8.4.31` (production dependency tree; actual exploitability not established) | GHSA-qx2v-qp2m-jg93, GHSA-6g55-p6wh-862q, GHSA-fxqj-rqcc-2cmp, GHSA-r28c-9q8g-f849; affected ranges and severity in the preliminary audit | `next@16.5.3 → postcss@8.5.23`, outside all four reported ranges. |
| `@tailwindcss/postcss@4.1.13 → @tailwindcss/oxide@4.1.13 → tar@7.5.24` (development dependency; no production request path established) | 33 tar advisory IDs, affected ranges and severity enumerated in the preliminary audit; combined npm range `<=8.2.0` | `@tailwindcss/postcss@4.1.18 → @tailwindcss/oxide@4.1.18` has no tar dependency; tar is absent from the installed tree. The affected package is removed rather than upgraded. |

The official registry metadata confirms Next 16.5.3 pins PostCSS 8.5.23; the 15.x metadata examined retained 8.4.31. npm recommended 16.5.3. Upstream's [Next 16 migration guide](https://nextjs.org/docs/app/guides/upgrading/version-16) and [16.5.3 release](https://github.com/vercel/next.js/releases/tag/v16.5.3) were reviewed; Next 16 requires Node >=20.9.0. The matching `eslint-config-next` was upgraded. The official registry metadata and [Tailwind 4.1.18 release](https://github.com/tailwindlabs/tailwindcss/releases/tag/v4.1.18) were reviewed; the matching Tailwind packages move together within 4.1. The lock includes transitive changes from these upgrades; no override or `npm audit fix --force` was used.

Registry metadata identifies official npm tarball URLs, integrity hashes, signatures and provenance attestation references for Next and Tailwind oxide. `npm ci` checked lockfile integrity, but independent publisher identity and attestations were **not verified**: `npm audit signatures` and a retry with `--fetch-retries=1 --fetch-timeout=30000` both exited 1, failing to download TUF trust metadata (HTTP 403). This remains a provenance blocker; integrity metadata alone is not proof of publisher identity.

`npm ci --no-audit --prefer-offline --fetch-retries=2 --fetch-timeout=60000` exited 0. It warned that installed ESLint 9.39.5 is no longer supported; upgrading ESLint is outside this targeted phase and remains follow-up. The lock SHA-256 after remediation is `7b55fa094e423ec43fe4f363eb65973bb1ceaba45a8a33cadb1b14d8de1c0b62`. After reinstall, `npm audit --json > /private/tmp/rtl-116b-audit-after-ci.json` exited 0: zero npm advisories reported, 465 total dependencies. This covers the npm audit service's dependency and advisory coverage at that time, not Python, OS packages, native libraries or undisclosed vulnerabilities. Python findings and coverage gaps remain as recorded in the preliminary audit.

## Verification

All commands below ran from `frontend` on macOS ARM64. `npm run lint` and `npm run typecheck` exited 0. Next 16's ESLint presets now use flat config; its new `react-hooks/set-state-in-effect` rule flagged two existing effect state resets, so it is explicitly disabled to preserve the previous baseline. Review those effects and re-enable the rule in follow-up. The clean `rm -rf .next && npm run build` exited 0 with loopback access; it warned that `metadataBase` is unset. A sandboxed build first failed because Turbopack could not bind an internal port. Next updated its generated type references and TypeScript configuration for the new version.

Playwright 1.55.1 used its matching Chromium headless shell revision 1193, `Chromium 140.0.7339.186`, at `/Users/alfa/Library/Caches/ms-playwright/chromium_headless_shell-1193/chrome-mac/headless_shell`. Sequential commands, with normal five-worker concurrency:

1. `timeout 300s npm run test:e2e -- --reporter=line > /private/tmp/rtl-116b-e2e-1.log 2>&1` — exit 0, 36 passed in 29.8s; private run directory `/private/var/folders/k1/nxccsgr530g9g2j_5ptgztkm0000gn/T/rtl-e2e-vl7eR0` removed.
2. `timeout 300s npm run test:e2e -- --reporter=line > /private/tmp/rtl-116b-e2e-2.log 2>&1` — exit 0, 36 passed in 24.9s; private run directory `/private/var/folders/k1/nxccsgr530g9g2j_5ptgztkm0000gn/T/rtl-e2e-Om8Kjf` removed.

After each run `lsof -nP -iTCP:13000 -iTCP:18000 -sTCP:LISTEN` and `ps -axo pid,ppid,command` filtered for Playwright CLI/workers, its headless shell, the test Uvicorn and Next servers found no matching listeners or processes. Screenshot changes produced by the tests were restored. No backend contracts changed, so focused backend regressions were not rerun. Browser, local build and npm audit results do not clear the other production gates.
