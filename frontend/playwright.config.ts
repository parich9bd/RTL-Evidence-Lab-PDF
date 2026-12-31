import { defineConfig } from '@playwright/test';
import { realpathSync, statSync } from 'node:fs';
import { join } from 'node:path';

// The launcher creates one private, canonical directory for the entire run.
const runDir = process.env.RTL_E2E_RUN_DIR;
if (!runDir || realpathSync(runDir) !== runDir || !statSync(runDir).isDirectory()) {
  throw new Error('Run Playwright through npm run test:e2e to create isolated test storage');
}
const accountDb = join(runDir, 'database', 'accounts.sqlite3');
const documentDir = join(runDir, 'documents');

export default defineConfig({ testDir: './tests', use: { baseURL: 'http://127.0.0.1:13000', browserName: 'chromium', ...(process.env.PLAYWRIGHT_CHROME ? { channel: 'chrome' } : {}) }, webServer: [
  { command: '../.venv313/bin/uvicorn api.main:app --app-dir .. --host 127.0.0.1 --port 18000', env: { RTL_ACCOUNT_DB: accountDb, RTL_DOCUMENT_DIR: documentDir }, url: 'http://127.0.0.1:18000/docs', reuseExistingServer: false },
  { command: 'NEXT_DIST_DIR=.next-e2e NEXT_PUBLIC_API_PORT=18000 npm run dev -- --hostname 127.0.0.1 --port 13000', url: 'http://127.0.0.1:13000', reuseExistingServer: false, timeout: 120000 },
] });
