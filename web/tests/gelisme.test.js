import { describe, expect, it } from "vitest";
import { gelismeKartiHtml } from "../src/gelisme.js";
import { tahminEkraniKur } from "../src/ekranlar/tahmin.js";

export function sahteGelisme(ek = {}) {
  return {
    sembol: "THYAO", tarih: "2026-12-09", gun: 30,
    kaynak: "Google Haberler akışı (yalnız bilinen finans ve haber yayınları)",
    onemli: [
      { baslik: "THY'nin yolcu sayısı <b>azaldı</b>", zaman: "2026-12-08T18:30+03:00", kaynak: "Ekonomim",
        kaynak_adresi: "https://www.ekonomim.com", baglanti: "https://news.google.com/rss/articles/A1?oc=5",
        ton: "olumsuz", neden: ["azaldı"] },
      { baslik: "THY sözleşme imzaladı", zaman: "2026-12-07T12:00+03:00", kaynak: "Anadolu Ajansı",
        kaynak_adresi: "https://www.aa.com.tr", baglanti: "javascript:alert(1)",
        ton: "olumlu", neden: ["sözleşme imzaladı"] },
    ],
    diger: [
      { baslik: "Trafik sonuçları değerlendirmesi", zaman: "2026-12-09T10:22+03:00", kaynak: "Bigpara (Hürriyet)",
        kaynak_adresi: "https://bigpara.hurriyet.com.tr", baglanti: "https://news.google.com/rss/articles/A3",
        ton: "notr", neden: [] },
    ],
    dogrulama: { ornek: 36, guvenilir: false, neden: "Etiket gerçek haber başlıklarında ölçülmedi." },
    not: "Haberin fiyata etkisi ölçülmedi.",
    uyari: "Bu bir yatırım tavsiyesi değildir.",
    ...ek,
  };
}

function dom(html) {
  const d = document.createElement("div");
  d.innerHTML = html;
  return d;
}

describe("gelismeKartiHtml", () => {
  it("önemli haberleri başlık, tarih, kaynak ve olumlu/olumsuz etiketiyle gösterir", () => {
    const d = dom(gelismeKartiHtml(sahteGelisme()));
    const ogeler = d.querySelectorAll(".gelismeler.onemli > li");
    expect(ogeler).toHaveLength(2);
    expect(ogeler[0].dataset.ton).toBe("dusus");
    expect(ogeler[0].querySelector(".rozet").textContent).toContain("Olumsuz");
    expect(ogeler[0].textContent).toContain("8 Ara");
    expect(ogeler[0].textContent).toContain("Ekonomim");
    expect(ogeler[0].textContent).toContain("azaldı");
    expect(ogeler[1].dataset.ton).toBe("yukselis");
  });

  it("başlık HTML olarak işlenmez, yalnız güvenli bağlantı verilir", () => {
    const d = dom(gelismeKartiHtml(sahteGelisme()));
    expect(d.querySelector(".gelismeler b")).toBeNull();
    const baglar = [...d.querySelectorAll(".gelismeler.onemli a")].map((a) => a.getAttribute("href"));
    expect(baglar).toEqual(["https://news.google.com/rss/articles/A1?oc=5"]);
    expect(d.querySelector(".gelismeler.onemli a").getAttribute("rel")).toContain("noopener");
  });

  it("etiketin otomatik olduğunu ve ölçümünü sade notta yazar, güvenme uyarısı yok", () => {
    const d = dom(gelismeKartiHtml(sahteGelisme()));
    expect(d.textContent).toContain("otomatik");
    expect(d.textContent).toContain("ölçülmedi");
    expect(d.textContent).not.toMatch(/güvenme|güvenilmez/i);
  });

  it("etiketsiz haberler ayrı, kapalı bir bölümde", () => {
    const d = dom(gelismeKartiHtml(sahteGelisme()));
    expect(d.querySelector("details").textContent).toContain("Trafik sonuçları");
  });

  it("önemli haber yoksa uydurmaz, yok der", () => {
    const d = dom(gelismeKartiHtml(sahteGelisme({ onemli: [], diger: [] })));
    expect(d.textContent).toContain("bulunamadı");
    expect(d.querySelector("details")).toBeNull();
  });
});

function tahminVerisi() {
  return {
    sembol: "THYAO", tarih: "2026-12-09", son_kapanis: 300,
    model: { ad: "Referans", not: "" },
    bant: [{ gun: 5, tarih: "2026-12-16", orta: 300, alt: 290, ust: 310 }],
    gecmis: [{ tarih: "t0", kapanis: 300 }],
    yon: { ufuk: 5, olasilik: 0.5, anlamli: false, hukum: "", onemli_ozellikler: [] },
    backtest: { donem: ["2024-12-10", "2026-12-09"], gun_sayisi: 1, satirlar: [] },
    sinyal: { kisa_puan: 0, kisa_gorunum: "Nötr", uzun_puan: 0, uzun_gorunum: "Nötr", gerekceler: [] },
    mum: { formasyonlar: [], not: "" },
  };
}

async function kur(gelismeGetir) {
  const kok = document.createElement("section");
  const ekran = await tahminEkraniKur(kok, {
    listeGetir: async () => ["THYAO"], tahminGetir: async () => tahminVerisi(), gelismeGetir,
    depo: { oku: () => null, yaz() {} }, sembol: "THYAO",
  });
  await new Promise((r) => setTimeout(r, 0));
  return { kok, ekran };
}

describe("Tahmin ekranında gelişmeler", () => {
  it("seçili hissenin haber kartı görünür", async () => {
    const istenen = [];
    const { kok } = await kur(async (s) => { istenen.push(s); return sahteGelisme(); });
    const kart = kok.querySelector('[data-alan="gelisme"]');
    expect(istenen).toEqual(["THYAO"]);
    expect(kart.hidden).toBe(false);
    expect(kart.textContent).toContain("Son önemli gelişmeler");
  });

  it("haber dosyası yoksa ya da alınamazsa kart gizli, tahmin yine görünür", async () => {
    for (const getir of [async () => null, async () => { throw new Error("ağ"); }]) {
      const { kok } = await kur(getir);
      expect(kok.querySelector('[data-alan="gelisme"]').hidden).toBe(true);
      expect(kok.querySelector('[data-alan="govde"]').hidden).toBe(false);
    }
  });

  it("gelismeGetir verilmezse ekran eskisi gibi çalışır", async () => {
    const { kok } = await kur(undefined);
    expect(kok.querySelector('[data-alan="gelisme"]').hidden).toBe(true);
  });
});
