import { spawn } from 'node:child_process';
import { lstat, mkdir, mkdtemp, realpath, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import net from 'node:net';

// This process owns the directory. A signal or unsuccessful run leaves it intact,
// since Playwright may not have had an opportunity to stop its detached servers.
const root = await realpath(tmpdir());
const runDir = await mkdtemp(join(root, 'rtl-e2e-'));
const created = await lstat(runDir);
await mkdir(join(runDir, 'database'), { mode: 0o700 });
await mkdir(join(runDir, 'documents'), { mode: 0o700 });
console.log(`E2E private run directory: ${runDir}`);

const cli = fileURLToPath(new URL('../node_modules/@playwright/test/cli.js', import.meta.url));
const child = spawn(process.execPath, [cli, 'test', ...process.argv.slice(2)], {
  stdio: 'inherit',
  env: { ...process.env, RTL_E2E_RUN_DIR: runDir },
});

const result = await new Promise((resolve) => {
  child.once('error', (error) => resolve({ error }));
  child.once('close', (code, signal) => resolve({ code, signal }));
});

function portIsFree(port) {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.once('error', (error) => {
      if (error.code === 'EADDRINUSE') resolve(false);
      else reject(error);
    });
    server.listen({ host: '127.0.0.1', port, exclusive: true }, () => server.close((error) => error ? reject(error) : resolve(true)));
  });
}

if (result.code === 0 && !result.signal && !result.error) {
  try {
    const current = await lstat(runDir);
    if (!current.isDirectory() || current.isSymbolicLink() || current.dev !== created.dev || current.ino !== created.ino || await realpath(runDir) !== runDir) {
      throw new Error('run directory identity changed');
    }
    if (!(await portIsFree(13000)) || !(await portIsFree(18000))) throw new Error('a test port is still in use');
    await rm(runDir, { recursive: true });
    console.log(`E2E private run directory removed: ${runDir}`);
  } catch (error) {
    console.error(`E2E cleanup refused; inspect ${runDir}:`, error);
    process.exitCode = 1;
  }
} else {
  console.error(`E2E data retained at ${runDir}; inspect test processes before removal.`);
  if (result.error) console.error(result.error);
  process.exitCode = result.code || 1;
}
