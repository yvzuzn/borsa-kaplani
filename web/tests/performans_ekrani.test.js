import { describe, expect, it, vi } from "vitest";
import { performansEkraniKur } from "../src/ekranlar/performans.js";

const OZ = (yon, hep, ek = {}) => ({ n: 480, yon_n: 300, yon_isabet: yon, hep_yukari: hep, yukselen: 51,
  brier: 0.24, brier_ref: 0.25, mae: 1.8, mae_ref: 1.9, ilk10_getiri: 0.6, son10_getiri: -0.2, tum_getiri: 0.1, ...ek });
const D = (donem, yon, hep) => ({ donem, bas: donem, son: donem, gun: 1, ...OZ(yon, hep) });
const KARNE = {
  zaman: "2026-12-12T19:10:00+03:00",
  arsiv: { ilk_tarih: "2026-12-10", son_tarih: "2026-12-12", gun: 3, tahmin: 1440 },
  ufuklar: {
    1: { bekleyen: 480, ilk_sonuc: "2026-12-11", toplam: OZ(57, 51),
      etiketler: [{ etiket: "Yükselecek", n: 40, yukselen: 62.5, ort_getiri: 0.8 },
        { etiket: "Düşecek", n: 20, yukselen: 35, ort_getiri: -0.4 }],
      gunluk: [D("2026-12-10", 55, 50), D("2026-12-11", 59, 52)],
      haftalik: [D("2026-12-07", 57, 51)], aylik: [D("2026-12", 57, 51)] },
    5: { bekleyen: 1440, ilk_sonuc: "2026-12-17", toplam: OZ(null, null, { n: 0, yon_n: 0 }),
      etiketler: [], gunluk: [], haftalik: [], aylik: [] },
  },
  not: "Karne yalnız ...",
  uyari: "Bu bir yatırım tavsiyesi değildir.",
};

async function kur(getir = vi.fn(async () => KARNE)) {
  document.body.innerHTML = '<section id="p"></section>';
  const kok = document.getElementById("p");
  const ekran = await performansEkraniKur(kok, { karneGetir: getir });
  return { kok, ekran, getir };
}

describe("Performans ekranı", () => {
  it("varsayılan yarın tahminleri: yön isabeti referanslarla birlikte", async () => {
    const { kok } = await kur();
    const ozet = kok.querySelector('[data-alan="toplam"]').textContent;
    expect(ozet).toContain("%57");
    expect(ozet).toContain("%50");  // yazı-tura
    expect(ozet).toContain("%51");  // hep yükselecek
    expect(ozet).toContain("+%0,6"); // ilk 10
    expect(ozet).toContain("+%0,1"); // tüm hisseler
    expect(kok.querySelector('[data-alan="grafik"] svg')).not.toBeNull();
  });

  it("haftalık ve aylık görünüme geçer", async () => {
    const { kok } = await kur();
    kok.querySelector('[data-donem="haftalik"]').click();
    expect(kok.querySelector('[data-alan="donemler"]').textContent).toContain("7 Ara haftası");
    kok.querySelector('[data-donem="aylik"]').click();
    expect(kok.querySelector('[data-alan="donemler"]').textContent).toContain("Aralık 2026");
  });

  it("vadesi gelmemiş ufukta dürüst boş durum", async () => {
    const { kok } = await kur();
    kok.querySelector('[data-ufuk="5"]').click();
    const metin = kok.querySelector('[data-alan="durum"]').textContent;
    expect(metin).toContain("17 Ara 2026");
    expect(kok.querySelector('[data-alan="sonuclar"]').hidden).toBe(true);
  });

  it("etiketlere göre gerçekleşen tablosu", async () => {
    const { kok } = await kur();
    const tablo = kok.querySelector('[data-alan="etiketler"]').textContent;
    expect(tablo).toContain("Yükselecek");
    expect(tablo).toContain("%62,5");
  });

  it("karne dosyası yoksa başlamadı mesajı", async () => {
    const { kok } = await kur(vi.fn(async () => null));
    expect(kok.querySelector('[data-alan="durum"]').textContent).toContain("henüz");
  });
  it("temel analiz kurallarının canlı karnesi: hisse sayısı, ortalamaya göre fark, geçen ay", async () => {
    const temel = { ilk_tarih: "2026-12-11", not: "Kuralların canlı sonucu.", kurallar: [
      { ad: "graham", baslik: "Graham <F/K>", ort_fark: 1.25, pozitif: 1,
        kohortlar: [{ tarih: "2026-12-11", hisse: 90, getiri: 2, tum: 0.75, fark: 1.25 }] },
      { ad: "buffett", baslik: "Buffett", ort_fark: null, pozitif: 0,
        kohortlar: [{ tarih: "2026-12-11", hisse: 0, getiri: null, tum: 0.75, fark: null }] },
    ] };
    const { kok } = await kur(vi.fn(async () => ({ ...KARNE, temel })));
    const kap = kok.querySelector('[data-alan="temel-karne-kap"]');
    expect(kap.hidden).toBe(false);
    const g = kok.querySelector('[data-temel-kural="graham"]');
    expect(g.textContent).toContain("90");
    expect(g.textContent).toContain("+%1,3");
    expect(g.textContent).toContain("1 / 1");
    expect(g.innerHTML).toContain("&lt;F/K&gt;");
    expect(kok.querySelector('[data-temel-kural="buffett"]').textContent).toContain("–");
  });

  it("temel karnesi yoksa bölüm gizli", async () => {
    const { kok } = await kur();
    expect(kok.querySelector('[data-alan="temel-karne-kap"]').hidden).toBe(true);
  });
});

describe("Performans ekranı: hatalardan öğrenme", () => {
  const OG = {
    zaman: "2026-12-12T19:10:00+03:00", not: "",
    ufuklar: {
      1: { devrede: false, neden: "Fark şans olabilir.", agirlik: 0.1, test: {}, egitim: {}, onemler: [],
        hatalar: { n: 0, boyutlar: [] } },
      5: { devrede: true, neden: "Görmediği 200 günde iyileşti.", agirlik: 0.5, duzeltilen: 10, test: {}, egitim: {}, onemler: [],
        hatalar: { n: 10, isabet: 50, boyutlar: [{ ad: "Sektör", gruplar: [{ ad: "Finans", n: 10, gun: 30, isabet: 40, fark: -10, anlamli: true }] }] } },
    },
    gunluk: [{ tarih: "2026-12-12", ufuk: 5, olay: "devreye girdi", devrede: true, neden: "Geçti.", agirlik: 0.5 }],
  };
  const KARNE_CANLI = { ...KARNE, ufuklar: { ...KARNE.ufuklar,
    5: { ...KARNE.ufuklar[5], hatalar: { n: 3, isabet: 33, boyutlar: [{ ad: "Piyasa", gruplar: [{ ad: "Piyasa son 20 günde düşüşteyken", n: 3, gun: 3, isabet: 33, fark: 0, anlamli: false }] }] } } } };

  async function kurO() {
    document.body.innerHTML = '<section id="p"></section>';
    const kok = document.getElementById("p");
    await performansEkraniKur(kok, { karneGetir: async () => KARNE_CANLI, ogrenmeGetir: async () => OG });
    return kok;
  }

  it("seçili ufkun durumunu, hata analizini ve günlüğünü gösterir; ufukla değişir", async () => {
    const kok = await kurO();
    expect(kok.querySelector('[data-alan="ogrenme-kap"]').hidden).toBe(false);
    expect(kok.querySelector('[data-alan="neden"]').textContent).toContain("şans");
    kok.querySelector('[data-ufuk="5"]').click();
    expect(kok.querySelector('[data-alan="neden"]').textContent).toContain("iyileşti");
    expect(kok.querySelector('[data-alan="hatalar"]').textContent).toContain("Finans");
    expect(kok.querySelector('[data-alan="gunluk"]').textContent).toContain("Devreye girdi");
    kok.querySelector('[data-hata="canli"]').click();
    expect(kok.querySelector('[data-alan="hatalar"]').textContent).toContain("düşüşteyken");
  });

  it("piyasadan iyi gidecekler kartı ufukla değişir; verisi yoksa gizli", async () => {
    const kok = await kurO();
    expect(kok.querySelector('[data-alan="goreli-kap"]').hidden).toBe(true);   // eski ogrenme.json
    OG.ufuklar[1].goreli = { devrede: true, neden: "İlk 10 piyasadan iyi.", test: { gun: 300, fazla: 0.7 },
      liste: [{ sembol: "BIGEN", ihtimal: 66 }], egitim: {}, onemler: [] };
    const kok2 = await kurO();
    expect(kok2.querySelector('[data-alan="goreli-kap"]').hidden).toBe(false);
    expect(kok2.querySelector('[data-alan="goreli"]').textContent).toContain("BIGEN");
    kok2.querySelector('[data-ufuk="5"]').click();
    expect(kok2.querySelector('[data-alan="goreli-kap"]').hidden).toBe(true);
    delete OG.ufuklar[1].goreli;
  });

  it("öğrenme verisi yoksa bölüm gizli, karne yine çalışır", async () => {
    const { kok } = await kur();
    expect(kok.querySelector('[data-alan="ogrenme-kap"]').hidden).toBe(true);
    expect(kok.querySelector('[data-alan="toplam"]').textContent).toContain("%57");
  });

  it("güven eşiği tablosu: canlı karne ile geçmiş test ayrı gösterilir", async () => {
    const D = (n, isabet) => ({ n, gun: 20, yeterli: isabet !== null, isabet, alt: isabet && isabet - 5, ust: isabet && isabet + 5 });
    const T = (y55) => ({ n: 500, gun: 20, taban_yukari: 50, min_n: 30, min_gun: 10,
      esikler: [{ esik: 55, alt_sinir: 45, yukari: D(300, y55), asagi: D(100, 52), ikisi: D(400, 55) }],
      hedefler: { yukari: { 65: null, 70: null }, asagi: { 65: null, 70: null }, ikisi: { 65: null, 70: null } } });
    const karne = structuredClone(KARNE);
    karne.ufuklar[1].guven = T(57);
    karne.guven_gecmis = { bas: "2025-12-01", son: "2026-12-10", hisse: 480, ufuklar: { 1: T(61), 5: T(62) } };
    const { kok } = await kur(async () => karne);
    const alan = () => kok.querySelector('[data-alan="guven"]').textContent;
    expect(alan()).toContain("%57");
    kok.querySelector('button[data-guven="gecmis"]').click();
    expect(alan()).toContain("%61");
    expect(alan()).toContain("480 hisse");
    expect(alan()).not.toContain("%57");
  });
});
