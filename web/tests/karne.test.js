import { describe, expect, it } from "vitest";
import { donemAdi, guvenTablosuHtml, karneDurumu, karneGrafigiSvg } from "../src/karne.js";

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

  it("güven eşiği tablosu: eşik başına isabet, aralık, sayı; az örnekte isabet yok", () => {
    const D = (n, gun, isabet, alt = null, ust = null) => ({ n, gun, yeterli: isabet !== null, isabet, alt, ust });
    const t = {
      n: 9000, gun: 240, taban_yukari: 51.2, min_n: 30, min_gun: 10,
      esikler: [
        { esik: 55, alt_sinir: 45, yukari: D(2400, 240, 56.4, 52, 60.8), asagi: D(1800, 238, 54.1, 50, 58), ikisi: D(4200, 240, 55.4) },
        { esik: 65, alt_sinir: 35, yukari: D(600, 180, 66.2, 60.1, 72.3), asagi: D(25, 9, null), ikisi: D(625, 180, 65.9) },
      ],
      hedefler: { yukari: { 65: 65, 70: null }, asagi: { 65: null, 70: null }, ikisi: { 65: 65, 70: null } },
    };
    const html = guvenTablosuHtml(t, "gecmis");
    document.body.innerHTML = html;
    const satirlar = document.querySelectorAll("tbody tr");
    expect(satirlar).toHaveLength(2);
    expect(satirlar[1].textContent).toContain("%65 ve üstü");
    expect(satirlar[1].textContent).toContain("%35 ve altı");
    expect(satirlar[1].textContent).toContain("%66");
    expect(satirlar[1].textContent).toContain("%60–72");
    expect(satirlar[1].textContent).toContain("600 tahmin");
    expect(satirlar[1].textContent).toContain("25 tahmin"); // az örnek: sayı görünür, isabet yok
    expect(satirlar[1].querySelectorAll("td")[1].querySelector("strong").textContent).toBe("–");
    const metin = document.body.textContent;
    expect(metin).toContain("%65 isabete");    // hedef özeti
    expect(metin).toContain("%70");
    expect(metin).toContain("%51");           // hep yükselecek referansı
    expect(metin).toContain("30 tahmin");      // en az örnek kuralı açık
  });

  it("güven tablosu boşsa dürüst mesaj", () => {
    expect(guvenTablosuHtml(null, "canli")).toContain("henüz");
    expect(guvenTablosuHtml({ n: 0, esikler: [] }, "gecmis")).toContain("henüz");
  });
});
