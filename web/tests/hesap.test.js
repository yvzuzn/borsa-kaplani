import { describe, expect, it } from "vitest";
import { araligaKes, sembolTemizle, aramaOnerileri, rsiTonu } from "../src/hesap.js";
import { ARALIKLAR } from "../src/ayarlar.js";

function gunler(baslangic, adet) {
  const sonuc = [];
  const t = new Date(`${baslangic}T00:00:00Z`);
  for (let i = 0; i < adet; i++) {
    sonuc.push({ tarih: t.toISOString().slice(0, 10), kapanis: 100 + i });
    t.setUTCDate(t.getUTCDate() + 1);
  }
  return sonuc;
}

describe("ARALIKLAR", () => {
  it("1A, 3A, 1Y, 5Y sırasıyla tanımlı", () => {
    expect(ARALIKLAR.map((a) => a.kod)).toEqual(["1A", "3A", "1Y", "5Y"]);
  });
});

describe("araligaKes", () => {
  const veri = gunler("2021-01-01", 2200); // ~6 yıl, son gün 2027-01-09

  it("son günden geriye 1 ay alır", () => {
    const kesit = araligaKes(veri, "1A");
    expect(kesit.at(-1).tarih).toBe(veri.at(-1).tarih);
    expect(kesit[0].tarih).toBe("2026-12-09");
  });
  it("3A ve 1Y doğru başlar", () => {
    expect(araligaKes(veri, "3A")[0].tarih).toBe("2026-10-09");
    expect(araligaKes(veri, "1Y")[0].tarih).toBe("2026-01-09");
  });
  it("5Y veriden uzun değilse hepsini döndürür", () => {
    expect(araligaKes(veri, "5Y")[0].tarih).toBe("2022-01-09");
    const kisa = gunler("2026-06-01", 30);
    expect(araligaKes(kisa, "5Y")).toHaveLength(30);
  });
  it("boş veri ve bilinmeyen kodda güvenli davranır", () => {
    expect(araligaKes([], "1A")).toEqual([]);
    expect(araligaKes(veri, "XX")).toHaveLength(veri.length);
  });
});

describe("sembolTemizle", () => {
  it("küçük harf, boşluk ve .IS sonekini düzeltir", () => {
    expect(sembolTemizle(" thyao ")).toBe("THYAO");
    expect(sembolTemizle("thyao.is")).toBe("THYAO");
    expect(sembolTemizle("ŞOK")).toBe(null);
  });
  it("geçersiz girişte null döner", () => {
    expect(sembolTemizle("")).toBe(null);
    expect(sembolTemizle("TH YAO")).toBe(null);
    expect(sembolTemizle(null)).toBe(null);
  });
});

describe("aramaOnerileri", () => {
  const liste = ["ASELS", "GARAN", "THYAO", "TUPRS", "TTKOM"];
  it("başı eşleşenleri liste sırasıyla verir", () => {
    expect(aramaOnerileri(liste, "t")).toEqual(["THYAO", "TUPRS", "TTKOM"]);
  });
  it("sınırı uygular, boş sorguda boş döner", () => {
    expect(aramaOnerileri(liste, "t", 2)).toEqual(["THYAO", "TUPRS"]);
    expect(aramaOnerileri(liste, "  ")).toEqual([]);
  });
});

describe("rsiTonu", () => {
  it("sinyali renk tonuna çevirir", () => {
    expect(rsiTonu("aşırı alım")).toBe("dikkat");
    expect(rsiTonu("aşırı satım")).toBe("dikkat");
    expect(rsiTonu("nötr")).toBe("notr");
    expect(rsiTonu("yetersiz veri")).toBe("notr");
  });
});

describe("aramaOnerileri içinde geçen", () => {
  it("başı eşleşmeyenleri sona koyar", () => {
    expect(aramaOnerileri(["ASELS", "SASA", "SELEC"], "se")).toEqual(["SELEC", "ASELS"]);
  });
});
