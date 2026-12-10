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

describe("Piyasa ekranı: beklenen değişim sütunu", () => {
  const OZET = {
    THYAO: { fiyat: 330, beklenen: { tarih: "2026-12-10", yuzde: 0.83, guvenilir: false } },
    GARAN: { fiyat: 120, beklenen: { tarih: "2026-12-10", yuzde: -0.4, guvenilir: true } },
  };
  async function kurOzetli(ozetGetir = vi.fn(async () => OZET)) {
    document.body.innerHTML = '<section id="p"></section>';
    const kok = document.getElementById("p");
    await piyasaEkraniKur(kok, { piyasaGetir: async () => VERI, ozetGetir, hisseAc: vi.fn() });
    return kok;
  }
  const hucre = (kok, s) => kok.querySelector(`[data-alan="liste"] tr[data-sembol="${s}"] td.beklenen`)?.textContent.trim();

  it("her hissede yarın için beklenen yüzdeyi gösterir, güven etiketi yazmaz", async () => {
    const kok = await kurOzetli();
    const basliklar = [...kok.querySelectorAll(".piyasa-liste thead th")].map((t) => t.textContent.trim());
    expect(basliklar).toEqual(["Hisse", "Fiyat", "Günlük", "Beklenen"]);
    expect(hucre(kok, "THYAO")).toMatch(/^\+%0,8/);
    expect(hucre(kok, "THYAO")).toBe("+%0,8");
    expect(hucre(kok, "GARAN")).not.toMatch(/güven|tuttu/i);
    expect(hucre(kok, "ASELS")).toBe("–");
  });

  it("özet alınamazsa liste yine çizilir, sütunda tire olur", async () => {
    const kok = await kurOzetli(vi.fn(async () => { throw new Error("yok"); }));
    expect(hucre(kok, "THYAO")).toBe("–");
    expect(kok.querySelectorAll('[data-alan="liste"] tr')).toHaveLength(3);
  });

  it("beklenene göre sıralanabilir (çoktan aza, verisi olmayan sonda)", async () => {
    const kok = await kurOzetli();
    const s = kok.querySelector("#piyasa-sirala");
    s.value = "beklenen";
    s.dispatchEvent(new Event("change"));
    const sira = [...kok.querySelectorAll('[data-alan="liste"] tr')].map((t) => t.dataset.sembol);
    expect(sira).toEqual(["THYAO", "GARAN", "ASELS"]);
  });
});

describe("Piyasa ekranı: anlık fiyat", () => {
  it("canlı fiyat geldiyse son işlem saatini ve gecikmeyi yazar", async () => {
    const { kok } = await kur(vi.fn(async () => ({ ...VERI, canli_zaman: 1796903160 })));
    expect(kok.querySelector('[data-alan="zaman"]').textContent).toBe("Anlık · son işlem 10 Ara 2026, 14:46 · Yahoo Finance, ~15 dk gecikmeli");
  });

  it("ana ekranda performans karnesi kartı: dürüst boş durum ve ayrıntıya bağlantı", async () => {
    document.body.innerHTML = '<section id="p"></section>';
    const kok = document.getElementById("p");
    const karne = { arsiv: { gun: 1, tahmin: 480 }, ufuklar: { 1: { toplam: { n: 0 }, gunluk: [], ilk_sonuc: "2026-12-11" } } };
    await piyasaEkraniKur(kok, { piyasaGetir: async () => VERI, hisseAc: vi.fn(), karneGetir: async () => karne });
    const kart = kok.querySelector('[data-alan="karne"]');
    expect(kart.getAttribute("href")).toBe("#/performans");
    expect(kart.textContent).toContain("Performans");
    expect(kart.textContent).toContain("11 Ara 2026");
  });

  it("karne sonuçları varsa kartta son gün, son hafta ve tümü", async () => {
    document.body.innerHTML = '<section id="p"></section>';
    const kok = document.getElementById("p");
    const d = (donem, yon) => ({ donem, n: 400, yon_n: 300, yon_isabet: yon, hep_yukari: 50 });
    const karne = { arsiv: { gun: 6, tahmin: 2900 }, ufuklar: { 1: { toplam: d("", 56), gunluk: [d("2026-12-17", 61)],
      haftalik: [d("2026-12-14", 58)] } } };
    await piyasaEkraniKur(kok, { piyasaGetir: async () => VERI, hisseAc: vi.fn(), karneGetir: async () => karne });
    const metin = kok.querySelector('[data-alan="karne"]').textContent;
    expect(metin).toContain("%61");
    expect(metin).toContain("%58");
    expect(metin).toContain("%56");
  });
});

