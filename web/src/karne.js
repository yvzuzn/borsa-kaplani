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

/** Temel analiz kurallarının canlı karnesi (karne.json → temel). Kohort: her ayın ilk kaydı. */
export function temelKarnesiHtml(t) {
  if (!t?.kurallar?.length) return "";
  const kac = (x) => String(x ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fark = (x) => (x === null || x === undefined ? "–"
    : `<span data-ton="${x > 0 ? "yukselis" : x < 0 ? "dusus" : "notr"}">${x > 0 ? "+" : x < 0 ? "-" : ""}%${Math.abs(x).toFixed(1).replace(".", ",")}</span>`);
  if (!t.ilk_tarih) {
    return `<p class="dipnot">Kayıt henüz yok: ilk kapanışta hangi hissenin hangi kuralı sağladığı arşivlenmeye başlar.</p>`;
  }
  const satirlar = t.kurallar.map((r) => {
    const son = [...r.kohortlar].reverse().find((c) => c.fark !== null && c.fark !== undefined);
    const n = r.kohortlar.filter((c) => c.fark !== null && c.fark !== undefined).length;
    return `<tr data-temel-kural="${kac(r.ad)}"><th scope="row">${kac(r.baslik)}</th>
      <td class="sayi">${son ? son.hisse : "–"}</td>
      <td class="sayi">${fark(r.ort_fark)}</td>
      <td class="sayi">${n ? `${r.pozitif} / ${n}` : "–"}</td></tr>`;
  }).join("");
  return `<p class="dipnot">${kac(t.not)} İlk kayıt: ${kac(t.ilk_tarih)}.</p>
    <div class="tablo-kap"><table class="backtest">
      <thead><tr><th scope="col">Kural</th><th scope="col" class="sayi">Hisse</th>
        <th scope="col" class="sayi">Ortalamaya göre</th><th scope="col" class="sayi">Geçen ay</th></tr></thead>
      <tbody>${satirlar}</tbody>
    </table></div>`;
}

const sayi = (x) => Number(x).toLocaleString("tr-TR");
const yuzde0 = (x) => (x === null || x === undefined ? "–" : `%${Math.round(x)}`);

function guvenHucresi(d) {
  if (!d?.n) return '<td class="sayi"><strong>–</strong><small>tahmin yok</small></td>';
  const ton = d.isabet === null || d.isabet === undefined ? "notr" : d.isabet >= 65 ? "yukselis" : d.isabet < 50 ? "dusus" : "notr";
  const aralik = d.isabet === null || d.isabet === undefined ? "" : `${yuzde0(d.alt)}–${Math.round(d.ust)} · `;
  return `<td class="sayi"><strong data-ton="${ton}">${yuzde0(d.isabet)}</strong>
    <small>${aralik}${sayi(d.n)} tahmin, ${sayi(d.gun)} gün</small></td>`;
}

function hedefCumlesi(h, taraf) {
  if (!h) return "";
  const p65 = h["65"], p70 = h["70"];
  const esik = (e) => (taraf === "asagi" ? `%${100 - e} ve altı` : `%${e} ve üstü`);
  const ad = taraf === "asagi" ? "“Düşecek” tarafında" : "“Yükselecek” tarafında";
  if (p65 === null && p70 === null) return `${ad} hiçbir eşikte yeterli örnekle %65 isabete ulaşılmadı.`;
  const a = p65 === null ? "" : `%65 isabete ihtimal ${esik(p65)} olunca`;
  const b = p70 === null ? "%70'e hiçbir eşikte ulaşılmadı" : `%70'e ${esik(p70)} olunca ulaşıldı`;
  return `${ad} ${a}${a ? ", " : ""}${b}.`;
}

/** Güven eşiğine göre isabet (karne.json → ufuklar[u].guven ya da guven_gecmis.ufuklar[u]). */
export function guvenTablosuHtml(t, kaynak = "canli") {
  if (!t?.n || !t.esikler?.length) {
    return `<p class="dipnot">${kaynak === "canli"
      ? "Canlı karnede henüz vadesi dolmuş tahmin yok; tablo sonuçlar geldikçe dolacak."
      : "Geçmiş test verisi henüz yok; ilk kapanış çalışmasından sonra gelecek."}</p>`;
  }
  const satirlar = t.esikler.map((e) => `<tr data-esik="${e.esik}">
    <th scope="row">≥ ${e.esik} / ≤ ${e.alt_sinir}</th>
    ${guvenHucresi(e.yukari).replace("<small>", `<small>%${e.esik} ve üstü · `)}
    ${guvenHucresi(e.asagi).replace("<small>", `<small>%${e.alt_sinir} ve altı · `)}</tr>`).join("");
  const hedef = [hedefCumlesi(t.hedefler?.yukari, "yukari"), hedefCumlesi(t.hedefler?.asagi, "asagi")]
    .filter(Boolean).join(" ");
  return `<p class="guven-hedef">${hedef}</p>
    <p class="dipnot">${sayi(t.n)} tahmin, ${sayi(t.gun)} gün. Aynı dönemde tüm tahminlerin
      ${yuzde0(t.taban_yukari)}'i yükseldi (hep “yükselecek” deseydik). İsabet, dilimde en az
      ${sayi(t.min_n)} tahmin ve ${sayi(t.min_gun)} farklı gün olunca gösterilir; altındaki küçük sayı %95 aralık.</p>
    <div class="tablo-kap"><table class="backtest guven-tablo">
      <thead><tr><th scope="col">İhtimal eşiği</th><th scope="col" class="sayi">Yükselecek dediklerimiz</th>
        <th scope="col" class="sayi">Düşecek dediklerimiz</th></tr></thead>
      <tbody>${satirlar}</tbody>
    </table></div>`;
}
