import { describe, expect, it } from "vitest";
import { goreliKartiHtml, gunlukHtml, hatalarHtml, ogrenmeKartiHtml } from "../src/ogrenme.js";

const U = {
  devrede: true, neden: "Görmediği 240 günde ihtimal skoru %1,2 iyileşti (p = 0,0031), iki yarıda da.",
  agirlik: 0.4, duzeltilen: 312, ort_degisim: 3.4,
  test: { bas: "2025-01-02", son: "2026-12-04", gun: 240, n: 96000, brier_ham: 0.2481, brier_karma: 0.2452,
    iyilesme: 1.2, p: 0.0031, esik: 0.025, isabet_ham: 52.1, kararli_ham: 40000, isabet_karma: 54.3, kararli_karma: 38000 },
  egitim: { ornek: 230000, hisse: 480, bas: "2024-12-02", son: "2026-12-04" },
  onemler: [{ ad: "Sektör", pay: 31.2 }, { ad: "Piyasanın son 20 günü", pay: 22 }],
  hatalar: { n: 40000, isabet: 52.1, boyutlar: [
    { ad: "Söylediğimiz", gruplar: [{ ad: "Yükselecek dediklerimiz", n: 9000, gun: 240, isabet: 48, fark: -4, anlamli: true, isabet_duzeltilmis: 53 }] },
    { ad: "Sektör", gruplar: [{ ad: "Finans", n: 3000, gun: 240, isabet: 51, fark: -1, anlamli: false, isabet_duzeltilmis: 52 }] }] },
};

describe("Hatalardan öğrenme kartı", () => {
  it("devredeyken karışım oranını, testi, eğitimi ve neye baktığını gösterir", () => {
    const h = ogrenmeKartiHtml(U, { gun: 25, n: 9000, brier_ham: 0.25, brier_yeni: 0.248, isabet_ham: 51, isabet_yeni: 53 }, 5);
    expect(h).toContain("Devrede");
    expect(h).toContain("%60 / %40");
    expect(h).toContain("0,248 → 0,245");
    expect(h).toContain("%52 → %54");
    expect(h).toContain("230.000 tahmin");
    expect(h).toContain("eski veri atılmaz");
    expect(h).toContain("312 hisse");
    expect(h).toContain("Canlıda");
    expect(h).toContain("Sektör");
  });

  it("devrede değilken nedenini dürüstçe yazar, düzeltilen sayısı yok", () => {
    const h = ogrenmeKartiHtml({ ...U, devrede: false, neden: "Fark şans olabilir (p = 0,2)." }, null, 1);
    expect(h).toContain("Devrede değil");
    expect(h).toContain("Fark şans olabilir");
    expect(h).not.toContain("Bu akşam düzeltilen");
  });
});

describe("Nerede yanıldı?", () => {
  it("anlamlı zayıf durumu işaretler, düzeltilince isabeti gösterir", () => {
    const h = hatalarHtml(U.hatalar);
    expect(h).toContain("anlamlı zayıf");
    expect(h).toContain("Düzeltilince");
    expect(h).toContain("%53");
    expect(h.match(/anlamlı zayıf/g).length).toBe(1); // Finans farkı anlamlı değil
  });

  it("canlı veri yokken boş durum", () => {
    expect(hatalarHtml({ n: 0, boyutlar: [] }, "canli")).toContain("henüz");
  });
});

describe("Ayar günlüğü", () => {
  const G = [
    { tarih: "2026-12-10", ufuk: 5, olay: "ilk", devrede: false, neden: "Fark şans olabilir.", agirlik: null },
    { tarih: "2026-12-11", ufuk: 5, olay: "devreye girdi", devrede: true, neden: "Geçti.", agirlik: 0.3 },
    { tarih: "2026-12-12", ufuk: 5, olay: "aynı", devrede: true, neden: "Geçti.", agirlik: 0.3 },
    { tarih: "2026-12-15", ufuk: 5, olay: "aynı", devrede: true, neden: "Geçti.", agirlik: 0.3 },
    { tarih: "2026-12-15", ufuk: 1, olay: "ilk", devrede: false, neden: "x", agirlik: null },
  ];
  it("değişiklikleri ve son kaydı yeniden eskiye sıralar", () => {
    document.body.innerHTML = `<ol>${gunlukHtml(G, 5)}</ol>`;
    const olaylar = [...document.querySelectorAll("li[data-olay]")].map((l) => l.dataset.olay);
    expect(olaylar).toEqual(["aynı", "devreye girdi", "ilk"]);
    expect(document.body.textContent).toContain("Devreye girdi");
    expect(document.body.textContent).toContain("%70 / %30");
    expect(document.body.textContent).toContain("2 akşam değişiklik olmadan");
  });
});

describe("Kalibrasyon ve piyasadan iyi gidecekler", () => {
  it("kalibrasyon devredeyken karışım yerine yöntemi ve denenen yolları gösterir", () => {
    const u = { ...U, yontem: "kalibrasyon",
      neden: "Kalibrasyon ile görmediği 406 günde ihtimal skoru %2,0 iyileşti (p = 0,0000), iki yarıda da.",
      test: { ...U.test, brier_taban: 0.2484 },
      adaylar: { duzeltme: { gecti: false, brier_ham: 0.2537, brier_karma: 0.2538 },
                 kalibrasyon: { gecti: true, brier_ham: 0.2537, brier_karma: 0.2487 } } };
    const h = ogrenmeKartiHtml(u, null, 1);
    expect(h).not.toContain("%60 / %40");
    expect(h).toContain("Kalibrasyon");
    expect(h).toContain("Düzeltme modeli");
    expect(h).toContain("0,254 → 0,254");
    expect(h).toContain("Hep aynı oranı söylese");
  });

  it("göreli kart: test sonucu, ilk 10 listesi, canlı karne", () => {
    const g = { devrede: true, neden: "Görmediği 446 günde ilk 10 ...",
      test: { gun: 446, bas: "2025-03-03", son: "2026-12-11", fazla: 0.711, ilk: 0.55, hepsi: -0.16, isabet: 62.7, arti: 53.2, p: 0.00001, esik: 0.025 },
      liste: [{ sembol: "BIGEN", ihtimal: 66.8 }, { sembol: "ANELE", ihtimal: 66.6 }],
      egitim: { ornek: 190000, hisse: 449 }, onemler: [{ ad: "1 yıllık zirveye uzaklık", pay: 16 }] };
    const h = goreliKartiHtml(g, { gun: 22, ilk: 0.4, hepsi: 0.1, fazla: 0.3, isabet: 58 }, 1);
    expect(h).toContain("Devrede");
    expect(h).toContain("446 gün");
    expect(h).toContain("%0,71");
    expect(h).toContain("%63");
    expect(h).toContain("BIGEN");
    expect(h).toContain("Canlıda");
    expect(h).toContain("1 yıllık zirveye uzaklık");
    expect(goreliKartiHtml(null, null, 1)).toBe("");
  });

  it("devrede değilse listeyi göstermez, nedenini yazar", () => {
    const h = goreliKartiHtml({ devrede: false, neden: "Fark şans olabilir.", test: { gun: 100 }, liste: [] }, null, 5);
    expect(h).toContain("Devrede değil");
    expect(h).toContain("Fark şans olabilir.");
  });
});
