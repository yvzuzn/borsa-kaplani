// Grafikteki çizimler (yatay çizgi, trend çizgisi) telefonda, hisse başına saklanır.
// Yatay çizgi bir fiyattır: tüm aralıklarda (gün içi ve günlük) görünür.
// Trend çizgisi iki zaman noktası ister: gün içi (saniye) ve günlük (tarih) ayrı tutulur.

const bos = () => ({ yataylar: [], trendler: { gunici: [], gunluk: [] }, sira: [] });

export function cizimDeposu(depo) {
  const anahtar = (sembol) => `cizim.${sembol}`;

  function hamOku(sembol) {
    try {
      const v = JSON.parse(depo.oku(anahtar(sembol)) ?? "null");
      if (!v || !Array.isArray(v.yataylar)) return bos();
      return {
        yataylar: v.yataylar.filter((x) => typeof x === "number"),
        trendler: { gunici: v.trendler?.gunici ?? [], gunluk: v.trendler?.gunluk ?? [] },
        sira: Array.isArray(v.sira) ? v.sira : [],
      };
    } catch {
      return bos();
    }
  }
  const yaz = (sembol, v) => depo.yaz(anahtar(sembol), JSON.stringify(v));

  return {
    oku(sembol) {
      const { yataylar, trendler } = hamOku(sembol);
      return { yataylar, trendler };
    },
    yatayEkle(sembol, fiyat) {
      const v = hamOku(sembol);
      v.yataylar.push(fiyat);
      v.sira.push("yatay");
      yaz(sembol, v);
    },
    trendEkle(sembol, kip, { t1, f1, t2, f2 }) {
      if (t1 === t2) return false;
      const v = hamOku(sembol);
      v.trendler[kip].push(t1 < t2 ? { t1, f1, t2, f2 } : { t1: t2, f1: f2, t2: t1, f2: f1 });
      v.sira.push(kip);
      yaz(sembol, v);
      return true;
    },
    geriAl(sembol) {
      const v = hamOku(sembol);
      const son = v.sira.pop();
      if (son === "yatay") v.yataylar.pop();
      else if (son) v.trendler[son]?.pop();
      yaz(sembol, v);
    },
    temizle(sembol) {
      yaz(sembol, bos());
    },
  };
}

/** Grafikte olmayan bir zamana uzanan çizgi zaman eksenine boşluk ekler: o çizgiler gösterilmez. */
export const gorunurTrendler = (trendler, ilk, son) =>
  trendler.filter((c) => c.t1 >= ilk && c.t2 <= son);
