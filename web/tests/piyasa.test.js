import { describe, expect, it } from "vitest";
import { enCokDegisenler, hisseleriSuz, saatBicimle } from "../src/piyasa.js";

const h = (sembol, degisim_yuzde, tarih = "2026-12-09", fiyat = 10) => ({ sembol, fiyat, degisim_yuzde, tarih });

describe("enCokDegisenler", () => {
  it("en çok yükselen ve düşenleri sırayla verir", () => {
    const l = [h("A", 1), h("B", 5), h("C", -3), h("D", -7), h("E", 0)];
    const { yukselenler, dusenler } = enCokDegisenler(l, 2);
    expect(yukselenler.map((x) => x.sembol)).toEqual(["B", "A"]);
    expect(dusenler.map((x) => x.sembol)).toEqual(["D", "C"]);
  });
  it("son işlem gününden eski fiyatlı ve değişimi olmayan hisseler sıralamaya girmez", () => {
    const l = [h("ESKI", 9, "2026-12-08"), h("YOK", null), h("A", 2), h("B", -1)];
    const { yukselenler, dusenler } = enCokDegisenler(l, 5);
    expect(yukselenler.map((x) => x.sembol)).toEqual(["A"]);
    expect(dusenler.map((x) => x.sembol)).toEqual(["B"]);
  });
  it("boş liste", () => {
    expect(enCokDegisenler([], 5)).toEqual({ yukselenler: [], dusenler: [] });
  });
});

describe("hisseleriSuz", () => {
  const l = [h("THYAO", 1), h("ASELS", 3), h("AKBNK", -2), h("TTKOM", null)];
  it("aramaya göre süzer (büyük/küçük harf ve Türkçe i)", () => {
    expect(hisseleriSuz(l, "th").map((x) => x.sembol)).toEqual(["THYAO"]);
    expect(hisseleriSuz(l, "a", "ad").map((x) => x.sembol)).toEqual(["AKBNK", "ASELS", "THYAO"]);
    expect(hisseleriSuz(l, "ı").length).toBe(0);
    expect(hisseleriSuz(l, "aselş").length).toBe(0);
    expect(hisseleriSuz(l, "asels").length).toBe(1);
  });
  it("değişime göre çoktan aza sıralar, değişimi olmayan sonda", () => {
    expect(hisseleriSuz(l, "").map((x) => x.sembol)).toEqual(["ASELS", "THYAO", "AKBNK", "TTKOM"]);
  });
  it("ada göre sıralar", () => {
    expect(hisseleriSuz(l, "", "ad").map((x) => x.sembol)).toEqual(["AKBNK", "ASELS", "THYAO", "TTKOM"]);
  });
});

describe("saatBicimle", () => {
  it("İstanbul saatini gün ve saatle yazar", () => {
    expect(saatBicimle("2026-12-09T12:15:30+03:00")).toBe("9 Ara 2026, 12:15");
    expect(saatBicimle(null)).toBe("–");
  });
});
