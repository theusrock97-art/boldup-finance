/* BoldUp Finance Service Worker — boldup-finance-v0.1.0-040c9a16 */
const CACHE_NAME = 'boldup-finance-v0.1.0-040c9a16';
const STATIC_ASSETS = [
  "./",
  "./assets/html2canvas.esm-QH1iLAAe.js",
  "./assets/index-B-yxy67D.css",
  "./assets/index-CKXb0aEI.js",
  "./assets/index.es-B1I4vbTh.js",
  "./assets/inter-latin-400-normal-C38fXH4l.woff2",
  "./assets/inter-latin-400-normal-CyCys3Eg.woff",
  "./assets/inter-latin-500-normal-BL9OpVg8.woff",
  "./assets/inter-latin-500-normal-Cerq10X2.woff2",
  "./assets/inter-latin-600-normal-CiBQ2DWP.woff",
  "./assets/inter-latin-600-normal-LgqL8muc.woff2",
  "./assets/inter-latin-700-normal-BLAVimhd.woff",
  "./assets/inter-latin-700-normal-Yt3aPRUw.woff2",
  "./assets/inter-latin-ext-400-normal-77YHD8bZ.woff",
  "./assets/inter-latin-ext-400-normal-C1nco2VV.woff2",
  "./assets/inter-latin-ext-600-normal-CIVaiw4L.woff",
  "./assets/inter-latin-ext-600-normal-D2bJ5OIk.woff2",
  "./assets/inter-latin-ext-700-normal-Ca8adRJv.woff2",
  "./assets/inter-latin-ext-700-normal-TidjK2hL.woff",
  "./assets/jetbrains-mono-latin-400-normal-6-qcROiO.woff",
  "./assets/jetbrains-mono-latin-400-normal-V6pRDFza.woff2",
  "./assets/jetbrains-mono-latin-600-normal-BfsvjouI.woff",
  "./assets/jetbrains-mono-latin-600-normal-C8RAYTDA.woff2",
  "./assets/pdf-B2DSLiJD.js",
  "./assets/pdfExport-CR4_xw_u.js",
  "./assets/purify.es-BwoZCkIS.js",
  "./boot-guard.js",
  "./icons/apple-touch-icon-180.png",
  "./icons/favicon-32.png",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
  "./icons/icon-maskable-512.png",
  "./icons/icon.svg",
  "./index.html",
  "./manifest.webmanifest"
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      Promise.all(
        STATIC_ASSETS.map((asset) =>
          cache.add(asset).catch(() => {
            // Não aborta instalação inteira se um proxy bloquear um asset auxiliar
          })
        )
      )
    )
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((key) => key.startsWith('boldup-finance-') && key !== CACHE_NAME)
          .map((oldKey) => caches.delete(oldKey))
      )
    ).then(() => self.clients.claim())
  );
});

self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'BOLDUP_SKIP_WAITING') {
    self.skipWaiting();
  }
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  // Navegação HTML: network-first com fallback para cache offline ('./index.html')
  if (req.mode === 'navigate') {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res && res.ok) {
            const clone = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put('./index.html', clone));
          }
          return res;
        })
        .catch(() => caches.match('./index.html').then((r) => r || caches.match('./')))
    );
    return;
  }

  // Recursos estáticos (JS, CSS, fontes, ícones): cache-first com validação de resposta OK
  event.respondWith(
    caches.match(req).then((cached) => {
      if (cached) return cached;
      return fetch(req).then((res) => {
        if (res && res.ok && res.type === 'basic') {
          const clone = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(req, clone));
        }
        return res;
      });
    })
  );
});
