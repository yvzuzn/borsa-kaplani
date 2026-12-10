import { describe, expect, it } from "vitest";
import { analizKartiHtml, mumKartiHtml, mumKataloguHtml, puanTonu } from "../src/mum.js";

const analiz = {
  etkenler: [
    { ad: "Yön modeli (5 iş günü)", puan: 6.0, oran: 60, ornek: 40, dayanak: "40 günde %60 yükseldi." },
    { ad: "Mum grafiği (5 iş günü)", puan: 4.2, oran: 42, ornek: 300, dayanak: "Kayan yıldız işe yaradı." },
  ],
  ortalama: 5.1,
  ortalama_not: "Her puan = 10 × geçmişte ...",
  nedenler: [
    { baslik: "Modeller", metin: "Yön modeli GEÇEMEDİ." },
    { baslik: "Mum grafiği yorumu", metin: "Son mumda <Kayan Yıldız> oluştu." },
  ],
};

function kap(html) {
  const d = document.createElement("div");
  d.innerHTML = html;
  return d;
}

describe("Analiz özeti kartı", () => {
  it("her etkeni 10 üzerinden puanı ve dayanağıyla yazar, ortalamayı gösterir", () => {
    const d = kap(analizKartiHtml(analiz));
    const satirlar = d.querySelectorAll("[data-etken]");
    expect(satirlar).toHaveLength(2);
    expect(satirlar[0].textContent).toContain("6,0 / 10");
    expect(satirlar[0].textContent).toContain("40 günde %60 yükseldi.");
    expect(d.querySelector("[data-alan='analiz-ortalama']").textContent).toContain("5,1 / 10");
  });

  it("'Neden bu şekilde?' altında mum grafiği yorumu ayrı başlık, metin kaçırılır", () => {
    const d = kap(analizKartiHtml(analiz));
    expect(d.textContent).toContain("Neden bu şekilde?");
    const basliklar = [...d.querySelectorAll("h4")].map((h) => h.textContent);
    expect(basliklar).toContain("Mum grafiği yorumu");
    expect(d.innerHTML).toContain("&lt;Kayan Yıldız&gt;");
  });

  it("puan tonu: 5,5 ve üstü yükseliş, 4,5 ve altı düşüş", () => {
    expect(puanTonu(6)).toBe("yukselis");
    expect(puanTonu(4.2)).toBe("dusus");
    expect(puanTonu(5)).toBe("notr");
  });

  it("analiz yoksa boş", () => {
    expect(analizKartiHtml(null)).toBe("");
  });
});

describe("Mum kartı", () => {
  const mum = {
    formasyonlar: ["Kayan Yıldız (Shooting Star)"],
    detay: [{ kod: "kayan_yildiz", ad: "Kayan Yıldız (Shooting Star)", yon: -1, sinyal: "Düşüş dönüşü",
      yapi: "Ters çekiçle aynı şekil.", yorum: "Satış baskısı başladı.", olay: 812, yukselis: 47.3,
      sonuc: "İşe yarıyor" }],
    puan: { puan: 4.6, dayanak: "Doğrulama döneminde %46 yükseldi." },
    not: "Formasyonlar 500 BIST hissesinde test edildi.",
  };

  it("formasyonun yapısını, yorumunu ve BIST geçmişini yazar", () => {
    const d = kap(mumKartiHtml(mum));
    expect(d.textContent).toContain("Kayan Yıldız (Shooting Star)");
    expect(d.textContent).toContain("Düşüş dönüşü");
    expect(d.textContent).toContain("Ters çekiçle aynı şekil.");
    expect(d.textContent).toContain("812 kez");
    expect(d.textContent).toContain("%47,3");
    expect(d.textContent).toContain("İşe yarıyor");
    expect(d.textContent).toContain("4,6 / 10");
  });

  it("formasyon yoksa söyler; eski dosyada yalnız adlar", () => {
    expect(kap(mumKartiHtml({ formasyonlar: [], detay: [], not: "" })).textContent)
      .toContain("tanımlı formasyon yok");
    expect(kap(mumKartiHtml({ formasyonlar: ["Çekiç"], not: "eski" })).textContent).toContain("Çekiç");
  });
});

describe("Tüm mum formasyonları listesi", () => {
  const katalog = {
    aciklama: "Her formasyon BIST'te arandı.",
    gruplar: { tekli: "Tekli mum formasyonları", ikili: "İkili mum formasyonları" },
    hisse_sayisi: 500, ufuk: 5, baz_yukselis: 50.8, donem: ["2021-12-10", "2026-12-10"],
    formasyonlar: [
      { kod: "cekic", ad: "Çekiç (Hammer)", grup: "tekli", yon: 1, sinyal: "Yükseliş dönüşü",
        yapi: "Küçük gövde.", yorum: "Alıcılar geri aldı.", olay: 900, yukselis: 52.1, sonuc: "İşe yaramıyor" },
      { kod: "yutan_boga", ad: "Boğa Yutan", grup: "ikili", yon: 1, sinyal: "Güçlü yükseliş dönüşü",
        yapi: "Yutar.", yorum: "Kontrol alıcıda.", olay: 0, yukselis: null, sonuc: "Yetersiz örnek" },
    ],
  };

  it("gruplar başlık, her formasyon açılır satır; geçmiş sayıları ve sonuç", () => {
    const d = kap(mumKataloguHtml(katalog));
    expect([...d.querySelectorAll("h4")].map((h) => h.textContent)).toEqual(
      ["Tekli mum formasyonları", "İkili mum formasyonları"]);
    const satirlar = d.querySelectorAll("details[data-kod]");
    expect(satirlar).toHaveLength(2);
    expect(satirlar[0].textContent).toContain("900 kez");
    expect(satirlar[0].textContent).toContain("İşe yaramıyor");
    expect(satirlar[1].textContent).toContain("Yetersiz örnek");
    expect(d.textContent).toContain("500 hisse");
  });

  it("katalog yoksa mesaj", () => {
    expect(kap(mumKataloguHtml(null)).textContent).toContain("henüz");
  });
});
