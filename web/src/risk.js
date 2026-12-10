// Portföy risk araçları: zarar-kes, pozisyon büyüklüğü ve fazla yüklenme.
// Ölçümler web/src/risk_verisi.js içinde (betikler/risk_olcumu.py, gerçek BIST 500 verisi).

// zararKesYuzde: BIST 500 backtest'i (docs/sonuclar/2026-12-10-buyuk-yatirimcilar.md):
//   %15 zarar-kes en kötü %5'lik 60 günlük kaybı ~−%34'ten ~−%20'ye indirdi, ortalamayı ~1 puan
//   düşürdü; O'Neil'in %8'i sinyallerin yarısından fazlasında tetiklenip ortalamayı ~3 puan düşürdü.
// riskYuzde, hisseSiniri: kullanıcının tercihi (ölçüm değil); ekranda değiştirilir.
// Sektör sınırı yok: BIST 500 ölçümünde aynı sektörden 5 hisselik sepet (-%20,4) ile 5 farklı
// sektörden sepet (-%19,5) kötü dönemde neredeyse aynı düştü; fark hisse sayısında (tek hisse -%29,8).
export const RISK_VARSAYILAN = Object.freeze({
  zararKesYuzde: 15,
  riskYuzde: 1,
  hisseSiniri: 25,
});

const ARALIKLAR = {
  zararKesYuzde: [1, 50],
  riskYuzde: [0.1, 10],
  hisseSiniri: [5, 100],
};

const ANAHTAR = "risk";

function temizle(ham) {
  const sonuc = { ...RISK_VARSAYILAN };
  if (!ham || typeof ham !== "object") return sonuc;
  for (const [k, [alt, ust]] of Object.entries(ARALIKLAR)) {
    const v = ham[k];
    if (typeof v === "number" && Number.isFinite(v) && v >= alt && v <= ust) sonuc[k] = v;
  }
  return sonuc;
}

export const ayarAraligi = (k) => ARALIKLAR[k];

/** Risk ayarları telefonda (localStorage, bk.risk) saklanır. */
export function riskAyarlari(depo) {
  function oku() {
    try {
      return temizle(JSON.parse(depo.oku(ANAHTAR) ?? "null"));
    } catch {
      return { ...RISK_VARSAYILAN };
    }
  }
  return {
    oku,
    yaz(degisen) {
      const yeni = temizle({ ...oku(), ...degisen });
      depo.yaz(ANAHTAR, JSON.stringify(yeni));
      return yeni;
    },
  };
}

/** Zarar-kes ortalama maliyetin oran% altıdır. mesafeYuzde: güncel fiyatın ne kadar düşerse tetikleneceği. */
export function zararKesDurumu({ ortMaliyet, guncel }, oran) {
  const fiyat = ortMaliyet * (1 - oran / 100);
  if (!(guncel > 0)) return { fiyat, mesafeYuzde: null, tetiklendi: false };
  return { fiyat, mesafeYuzde: ((guncel - fiyat) / guncel) * 100, tetiklendi: guncel <= fiyat };
}

/** Zarar-kes seviyesine inmiş hisseler (bildirim ve ekran uyarısı için). */
export function zararKesUyarilari(satirlar, oran) {
  return satirlar
    .filter((s) => s.adet > 0 && s.guncel !== null)
    .map((s) => ({ s, d: zararKesDurumu(s, oran) }))
    .filter(({ d }) => d.tetiklendi)
    .map(({ s, d }) => ({
      sembol: s.sembol, guncel: s.guncel, ortMaliyet: s.ortMaliyet, zararKes: d.fiyat,
      kayipYuzde: ((s.guncel - s.ortMaliyet) / s.ortMaliyet) * 100,
    }));
}

/**
 * Bir işlemde en çok sermayenin riskYuzde'si kaybedilsin: zarar-kes çalışırsa kayıp =
 * adet × fiyat × zarar-kes%. Adet bu sınırla ve eldeki sermayeyle sınırlıdır.
 */
export function pozisyonBuyuklugu({ sermaye, riskYuzde, fiyat, zararKesYuzde }) {
  if (![sermaye, riskYuzde, fiyat, zararKesYuzde].every((x) => Number.isFinite(x) && x > 0)) return null;
  const hisseBasiRisk = fiyat * (zararKesYuzde / 100);
  const riskeGore = Math.floor((sermaye * (riskYuzde / 100)) / hisseBasiRisk);
  const sermayeyeGore = Math.floor(sermaye / fiyat);
  const adet = Math.min(riskeGore, sermayeyeGore);
  const tutar = adet * fiyat;
  return {
    adet, tutar,
    riskTl: adet * hisseBasiRisk,
    zararKesFiyati: fiyat - hisseBasiRisk,
    agirlikYuzde: (tutar / sermaye) * 100,
    sermayeSiniri: sermayeyeGore < riskeGore,
  };
}

/**
 * Sınırı aşan hisseler. kotu60: hissenin ölçülen kötü dönem düşüşü (%, 60 iş günü, en kötü %5);
 * portfoyEtkisi: o düşüş tekrarlanırsa portföyün kaybı (ağırlık × kotu60).
 */
export function yuklenmeUyarilari(satirlar, olcum, { hisseSiniri }) {
  return satirlar
    .filter((s) => s.agirlik !== null && s.agirlik * 100 > hisseSiniri)
    .map((s) => {
      const agirlikYuzde = s.agirlik * 100;
      const kotu60 = olcum?.hisseler?.[s.sembol]?.kotu60 ?? null;
      return {
        sembol: s.sembol, agirlikYuzde, kotu60,
        portfoyEtkisi: kotu60 === null ? null : (agirlikYuzde * kotu60) / 100,
      };
    });
}
