// Run: node --test cloudflare/worker.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';

const FILES = new Set(['/index.html', '/services.html', '/404.html', '/robots.txt']);
const env = { ASSETS: { fetch: async (req) => {
  const p = new URL(req.url).pathname;
  return FILES.has(p) ? new Response(p, { status: 200 }) : new Response('', { status: 404 });
} } };
const T = 'https://scc-site-test.example.workers.dev';
const get = (u, init) => worker.fetch(new Request(u, init), env);

test('www 301s to apex keeping path and query as sent', async () => {
  const r = await get('https://www.thespringcleaningcrew.com/services?b=2&a=%20x');
  assert.equal(r.status, 301);
  assert.equal(r.headers.get('location'), 'https://thespringcleaningcrew.com/services?b=2&a=%20x');
});
for (const [path, file] of [['/', '/index.html'], ['/services', '/services.html'], ['/services.html', '/services.html'], ['/robots.txt', '/robots.txt']]) {
  test(`${path} serves ${file} with 200`, async () => {
    const r = await get(T + path);
    assert.equal(r.status, 200);
    assert.equal(await r.text(), file);
  });
}
for (const path of ['/nope', '/nope.png', '/services/', '/README.md', '/.well-known/x']) {
  test(`${path} is the 404 page with status 404`, async () => {
    const r = await get(T + path);
    assert.equal(r.status, 404);
    assert.equal(await r.text(), '/404.html');
    assert.equal(r.headers.get('x-frame-options'), 'DENY');
  });
}
test('security and cache headers', async () => {
  const h = (await get(T + '/')).headers;
  assert.match(h.get('content-security-policy'), /^default-src 'none'; .*upgrade-insecure-requests$/);
  assert.equal(h.get('strict-transport-security'), 'max-age=31536000');
  assert.equal(h.get('x-content-type-options'), 'nosniff');
  assert.equal(h.get('referrer-policy'), 'strict-origin-when-cross-origin');
  assert.equal(h.get('permissions-policy'), 'camera=(), microphone=(), geolocation=()');
  assert.equal(h.get('cache-control'), 'max-age=300');
});
test('noindex on workers.dev only', async () => {
  assert.equal((await get(T + '/')).headers.get('x-robots-tag'), 'noindex');
  assert.equal((await get('https://thespringcleaningcrew.com/')).headers.get('x-robots-tag'), null);
});
test('writes are refused', async () => {
  assert.equal((await get(T + '/', { method: 'POST' })).status, 405);
});
