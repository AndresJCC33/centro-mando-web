/* App instalada: siempre pide lo nuevo a internet; lo guardado solo se usa si no hay conexión. */
const CAJA = 'centro-v1';
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil((async () => {
  for (const k of await caches.keys()) if (k.startsWith('centro-') && k !== CAJA) await caches.delete(k);
  await self.clients.claim();
})()));
self.addEventListener('fetch', (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin) return;
  const clave = u.origin + u.pathname;   // sin «?v=» ni «?t=»: una sola copia de cada archivo
  e.respondWith((async () => {
    try {
      const r = await fetch(e.request);
      if (r.status === 200) { const c = r.clone(); e.waitUntil(caches.open(CAJA).then((k) => k.put(clave, c)).catch(() => {})); }
      return r;
    } catch (err) {
      const g = await (await caches.open(CAJA)).match(clave);
      if (g) return g;
      throw err;
    }
  })());
});
