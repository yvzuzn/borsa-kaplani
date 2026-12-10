import { describe, expect, it, vi } from "vitest";
import { onRequestGet, PARCA, EN_COK } from "../functions/api/canli.js";

const istek = (s) => new Request(`https://x/api/canli?s=${encodeURIComponent(s)}`);
const spark = (veri) => new Response(JSON.stringify(veri), { status: 200 });

describe("canlı fiyat API (Cloudflare Pages Function)", () => {
  it("Yahoo spark'tan son fiyatı, zamanını ve resmi günlük değişimi döndürür", async () => {
    const getir = vi.fn(async () => spark({
      "THYAO.IS": { symbol: "THYAO.IS", close: [315.5], timestamp: [1796903160], fulldayChangePercent: 1.939, chartPreviousClose: 309.5 },
      // chartPreviousClose Yahoo'nun eksik günlük mumu yüzünden yanlış olabilir: kullanılmaz.
      "XU100.IS": { symbol: "XU100.IS", close: [10793.03], timestamp: [1796903161], fulldayChangePercent: -0.177, chartPreviousClose: 10665.3 },
    }));
    const yanit = await onRequestGet({ request: istek("THYAO.IS,XU100.IS") }, { getir });
    expect(yanit.status).toBe(200);
    const govde = await yanit.json();
    expect(govde.fiyatlar).toEqual({
      "THYAO.IS": { fiyat: 315.5, degisim_yuzde: 1.939, zaman: 1796903160 },
      "XU100.IS": { fiyat: 10793.03, degisim_yuzde: -0.177, zaman: 1796903161 },
    });
    const url = new URL(getir.mock.calls[0][0]);
    expect(url.hostname).toBe("query1.finance.yahoo.com");
    expect(url.searchParams.get("symbols")).toBe("THYAO.IS,XU100.IS");
    expect(yanit.headers.get("cache-control")).toMatch(/max-age=\d+/);
  });

  it(`sembolleri ${PARCA}'lik parçalara böler (Yahoo daha fazlasını reddeder)`, async () => {
    const getir = vi.fn(async () => spark({}));
    const s = Array.from({ length: 45 }, (_, i) => `H${i}.IS`).join(",");
    await onRequestGet({ request: istek(s) }, { getir });
    expect(getir).toHaveBeenCalledTimes(3);
    for (const [u] of getir.mock.calls) {
      expect(new URL(u).searchParams.get("symbols").split(",").length).toBeLessThanOrEqual(PARCA);
    }
  });

  it("fiyatı ya da değişimi eksik sembolü uydurmaz, atlar", async () => {
    const getir = vi.fn(async () => spark({
      "A.IS": { close: [null], timestamp: [1], fulldayChangePercent: 1 },
      "B.IS": { close: [10], timestamp: [1] },
    }));
    const govde = await (await onRequestGet({ request: istek("A.IS,B.IS") }, { getir })).json();
    expect(govde.fiyatlar).toEqual({});
  });

  it("bir parça düşerse diğerleri yine döner", async () => {
    let n = 0;
    const getir = vi.fn(async () => (n++ === 0
      ? new Response("x", { status: 500 })
      : spark({ "Z.IS": { close: [5], timestamp: [9], fulldayChangePercent: 0.5 } })));
    const s = Array.from({ length: 21 }, (_, i) => (i === 20 ? "Z.IS" : `H${i}.IS`)).join(",");
    const govde = await (await onRequestGet({ request: istek(s) }, { getir })).json();
    expect(govde.fiyatlar).toEqual({ "Z.IS": { fiyat: 5, degisim_yuzde: 0.5, zaman: 9 } });
  });

  it("geçersiz sembolleri atar, sayıyı sınırlar, boş istekte Yahoo'ya gitmez", async () => {
    const getir = vi.fn(async () => spark({}));
    let yanit = await onRequestGet({ request: istek("<script>,../x") }, { getir });
    expect(yanit.status).toBe(400);
    expect(getir).not.toHaveBeenCalled();
    const cok = Array.from({ length: EN_COK + 50 }, (_, i) => `H${i}.IS`).join(",");
    await onRequestGet({ request: istek(cok) }, { getir });
    expect(getir).toHaveBeenCalledTimes(Math.ceil(EN_COK / PARCA));
  });
});
