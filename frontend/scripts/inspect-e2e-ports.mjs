import { e2ePorts, portIsFree } from './e2e-ports.mjs';

for (const port of e2ePorts) {
  const free = await portIsFree(port);
  console.log(`Port ${port}: ${free ? 'free' : 'unavailable'}`);
  if (!free) process.exitCode = 1;
}
