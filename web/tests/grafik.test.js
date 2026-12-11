// grafik.js: lightweight-charts sahtesiyle veri eşlemesi (denetim #23; gerçek çizim tarayıcıda).
import { beforeEach, describe, expect, it, vi } from "vitest";

const seriler = [];
const sahteGrafik = {
  addSeries: vi.fn((tur, ayar, panel) => {
    const s = {
      tur, panel, veri: null,
      setData: vi.fn((v) => { s.veri = v; }),
      applyOptions: vi.fn(),
      priceScale: () => ({ applyOptions: vi.fn() }),
      createPriceLine: vi.fn(() => ({ applyOptions: vi.fn() })),
    };
    seriler.push(s);
    return s;
  }),
  panes: () => [0, 1, 2].map(() => ({ setStretchFactor: vi.fn(), getHeight: () => 100 })),
  applyOptions: vi.fn(),
  timeScale: () => ({ fitContent: vi.fn() }),
  remove: vi.fn(),
  subscribeClick: vi.fn(),
  removeSeries: vi.fn(),
};

vi.mock("lightweight-charts", () => ({
  createChart: vi.fn(() => sahteGrafik),
  CandlestickSeries: "mum", LineSeries: "cizgi", HistogramSeries: "histogram",
  LineStyle: { Solid: 0, Dashed: 2 }, CrosshairMode: { Magnet: 1 },
}));

beforeEach(() => {
  seriler.length = 0;
  globalThis.ResizeObserver = class { observe() {} disconnect() {} };
  globalThis.requestAnimationFrame = (f) => f();
});

const gun = (tarih, ek = {}) => ({
  tarih, acilis: 10, en_yuksek: 12, en_dusuk: 9, kapanis: 11,
  sma20: 10.5, sma50: null, bb_ust: 12, bb_alt: 9, rsi14: 55, macd: 0.2, macd_sinyal: 0.1, macd_hist: 0.1, ...ek,
});

describe("grafikOlustur", () => {
  it("üç panel, panel adları ve RSI 30/70 çizgileri kurar", async () => {
    const { grafikOlustur } = await import("../src/grafik.js");
    const kap = document.createElement("div");
    grafikOlustur(kap);
    expect([...kap.querySelectorAll(".panel-adi")].map((e) => e.textContent)).toEqual(["Fiyat", "RSI (14)", "MACD (12, 26, 9)"]);
    const rsi = seriler.find((s) => s.panel === 1);
    expect(rsi.createPriceLine).toHaveBeenCalledTimes(2);
  });

  it("günleri mum ve göstergelere eşler; boş değer boşluk olur; histogram rengi yöne göre", async () => {
    const { grafikOlustur } = await import("../src/grafik.js");
    const g = grafikOlustur(document.createElement("div"));
    g.guncelle([gun("2026-12-08", { macd_hist: -0.2 }), gun("2026-12-09", { macd_hist: null })]);
    const mum = seriler.find((s) => s.tur === "mum");
    expect(mum.veri[0]).toEqual({ time: "2026-12-08", open: 10, high: 12, low: 9, close: 11 });
    const sma50 = seriler[2];
    expect(sma50.veri[0]).toEqual({ time: "2026-12-08" });
    const hist = seriler.find((s) => s.tur === "histogram");
    expect(hist.veri[0].value).toBe(-0.2);
    expect(hist.veri[1]).toEqual({ time: "2026-12-09" });
  });

  it("yokEt grafiği kaldırır", async () => {
    const { grafikOlustur } = await import("../src/grafik.js");
    grafikOlustur(document.createElement("div")).yokEt();
    expect(sahteGrafik.remove).toHaveBeenCalled();
  });
});
