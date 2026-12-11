import { describe, expect, it, vi } from "vitest";
import { onRequestGet, mumlariAyikla, ARALIK_AYARI } from "../functions/api/gunici.js";

const istek = (q) => new Request(`https://x/api/gunici?${q}`);
const cevap = (veri, status = 200) => new Response(JSON.stringify(veri), { status });

const yahoo = ({ ts = [1796893200, 1796893500, 1796893800], kapanis = [310, null, 312] } = {}) => ({
  chart: {
    result: [{
      meta: { symbol: "THYAO.IS", regularMarketPrice: 312, regularMarketTime: 1796893900, dataGranularity: "5m" },
      timestamp: ts,
      indicators: { quote: [{ open: [309, null, 311], high: [311, null, 313], low: [308, null, 310], close: kapanis, volume: [1000, null, 2500] }] },
    }],
    error: null,
  },
});

describe("gün içi mum API'si", () => {
  it("Yahoo grafik uç noktasından 1G için 5 dk mumları ister ve boş mumu atar", async () => {
    const getir = vi.fn(async () => cevap(yahoo()));
    const y = await onRequestGet({ request: istek("s=thyao&aralik=1G") }, { getir });
    expect(y.status).toBe(200);
    const g = await y.json();
    const url = new URL(getir.mock.calls[0][0]);
    expect(url.hostname).toBe("query1.finance.yahoo.com");
    expect(url.pathname).toBe("/v8/finance/chart/THYAO.IS");
    expect(url.searchParams.get("range")).toBe("1d");
    expect(url.searchParams.get("interval")).toBe("5m");
    expect(g.sembol).toBe("THYAO");
    expect(g.mum_dk).toBe(5);
    expect(g.mumlar).toEqual([
      { t: 1796893200, a: 309, y: 311, d: 308, k: 310, h: 1000 },
      { t: 1796893800, a: 311, y: 313, d: 310, k: 312, h: 2500 },
    ]);
    expect(g.kaynak).toMatch(/Yahoo/);
  });

  it("5G varsayılan 15 dk mum ister; mum seçimi aralığın izin verdiğiyle sınırlı", async () => {
    const getir = vi.fn(async () => cevap(yahoo()));
    await onRequestGet({ request: istek("s=ASELS&aralik=5G") }, { getir });
    let url = new URL(getir.mock.calls[0][0]);
    expect([url.searchParams.get("range"), url.searchParams.get("interval")]).toEqual(["5d", "15m"]);
    await onRequestGet({ request: istek("s=ASELS&aralik=1G&mum=15") }, { getir });
    url = new URL(getir.mock.calls[1][0]);
    expect(url.searchParams.get("interval")).toBe("15m");
    await onRequestGet({ request: istek("s=ASELS&aralik=1G&mum=7") }, { getir });
    url = new URL(getir.mock.calls[2][0]);
    expect(url.searchParams.get("interval")).toBe(ARALIK_AYARI["1G"].mumlar[0] + "m");
  });

  it("geçersiz sembol ya da aralıkta 400 döner, Yahoo'ya gitmez", async () => {
    const getir = vi.fn();
    expect((await onRequestGet({ request: istek("s=../x&aralik=1G") }, { getir })).status).toBe(400);
    expect((await onRequestGet({ request: istek("s=THYAO&aralik=9Y") }, { getir })).status).toBe(400);
    expect(getir).not.toHaveBeenCalled();
  });

  it("Yahoo hata verirse ya da veri yoksa 502 ile mesaj döner, sayı uydurmaz", async () => {
    const y1 = await onRequestGet({ request: istek("s=THYAO&aralik=1G") }, { getir: async () => cevap({}, 500) });
    expect(y1.status).toBe(502);
    const y2 = await onRequestGet({ request: istek("s=THYAO&aralik=1G") }, { getir: async () => { throw new Error("ağ"); } });
    expect(y2.status).toBe(502);
    expect((await y2.json()).hata).toBeTruthy();
  });

  it("mumlariAyikla: fiyatı eksik ya da sıfır/negatif mumu atar, hacim yoksa 0 yazmaz (null)", () => {
    const r = yahoo({ ts: [1, 2, 3], kapanis: [10, 0, 11] }).chart.result[0];
    r.indicators.quote[0].volume = [null, 5, 7];
    r.indicators.quote[0].open = [10, 1, 11];
    r.indicators.quote[0].high = [10, 1, 11];
    r.indicators.quote[0].low = [10, 1, 11];
    expect(mumlariAyikla(r)).toEqual([
      { t: 1, a: 10, y: 10, d: 10, k: 10, h: null },
      { t: 3, a: 11, y: 11, d: 11, k: 11, h: 7 },
    ]);
  });
});
