import { describe, expect, it, vi } from "vitest";
import { piyasaEkraniKur } from "../src/ekranlar/piyasa.js";

const VERI = {
  zaman: "2026-12-09T12:15:00+03:00",
  kaynak: "Yahoo Finance, ~15 dk gecikmeli",
  gostergeler: [
    { kod: "XU100", ad: "BIST 100", deger: 10100, degisim_yuzde: 1, tarih: "2026-12-09" },
    { kod: "USDTRY", ad: "Dolar/TL", deger: 40.4, degisim_yuzde: -0.5, tarih: "2026-12-09" },
    { kod: "GRAM_ALTIN", ad: "Gram altın", deger: 4040, degisim_yuzde: 0.2, tarih: "2026-12-09",
      aciklama: "Ons altın × dolar/TL ÷ 31,1035 ile hesaplandı." },
  ],
  hisseler: [
    { sembol: "THYAO", fiyat: 330, degisim_yuzde: 10, tarih: "2026-12-09" },
    { sembol: "ASELS", fiyat: 95, degisim_yuzde: -5, tarih: "2026-12-09" },
    { sembol: "GARAN", fiyat: 120, degisim_yuzde: 2, tarih: "2026-12-09" },
  ],
  eksik: [],
};

async function kur(getir = vi.fn(async () => VERI)) {
  document.body.innerHTML = '<section id="p"></section>';
  const kok = document.getElementById("p");
  const hisseAc = vi.fn();
  const ekran = await piyasaEkraniKur(kok, { piyasaGetir: getir, hisseAc });
  return { kok, ekran, getir, hisseAc };
}

describe("Piyasa ekranı", () => {
  it("göstergeleri değer ve değişimle, zamanı ve kaynağı gösterir", async () => {
    const { kok } = await kur();
    const kartlar = [...kok.querySelectorAll("[data-gosterge]")];
    expect(kartlar.map((k) => k.dataset.gosterge)).toEqual(["XU100", "USDTRY", "GRAM_ALTIN"]);
    expect(kartlar[0].textContent).toContain("10.100");
    expect(kartlar[0].textContent).toContain("+%1,0");
    expect(kartlar[0].querySelector("[data-ton]").dataset.ton).toBe("yukselis");
    expect(kok.textContent).toContain("9 Ara 2026, 12:15");
    expect(kok.textContent).toContain("15 dk gecikmeli");
    expect(kok.textContent).toContain("31,1035"); // gram altın hesap açıklaması
  });

  it("günün yükselen ve düşenlerini sıralar", async () => {
    const { kok } = await kur();
    const y = [...kok.querySelectorAll('[data-alan="yukselenler"] [data-sembol]')].map((x) => x.dataset.sembol);
    const d = [...kok.querySelectorAll('[data-alan="dusenler"] [data-sembol]')].map((x) => x.dataset.sembol);
    expect(y).toEqual(["THYAO", "GARAN"]);
    expect(d).toEqual(["ASELS"]);
  });

  it("tüm liste aramayla süzülür", async () => {
    const { kok } = await kur();
    const satirlar = () => [...kok.querySelectorAll('[data-alan="liste"] tr[data-sembol]')].map((x) => x.dataset.sembol);
    expect(satirlar()).toEqual(["THYAO", "GARAN", "ASELS"]);
    const kutu = kok.querySelector('input[type="search"]');
    kutu.value = "gar";
    kutu.dispatchEvent(new Event("input"));
    expect(satirlar()).toEqual(["GARAN"]);
  });

  it("hisseye dokununca grafik ekranını açar", async () => {
    const { kok, hisseAc } = await kur();
    kok.querySelector('[data-alan="liste"] tr[data-sembol="GARAN"] td').click();
    expect(hisseAc).toHaveBeenCalledWith("GARAN");
  });

  it("veri henüz yoksa açıklayıcı mesaj, sayı uydurmaz", async () => {
    const { kok } = await kur(vi.fn(async () => null));
    expect(kok.querySelector('[data-alan="mesaj"]').hidden).toBe(false);
    expect(kok.querySelector('[data-alan="mesaj"]').textContent).toContain("henüz");
    expect(kok.querySelectorAll("[data-gosterge]").length).toBe(0);
  });

  it("hata mesajı gösterir, yenile tekrar dener", async () => {
    const getir = vi.fn().mockRejectedValueOnce(new Error("Veri alınamadı.")).mockResolvedValue(VERI);
    const { kok, ekran } = await kur(getir);
    expect(kok.querySelector('[data-alan="mesaj"]').textContent).toContain("Veri alınamadı");
    await ekran.yenile();
    expect(kok.querySelector('[data-alan="mesaj"]').hidden).toBe(true);
    expect(kok.querySelectorAll("[data-gosterge]").length).toBe(3);
  });

  it("sembol adları HTML olarak yorumlanmaz", async () => {
    const kotu = { ...VERI, hisseler: [{ sembol: "<b>X</b>", fiyat: 1, degisim_yuzde: 1, tarih: "2026-12-09" }] };
    const { kok } = await kur(vi.fn(async () => kotu));
    expect(kok.querySelector('[data-alan="liste"] b')).toBeNull();
  });
});
