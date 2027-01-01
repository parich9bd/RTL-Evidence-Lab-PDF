import assert from 'node:assert/strict';
import net from 'node:net';
import { test } from 'node:test';
import { portIsFree } from './e2e-ports.mjs';

test('detects a listener and accepts the port after it closes', async () => {
  const server = net.createServer();
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen({ host: '127.0.0.1', port: 0, exclusive: true }, resolve);
  });
  const port = server.address().port;
  try {
    assert.equal(await portIsFree(port), false);
  } finally {
    await new Promise((resolve, reject) => server.close((error) => error ? reject(error) : resolve()));
  }
  assert.equal(await portIsFree(port), true);
});
