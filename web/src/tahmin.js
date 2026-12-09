// Tahmin sayfasının hesap ve çizim yardımcıları (DOM'a dokunmaz).
import { TAHMIN_GUNLERI } from "./ayarlar.js";
import { sayiBicimle, tarihBicimle, tlBicimle, tonu, yuzdeBicimle } from "./bicim.js";

export const UFUK_SECENEKLERI = TAHMIN_GUNLERI;

/** Yüzde yalnız geçmişte kalibrasyon testini geçtiyse (olasilik_guvenilir) yazılır;
 *  yoksa yalnız yön söylenir (denetim 2 #3: "%62" gerçekten %62 değilse gösterme). */
export function yonMetni({ olasilik, ufuk, olasilik_guvenilir = false }) {
  if (olasilik === null || olasilik === undefined || Number.isNaN(olasilik)) {
    return `Olasılık hesaplanamadı (${ufuk} iş günü sonra)`;
  }
  if (olasilik_guvenilir === true) {
    return `%${Math.round(olasilik * 100)} yükseliş olasılığı (${ufuk} iş günü sonra)`;
  }
  const yon = olasilik > 0.5 ? "yükseliş" : olasilik < 0.5 ? "düşüş" : "belirsiz";
  return `Yön: ${yon} (${ufuk} iş günü sonra)`;
}

/** İstenen günün bandı; yoksa null (başka günü o günmüş gibi göstermez). */
export const bantGunu = (bant, gun) => bant.find((b) => b.gun === gun) ?? null;

const OZELLIK_ADLARI = {
  rsi14: "RSI (14)",
  macd_oran: "MACD",
  macd_hist_oran: "MACD histogramı",
  bb_konum: "Bollinger bandındaki yeri",
  sma20_uzaklik: "20 günlük ortalamaya uzaklık",
  sma50_uzaklik: "50 günlük ortalamaya uzaklık",
  sma200_uzaklik: "200 günlük ortalamaya uzaklık",
  getiri_1: "1 günlük getiri",
  getiri_5: "5 günlük getiri",
  getiri_10: "10 günlük getiri",
  getiri_20: "20 günlük getiri",
  oynaklik_20: "20 günlük oynaklık",
  hacim_degisim: "Hacim değişimi",
  hacim_oran20: "Hacim / 20 gün ortalaması",
};
export const ozellikAdi = (ad) => OZELLIK_ADLARI[ad] ?? ad;

const G = 360;  // genişlik
const Y = 200;  // yükseklik
const PAY = 10;

/** Son kapanışlar (çizgi) + seçilen güne kadar %80 bant (alan) ve orta çizgi. */
export function tahminGrafigiSvg(gecmis, bant, gun) {
  const ileri = bant.filter((b) => b.gun <= gun);
  gecmis = gecmis.filter((g) => Number.isFinite(g.kapanis)); // boş kapanış ölçeği bozmasın
  const degerler = [...gecmis.map((g) => g.kapanis), ...ileri.flatMap((b) => [b.alt, b.ust])]
    .filter(Number.isFinite);
  const enAz = Math.min(...degerler);
  const enCok = Math.max(...degerler);
  const aralik = enCok - enAz || 1;
  const adimSay = gecmis.length - 1 + ileri.length;
  const x = (i) => PAY + (i / adimSay) * (G - 2 * PAY);
  const y = (v) => PAY + (1 - (v - enAz) / aralik) * (Y - 2 * PAY);
  const nokta = (i, v) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`;

  const bugun = gecmis.length - 1;
  const son = gecmis.at(-1).kapanis;
  const gecmisCizgi = gecmis.map((g, i) => nokta(i, g.kapanis)).join(" ");
  const ust = ileri.map((b) => nokta(bugun + b.gun, b.ust));
  const alt = ileri.map((b) => nokta(bugun + b.gun, b.alt)).reverse();
  const bantAlan = [nokta(bugun, son), ...ust, ...alt, nokta(bugun, son)].join(" ");
  const orta = [nokta(bugun, son), ...ileri.map((b) => nokta(bugun + b.gun, b.orta))].join(" ");

  return `<svg viewBox="0 0 ${G} ${Y}" role="img" aria-label="Son ${gecmis.length} günün kapanışı ve önümüzdeki ${gun} iş günü için %80 olasılıklı fiyat aralığı" preserveAspectRatio="none">
  <line class="bugun" x1="${x(bugun).toFixed(1)}" x2="${x(bugun).toFixed(1)}" y1="0" y2="${Y}" />
  <polygon class="bant" data-cizim="bant" points="${bantAlan}" />
  <polyline class="gecmis" data-cizim="gecmis" points="${gecmisCizgi}" />
  <polyline class="orta" data-cizim="orta" points="${orta}" />
</svg>`;
}

/** Beklenen değişim satırının metinleri. Sayı her zaman yazılır; güvenilmezse
 *  etiket bunu açıkça söyler (gizlenmez, süslenmez). */
export function beklenenMetni(g) {
  const baslik = g.ufuk === 1
    ? `Yarın (${tarihBicimle(g.tarih)})`
    : `${g.ufuk} iş günü sonra (${tarihBicimle(g.tarih)})`;
  const aralikNotu = g.aralik_guvenilir === false
    ? `Bu aralığa güvenme: geçmişte ${g.aralik_ornek} örnekte %${Math.round(g.aralik_isabeti)} tuttu (hedef %80).`
    : `Aralık geçmişte ${g.aralik_ornek} örnekte %${Math.round(g.aralik_isabeti)} tuttu (hedef %80).`;
  return {
    baslik,
    sayi: yuzdeBicimle(g.yuzde),
    ton: tonu(Math.round(g.yuzde * 10)),
    aralik: `%80 ihtimalle ${yuzdeBicimle(g.alt_yuzde)} ile ${yuzdeBicimle(g.ust_yuzde)} arası ` +
      `(${tlBicimle(g.alt)} – ${tlBicimle(g.ust)})`,
    etiket: g.etiket,
    guven: g.guvenilir === true ? "yuksek" : "dusuk",
    isabet: `Geçmişte yönü %${Math.round(g.yon_dogrulugu)} tuttu, ortalama hata ${sayiBicimle(g.mae, 2)} puan.`,
    aralikNotu,
  };
}

/** Liste hücresi (İzleme, Piyasa): beklenen yarınki %; tutmadıysa altında "güvenilmez". */
export function beklenenHucresi(b) {
  if (!b || b.yuzde === null || b.yuzde === undefined) return "–";
  const etiket = b.guvenilir === true
    ? `<small class="soluk">tuttu</small>`
    : `<small class="eski-fiyat">güvenilmez</small>`;
  return `<span data-ton="${tonu(Math.round(b.yuzde * 10))}">${yuzdeBicimle(b.yuzde)}</span>${etiket}`;
}
