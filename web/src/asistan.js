// Yapay zekâ asistanı: sorudaki hisseleri bulur, uygulamanın kendi verisinden (fiyat özeti,
// tahmin, haberler, portföy) kısa bir bağlam hazırlar ve /api/asistan'a gönderir (DOM'a dokunmaz).
// Asistan yalnız bu bağlamı görür; uydurma sayı vermemesi sunucu tarafındaki talimatla istenir.
import { HISSE_ADLARI, sadelestir } from "./hisse_adlari.js";
import { tahminSiralamasi } from "./siralama.js";
import { pozisyonlar } from "./portfoy.js";

export const API_ADRESI = "./api/asistan";
const EN_COK_HISSE = 3;

// Küçük harfle yazılınca sıradan kelime olan hisse kodları ("ekim", "ufuk", "hedef"...):
// bunlar yalnız BÜYÜK harfle yazılırsa hisse sayılır.
const KELIME_KODLAR = new Set([
  "arena", "arzum", "beste", "beyaz", "dagi", "denge", "deva", "edip", "efor", "ekim", "elite",
  "forte", "gozde", "hedef", "info", "konya", "lider", "link", "logo", "marti", "mavi", "merit",
  "metro", "otto", "quick", "smart", "soke", "ufuk", "yayla", "yesil", "yigit",
]);

const kacis = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const kelimeBasi = (metin, kelime) => {
  const m = new RegExp(`(^|[^a-z0-9])${kacis(kelime)}`).exec(metin);
  return m ? m.index + m[1].length : -1;
};
const tamKelime = (metin, kelime) => {
  const m = new RegExp(`(^|[^a-z0-9])${kacis(kelime)}(?![a-z0-9])`).exec(metin);
  return m ? m.index + m[1].length : -1;
};

/** Soruda geçen hisseler (koduyla ya da şirket adıyla), sorudaki sırasıyla, en çok 3 tane. */
export function sembolleriBul(soru, liste, adlar = HISSE_ADLARI) {
  const sade = sadelestir(soru);
  const buyukler = new Set(String(soru ?? "").match(/[A-ZÇĞİÖŞÜ0-9]{3,6}/g) ?? []);
  // Şirket adının ilk kelimesi yalnız tek bir şirkete aitse ("Aselsan") tek başına yeter.
  const ilkKelimeSayisi = new Map();
  for (const s of liste) {
    const ilk = sadelestir(adlar[s]).split(" ")[0];
    if (ilk) ilkKelimeSayisi.set(ilk, (ilkKelimeSayisi.get(ilk) ?? 0) + 1);
  }
  const bulunan = [];
  for (const s of liste) {
    const kod = s.toLowerCase();
    let yer = KELIME_KODLAR.has(kod) ? (buyukler.has(s) ? tamKelime(sade, kod) : -1) : tamKelime(sade, kod);
    const ad = sadelestir(adlar[s]);
    if (yer < 0 && ad) yer = kelimeBasi(sade, ad);
    const ilk = ad.split(" ")[0];
    if (yer < 0 && ilk.length >= 4 && ilkKelimeSayisi.get(ilk) === 1 && !KELIME_KODLAR.has(ilk)) {
      yer = kelimeBasi(sade, ilk);
    }
    if (yer >= 0) bulunan.push({ s, yer });
  }
  return bulunan.sort((a, b) => a.yer - b.yer).slice(0, EN_COK_HISSE).map((b) => b.s);
}

/** tahmin/<SEMBOL>.json'dan modele gerekmeyen ağır alanları atar. */
export function tahminKisalt(t) {
  if (!t || typeof t !== "object") return null;
  const { gecmis, backtest, coklu_test, ...kalan } = t; // eslint-disable-line no-unused-vars
  if (Array.isArray(kalan.bant)) {
    kalan.bant = kalan.bant.filter((b) => [5, 10, 20].includes(b.gun))
      .map(({ gun, tarih, orta, alt, ust }) => ({ gun, tarih, orta, alt, ust }));
  }
  if (kalan.mum) kalan.mum = { formasyonlar: kalan.mum.formasyonlar ?? [] };
  return kalan;
}

const guvenli = async (f) => { try { return await f(); } catch { return null; } };

function haberler(g) {
  return (g?.onemli ?? []).slice(0, 6).map((h) => ({
    baslik: h.baslik, ton: h.ton, tarih: h.zaman?.slice(0, 10) ?? null, kaynak: h.kaynak,
  }));
}

function portfoyOzeti(islemler, ozet) {
  try {
    return [...pozisyonlar(islemler).values()].filter((p) => p.adet > 0).map((p) => {
      const fiyat = ozet?.[p.sembol]?.fiyat ?? null;
      return {
        sembol: p.sembol, adet: p.adet, ortalama_maliyet: p.ortMaliyet, son_fiyat: fiyat,
        kz_yuzde: fiyat && p.ortMaliyet ? Math.round((fiyat / p.ortMaliyet - 1) * 1000) / 10 : null,
      };
    });
  } catch {
    return null;
  }
}

/** Asistana gidecek uygulama verisi. Sorulan hisse yoksa yükselme ihtimali sıralaması gider. */
export async function baglamHazirla({ sembolleri = [], v, portfoyGetir = null }) {
  const ozet = await guvenli(() => v.ozetGetir());
  const baglam = {
    aciklama: "Borsa Kaplanı uygulamasının verisi. ihtimal_5 / ihtimal_1: modelin geçmişte benzer " +
      "olasılık verdiği günlerde fiyatın gerçekten yükseldiği yüzde (5 / 1 iş günü). beklenen.yuzde: " +
      "yarın için beklenen % değişim, yuzde_5: 5 iş günü. sinyal: kural tabanlı kısa ve uzun vade görünümü.",
  };
  if (sembolleri.length) {
    baglam.hisseler = {};
    for (const s of sembolleri) {
      const [t, g] = await Promise.all([guvenli(() => v.tahminGetir(s)), guvenli(() => v.gelismeGetir?.(s))]);
      baglam.hisseler[s] = {
        ad: HISSE_ADLARI[s] ?? null,
        fiyat_ozeti: ozet?.[s] ?? null,
        tahmin: tahminKisalt(t),
        son_haberler: haberler(g),
      };
    }
  } else if (ozet) {
    const sira = tahminSiralamasi(ozet, 5).map(({ sembol, ad, fiyat, degisim_yuzde, ihtimal, beklenen }) =>
      ({ sembol, ad, fiyat, degisim_yuzde, ihtimal_5: ihtimal, beklenen_5_gun: beklenen }));
    baglam.yukselme_ihtimali_en_yuksek = sira.slice(0, 10);
    baglam.yukselme_ihtimali_en_dusuk = sira.slice(-5).reverse();
  }
  if (portfoyGetir) {
    const islemler = await guvenli(portfoyGetir);
    const p = islemler ? portfoyOzeti(islemler, ozet) : null;
    if (p?.length) baglam.portfoy = p;
  }
  return baglam;
}

/** Soruyu sunucuya gönderir; cevabı döndürür, hatada Türkçe mesajlı hata atar. */
export async function asistanaSor({ soru, baglam = {}, gecmis = [] }, f = globalThis.fetch) {
  let cevap;
  try {
    cevap = await f(API_ADRESI, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ soru, baglam, gecmis }),
    });
  } catch {
    throw new Error("Asistana ulaşılamadı. İnternet bağlantını kontrol et.");
  }
  let veri = null;
  try { veri = await cevap.json(); } catch { veri = null; }
  if (!cevap.ok || !veri?.cevap) {
    throw new Error(veri?.hata ?? `Asistana ulaşılamadı (hata ${cevap.status}).`);
  }
  return veri.cevap;
}
