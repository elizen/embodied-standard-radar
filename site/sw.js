/* Embodied AI & Standard Radar — Lightweight Cache Service Worker
 * - /assets/*, /thumb/* and /fonts/*: Cache-First (immutable / long-lived)
 * - / and /data/*.json: Stale-While-Revalidate (instant repeat load, quiet refresh)
 * - /api/* and non-GET requests: Always bypass SW (never cache authenticated/mutating traffic)
 */

const SW_VERSION = '__SW_VERSION__';
const CACHE_NAME = `radar-sw-${SW_VERSION}`;
const PRECACHE_URLS = /*__SW_PRECACHE__*/[];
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

  // HTML shell & public JSON snapshots: Stale-While-Revalidate
  if (p === '/' || p === '/index.html' || p.startsWith('/data/')) {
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
