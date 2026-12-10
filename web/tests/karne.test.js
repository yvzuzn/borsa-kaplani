import { describe, expect, it } from "vitest";
import { donemAdi, karneDurumu, karneGrafigiSvg } from "../src/karne.js";

const BOS_OZET = { n: 0, yon_n: 0, yon_isabet: null, hep_yukari: null };
const DONEM = (donem, yon, hep, n = 100) => ({ donem, bas: donem, son: donem, gun: 1, n, yon_n: n, yon_isabet: yon, hep_yukari: hep });

describe("karne yardımcıları", () => {
  it("karne yoksa ya da arşiv boşsa 'başlamadı' durumu", () => {
    expect(karneDurumu(null, 1).durum).toBe("yok");
    expect(karneDurumu({ arsiv: { gun: 0, tahmin: 0 }, ufuklar: {} }, 1).durum).toBe("yok");
  });

  it("arşiv var ama vadesi gelen yoksa ilk sonuç tarihini söyler (uydurma sayı yok)", () => {
    const k = { arsiv: { gun: 1, tahmin: 480, ilk_tarih: "2026-12-10" },
      ufuklar: { 1: { toplam: BOS_OZET, gunluk: [], bekleyen: 480, ilk_sonuc: "2026-12-11" } } };
    const d = karneDurumu(k, 1);
    expect(d.durum).toBe("bekliyor");
    expect(d.metin).toContain("480");
    expect(d.metin).toContain("11 Ara 2026");
  });

  it("sonuç varsa son gün, son hafta ve tümü", () => {
    const k = { arsiv: { gun: 3, tahmin: 1400 }, ufuklar: { 1: {
      toplam: { n: 900, yon_n: 600, yon_isabet: 56, hep_yukari: 51 },
      gunluk: [DONEM("2026-12-10", 50, 50), DONEM("2026-12-11", 60, 52)],
      haftalik: [{ ...DONEM("2026-12-07", 55, 51), gun: 2 }],
    } } };
    const d = karneDurumu(k, 1);
    expect(d.durum).toBe("var");
    expect(d.son_gun.yon_isabet).toBe(60);
    expect(d.son_hafta.yon_isabet).toBe(55);
    expect(d.toplam.yon_isabet).toBe(56);
  });

  it("dönem adları Türkçe", () => {
    expect(donemAdi("2026-12-11", "gunluk")).toBe("11 Ara");
    expect(donemAdi("2026-12-07", "haftalik")).toBe("7 Ara haftası");
    expect(donemAdi("2026-12", "aylik")).toBe("Aralık 2026");
  });

  it("grafik: model isabeti çizgisi, hep yükselecek referansı ve %50 çizgisi", () => {
    const svg = karneGrafigiSvg([DONEM("2026-12-10", 50, 48), DONEM("2026-12-11", 62, 52), DONEM("2026-12-12", null, null, 0)]);
    expect(svg).toContain('data-cizim="model"');
    expect(svg).toContain('data-cizim="referans"');
    expect(svg).toContain('data-cizim="yari"');
    expect((svg.match(/data-nokta/g) ?? []).length).toBe(2); // isabeti olmayan dönem nokta almaz
  });

  it("grafikte veri yoksa boş metin", () => {
    expect(karneGrafigiSvg([])).toBe("");
  });
});
