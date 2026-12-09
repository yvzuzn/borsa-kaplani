import { describe, expect, it } from "vitest";
import { tlBicimle, yuzdeBicimle, sayiBicimle, tarihBicimle } from "../src/bicim.js";

describe("tlBicimle", () => {
  it("Türkçe binlik ve ondalık ayraçla yazar", () => {
    expect(tlBicimle(1234.5)).toBe("1.234,50 TL");
  });
  it("boş değerde tire döner", () => {
    expect(tlBicimle(null)).toBe("–");
    expect(tlBicimle(undefined)).toBe("–");
  });
});

describe("yuzdeBicimle", () => {
  it("artıyı işaretli, bir ondalıkla yazar", () => {
    expect(yuzdeBicimle(8.94)).toBe("+%8,9");
  });
  it("eksiyi işaretli yazar", () => {
    expect(yuzdeBicimle(-3.21)).toBe("-%3,2");
  });
  it("sıfırda işaret koymaz, boşta tire döner", () => {
    expect(yuzdeBicimle(0)).toBe("%0,0");
    expect(yuzdeBicimle(null)).toBe("–");
  });
});

describe("sayiBicimle", () => {
  it("istenen ondalıkla yazar", () => {
    expect(sayiBicimle(58.456, 0)).toBe("58");
    expect(sayiBicimle(-0.1234, 2)).toBe("-0,12");
    expect(sayiBicimle(null)).toBe("–");
  });
});

describe("tarihBicimle", () => {
  it("ISO tarihi gün ay yıl olarak yazar", () => {
    expect(tarihBicimle("2026-12-09")).toBe("9 Ara 2026");
  });
});

describe("ortak yardımcılar (denetim #26)", () => {
  it("htmlKac özel karakterleri kaçırır", async () => {
    const { htmlKac } = await import("../src/bicim.js");
    expect(htmlKac(`<a href="x">&'</a>`)).toBe("&lt;a href=&quot;x&quot;&gt;&amp;&#39;&lt;/a&gt;");
    expect(htmlKac(null)).toBe("");
  });

  it("tonu işarete göre yukselis/dusus/notr verir", async () => {
    const { tonu } = await import("../src/bicim.js");
    expect([tonu(2), tonu(-1), tonu(0), tonu(null)]).toEqual(["yukselis", "dusus", "notr", "notr"]);
  });
});
