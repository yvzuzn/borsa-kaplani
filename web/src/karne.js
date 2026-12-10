// Portföy karnesi: işlemlerdeki parayı aynı günlerde BIST 100'e, dolara, gram altına
// koysaydın ya da paran enflasyon (TÜFE) kadar artsaydı bugün ne olurdu?
// Her alışta ödenen para (adet × fiyat + komisyon) o gün kıyas varlığından alınmış,
// her satışta eline geçen para (adet × fiyat − komisyon) o gün ondan çekilmiş sayılır.
// Kıyas verisi: veri/kiyas.json (python -m src.kiyas_aktar).
import { tarihBicimle } from "./bicim.js";

export const KIYAS_SIRASI = ["XU100", "USDTRY", "ALTIN", "TUFE"];
const GUN_MS = 86400000;
const gunFarki = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / GUN_MS);

/** noktalar ([[tarih, değer]], tarih sıralı) içinde tarih ≤ t olan son noktanın sırası; yoksa -1. */
function sonSira(noktalar, t) {
  let alt = 0, ust = noktalar.length - 1, sonuc = -1;
  while (alt <= ust) {
    const orta = (alt + ust) >> 1;
    if (noktalar[orta][0] <= t) { sonuc = orta; alt = orta + 1; } else ust = orta - 1;
  }
  return sonuc;
}

/**
 * Serinin t günündeki değeri. Günlük seride o gün ya da öncesindeki son kapanış.
 * Aylık seride (TÜFE, ay sonu noktaları) ay içindeki günlere aylık değişim bileşik
 * dağıtılır; son açıklanan aydan sonrası sabit kalır (açıklanmamış enflasyon uydurulmaz).
 * Seri başlamadan önceki gün için null.
 */
export function seriDegeri(seri, t) {
  const n = seri?.noktalar ?? [];
  const i = sonSira(n, t);
  if (i < 0) return null;
  if (!seri.aylik || n[i][0] === t || i === n.length - 1) return n[i][1];
  const [t0, v0] = n[i];
  const [t1, v1] = n[i + 1];
  return v0 * (v1 / v0) ** (gunFarki(t0, t) / gunFarki(t0, t1));
}

const yuvarla = (x) => Math.round(x * 1e6) / 1e6;

/** İşlemler → nakit akışları: alışta +ödenen, satışta −alınan (TL), tarih sırasıyla. */
function akislar(islemler) {
  return [...islemler]
    .sort((a, b) => (a.tarih === b.tarih ? (a.id ?? 0) - (b.id ?? 0) : a.tarih < b.tarih ? -1 : 1))
    .map((i) => {
      const brut = i.adet * i.fiyat;
      const kom = i.komisyon ?? 0;
      return { ...i, tutar: yuvarla(i.tur === "alis" ? brut + kom : -(brut - kom)) };
    });
}

/** Kıyas varlığından alınan/çekilen birimler; bir akışın günü için değer yoksa null. */
function birimler(akis, seri) {
  let birim = 0;
  for (const a of akis) {
    const fiyat = seriDegeri(seri, a.tarih);
    if (!fiyat) return null;
    birim += a.tutar / fiyat;
  }
  return birim;
}

/** Dönem içi para ağırlıklı getiri (Modified Dietz), %; yıllık değil. */
function dietz(akis, sonDeger, bitis) {
  const bas = akis[0].tarih;
  const sure = gunFarki(bas, bitis);
  let payda = 0, net = 0;
  for (const a of akis) {
    const agirlik = sure > 0 ? gunFarki(a.tarih, bitis) / sure : 1;
    payda += a.tutar * agirlik;
    net += a.tutar;
  }
  return payda > 0 ? ((sonDeger - net) / payda) * 100 : null;
}

/**
 * Karne. guncelDeger: portföyün bugünkü değeri (fiyatı bilinmiyorsa null).
 * Döndürür: { baslangic, bitis, yatirilan, cekilen, deger, kazanc, getiri,
 *   kiyaslar: [{ kod, ad, deger, kazanc, getiri, fark, eksik?, son_ay? }] }
 * fark = senin bugünkü değerin − kıyasın bugünkü değeri (+ ise kıyası geçtin).
 */
export function karneHesapla(islemler, guncelDeger, kiyas, bitis) {
  if (!islemler?.length) return null;
  const akis = akislar(islemler);
  const yatirilan = yuvarla(akis.filter((a) => a.tutar > 0).reduce((t, a) => t + a.tutar, 0));
  const cekilen = yuvarla(akis.filter((a) => a.tutar < 0).reduce((t, a) => t - a.tutar, 0));
  const net = yatirilan - cekilen;
  const bilinen = guncelDeger !== null && guncelDeger !== undefined;
  const kiyaslar = KIYAS_SIRASI.filter((kod) => kiyas?.seriler?.[kod]).map((kod) => {
    const seri = kiyas.seriler[kod];
    const satir = { kod, ad: seri.ad, son_ay: seri.son_ay ?? null };
    const birim = birimler(akis, seri);
    const son = seriDegeri(seri, bitis);
    if (birim === null || !son) {
      const ilk = seri.noktalar?.[0]?.[0];
      return { ...satir, deger: null, kazanc: null, getiri: null, fark: null,
        eksik: ilk ? `${seri.ad} verisi ${tarihBicimle(ilk)} tarihinden başlıyor; daha eski işlem için hesaplanamaz.`
          : `${seri.ad} verisi yok.` };
    }
    const deger = birim * son;
    return { ...satir, deger, kazanc: deger - net, getiri: dietz(akis, deger, bitis),
      fark: bilinen ? guncelDeger - deger : null };
  });
  return {
    baslangic: akis[0].tarih, bitis, yatirilan, cekilen,
    deger: bilinen ? guncelDeger : null,
    kazanc: bilinen ? guncelDeger - net : null,
    getiri: bilinen ? dietz(akis, guncelDeger, bitis) : null,
    kiyaslar,
  };
}

/** Uzun seriyi en fazla enFazla noktaya seyreltir; ilk ve son korunur. */
function seyrelt(n, enFazla) {
  if (n <= enFazla) return [...Array(n).keys()];
  const adim = Math.ceil((n - 1) / (enFazla - 2));
  const sira = [];
  for (let i = 0; i < n - 1; i += adim) sira.push(i);
  sira.push(n - 1);
  return sira;
}

/**
 * Zaman grafiği için: { tarihler, portfoy: [TL|null], kiyaslar: { KOD: [TL|null] } }.
 * Günler: ilk işlemden bugüne kıyas serilerinin işlem günleri + işlem günleri + bugün.
 * Portföy değeri o gün eldeki adet × hissenin o günkü kapanışı (gecmisler: { SEMBOL: [[tarih, kapanış]] });
 * bir hissenin o gün fiyatı yoksa nokta boş. Son nokta portföyün bugünkü değeri.
 */
export function karneSerisi(islemler, kiyas, gecmisler, bugun, guncelDeger, enFazla = 160) {
  const akis = akislar(islemler);
  if (!akis.length) return null;
  const bas = akis[0].tarih;
  const gunler = new Set([...akis.map((a) => a.tarih), bugun]);
  for (const kod of KIYAS_SIRASI) {
    const s = kiyas?.seriler?.[kod];
    if (!s || s.aylik) continue;
    for (const [t] of s.noktalar) if (t >= bas && t <= bugun) gunler.add(t);
  }
  const tumu = [...gunler].sort();
  const tarihler = seyrelt(tumu.length, enFazla).map((i) => tumu[i]);

  const hisseSerileri = Object.fromEntries(Object.entries(gecmisler ?? {})
    .map(([s, n]) => [s, { aylik: false, noktalar: n }]));
  const adetler = new Map();
  let j = 0;
  const portfoy = tarihler.map((t, k) => {
    while (j < akis.length && akis[j].tarih <= t) {
      const a = akis[j++];
      adetler.set(a.sembol, (adetler.get(a.sembol) ?? 0) + (a.tur === "alis" ? a.adet : -a.adet));
    }
    if (k === tarihler.length - 1 && t === bugun) return guncelDeger ?? null;
    let toplam = 0;
    for (const [s, adet] of adetler) {
      if (adet === 0) continue;
      const f = hisseSerileri[s] ? seriDegeri(hisseSerileri[s], t) : null;
      if (f === null) return null;
      toplam += adet * f;
    }
    return yuvarla(toplam);
  });

  const kiyaslar = {};
  for (const kod of KIYAS_SIRASI) {
    const seri = kiyas?.seriler?.[kod];
    if (!seri || birimler(akis, seri) === null) continue;
    let birim = 0, m = 0;
    kiyaslar[kod] = tarihler.map((t) => {
      while (m < akis.length && akis[m].tarih <= t) birim += akis[m].tutar / seriDegeri(seri, akis[m++].tarih);
      return birim * seriDegeri(seri, t);
    });
  }
  return { tarihler, portfoy, kiyaslar };
}
