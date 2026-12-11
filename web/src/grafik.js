// Mum grafiği + SMA/Bollinger, altında RSI ve MACD panelleri (lightweight-charts v5).
import {
  createChart,
  CandlestickSeries,
  LineSeries,
  HistogramSeries,
  LineStyle,
  CrosshairMode,
} from "lightweight-charts";
import { RSI_ALT, RSI_UST } from "./ayarlar.js";
import { cizimKatmani } from "./cizim_katmani.js";

const PANELLER = [
  { ad: "Fiyat", oran: 0.56 },
  { ad: "RSI (14)", oran: 0.22 },
  { ad: "MACD (12, 26, 9)", oran: 0.22 },
];

function renkler() {
  const stil = getComputedStyle(document.documentElement);
  const r = (ad) => stil.getPropertyValue(`--${ad}`).trim();
  return {
    zemin: r("yuzey"), yazi: r("soluk"), izgara: r("izgara"), cizgi: r("cizgi"),
    yukselis: r("yukselis"), dusus: r("dusus"),
    sma20: r("sma20"), sma50: r("sma50"), bant: r("bant"),
    rsi: r("rsi"), macd: r("macd"), sinyal: r("sinyal"),
    yukselisSoluk: r("yukselis-soluk"), dususSoluk: r("dusus-soluk"),
  };
}

const deger = (g, alan) => (g[alan] === null || g[alan] === undefined ? { time: g.tarih } : { time: g.tarih, value: g[alan] });

export function grafikOlustur(kap) {
  const chart = createChart(kap, {
    autoSize: true,
    layout: { fontFamily: "inherit", fontSize: 11, panes: { separatorColor: "transparent", enableResize: false } },
    rightPriceScale: { borderVisible: false, minimumWidth: 56 },
    timeScale: { borderVisible: false, fixLeftEdge: true, fixRightEdge: true },
    crosshair: { mode: CrosshairMode.Magnet },
    localization: { locale: "tr-TR", priceFormatter: (p) => p.toLocaleString("tr-TR", { maximumFractionDigits: 2 }) },
    handleScroll: { vertTouchDrag: false },
    handleScale: { axisPressedMouseMove: false },
  });

  const ince = { lineWidth: 1, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false };
  const s = {
    bantUst: chart.addSeries(LineSeries, ince, 0),
    bantAlt: chart.addSeries(LineSeries, ince, 0),
    sma50: chart.addSeries(LineSeries, { ...ince, lineWidth: 2 }, 0),
    sma20: chart.addSeries(LineSeries, { ...ince, lineWidth: 2 }, 0),
    mum: chart.addSeries(CandlestickSeries, { borderVisible: false, priceLineVisible: false }, 0),
    rsi: chart.addSeries(LineSeries, { ...ince, lineWidth: 2, lastValueVisible: true }, 1),
    hist: chart.addSeries(HistogramSeries, { priceLineVisible: false, lastValueVisible: false }, 2),
    macd: chart.addSeries(LineSeries, { ...ince, lineWidth: 2 }, 2),
    sinyal: chart.addSeries(LineSeries, { ...ince, lineWidth: 1 }, 2),
  };
  s.rsi.applyOptions({ autoscaleInfoProvider: () => ({ priceRange: { minValue: 0, maxValue: 100 } }) });
  s.rsi.priceScale().applyOptions({ scaleMargins: { top: 0.08, bottom: 0.08 } });
  s.macd.priceScale().applyOptions({ scaleMargins: { top: 0.12, bottom: 0.08 } });
  const rsiCizgileri = [RSI_UST, RSI_ALT].map((fiyat) =>
    s.rsi.createPriceLine({ price: fiyat, lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: false, title: "" })
  );
  chart.panes().forEach((p, i) => p.setStretchFactor(PANELLER[i].oran));

  // Panel adları: her panelin sol üst köşesine küçük etiket.
  kap.style.position = "relative";
  const etiketler = PANELLER.map((p) => {
    const e = document.createElement("span");
    e.className = "panel-adi";
    e.textContent = p.ad;
    kap.append(e);
    return e;
  });
  function etiketleriYerlestir() {
    let ust = 0;
    chart.panes().forEach((p, i) => {
      etiketler[i].style.top = `${ust + 4}px`;
      ust += p.getHeight() + 1;
    });
  }
  let genislik = 0;
  const gozlemci = new ResizeObserver(([kayit]) => {
    requestAnimationFrame(() => {
      // Telefon döndürülünce ya da ilk yerleşimde tüm aralığı yeniden sığdır.
      if (kayit.contentRect.width !== genislik) {
        genislik = kayit.contentRect.width;
        chart.timeScale().fitContent();
      }
      etiketleriYerlestir();
    });
  });
  gozlemci.observe(kap);

  let son = [];
  const cizim = cizimKatmani(chart, s.mum, () => son.map((g) => g.tarih));

  function temaUygula() {
    const r = renkler();
    chart.applyOptions({
      layout: { background: { color: r.zemin }, textColor: r.yazi },
      grid: { vertLines: { visible: false }, horzLines: { color: r.izgara } },
      crosshair: { vertLine: { color: r.cizgi, labelBackgroundColor: r.yazi }, horzLine: { color: r.cizgi, labelBackgroundColor: r.yazi } },
    });
    s.mum.applyOptions({ upColor: r.yukselis, downColor: r.dusus, wickUpColor: r.yukselis, wickDownColor: r.dusus });
    s.sma20.applyOptions({ color: r.sma20 });
    s.sma50.applyOptions({ color: r.sma50 });
    s.bantUst.applyOptions({ color: r.bant });
    s.bantAlt.applyOptions({ color: r.bant });
    s.rsi.applyOptions({ color: r.rsi });
    rsiCizgileri.forEach((c) => c.applyOptions({ color: r.cizgi }));
    s.macd.applyOptions({ color: r.macd });
    s.sinyal.applyOptions({ color: r.sinyal });
    if (son.length) histogramYaz(r);
  }

  function histogramYaz(r = renkler()) {
    s.hist.setData(
      son.map((g) =>
        g.macd_hist === null
          ? { time: g.tarih }
          : { time: g.tarih, value: g.macd_hist, color: g.macd_hist >= 0 ? r.yukselisSoluk : r.dususSoluk }
      )
    );
  }

  function guncelle(gunler) {
    son = gunler;
    s.mum.setData(gunler.map((g) => ({ time: g.tarih, open: g.acilis, high: g.en_yuksek, low: g.en_dusuk, close: g.kapanis })));
    s.sma20.setData(gunler.map((g) => deger(g, "sma20")));
    s.sma50.setData(gunler.map((g) => deger(g, "sma50")));
    s.bantUst.setData(gunler.map((g) => deger(g, "bb_ust")));
    s.bantAlt.setData(gunler.map((g) => deger(g, "bb_alt")));
    s.rsi.setData(gunler.map((g) => deger(g, "rsi14")));
    s.macd.setData(gunler.map((g) => deger(g, "macd")));
    s.sinyal.setData(gunler.map((g) => deger(g, "macd_sinyal")));
    histogramYaz();
    chart.timeScale().fitContent();
    requestAnimationFrame(() => {
      chart.timeScale().fitContent();
      etiketleriYerlestir();
    });
  }

  temaUygula();
  return {
    guncelle,
    temaUygula,
    cizim,
    yokEt() {
      gozlemci.disconnect();
      chart.remove();
    },
  };
}
