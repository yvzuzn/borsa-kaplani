// Telefona anlık bildirim (Web Push): izin, abonelik ve alarmların sunucuyla eşitlenmesi.
// iPhone'da yalnız ana ekrana eklenmiş uygulamada (iOS 16.4+) çalışır. Bildirimler açıksa
// alarmlar Cloudflare'deki bildirim servisine de gönderilir; servis borsa açıkken 5 dakikada
// bir kontrol eder ve uygulama kapalıyken de bildirim yollar. Portföy telefonda kalır.

export const BILDIRIM_API = "./api/bildirim";
const BAYRAK = "bildirim";

/** "var" | "ana-ekran" (iPhone Safari sekmesi: önce Ana Ekrana Ekle) | "yok" */
export function bildirimDestegi(pencere = globalThis) {
  const n = pencere.navigator ?? {};
  if (n.serviceWorker && pencere.PushManager && pencere.Notification) return "var";
  const iphone = /iPhone|iPad|iPod/.test(n.userAgent ?? "");
  const anaEkran = n.standalone === true || pencere.matchMedia?.("(display-mode: standalone)")?.matches;
  return iphone && !anaEkran ? "ana-ekran" : "yok";
}

function anahtarCoz(yazi) {
  const s = yazi.replaceAll("-", "+").replaceAll("_", "/");
  return Uint8Array.from(atob(s + "=".repeat((4 - (s.length % 4)) % 4)), (c) => c.charCodeAt(0));
}

export function bildirimIstemcisi({
  getir = (u, s) => fetch(u, s), depo, pencere = globalThis, alarmlar, adres = BILDIRIM_API,
} = {}) {
  async function api(yol, method = "GET", govde) {
    let c;
    try {
      c = await getir(`${adres}/${yol}`, {
        method, cache: "no-store",
        headers: { "content-type": "application/json", "X-Requested-With": "XMLHttpRequest" },
        ...(govde === undefined ? {} : { body: JSON.stringify(govde) }),
      });
    } catch {
      throw new Error("Bildirim servisine ulaşılamadı. İnternet bağlantını kontrol et.");
    }
    if (c.status === 401) globalThis.dispatchEvent?.(new CustomEvent("bk-oturum-bitti"));
    const j = await c.json().catch(() => null);
    if (!c.ok) throw new Error(j?.hata ?? `Bildirim servisi hata verdi (${c.status}).`);
    return j;
  }

  const acikMi = () => depo.oku(BAYRAK) === "acik";
  const pushYoneticisi = async () => (await pencere.navigator.serviceWorker.ready).pushManager;

  async function esitle() {
    if (!acikMi()) return 0;
    const sunucu = await api("alarmlar");
    const yeni = alarmlar.sunucuyuBirlestir(sunucu);
    await api("alarmlar", "PUT", alarmlar.oku());
    return yeni;
  }

  return {
    durum: () => ({
      destek: bildirimDestegi(pencere),
      izin: pencere.Notification?.permission ?? "default",
      acik: acikMi(),
    }),
    async ac() {
      // iPhone: izin isteği dokunuşun hemen içinde olmalı; ilk bekleme bu olsun.
      const izin = await pencere.Notification.requestPermission();
      if (izin !== "granted") {
        throw new Error("Bildirim izni verilmedi. Ayarlar → Bildirimler → Borsa Kaplanı'ndan açabilirsin.");
      }
      const [pm, { acik }] = await Promise.all([pushYoneticisi(), api("anahtar")]);
      const anahtar = anahtarCoz(acik);
      let abonelik = await pm.getSubscription();
      const eskiAnahtar = abonelik?.options?.applicationServerKey;
      if (abonelik && eskiAnahtar && new Uint8Array(eskiAnahtar).join() !== anahtar.join()) {
        await abonelik.unsubscribe();
        abonelik = null;
      }
      abonelik ??= await pm.subscribe({ userVisibleOnly: true, applicationServerKey: anahtar });
      await api("abonelik", "POST", abonelik.toJSON());
      depo.yaz(BAYRAK, "acik");
      await esitle();
    },
    async kapat() {
      depo.yaz(BAYRAK, "kapali");
      const abonelik = await (await pushYoneticisi()).getSubscription();
      if (abonelik) {
        await api("abonelik", "DELETE", { endpoint: abonelik.endpoint }).catch(() => {});
        await abonelik.unsubscribe();
      }
    },
    esitle,
    dene: () => api("dene", "POST"),
    ayarlarGetir: () => api("ayarlar"),
    // KAP duyuruları: izlenen hisseler servise gider (bildirim açık olmasa da liste tutulur).
    kapSembolleriGonder: (semboller) => api("kap/semboller", "PUT", semboller),
    kapGetir: () => api("kap"),
    ayarKaydet: (ayar) => api("ayarlar", "PUT", ayar),
  };
}
