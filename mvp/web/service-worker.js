/* Service worker da Jacoteca (PWA).
   Regras que não podem ser quebradas:
   - /api/* NUNCA entra no cache: resposta autenticada (dado de aluno) em cache vira vazamento
     entre sessões e mostra catálogo/empréstimo de outra pessoa depois do logout.
   - Navegação é rede-primeiro; sem rede cai em /offline.html (o catálogo depende do servidor,
     então fingir que está tudo lá seria mentira).
   - Assets com ?v= são cache-first com revalidação em segundo plano: publicar versão nova é só
     trocar o ?v= no index.html, o cache antigo fica órfão e morre no activate. */

const VERSAO = "jacoteca-v1";
const CASCA = [
  "/offline.html",
  "/tema.js",
  "/manifest.webmanifest",
  "/icone-192.png",
  "/icone-512.png",
  "/icone-maskable-512.png",
  "/favicon.ico",
  "/favicon-32.png",
  "/apple-touch-icon.png",
];

self.addEventListener("install", (evento) => {
  evento.waitUntil(
    caches
      .open(VERSAO)
      .then((cache) => cache.addAll(CASCA))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (evento) => {
  evento.waitUntil(
    caches
      .keys()
      .then((chaves) => Promise.all(chaves.filter((k) => k !== VERSAO).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (evento) => {
  const req = evento.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/")) return; // deixa o navegador falar direto com o servidor

  // Navegação: rede-primeiro, offline.html quando não há rede.
  if (req.mode === "navigate") {
    evento.respondWith(
      fetch(req).catch(() =>
        caches.match("/offline.html").then((r) => r || new Response("Sem conexão.", { status: 504 }))
      )
    );
    return;
  }

  // Assets: cache primero, rede atualiza em segundo plano (stale-while-revalidate).
  evento.respondWith(
    caches.open(VERSAO).then(async (cache) => {
      const guardado = await cache.match(req);
      const daRede = fetch(req)
        .then((resp) => {
          if (resp && resp.ok && resp.type === "basic") cache.put(req, resp.clone());
          return resp;
        })
        .catch(() => null);
      if (guardado) return guardado;
      const resp = await daRede;
      return resp || new Response("", { status: 504, statusText: "Sem conexão" });
    })
  );
});
