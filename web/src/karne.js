// Performans karnesi yardımcıları (DOM'a dokunmaz). Veri: karne.json (python -m src.karne).
// Karne yalnız uygulamanın gerçekten yayınladığı tahminlerden hesaplanır; boşken sayı uydurulmaz.
import { tarihBicimle } from "./bicim.js";

const AY_ADLARI = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos",
  "Eylül", "Ekim", "Kasım", "Aralık"];

export const ufukAdi = (u) => (Number(u) === 1 ? "Yarın" : `${u} iş günü`);

/** Kart ve ekran için durum: yok (arşiv boş) | bekliyor (vadesi gelen yok) | var. */
export function karneDurumu(karne, ufuk) {
  const arsiv = karne?.arsiv;
  if (!arsiv || !arsiv.gun) {
    return { durum: "yok", metin: "Karne henüz başlamadı: ilk tahminler bu akşamki kapanış çalışmasında arşive girecek." };
  }
  const u = karne.ufuklar?.[ufuk] ?? {};
  if (!u.toplam?.n) {
    const ilk = u.ilk_sonuc ? ` İlk sonuç ${tarihBicimle(u.ilk_sonuc)} kapanışından sonra gelecek.` : "";
    return {
      durum: "bekliyor",
      metin: `${arsiv.gun} günde ${arsiv.tahmin.toLocaleString("tr-TR")} tahmin arşivlendi; ` +
        `${ufukAdi(ufuk).toLocaleLowerCase("tr-TR")} tahminlerinin vadesi henüz dolmadı.${ilk}`,
    };
  }
  return {
    durum: "var", toplam: u.toplam,
    son_gun: u.gunluk?.at(-1) ?? null,
    son_hafta: u.haftalik?.at(-1) ?? null,
  };
}

/** "2026-12-11" → "11 Ara"; hafta → "7 Ara haftası"; "2026-12" → "Aralık 2026". */
export function donemAdi(donem, tur) {
  if (tur === "aylik") {
    const [y, a] = donem.split("-").map(Number);
    return `${AY_ADLARI[a - 1]} ${y}`;
  }
  const kisa = tarihBicimle(donem).split(" ").slice(0, 2).join(" ");
  return tur === "haftalik" ? `${kisa} haftası` : kisa;
}

const G = 360;
const Y = 170;
const PAY = 14;

/** Dönem dönem yön isabeti (çizgi + nokta), "hep yükselecek" referansı (kesikli) ve %50. */
export function karneGrafigiSvg(donemler) {
  const liste = (donemler ?? []).filter((d) => d.n > 0);
  if (!liste.some((d) => Number.isFinite(d.yon_isabet))) return "";
  const n = liste.length;
  const x = (i) => (n === 1 ? G / 2 : PAY + (i / (n - 1)) * (G - 2 * PAY));
  // Dikey ölçek veriye göre (en az %30–70): farklar 0–100 ölçeğinde görünmez kalmasın.
  const degerler = liste.flatMap((d) => [d.yon_isabet, d.hep_yukari]).filter(Number.isFinite);
  const alt = Math.max(0, Math.min(30, Math.floor(Math.min(...degerler) / 10) * 10));
  const ust = Math.min(100, Math.max(70, Math.ceil(Math.max(...degerler) / 10) * 10));
  const y = (v) => PAY + (1 - (v - alt) / (ust - alt)) * (Y - 2 * PAY);
  const nokta = (i, v) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`;
  const cizgi = (alan) => liste.map((d, i) => (Number.isFinite(d[alan]) ? nokta(i, d[alan]) : null))
    .filter(Boolean).join(" ");
  const noktalar = liste.map((d, i) => (Number.isFinite(d.yon_isabet)
    ? `<circle data-nokta r="3.5" cx="${x(i).toFixed(1)}" cy="${y(d.yon_isabet).toFixed(1)}" />` : "")).join("");
  return `<svg class="karne-grafik" viewBox="0 0 ${G} ${Y}" role="img" aria-label="Dönemlere göre yön isabeti; kesikli çizgi hep yükselecek deseydik, ince çizgi yazı-tura (%50)">
  <line class="yari" data-cizim="yari" x1="0" x2="${G}" y1="${y(50).toFixed(1)}" y2="${y(50).toFixed(1)}" />
  <text class="eksen" x="${G - 2}" text-anchor="end" y="${(y(50) - 4).toFixed(1)}">%50</text>
  <text class="eksen" x="2" y="${(y(ust) + 10).toFixed(1)}">%${ust}</text>
  <text class="eksen" x="2" y="${(y(alt) - 2).toFixed(1)}">%${alt}</text>
  <polyline class="referans" data-cizim="referans" points="${cizgi("hep_yukari")}" />
  <polyline class="model" data-cizim="model" points="${cizgi("yon_isabet")}" />
  ${noktalar}
</svg>`;
}
