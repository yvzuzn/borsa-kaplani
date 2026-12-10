// Service worker: uygulama çevrimdışı da açılır.
// - Sayfa (index.html): önce ağ; yayından sonraki ilk açılışta yeni sürüm gelir.
//   Ağ yoksa son kaydedilen sayfa.
// - Diğer uygulama dosyaları (adları içerik özetli, değişmez): önce önbellek.
// - Anlık fiyat (/api/): service worker'a girmez, her zaman ağdan (önbellek yok).
// - Veri (veri/*.json): önce ağ; ağ yoksa son kaydedilen veri, "x-bk-onbellek: 1"
//   başlığıyla döner ve uygulama "Çevrimdışı – son kaydedilen veri" uyarısı gösterir.
// SURUM derlemede (surum_eklentisi.js) her yayına özgü değerle değişir; yeni sürüm
// etkinleşince eski önbellekler silinir.
const SURUM = "__SURUM__";
const ONBELLEK = `bk-${SURUM}`;

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(ONBELLEK).then((c) => c.addAll(["./", "./index.html"])));
  self.skipWaiting();
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((adlar) => Promise.all(adlar.filter((a) => a !== ONBELLEK).map((a) => caches.delete(a))))
      .then(() => self.clients.claim()),
  );
});

async function agOnce(istek, { cevrimdisiBasligi = true, yedek = null } = {}) {
  const c = await caches.open(ONBELLEK);
  try {
    const cevap = await fetch(istek);
    if (cevap.ok) c.put(istek, cevap.clone());
    return cevap;
  } catch (hata) {
    const eski = (await c.match(istek)) ?? (yedek && (await c.match(yedek)));
    if (!eski) throw hata;
    if (!cevrimdisiBasligi) return eski;
    const basliklar = new Headers(eski.headers);
    basliklar.set("x-bk-onbellek", "1");
    return new Response(await eski.blob(), { status: eski.status, headers: basliklar });
  }
}

async function onbellekOnce(istek) {
  const c = await caches.open(ONBELLEK);
  const eski = await c.match(istek);
  if (eski) return eski;
  const cevap = await fetch(istek);
  if (cevap.ok) c.put(istek, cevap.clone());
  return cevap;
}

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  if (url.pathname.includes("/api/")) return;
  if (e.request.mode === "navigate") {
    e.respondWith(agOnce(e.request, { cevrimdisiBasligi: false, yedek: "./index.html" }));
  } else {
    e.respondWith(url.pathname.includes("/veri/") ? agOnce(e.request) : onbellekOnce(e.request));
  }
});
