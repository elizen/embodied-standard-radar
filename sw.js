/* 具身纪要 (robotics.elizen.me) — Lightweight Cache Service Worker */
const CACHE_NAME = 'radar-sw-9f73770b5c';
const PRECACHE_URLS = ["/", "/assets/app.js?v=5b802675e3"];
const SWR_ROOTS = new Set(['/', '/index.html', '/llms.txt', '/llms-full.txt', '/feed.xml', '/openapi.json']);
let _cacheP;
const getCache = () => (_cacheP ||= caches.open(CACHE_NAME));

self.addEventListener('install', (e) => {
  self.skipWaiting();
  e.waitUntil(getCache().then((c) => Promise.all(PRECACHE_URLS.map((u) => c.add(u).catch(() => {})))));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((ks) => Promise.all(ks.filter((k) => k.startsWith('radar-sw-') && k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  const p = url.pathname;
  if (p.startsWith('/api/') || p.startsWith('/cdn-cgi/') || p === '/sw.js') return;

  if (p.startsWith('/assets/') || p.startsWith('/thumb/') || p.startsWith('/fonts/')) {
    e.respondWith(getCache().then(async (c) => {
      const hit = await c.match(req);
      if (hit) return hit;
      const fresh = await fetch(req);
      if (fresh?.ok && fresh.status === 200) c.put(req, fresh.clone()).catch(() => {});
      return fresh;
    }));
    return;
  }

  if (SWR_ROOTS.has(p) || p.startsWith('/data/')) {
    const key = (p === '/' || p === '/index.html') ? new Request(`${url.origin}/`) : req;
    e.respondWith(getCache().then(async (c) => {
      const hit = await c.match(key);
      const net = fetch(req).then((r) => {
        if (r?.ok && r.status === 200) c.put(key, r.clone()).catch(() => {});
        return r;
      }).catch(() => null);
      if (hit) { e.waitUntil(net); return hit; }
      return (await net) || new Response('Offline', { status: 503 });
    }));
  }
});
