// Service worker: uygulama çevrimdışı da açılır.
// - Sayfa (index.html): önce ağ; yayından sonraki ilk açılışta yeni sürüm gelir.
//   Ağ yoksa son kaydedilen sayfa.
// - Diğer uygulama dosyaları (adları içerik özetli, değişmez): önce önbellek.
// - Anlık fiyat (/api/): service worker'a girmez, her zaman ağdan (önbellek yok).
// - Veri (veri/*.json): önce ağ; ağ yoksa son kaydedilen veri, "x-bk-onbellek: 1"
//   başlığıyla döner ve uygulama "Çevrimdışı – son kaydedilen veri" uyarısı gösterir.
// - Anlık bildirim (push): bildirim servisi (bildirim/worker.js) yollar; hemen gösterilir.
//   Dokununca uygulama ilgili ekranda (ör. Alarmlar) açılır.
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

self.addEventListener("push", (e) => {
  let yuk = {};
  try {
    yuk = e.data?.json?.() ?? {};
  } catch {
    yuk = {};
  }
  e.waitUntil(self.registration.showNotification(yuk.baslik || "Borsa Kaplanı", {
    body: yuk.govde || "Yeni bildirim",
    tag: yuk.etiket || undefined,
    icon: "./ikon-192.png",
    badge: "./ikon-192.png",
    data: { adres: yuk.adres || "#/piyasa" },
  }));
});

self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const hedef = new URL(`./${e.notification.data?.adres || ""}`, `${location.origin}/`).href;
  e.waitUntil((async () => {
    const pencereler = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    const p = pencereler[0];
    if (p) {
      // Açık uygulama mesajla ilgili ekrana geçer (src/main.js); sayfa yeniden yüklenmez.
      p.postMessage({ tur: "bildirim", adres: e.notification.data?.adres || "" });
      await p.focus?.();
      return;
    }
    await self.clients.openWindow(hedef);
  })());
});
