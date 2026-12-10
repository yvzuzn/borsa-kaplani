import { describe, expect, it, vi } from "vitest";
import { canliKaynagi, ozeteUygula, piyasayaUygula, istanbulGunu, istanbulSaati } from "../src/canli.js";

// 2026-12-10 14:46 İstanbul
const T = 1796903160;

describe("istanbul saat/gün", () => {
  it("epoch saniyeyi İstanbul gününe ve saatine çevirir", () => {
    expect(istanbulGunu(T)).toBe("2026-12-10");
    expect(istanbulSaati(T)).toBe("14:46");
    expect(istanbulGunu(1796940000)).toBe("2026-12-11"); // 00:00 İstanbul = 21:00 UTC
  });
});

describe("canlı kaynak", () => {
  const cevap = (fiyatlar) => new Response(JSON.stringify({ fiyatlar }), { status: 200 });

  it("istenen sembolleri .IS sonekiyle API'ye sorar, sonucu kısa süre saklar", async () => {
    let simdi = 0;
    const getir = vi.fn(async () => cevap({ "THYAO.IS": { fiyat: 315.5, degisim_yuzde: 1.9, zaman: T } }));
    const k = canliKaynagi({ getir, simdi: () => simdi });
    expect(await k.getir(["THYAO.IS"])).toEqual({ "THYAO.IS": { fiyat: 315.5, degisim_yuzde: 1.9, zaman: T } });
    expect(new URL(getir.mock.calls[0][0], "https://x").searchParams.get("s")).toBe("THYAO.IS");
    await k.getir(["THYAO.IS"]);
    expect(getir).toHaveBeenCalledTimes(1);
    simdi = 61_000;
    await k.getir(["THYAO.IS"]);
    expect(getir).toHaveBeenCalledTimes(2);
  });

  it("yalnız eksik ya da eskimiş sembolleri yeniden sorar", async () => {
    const getir = vi.fn(async (u) => {
      const s = new URL(u, "https://x").searchParams.get("s").split(",");
      return cevap(Object.fromEntries(s.map((x) => [x, { fiyat: 1, degisim_yuzde: 0, zaman: T }])));
    });
    const k = canliKaynagi({ getir, simdi: () => 0 });
    await k.getir(["A.IS", "B.IS"]);
    await k.getir(["B.IS", "C.IS"]);
    expect(new URL(getir.mock.calls[1][0], "https://x").searchParams.get("s")).toBe("C.IS");
  });

  it("API yoksa ya da hata verirse hata fırlatmaz, boş döner (yayınlanan veri kalır)", async () => {
    const k1 = canliKaynagi({ getir: async () => { throw new Error("ağ"); }, simdi: () => 0 });
    expect(await k1.getir(["A.IS"])).toEqual({});
    const k2 = canliKaynagi({ getir: async () => new Response("<html>", { status: 200 }), simdi: () => 0 });
    expect(await k2.getir(["A.IS"])).toEqual({});
    const k3 = canliKaynagi({ getir: async () => new Response("x", { status: 500 }), simdi: () => 0 });
    expect(await k3.getir(["A.IS"])).toEqual({});
  });
});

describe("özete uygula", () => {
  const ozet = {
    THYAO: { tarih: "2026-12-09", fiyat: 309.5, degisim_yuzde: 0.5, rsi: 55, beklenen: { yuzde: 1 } },
    ASELS: { tarih: "2026-12-09", fiyat: 350, degisim_yuzde: -1 },
  };

  it("canlı fiyatı olan hissede fiyat, değişim, tarih ve saat güncellenir; diğer alanlar kalır", () => {
    const yeni = ozeteUygula(ozet, { "THYAO.IS": { fiyat: 315.5, degisim_yuzde: 1.939, zaman: T } });
    expect(yeni.THYAO).toEqual({
      tarih: "2026-12-10", fiyat: 315.5, degisim_yuzde: 1.939, rsi: 55, beklenen: { yuzde: 1 }, canli_zaman: T,
    });
    expect(yeni.ASELS).toEqual(ozet.ASELS);
    expect(ozet.THYAO.fiyat).toBe(309.5); // girdi değişmez
  });

  it("canlı veri yayınlanandan eski bir güne aitse kullanılmaz", () => {
    const yeni = ozeteUygula(ozet, { "THYAO.IS": { fiyat: 1, degisim_yuzde: 0, zaman: T - 2 * 86400 } });
    expect(yeni.THYAO).toEqual(ozet.THYAO);
  });
});

describe("piyasaya uygula", () => {
  const piyasa = {
    zaman: "2026-12-10T12:15:00+03:00", kaynak: "Yahoo",
    gostergeler: [
      { kod: "XU100", ad: "BIST 100", deger: 10700, degisim_yuzde: 1, tarih: "2026-12-10" },
      { kod: "USDTRY", ad: "Dolar/TL", deger: 51, degisim_yuzde: 0, tarih: "2026-12-10" },
      { kod: "EURTRY", ad: "Euro/TL", deger: 55, degisim_yuzde: 0, tarih: "2026-12-10" },
      { kod: "GRAM_ALTIN", ad: "Gram altın", deger: 6000, degisim_yuzde: 0, tarih: "2026-12-10", aciklama: "x" },
    ],
    hisseler: [{ sembol: "THYAO", fiyat: 310, degisim_yuzde: 0.2, tarih: "2026-12-10" }, { sembol: "ASELS", fiyat: 350, degisim_yuzde: 0, tarih: "2026-12-10" }],
    eksik: [],
  };
  const canli = {
    "XU100.IS": { fiyat: 10790.63, degisim_yuzde: -0.199, zaman: T },
    "USDTRY=X": { fiyat: 51.013, degisim_yuzde: -0.0827, zaman: T + 900 },
    "GC=F": { fiyat: 3801.3, degisim_yuzde: -0.013, zaman: T },
    "THYAO.IS": { fiyat: 315.25, degisim_yuzde: 1.858, zaman: T + 60 },
  };

  it("göstergeleri, hisseleri ve gram altını canlı değerle günceller; zaman en yeni canlı veri olur", () => {
    const yeni = piyasayaUygula(piyasa, canli);
    const g = Object.fromEntries(yeni.gostergeler.map((x) => [x.kod, x]));
    expect(g.XU100).toMatchObject({ deger: 10790.63, degisim_yuzde: -0.199 });
    expect(g.USDTRY).toMatchObject({ deger: 51.013, degisim_yuzde: -0.0827 });
    expect(g.EURTRY).toEqual(piyasa.gostergeler[2]);
    expect(g.GRAM_ALTIN.deger).toBeCloseTo((3801.3 * 51.013) / 31.1035, 6);
    expect(g.GRAM_ALTIN.degisim_yuzde).toBeCloseTo(((1 - 0.00013) * (1 - 0.000827) - 1) * 100, 6);
    expect(g.GRAM_ALTIN.aciklama).toBe("x");
    expect(yeni.hisseler[0]).toMatchObject({ sembol: "THYAO", fiyat: 315.25, degisim_yuzde: 1.858, canli_zaman: T + 60 });
    expect(yeni.hisseler[1]).toEqual(piyasa.hisseler[1]);
    expect(yeni.canli_zaman).toBe(T + 900);
  });

  it("canlı veri yoksa piyasa aynen kalır", () => {
    expect(piyasayaUygula(piyasa, {})).toEqual(piyasa);
  });

  it("gram altın için ons ya da dolardan biri eksikse eski değer kalır", () => {
    const yeni = piyasayaUygula(piyasa, { "GC=F": canli["GC=F"] });
    expect(yeni.gostergeler[3]).toEqual(piyasa.gostergeler[3]);
  });
});

describe("canlı kaynak ve e-posta girişi", () => {
  it("varsayılan istek X-Requested-With başlığı taşır", async () => {
    const sahte = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("{}", { status: 200 }));
    await canliKaynagi({ simdi: () => 0 }).getir(["THYAO.IS"]);
    expect(sahte.mock.calls[0][1].headers["X-Requested-With"]).toBe("XMLHttpRequest");
    sahte.mockRestore();
  });

  it("oturum bittiyse (401) bk-oturum-bitti olayı yayar, boş döner", async () => {
    const dinleyici = vi.fn();
    addEventListener("bk-oturum-bitti", dinleyici);
    const k = canliKaynagi({ getir: async () => new Response("", { status: 401 }), simdi: () => 0 });
    expect(await k.getir(["THYAO.IS"])).toEqual({});
    expect(dinleyici).toHaveBeenCalled();
    removeEventListener("bk-oturum-bitti", dinleyici);
  });
});
