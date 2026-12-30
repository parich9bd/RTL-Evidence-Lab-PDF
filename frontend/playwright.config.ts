import { defineConfig } from '@playwright/test';
export default defineConfig({ testDir: './tests', use: { baseURL: 'http://127.0.0.1:13000', browserName: 'chromium', ...(process.env.PLAYWRIGHT_CHROME ? { channel: 'chrome' } : {}) }, webServer: [
  { command: 'RTL_ACCOUNT_DB=/tmp/rtl-e2e-' + process.pid + '.sqlite3 ../.venv313/bin/uvicorn api.main:app --app-dir .. --host 127.0.0.1 --port 18000', url: 'http://127.0.0.1:18000/docs', reuseExistingServer: false },
  { command: 'NEXT_DIST_DIR=.next-e2e NEXT_PUBLIC_API_PORT=18000 npm run dev -- --hostname 127.0.0.1 --port 13000', url: 'http://127.0.0.1:13000', reuseExistingServer: false, timeout: 120000 },
] });
