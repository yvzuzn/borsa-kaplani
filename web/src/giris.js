// E-posta koduyla giriş sunucuda yapılır (functions/_middleware.js, bkz. docs/giris.md).
// Uygulama yalnızca oturum bittiğinde (401) sayfayı yeniler; giriş ekranı gelir.
// Aynı dakikada tekrar yenilemez ki bir sorun varsa sonsuz döngüye girmesin.
const ANAHTAR = "bk.oturumYenileme";
const BEKLEME_MS = 60_000;

export function oturumBittiDinleyicisi({
  yenile = () => globalThis.location.reload(),
  simdi = () => Date.now(),
  depo = globalThis.sessionStorage,
} = {}) {
  return () => {
    const son = Number(depo?.getItem(ANAHTAR) ?? 0);
    if (simdi() - son < BEKLEME_MS) return;
    depo?.setItem(ANAHTAR, simdi());
    yenile();
  };
}

/** Kim girdi, Pro mu, uygulama sahibi mi: { eposta, pro, sahip }. Giriş kapalıysa (404) ya da
 *  ağ yoksa tam erişim varsayılır; asıl denetim sunucuda (functions/_middleware.js). */
export async function erisimGetir({ getir = (u) => fetch(u, { cache: "no-store" }) } = {}) {
  try {
    const c = await getir("./api/giris/ben");
    if (c.ok) {
      const j = await c.json();
      if (j && typeof j.pro === "boolean") return j;
    }
  } catch { /* aşağıda */ }
  return { pro: true, sahip: false };
}

async function postJson(yol, veri) {
  const c = await fetch(yol, {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(veri),
  });
  const j = await c.json().catch(() => ({}));
  if (!c.ok) throw new Error(j.hata || "Bir sorun oldu, tekrar dene.");
  return j;
}

/** Pro anahtarını sunucuya gönderir; yanlışsa Error("Pro anahtarı geçersiz."). */
export const proGonder = (anahtar) => postJson("./api/giris/pro", { anahtar });

/** Yalnız uygulama sahibi: [{ eposta, anahtar, iptal }]. */
export async function anahtarlariGetir() {
  const c = await fetch("./api/giris/anahtarlar", { cache: "no-store" });
  if (!c.ok) throw new Error("Anahtarlar alınamadı.");
  return c.json();
}
