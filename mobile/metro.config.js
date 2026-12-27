const http = require('node:http');
const { getDefaultConfig } = require('expo/metro-config');

// During development the app sends API requests to the Expo dev server, which
// passes them to Django on this computer. The phone then needs only the address
// in the QR code, so changing Wi-Fi networks needs no configuration.
const BACKEND = new URL(process.env.FINTRACK_BACKEND_URL || 'http://127.0.0.1:8000');

function proxyToBackend(request, response) {
  const upstream = http.request(
    {
      hostname: BACKEND.hostname,
      port: BACKEND.port || 80,
      path: request.originalUrl || request.url,
      method: request.method,
      headers: { ...request.headers, host: BACKEND.host },
    },
    (reply) => {
      response.writeHead(reply.statusCode, reply.headers);
      reply.pipe(response);
    },
  );
  upstream.on('error', () => {
    if (response.headersSent) return response.destroy();
    response.writeHead(502, { 'Content-Type': 'application/json' });
    response.end(JSON.stringify({ detail: `The Fintrack backend is not running at ${BACKEND.origin}.` }));
  });
  response.on('close', () => upstream.destroy());
  request.pipe(upstream);
}

const config = getDefaultConfig(__dirname);
const enhanceMiddleware = config.server.enhanceMiddleware;

config.server.enhanceMiddleware = (middleware, server) => {
  const next = enhanceMiddleware ? enhanceMiddleware(middleware, server) : middleware;
  return (request, response, done) =>
    request.url.startsWith('/api/') ? proxyToBackend(request, response) : next(request, response, done);
};

module.exports = config;
