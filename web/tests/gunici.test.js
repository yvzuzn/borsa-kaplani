import { describe, expect, it, vi } from "vitest";
import { gunIciKaynagi, gunIciSeriye, GUN_ICI_ARALIKLARI, IST_FARK_SN } from "../src/gunici.js";

describe("gün içi veri istemcisi", () => {
  it("/api/gunici'yi sembol, aralık ve mumla çağırır", async () => {
    const getir = vi.fn(async () => new Response(JSON.stringify({ mumlar: [], mum_dk: 5 }), { status: 200 }));
    const v = await gunIciKaynagi({ getir }).getir("THYAO", "1G", 5);
    expect(getir.mock.calls[0][0]).toBe("./api/gunici?s=THYAO&aralik=1G&mum=5");
    expect(v.mum_dk).toBe(5);
  });

  it("sunucu hata verirse mesajlı hata fırlatır", async () => {
    const getir = async () => new Response(JSON.stringify({ hata: "Yahoo vermedi." }), { status: 502 });
    await expect(gunIciKaynagi({ getir }).getir("THYAO", "1G", 5)).rejects.toThrow("Yahoo vermedi.");
    const agYok = async () => { throw new TypeError("Failed to fetch"); };
    await expect(gunIciKaynagi({ getir: agYok }).getir("THYAO", "1G", 5)).rejects.toThrow(/alınamadı/);
  });

  it("1G ve 5G aralıkları ve seçilebilen mumlar API ile aynı", async () => {
    const { ARALIK_AYARI } = await import("../functions/api/gunici.js");
    for (const a of GUN_ICI_ARALIKLARI) expect(a.mumlar).toEqual(ARALIK_AYARI[a.kod].mumlar);
  });
});

describe("gunIciSeriye", () => {
  it("zamanı İstanbul saatine kaydırır (grafik ekseni UTC yazar), hacmi ayırır", () => {
    const s = gunIciSeriye([{ t: 1796886000, a: 310, y: 312.25, d: 309.75, k: 311.25, h: 1162167 }, { t: 1796886300, a: 1, y: 1, d: 1, k: 1, h: null }]);
    expect(s.mumlar[0]).toEqual({ time: 1796886000 + IST_FARK_SN, open: 310, high: 312.25, low: 309.75, close: 311.25 });
    expect(s.hacim[0]).toEqual({ time: 1796886000 + IST_FARK_SN, value: 1162167, yon: 1 });
    // Hacmi bilinmeyen mumda hacim çubuğu yok (0 uydurulmaz).
    expect(s.hacim[1]).toEqual({ time: 1796886300 + IST_FARK_SN });
  });
});
