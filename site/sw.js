/* Embodied AI & Standard Radar — Lightweight Cache Service Worker
 * - /assets/*, /thumb/* and /fonts/*: Cache-First (immutable / long-lived)
 * - /, /data/*.json (including standards.json, framework.json, theses.json, taxonomy.json, meta.json),
 *   /llms.txt, /llms-full.txt, /feed.xml, /openapi.json: Stale-While-Revalidate
 * - /api/* (including /api/leads/subscribe, /api/v1/standards, /api/billing/*) and non-GET requests:
 *   Always bypass SW (network-only; never cache dynamic/authenticated traffic)
 */

const SW_VERSION = '__SW_VERSION__';
const CACHE_NAME = `radar-sw-${SW_VERSION}`;
const PRECACHE_URLS = /*__SW_PRECACHE__*/[];
const SWR_ROOT_PATHS = new Set([
  '/',
  '/index.html',
  '/llms.txt',
  '/llms-full.txt',
  '/feed.xml',
  '/openapi.json',
]);

let _cachePromise;
const getCache = () => (_cachePromise ||= caches.open(CACHE_NAME));

self.addEventListener('install', (event) => {
  self.skipWaiting();
  event.waitUntil(
    getCache().then((cache) =>
      Promise.all(PRECACHE_URLS.map((u) => cache.add(u).catch(() => {})))
    )
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith('radar-sw-') && k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  const p = url.pathname;
  // Network-only bypass for all live API (/api/v1/*, /api/leads/*, /api/billing/*, /api/auth/*) routes
  if (p.startsWith('/api/') || p.startsWith('/cdn-cgi/') || p === '/sw.js') return;

  // Immutable hashed static assets, proxied video thumbnails & webfonts: Cache-First
  if (p.startsWith('/assets/') || p.startsWith('/thumb/') || p.startsWith('/fonts/')) {
    event.respondWith(
      getCache().then(async (cache) => {
        const cached = await cache.match(req);
        if (cached) return cached;
        const fresh = await fetch(req);
        if (fresh && fresh.ok && fresh.status === 200) {
          cache.put(req, fresh.clone()).catch(() => {});
        }
        return fresh;
      })
    );
    return;
  }

  // HTML shell, public JSON snapshots (/data/standards.json, /data/framework.json, /data/theses.json, /data/taxonomy.json, etc.) & feeds
  if (SWR_ROOT_PATHS.has(p) || p.startsWith('/data/')) {
    const cacheKey = (p === '/' || p === '/index.html') ? new Request(`${url.origin}/`) : req;
    event.respondWith(
      getCache().then(async (cache) => {
        const cached = await cache.match(cacheKey);
        const networkPromise = fetch(req)
          .then((fresh) => {
            if (fresh && fresh.ok && fresh.status === 200) {
              cache.put(cacheKey, fresh.clone()).catch(() => {});
            }
            return fresh;
          })
          .catch(() => null);

        if (cached) {
          event.waitUntil(networkPromise);
          return cached;
        }
        const fresh = await networkPromise;
        return fresh || new Response('Offline', { status: 503 });
      })
    );
  }
});
