import { createServer } from 'node:http';
import { readFileSync } from 'node:fs';

// Only serve the public assets, even when run from the repository root.
const files = new Map([
  ['/', 'text/html'], ['/style.css', 'text/css'], ['/app.mjs', 'text/javascript'],
  ['/examples.mjs', 'text/javascript'], ['/checker.mjs', 'text/javascript'],
  ['/mark.svg', 'image/svg+xml']
].map(([path, type]) => [path, {
  type, body: readFileSync(new URL('./web' + (path === '/' ? '/index.html' : path), import.meta.url))
}]));

const port = Number(process.env.PORT || 5173);
createServer((request, response) => {
  const file = files.get(request.url.split('?')[0]);
  if (!file || !['GET', 'HEAD'].includes(request.method)) {
    response.writeHead(404).end('Not found');
    return;
  }
  response.writeHead(200, {
    'Content-Type': file.type + '; charset=utf-8',
    'Content-Security-Policy': "default-src 'self'; connect-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
    'X-Content-Type-Options': 'nosniff'
  });
  response.end(file.body);
}).listen(port, process.env.PORT ? '0.0.0.0' : '127.0.0.1', () => {
  console.log(`Open http://127.0.0.1:${port}`);
});
