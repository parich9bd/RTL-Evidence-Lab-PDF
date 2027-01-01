import net from 'node:net';

export const e2ePorts = [13000, 18000];

// Node's TCP server uses SO_REUSEADDR. Listen as well as bind so an active
// listener still prevents the port from being reported as available.
export function portIsFree(port) {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.once('error', (error) => {
      if (error.code === 'EADDRINUSE') resolve(false);
      else reject(error);
    });
    server.listen({ host: '127.0.0.1', port, exclusive: true }, () => server.close((error) => error ? reject(error) : resolve(true)));
  });
}
