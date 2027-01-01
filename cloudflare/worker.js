// Serves the site's static files the way CloudFront does (function scc-site-www-redirect, policy scc-site-headers).
const HEADERS = {
  'Content-Security-Policy': "default-src 'none'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; upgrade-insecure-requests",
  'Strict-Transport-Security': 'max-age=31536000',
  'X-Content-Type-Options': 'nosniff',
  'X-Frame-Options': 'DENY',
  'Referrer-Policy': 'strict-origin-when-cross-origin',
  'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
  'Cache-Control': 'max-age=300',
};

function finish(res, url, status = res.status) {
  const headers = new Headers(res.headers);
  for (const [k, v] of Object.entries(HEADERS)) headers.set(k, v);
  if (url.hostname.endsWith('.workers.dev')) headers.set('X-Robots-Tag', 'noindex');
  return new Response(res.body, { status, headers });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.hostname === 'www.thespringcleaningcrew.com') {
      return finish(new Response(null, { status: 301, headers: { location: 'https://thespringcleaningcrew.com' + url.pathname + url.search } }), url);
    }
    if (request.method !== 'GET' && request.method !== 'HEAD') {
      return finish(new Response(null, { status: 405, headers: { allow: 'GET, HEAD' } }), url);
    }
    let path = url.pathname;
    const last = path.slice(path.lastIndexOf('/') + 1);
    if (path === '/') path = '/index.html';
    else if (last && !last.includes('.') && !path.startsWith('/.well-known/')) path += '.html';
    const res = await env.ASSETS.fetch(new Request(new URL(path, url), request));
    if (res.status !== 404) return finish(res, url);
    const page = await env.ASSETS.fetch(new Request(new URL('/404.html', url), { method: request.method }));
    return finish(page, url, 404);
  },
};
