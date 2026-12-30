// Guarda só os arquivos do app, para abrir sem internet. Dados do banco nunca entram no cache.
const CACHE = "vagas-qa-v35";
const ARQUIVOS = ["./", "index.html", "estilo.css", "app.js", "elemento.js", "dados.js", "anuncio.js", "metricas.js", "cadastro.html", "cadastro.css", "cadastro.js", "curriculo.js", "nota.js", "ditado.js", "respostas.js", "areas.js", "privacidade.html", "privacidade.js", "config.js", "manifest.webmanifest", "icone-192.png", "icone.svg"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(ARQUIVOS.map((a) => new Request(a, { cache: "reload" })))).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys()
    .then((ks) => Promise.all(ks.filter((k) => k.startsWith("vagas-qa-") && k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  // "no-cache" confere com o servidor: sem isso, uma atualização misturaria arquivos novos e antigos.
  e.respondWith(fetch(e.request, { cache: "no-cache" }).then((r) => {
    if (r.ok) { const copia = r.clone(); caches.open(CACHE).then((c) => c.put(e.request, copia)); }
    return r;
  }).catch(() => caches.match(e.request, { ignoreSearch: true })));
});
