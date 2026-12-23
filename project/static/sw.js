// sw.js coded with help by Gemini
const CACHE_NAME = "lagerapp-static-v1";
const STATIC_ASSETS = [
  "/static/css/style.css",
  "/static/js/nav.js",
  "/static/manifest.json",
  "/static/icons/icon-192.png",
  "/static/icons/icon-512.png"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(STATIC_ASSETS))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((key) => key !== CACHE_NAME)
          .map((key) => caches.delete(key))
      )
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);

  // Nur eigene Origin anfassen; Schreibvorgänge & API-Daten immer live lassen
  if (url.origin !== self.location.origin) {
    return;
  }
  if (request.method !== "GET" || url.pathname.startsWith("/api/")) {
    return;
  }

  // Statische Assets: Cache-first mit Netzwerk-Fallback
  if (url.pathname.startsWith("/static/")) {
    event.respondWith(
      caches.match(request).then((cached) => {
        if (cached) {
          return cached;
        }
        return fetch(request).then((response) => {
          if (response.ok) {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
          }
          return response;
        });
      })
    );
    return;
  }

  // HTML-Navigation: Network-first, bei Offline-Ausfall saubere Fallback-Meldung
  event.respondWith(
    fetch(request).catch(
      () =>
        new Response(
          "<!doctype html><html lang='de'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Offline – Lagerverwaltung</title></head><body style='font-family:system-ui,sans-serif;padding:32px;text-align:center;'><h2>Keine Verbindung zum Server</h2><p>Für Buchungen und Mandantendaten wird eine aktive Internetverbindung benötigt.</p><button onclick='location.reload()'>Erneut versuchen</button></body></html>",
          {
            status: 503,
            headers: { "Content-Type": "text/html; charset=utf-8" }
          }
        )
    )
  );
});