// cizim_katmani.js ve gunici_grafik.js: lightweight-charts sahtesiyle (gerçek çizim tarayıcıda).
import { beforeEach, describe, expect, it, vi } from "vitest";

let seriler, tiklama, sahte;
function sahteGrafikKur() {
  seriler = [];
  tiklama = null;
  sahte = {
    addSeries: vi.fn((tur, ayar, panel) => {
      const s = {
        tur, ayar, panel, veri: null, cizgiler: [],
        setData: vi.fn((v) => { s.veri = v; }),
        applyOptions: vi.fn(),
        priceScale: () => ({ applyOptions: vi.fn() }),
        createPriceLine: vi.fn((o) => { const c = { o, applyOptions: vi.fn() }; s.cizgiler.push(c); return c; }),
        removePriceLine: vi.fn((c) => { s.cizgiler = s.cizgiler.filter((x) => x !== c); }),
        coordinateToPrice: (y) => 1000 - y,
      };
      seriler.push(s);
      return s;
    }),
    removeSeries: vi.fn((s) => { seriler = seriler.filter((x) => x !== s); }),
    subscribeClick: vi.fn((f) => { tiklama = f; }),
    panes: () => [0, 1, 2].map(() => ({ setStretchFactor: vi.fn(), getHeight: () => 100 })),
    applyOptions: vi.fn(),
    priceScale: () => ({ applyOptions: vi.fn() }),
    timeScale: () => ({ fitContent: vi.fn(), applyOptions: vi.fn() }),
    remove: vi.fn(),
  };
  return sahte;
}

vi.mock("lightweight-charts", () => ({
  createChart: vi.fn(() => sahteGrafikKur()),
  CandlestickSeries: "mum", LineSeries: "cizgi", HistogramSeries: "histogram",
  LineStyle: { Solid: 0, Dashed: 2 }, CrosshairMode: { Normal: 0, Magnet: 1 },
}));

beforeEach(() => {
  globalThis.ResizeObserver = class { observe() {} disconnect() {} };
  globalThis.requestAnimationFrame = (f) => f();
});

describe("cizimKatmani", () => {
  it("dokunulan yeri en yakın mumun zamanına ve o noktadaki fiyata çevirir; alt panelleri yok sayar", async () => {
    const { cizimKatmani } = await import("../src/cizim_katmani.js");
    const g = sahteGrafikKur();
    const mum = g.addSeries("mum");
    const k = cizimKatmani(g, mum, () => [100, 200, 300]);
    const f = vi.fn();
    k.tiklandiginda(f);
    tiklama({ point: { x: 5, y: 690 }, logical: 1.4, paneIndex: 0 });
    expect(f).toHaveBeenCalledWith({ zaman: 200, fiyat: 310 });
    tiklama({ point: { x: 5, y: 690 }, logical: 9, paneIndex: 0 });
    expect(f).toHaveBeenLastCalledWith({ zaman: 300, fiyat: 310 });
    f.mockClear();
    tiklama({ point: { x: 5, y: 690 }, logical: 1, paneIndex: 1 });
    tiklama({ logical: 1, paneIndex: 0 });
    expect(f).not.toHaveBeenCalled();
  });

  it("yatay çizgiyi fiyat çizgisi, trend çizgisini iki noktalı çizgi olarak çizer; yeniden çizimde eskileri siler", async () => {
    const { cizimKatmani } = await import("../src/cizim_katmani.js");
    const g = sahteGrafikKur();
    const mum = g.addSeries("mum");
    const k = cizimKatmani(g, mum, () => [1, 2, 3, 4]);
    k.goster({ yataylar: [12.5], trendler: [{ t1: 1, f1: 10, t2: 3, f2: 11 }, { t1: 0, f1: 1, t2: 9, f2: 2 }] }, "#f90");
    expect(mum.cizgiler.map((c) => c.o.price)).toEqual([12.5]);
    const trend = seriler.filter((s) => s.tur === "cizgi");
    // Veri aralığı dışına uzanan çizgi gösterilmez.
    expect(trend).toHaveLength(1);
    expect(trend[0].veri).toEqual([{ time: 1, value: 10 }, { time: 3, value: 11 }]);
    // Çizim ölçeği bozmasın: trend serisi otomatik ölçeğe katılmaz.
    expect(trend[0].ayar.autoscaleInfoProvider()).toBeNull();
    k.goster({ yataylar: [], trendler: [] }, "#f90");
    expect(mum.cizgiler).toHaveLength(0);
    expect(seriler.filter((s) => s.tur === "cizgi")).toHaveLength(0);
  });
});

describe("oturt", () => {
  it("başka mum süresinde çizilen ucu bu grafikteki mumlardan birine oturtur", async () => {
    const { oturt } = await import("../src/cizim_katmani.js");
    expect(oturt([0, 900, 1800], 1200)).toBe(900);
    expect(oturt([0, 900, 1800], 1800)).toBe(1800);
    expect(oturt(["2026-01-02", "2026-01-05"], "2026-01-03")).toBe("2026-01-02");
  });
});

describe("gunIciGrafikOlustur", () => {
  it("mumları ve yöne göre renkli hacmi çizer, ekseni saatli gösterir", async () => {
    const { gunIciGrafikOlustur } = await import("../src/gunici_grafik.js");
    const g = gunIciGrafikOlustur(document.createElement("div"));
    g.guncelle([
      { t: 100, a: 10, y: 12, d: 9, k: 11, h: 500 },
      { t: 400, a: 11, y: 11, d: 9, k: 10, h: null },
    ]);
    const mum = seriler.find((s) => s.tur === "mum");
    expect(mum.veri.map((m) => m.close)).toEqual([11, 10]);
    const hacim = seriler.find((s) => s.tur === "histogram");
    expect(hacim.veri[0].value).toBe(500);
    expect(hacim.veri[0]).toHaveProperty("color");
    expect(hacim.veri[1].value).toBeUndefined();
    const { createChart } = await import("lightweight-charts");
    expect(createChart.mock.calls.at(-1)[1].timeScale.timeVisible).toBe(true);
    expect(g.cizim).toBeTruthy();
  });
});
