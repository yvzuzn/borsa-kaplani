import { describe, expect, it, vi } from "vitest";
import { sembolleriBul, tahminKisalt, baglamHazirla, asistanaSor } from "../src/asistan.js";

const LISTE = ["THYAO", "ASELS", "AEFES", "AGHOL", "MAVI", "SASA"];
const ADLAR = { THYAO: "Türk Hava Yolları", ASELS: "Aselsan", AEFES: "Anadolu Efes",
  AGHOL: "Anadolu Grubu Holding", MAVI: "Mavi Giyim", SASA: "Sasa Polyester" };

describe("sembolleriBul", () => {
  it("kodu büyük ya da küçük harfle, ekli hâliyle bulur", () => {
    expect(sembolleriBul("THYAO'yu neden öneriyorsun?", LISTE, ADLAR)).toEqual(["THYAO"]);
    expect(sembolleriBul("thyao ile asels karşılaştır", LISTE, ADLAR)).toEqual(["THYAO", "ASELS"]);
  });
  it("şirket adıyla bulur, ortak ilk kelimeyle (Anadolu) bulmaz", () => {
    expect(sembolleriBul("Aselsan alınır mı", LISTE, ADLAR)).toEqual(["ASELS"]);
    expect(sembolleriBul("türk hava yolları nasıl", LISTE, ADLAR)).toEqual(["THYAO"]);
    expect(sembolleriBul("anadolu tarafında ne var", LISTE, ADLAR)).toEqual([]);
  });
  it("sıradan kelimeyi (mavi) küçük harfle hisse saymaz, büyük harfle sayar", () => {
    expect(sembolleriBul("mavi kartlar ne demek", LISTE, ADLAR)).toEqual([]);
    expect(sembolleriBul("MAVI nasıl", LISTE, ADLAR)).toEqual(["MAVI"]);
  });
  it("en çok 3 hisse döner", () => {
    expect(sembolleriBul("THYAO ASELS AEFES SASA", LISTE, ADLAR)).toHaveLength(3);
  });
});

describe("tahminKisalt", () => {
  it("ağır alanları atar, bandı 5/10/20. güne indirir", () => {
    const k = tahminKisalt({
      sembol: "THYAO", tarih: "2026-12-09", gecmis: [1, 2], backtest: { satirlar: [] }, coklu_test: {},
      bant: Array.from({ length: 20 }, (_, i) => ({ gun: i + 1, orta: 1, alt: 0, ust: 2, isabet: 80 })),
      sinyal: { kisa_gorunum: "Olumlu" }, mum: { formasyonlar: ["Çekiç"], not: "uzun not" },
    });
    expect(k.gecmis).toBeUndefined();
    expect(k.backtest).toBeUndefined();
    expect(k.bant.map((b) => b.gun)).toEqual([5, 10, 20]);
    expect(k.sinyal.kisa_gorunum).toBe("Olumlu");
    expect(k.mum).toEqual({ formasyonlar: ["Çekiç"] });
  });
});

describe("baglamHazirla", () => {
  const ozet = {
    THYAO: { fiyat: 300, degisim_yuzde: 1.2, beklenen: { yuzde: 0.4, ihtimal_5: 62 } },
    ASELS: { fiyat: 100, degisim_yuzde: -1, beklenen: { yuzde: -0.2, ihtimal_5: 40 } },
  };
  const v = {
    ozetGetir: vi.fn(async () => ozet),
    tahminGetir: vi.fn(async (s) => ({ sembol: s, gecmis: [1] })),
    gelismeGetir: vi.fn(async () => ({ onemli: [{ baslik: "Yeni uçak", ton: "olumlu", zaman: "2026-12-08T10:00", kaynak: "AA", baglanti: "x" }] })),
  };

  it("sorulan hissenin fiyat, tahmin ve haberini koyar", async () => {
    const b = await baglamHazirla({ sembolleri: ["THYAO"], v });
    expect(b.hisseler.THYAO.fiyat_ozeti.fiyat).toBe(300);
    expect(b.hisseler.THYAO.tahmin.gecmis).toBeUndefined();
    expect(b.hisseler.THYAO.son_haberler[0]).toEqual({ baslik: "Yeni uçak", ton: "olumlu", tarih: "2026-12-08", kaynak: "AA" });
  });

  it("hisse sorulmadıysa yükselme ihtimaline göre sıralı listeyi koyar", async () => {
    const b = await baglamHazirla({ sembolleri: [], v });
    expect(b.hisseler).toBeUndefined();
    expect(b.yukselme_ihtimali_en_yuksek[0].sembol).toBe("THYAO");
    expect(b.yukselme_ihtimali_en_dusuk[0].sembol).toBe("ASELS");
  });

  it("portföy varsa elde kalan pozisyonları ve kâr/zararı ekler", async () => {
    const portfoyGetir = async () => [
      { id: 1, tur: "alis", sembol: "THYAO", adet: 10, fiyat: 250, tarih: "2026-11-01" },
    ];
    const b = await baglamHazirla({ sembolleri: [], v, portfoyGetir });
    expect(b.portfoy).toEqual([{ sembol: "THYAO", adet: 10, ortalama_maliyet: 250, son_fiyat: 300, kz_yuzde: 20 }]);
  });

  it("bir hissenin verisi alınamazsa diğerlerini yine verir", async () => {
    const v2 = { ...v, tahminGetir: vi.fn(async () => { throw new Error("yok"); }) };
    const b = await baglamHazirla({ sembolleri: ["THYAO"], v: v2 });
    expect(b.hisseler.THYAO.tahmin).toBeNull();
    expect(b.hisseler.THYAO.fiyat_ozeti.fiyat).toBe(300);
  });
});

describe("asistanaSor", () => {
  it("API'ye gönderir, cevabı döndürür", async () => {
    const f = vi.fn(async () => new Response(JSON.stringify({ cevap: "ok" }), { status: 200 }));
    expect(await asistanaSor({ soru: "s", baglam: {}, gecmis: [] }, f)).toBe("ok");
    expect(f.mock.calls[0][0]).toBe("./api/asistan");
    expect(JSON.parse(f.mock.calls[0][1].body).soru).toBe("s");
  });
  it("hata mesajını Türkçe iletir", async () => {
    const f = async () => new Response(JSON.stringify({ hata: "Bugünkü günlük ücretsiz soru hakkı doldu." }), { status: 429 });
    await expect(asistanaSor({ soru: "s" }, f)).rejects.toThrow(/günlük ücretsiz/);
    const kopuk = async () => { throw new TypeError("Failed to fetch"); };
    await expect(asistanaSor({ soru: "s" }, kopuk)).rejects.toThrow(/İnternet/);
  });
});
