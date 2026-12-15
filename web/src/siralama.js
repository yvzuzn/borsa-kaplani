// Tahmin ekranının sıralı listesi: hisseler ölçülmüş yükselme ihtimaline göre (DOM'a dokunmaz).
// İhtimal, modelin ham olasılığı değil: model geçmişte bugünküne en yakın olasılığı verdiği
// günlerde fiyatın gerçekten yükseldiği oran (src/tahmin/yon.py: benzer_gun_orani).
import { HISSE_ADLARI } from "./hisse_adlari.js";

export const SIRA_UFUKLARI = [1, 5];
export const VARSAYILAN_SIRA_UFKU = 5;

const sayiMi = (x) => typeof x === "number" && Number.isFinite(x);

/** Yavuz'un istediği dört etiket (2026-12-10); sınırlar ölçülmüş yükselme oranına göre. */
export function ihtimalEtiketi(oran) {
  if (!sayiMi(oran)) return null;
  if (oran >= 65) return { metin: "Yükselecek", ton: "yukselis" };
  if (oran >= 55) return { metin: "Büyük ihtimalle yükselecek", ton: "yukselis" };
  if (oran > 45) return { metin: "Sabit kalacak", ton: "notr" };
  return { metin: "Düşecek", ton: "dusus" };
}

/** Piyasadan iyi gidecekler (src/goreli.py): ihtimal, hissenin ertesi gün açılışta alınıp vade
 *  sonunda satılınca o günün hisselerinin yarısından iyi getirmesi. Geçmiş testte ilk 10'un
 *  ihtimali %58 ve üstündeydi; altı için etiket yok (sıralama yine görünür). */
export const GORELI_ESIK = 58;
export function goreliEtiketi(oran) {
  if (!sayiMi(oran) || oran < GORELI_ESIK) return null;
  return { metin: "Piyasadan iyi gidebilir", ton: "yukselis" };
}

export const SIRA_OLCUTLERI = ["yukselme", "goreli"];

/** ozet.json → kart satırları. Önce ihtimal (büyükten küçüğe), eşitlikte beklenen %;
 *  ihtimali henüz hesaplanmamış hisseler sona; tahmini hiç olmayan hisse girmez.
 *  olcut "goreli": piyasadan iyi gitme ihtimaline göre (olmayanlar sona). */
export function tahminSiralamasi(ozetler, ufuk = VARSAYILAN_SIRA_UFKU, adlar = HISSE_ADLARI, olcut = "yukselme") {
  if (!ozetler || typeof ozetler !== "object") return [];
  const satirlar = [];
  for (const [sembol, o] of Object.entries(ozetler)) {
    const b = o?.beklenen;
    if (!b) continue;
    const ihtimal = sayiMi(b[`ihtimal_${ufuk}`]) ? b[`ihtimal_${ufuk}`] : null;
    const beklenen = ufuk === 1 ? b.yuzde : b.yuzde_5;
    if (ihtimal === null && !sayiMi(beklenen)) continue;
    satirlar.push({
      sembol, ad: adlar[sembol] ?? "", fiyat: o.fiyat ?? null, degisim_yuzde: o.degisim_yuzde ?? null,
      ihtimal, ornek: b[`ihtimal_${ufuk}_ornek`] ?? 0, beklenen: sayiMi(beklenen) ? beklenen : null,
      tarih: typeof b.tarih === "string" ? b.tarih : null,
      seans_ici: typeof b.seans_ici === "string" ? b.seans_ici : null,
      goreli: sayiMi(b[`goreli_${ufuk}`]) ? b[`goreli_${ufuk}`] : null,
      goreli_sira: sayiMi(b[`goreli_sira_${ufuk}`]) ? b[`goreli_sira_${ufuk}`] : null,
      duzeltildi: sayiMi(b[`ihtimal_${ufuk}_ham`]),
    });
  }
  // Tahmin adımının süre sınırı var: o akşam yenilenemeyen hisse eski tahminiyle kalır.
  // En yeni tarihten eski (ya da tarihsiz) olanlar güncellerin arkasına gider ve işaretlenir.
  const enYeni = satirlar.reduce((m, r) => (r.tarih && (!m || r.tarih > m) ? r.tarih : m), null);
  for (const r of satirlar) r.eski = enYeni !== null && (r.tarih === null || r.tarih < enYeni);
  const k = (x) => (x === null ? -Infinity : x);
  const g = olcut === "goreli" ? (a, b) => k(b.goreli) - k(a.goreli) : () => 0;
  return satirlar.sort((a, b) => Number(a.eski) - Number(b.eski) || g(a, b) ||
    k(b.ihtimal) - k(a.ihtimal) || k(b.beklenen) - k(a.beklenen) || a.sembol.localeCompare(b.sembol));
}
