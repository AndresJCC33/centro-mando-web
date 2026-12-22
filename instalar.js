/* Lo que necesita la página cuando se usa como app (agregada a la pantalla de inicio). */
(() => {
  'use strict';
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
  const app = navigator.standalone === true || matchMedia('(display-mode: standalone)').matches;
  if (!app) return;
  // la app no tiene botón de recargar: si vuelve después de 5 minutos, trae lo último
  let fuera = 0;
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) fuera = Date.now();
    else if (fuera && Date.now() - fuera > 3e5 && navigator.onLine) location.reload();
  });
})();
