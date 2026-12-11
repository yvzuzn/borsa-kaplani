// Grafiğin üstündeki çizimler (lightweight-charts): yatay çizgi = fiyat çizgisi,
// trend çizgisi = iki noktalı ince çizgi serisi. Dokunuş en yakın mumun zamanına oturur.
import { LineSeries, LineStyle } from "lightweight-charts";
import { gorunurTrendler } from "./cizim.js";

/** Sıralı zamanlarda t'den küçük ya da eşit en yakın zaman (yoksa ilki). */
export function oturt(zamanlar, t) {
  let sonuc = zamanlar[0];
  for (const z of zamanlar) {
    if (z > t) break;
    sonuc = z;
  }
  return sonuc;
}

export function cizimKatmani(chart, seri, zamanlar) {
  let dinleyici = null;
  let fiyatCizgileri = [];
  let trendSerileri = [];

  chart.subscribeClick((p) => {
    if (!dinleyici || !p?.point || (p.paneIndex ?? 0) !== 0 || typeof p.logical !== "number") return;
    const z = zamanlar();
    if (!z.length) return;
    const i = Math.min(z.length - 1, Math.max(0, Math.round(p.logical)));
    const fiyat = seri.coordinateToPrice(p.point.y);
    if (fiyat === null || !Number.isFinite(fiyat)) return;
    dinleyici({ zaman: z[i], fiyat });
  });

  return {
    tiklandiginda(f) { dinleyici = f; },
    goster({ yataylar, trendler }, renk) {
      fiyatCizgileri.forEach((c) => seri.removePriceLine(c));
      trendSerileri.forEach((s) => chart.removeSeries(s));
      fiyatCizgileri = yataylar.map((price) => seri.createPriceLine({
        price, color: renk, lineWidth: 1, lineStyle: LineStyle.Solid, axisLabelVisible: true, title: "",
      }));
      const z = zamanlar();
      const gorunur = z.length ? gorunurTrendler(trendler, z[0], z.at(-1)) : [];
      trendSerileri = gorunur.map((c) => {
        const s = chart.addSeries(LineSeries, {
          color: renk, lineWidth: 2, priceLineVisible: false, lastValueVisible: false,
          crosshairMarkerVisible: false, autoscaleInfoProvider: () => null,
        }, 0);
        // Başka mum süresinde çizilmiş uç, bu grafikteki mumlardan birine oturur
        // (eksende olmayan zaman grafiğe boşluk ekler).
        const t1 = oturt(z, c.t1);
        const t2 = oturt(z, c.t2);
        s.setData(t1 === t2 ? [] : [{ time: t1, value: c.f1 }, { time: t2, value: c.f2 }]);
        return s;
      });
    },
  };
}
