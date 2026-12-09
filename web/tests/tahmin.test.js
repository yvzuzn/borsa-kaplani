import { describe, expect, it } from "vitest";
import { bantGunu, beklenenMetni, ozellikAdi, tahminGrafigiSvg, yonMetni, UFUK_SECENEKLERI } from "../src/tahmin.js";

const bant = Array.from({ length: 20 }, (_, i) => ({
  gun: i + 1, tarih: `2026-12-${String(10 + i).padStart(2, "0")}`,
  orta: 100, alt: 100 - (i + 1), ust: 100 + (i + 1),
}));
const gecmis = Array.from({ length: 60 }, (_, i) => ({ tarih: `g${i}`, kapanis: 90 + i / 6 }));

describe("yonMetni", () => {
  it("yüzde doğrulandıysa olasılığı yüzdeye çevirir", () => {
    expect(yonMetni({ olasilik: 0.58, ufuk: 5, olasilik_guvenilir: true })).toBe("%58 yükseliş olasılığı (5 iş günü sonra)");
    expect(yonMetni({ olasilik: 0.19, ufuk: 5, olasilik_guvenilir: true })).toBe("%19 yükseliş olasılığı (5 iş günü sonra)");
  });

  it("yüzde doğrulanmadıysa (ya da bilgi yoksa) yalnız yönü yazar, yüzde göstermez", () => {
    expect(yonMetni({ olasilik: 0.58, ufuk: 5, olasilik_guvenilir: false })).toBe("Yön: yükseliş (5 iş günü sonra)");
    expect(yonMetni({ olasilik: 0.19, ufuk: 5 })).toBe("Yön: düşüş (5 iş günü sonra)");
    expect(yonMetni({ olasilik: 0.5, ufuk: 1 })).toBe("Yön: belirsiz (1 iş günü sonra)");
  });
});

describe("bantGunu", () => {
  it("istenen günün bandını verir", () => {
    expect(bantGunu(bant, 10)).toMatchObject({ gun: 10, alt: 90, ust: 110 });
  });
  it("seçenekler 5–20 gün", () => {
    expect(UFUK_SECENEKLERI).toEqual([5, 10, 20]);
  });
});

describe("ozellikAdi", () => {
  it("teknik adları Türkçe okunur hale getirir", () => {
    expect(ozellikAdi("sma200_uzaklik")).toBe("200 günlük ortalamaya uzaklık");
    expect(ozellikAdi("bilinmeyen")).toBe("bilinmeyen");
  });
});

describe("tahminGrafigiSvg", () => {
  it("geçmiş çizgisi, bant alanı ve orta çizgi çizer", () => {
    const svg = tahminGrafigiSvg(gecmis, bant, 20);
    const kap = document.createElement("div");
    kap.innerHTML = svg;
    expect(kap.querySelector("svg")).not.toBeNull();
    expect(kap.querySelector("[data-cizim=gecmis]").getAttribute("points").trim().split(/\s+/)).toHaveLength(60);
    // Bant: 20 üst + 20 alt + başlangıç noktası (bugünkü kapanış) iki kez
    expect(kap.querySelector("[data-cizim=bant]").getAttribute("points").trim().split(/\s+/)).toHaveLength(42);
    expect(kap.querySelector("[data-cizim=orta]")).not.toBeNull();
    expect(kap.querySelector("svg").getAttribute("role")).toBe("img");
  });

  it("seçilen gün kadar bant çizer", () => {
    const kap = document.createElement("div");
    kap.innerHTML = tahminGrafigiSvg(gecmis, bant, 5);
    expect(kap.querySelector("[data-cizim=bant]").getAttribute("points").trim().split(/\s+/)).toHaveLength(12);
  });

  it("bant grafiğin içinde kalır (y koordinatları sınırlar içinde)", () => {
    const kap = document.createElement("div");
    kap.innerHTML = tahminGrafigiSvg(gecmis, bant, 20);
    const ys = kap.querySelector("[data-cizim=bant]").getAttribute("points").trim().split(/\s+/)
      .map((p) => Number(p.split(",")[1]));
    const yukseklik = Number(kap.querySelector("svg").getAttribute("viewBox").split(" ")[3]);
    expect(Math.min(...ys)).toBeGreaterThanOrEqual(0);
    expect(Math.max(...ys)).toBeLessThanOrEqual(yukseklik);
  });
});

describe("eksik veride yanıltmaz (denetim #28)", () => {
  it("olasılık yoksa %0 yazmaz", () => {
    expect(yonMetni({ olasilik: null, ufuk: 5 })).toBe("Olasılık hesaplanamadı (5 iş günü sonra)");
  });

  it("istenen gün bantta yoksa başka günü o günmüş gibi vermez", () => {
    expect(bantGunu([{ gun: 1, alt: 1, ust: 2 }], 10)).toBeNull();
  });

  it("boş kapanış grafiğin ölçeğini bozmaz", () => {
    const gecmis = [{ kapanis: 100 }, { kapanis: null }, { kapanis: 102 }];
    const bant = [{ gun: 1, orta: 102, alt: 101, ust: 103 }];
    const svg = tahminGrafigiSvg(gecmis, bant, 1);
    expect(svg).not.toContain("NaN");
  });
});

describe("beklenenMetni", () => {
  const g = {
    ufuk: 1, tarih: "2026-12-10", yuzde: 0.83, alt_yuzde: -2.11, ust_yuzde: 3.42, alt: 293.6, ust: 310.3,
    yon_dogrulugu: 50.8, taban: 51.2, mae: 1.42, mae_referans: 1.41, ornek: 480,
    aralik_isabeti: 79.5, aralik_ornek: 480, aralik_guvenilir: true,
    guvenilir: false, etiket: "Güvenilmez — yazı-turadan iyi değil", neden: "Son 2 yılda ...",
  };

  it("sayıyı büyük ve net yazar, aralığı ve etiketi ekler", () => {
    const m = beklenenMetni(g);
    expect(m.baslik).toBe("Yarın (10 Ara 2026)");
    expect(m.sayi).toBe("+%0,8");
    expect(m.aralik).toBe("%80 ihtimalle -%2,1 ile +%3,4 arası (293,60 TL – 310,30 TL)");
    expect(m.etiket).toBe("Güvenilmez — yazı-turadan iyi değil");
    expect(m.guven).toBe("dusuk");
    expect(m.isabet).toBe("Geçmişte yönü %51 tuttu, ortalama hata 1,42 puan.");
  });

  it("5 gün için başlık ve güvenilir etiket", () => {
    const m = beklenenMetni({ ...g, ufuk: 5, tarih: "2026-12-16", guvenilir: true, etiket: "Geçmişte tuttu" });
    expect(m.baslik).toBe("5 iş günü sonra (16 Ara 2026)");
    expect(m.guven).toBe("yuksek");
  });

  it("aralık geçmişte tutmadıysa bunu söyler", () => {
    const m = beklenenMetni({ ...g, aralik_guvenilir: false, aralik_isabeti: 70.1 });
    expect(m.aralikNotu).toContain("güvenme");
    expect(m.aralikNotu).toContain("%70");
  });
});
