// HostPrice Radar — Service Worker.
// Caches the app shell so the installed app opens instantly (and still opens
// while the free Render server is waking up). Live data is NEVER served stale:
// every /api/* request bypasses this worker and goes straight to the network.
const CACHE_VERSION = 'hostprice-shell-v1';
const SHELL_ASSETS = [
  '/manifest.webmanifest',
  '/icon-192.png',
  '/icon-512.png',
  '/static/style.css',
  '/static/app.js',
  '/static/favicon.svg',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches
      .open(CACHE_VERSION)
      .then((cache) =>
        Promise.all(
          ['/', ...SHELL_ASSETS].map((url) =>
            cache.add(new Request(url, { cache: 'reload' })).catch(() => null)
          )
        )
      )
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys.filter((key) => key !== CACHE_VERSION).map((key) => caches.delete(key))
        )
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // Live data (events, cities, waitlist): never intercepted — the browser hits
  // the network directly so prices/events are always fresh.
  if (url.pathname.startsWith('/api/')) return;

  // App page: stale-while-revalidate. Paint from cache instantly, refresh in
  // the background so the next open has the newest build.
  if (request.mode === 'navigate' || url.pathname === '/' || url.pathname === '/index.html') {
    event.respondWith(
      (async () => {
        const cache = await caches.open(CACHE_VERSION);
        const cached = await cache.match('/');
        const network = fetch(request)
          .then(async (res) => {
            if (res && res.ok) {
              try {
                await cache.put('/', res.clone());
              } catch (e) {}
            }
            return res;
          })
          .catch(() => null);

        if (cached) {
          event.waitUntil(network);
          return cached;
        }
        const fresh = await network;
        if (fresh) return fresh;
        return new Response(
          '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>HostPrice Radar</title><p style="font-family:system-ui;padding:32px;text-align:center">HostPrice Radar is waking up — please open the app again in a moment.</p>',
          { status: 503, headers: { 'Content-Type': 'text/html; charset=utf-8' } }
        );
      })()
    );
    return;
  }

  // Manifest: network-first (so installs pick up changes), cache as fallback.
  if (url.pathname === '/manifest.webmanifest') {
    event.respondWith(
      (async () => {
        const cache = await caches.open(CACHE_VERSION);
        try {
          const res = await fetch(request);
          if (res && res.ok) {
            try {
              await cache.put('/manifest.webmanifest', res.clone());
            } catch (e) {}
            return res;
          }
          return (await cache.match('/manifest.webmanifest')) || res;
        } catch (e) {
          const fallback = await cache.match('/manifest.webmanifest');
          if (fallback) return fallback;
          throw e;
        }
      })()
    );
    return;
  }

  // Static shell assets + icons: cache-first with a background refresh
  // (stale-while-revalidate), fill the cache on miss.
  event.respondWith(
    (async () => {
      const cache = await caches.open(CACHE_VERSION);
      const cached = await cache.match(request, { ignoreSearch: true });
      if (cached) {
        const refresh = fetch(request)
          .then(async (res) => {
            if (res && res.ok) {
              try {
                await cache.put(request, res.clone());
              } catch (e) {}
            }
            return res;
          })
          .catch(() => null);
        event.waitUntil(refresh);
        return cached;
      }
      try {
        const res = await fetch(request);
        if (res && res.ok) {
          try {
            await cache.put(request, res.clone());
          } catch (e) {}
        }
        return res;
      } catch (e) {
        const fallback = await cache.match(request, { ignoreSearch: true });
        if (fallback) return fallback;
        throw e;
      }
    })()
  );
});
