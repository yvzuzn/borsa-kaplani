// Gün içi mum grafiği (lightweight-charts v5): dakikalık mumlar + altta hacim, eksende İstanbul saati.
import { createChart, CandlestickSeries, HistogramSeries, CrosshairMode } from "lightweight-charts";
import { gunIciSeriye } from "./gunici.js";
import { cizimKatmani } from "./cizim_katmani.js";

function renkler() {
  const stil = getComputedStyle(document.documentElement);
  const r = (ad) => stil.getPropertyValue(`--${ad}`).trim();
  return {
    zemin: r("yuzey"), yazi: r("soluk"), izgara: r("izgara"), cizgi: r("cizgi"),
    yukselis: r("yukselis"), dusus: r("dusus"),
    yukselisSoluk: r("yukselis-soluk"), dususSoluk: r("dusus-soluk"),
  };
}

export function gunIciGrafikOlustur(kap) {
  const chart = createChart(kap, {
    autoSize: true,
    layout: { fontFamily: "inherit", fontSize: 11 },
    rightPriceScale: { borderVisible: false, minimumWidth: 56, scaleMargins: { top: 0.08, bottom: 0.24 } },
    timeScale: { borderVisible: false, timeVisible: true, secondsVisible: false, rightOffset: 2 },
    crosshair: { mode: CrosshairMode.Normal },
    localization: { locale: "tr-TR", priceFormatter: (p) => p.toLocaleString("tr-TR", { maximumFractionDigits: 2 }) },
    handleScroll: { vertTouchDrag: false },
    handleScale: { axisPressedMouseMove: false },
  });

  const mum = chart.addSeries(CandlestickSeries, { borderVisible: false, priceLineVisible: true }, 0);
  const hacim = chart.addSeries(HistogramSeries, {
    priceScaleId: "hacim", priceLineVisible: false, lastValueVisible: false, priceFormat: { type: "volume" },
  }, 0);
  hacim.priceScale().applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });

  let seri = { mumlar: [], hacim: [] };
  const cizim = cizimKatmani(chart, mum, () => seri.mumlar.map((m) => m.time));

  function hacimYaz(r = renkler()) {
    hacim.setData(seri.hacim.map(({ yon, ...h }) =>
      h.value === undefined ? h : { ...h, color: yon > 0 ? r.yukselisSoluk : r.dususSoluk }));
  }

  function temaUygula() {
    const r = renkler();
    chart.applyOptions({
      layout: { background: { color: r.zemin }, textColor: r.yazi },
      grid: { vertLines: { visible: false }, horzLines: { color: r.izgara } },
      crosshair: { vertLine: { color: r.cizgi, labelBackgroundColor: r.yazi }, horzLine: { color: r.cizgi, labelBackgroundColor: r.yazi } },
    });
    mum.applyOptions({ upColor: r.yukselis, downColor: r.dusus, wickUpColor: r.yukselis, wickDownColor: r.dusus });
    if (seri.hacim.length) hacimYaz(r);
  }

  function guncelle(mumlar) {
    seri = gunIciSeriye(mumlar);
    mum.setData(seri.mumlar);
    hacimYaz();
    chart.timeScale().fitContent();
    requestAnimationFrame(() => chart.timeScale().fitContent());
  }

  temaUygula();
  return {
    guncelle,
    temaUygula,
    cizim,
    yokEt() { chart.remove(); },
  };
}
