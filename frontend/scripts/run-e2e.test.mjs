import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { lstat, mkdtemp, realpath, rmdir, unlink, writeFile, readFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import net from 'node:net';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import test from 'node:test';

const execFileAsync = promisify(execFile);
const launcher = fileURLToPath(new URL('./run-e2e.mjs', import.meta.url));
const directoryFrom = (output) => {
  const match = output.match(/^E2E private run directory: (.+)$/m);
  assert.ok(match, output);
  return match[1];
};

test('successful discovery removes its run directory and leaves a neighbour alone', async () => {
  const parent = await realpath(tmpdir());
  const neighbour = await mkdtemp(join(parent, 'rtl-e2e-neighbour-'));
  const marker = join(neighbour, 'marker');
  await writeFile(marker, 'untouched');
  try {
    const { stdout } = await execFileAsync(process.execPath, [launcher, '--list']);
    const runDir = directoryFrom(stdout);
    assert.equal(await readFile(marker, 'utf8'), 'untouched');
    await assert.rejects(lstat(runDir), { code: 'ENOENT' });
  } finally {
    await unlink(marker);
    await rmdir(neighbour);
  }
});

test('failed invocation retains a canonical private run directory', async () => {
  let failure;
  try {
    await execFileAsync(process.execPath, [launcher, '--definitely-invalid-option']);
    assert.fail('invalid option unexpectedly succeeded');
  } catch (error) {
    failure = error;
  }
  assert.equal(failure.code, 1);
  const runDir = directoryFrom(failure.stdout);
  try {
    assert.equal(await realpath(runDir), runDir);
    const info = await lstat(runDir);
    assert.ok(info.isDirectory());
    assert.equal(info.mode & 0o777, 0o700);
    for (const name of ['database', 'documents']) {
      const path = join(runDir, name);
      assert.equal(await realpath(path), path);
      assert.equal((await lstat(path)).mode & 0o777, 0o700);
    }
    assert.match(failure.stderr, /E2E data retained/);
  } finally {
    // This invalid-option invocation never starts servers or writes test data.
    await rmdir(join(runDir, 'database'));
    await rmdir(join(runDir, 'documents'));
    await rmdir(runDir);
  }
});

test('cleanup refuses to remove data while a test port is occupied', async () => {
  const server = net.createServer();
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(13000, '127.0.0.1', resolve);
  });
  let runDir;
  try {
    let failure;
    try {
      await execFileAsync(process.execPath, [launcher, '--list']);
      assert.fail('cleanup unexpectedly succeeded');
    } catch (error) {
      failure = error;
    }
    assert.equal(failure.code, 1);
    runDir = directoryFrom(failure.stdout);
    assert.match(failure.stderr, /a test port is still in use/);
    assert.ok((await lstat(runDir)).isDirectory());
  } finally {
    await new Promise((resolve, reject) => server.close((error) => error ? reject(error) : resolve()));
    if (runDir) {
      await rmdir(join(runDir, 'database'));
      await rmdir(join(runDir, 'documents'));
      await rmdir(runDir);
    }
  }
});
