/* AIRA Service Worker — Safe Static Asset Caching & Offline Fallback (Phase 2) */
const CACHE_VERSION = 'aira-static-v20261204arise';
const PRECACHE_ASSETS = [
  '/offline.html',
  '/manifest.json',
  '/assets/logo.png',
  '/assets/logo-mark.png',
  '/icons/icon-192.png',
  '/icons/icon-512.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_VERSION).then((cache) => cache.addAll(PRECACHE_ASSETS)).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_VERSION).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);

  // SECURITY: Never cache API responses, auth endpoints, or Supabase requests
  if (
    url.pathname.startsWith('/api/') ||
    url.hostname.includes('supabase.co') ||
    req.headers.has('Authorization')
  ) {
    return;
  }

  // HTML page navigations: Network-First with Offline fallback
  if (req.mode === 'navigate') {
    event.respondWith(
      fetch(req).catch(() => caches.match('/offline.html'))
    );
    return;
  }

  // Same-origin static assets (CSS, JS, icons): Network-First so updates apply immediately
  if (url.origin === self.location.origin) {
    const isStatic = /\.(css|js|png|svg|ico|webp|woff2?)$/i.test(url.pathname);
    if (isStatic) {
      event.respondWith(
        fetch(req)
          .then((res) => {
            if (res && res.status === 200) {
              const copy = res.clone();
              caches.open(CACHE_VERSION).then((c) => c.put(req, copy)).catch(() => {});
            }
            return res;
          })
          .catch(() => caches.match(req))
      );
    }
  }
});
