/* Registro do service worker (PWA). Arquivo separado porque o CSP é script-src 'self':
   script inline é bloqueado, então nada de <script> dentro do index.html. */
(function () {
  if (!("serviceWorker" in navigator)) return;
  // Só registra em contexto seguro (HTTPS ou localhost); em http://192.168 o navegador recusaria.
  if (!window.isSecureContext) return;

  window.addEventListener("load", function () {
    navigator.serviceWorker.register("/service-worker", { scope: "/" }).catch(function (erro) {
      // Falhar aqui não pode quebrar o site: sem SW ele funciona igual, só não instala/offline.
      console.warn("Service worker não registrou:", erro && erro.message);
    });
  });
})();
