import { describe, expect, it } from "vitest";
import { rotaCoz, hisseAdresi } from "../src/yonlendirme.js";

describe("rotaCoz", () => {
  it("boş adreste portföy açılır", () => {
    expect(rotaCoz("")).toEqual({ ekran: "portfoy" });
    expect(rotaCoz("#/")).toEqual({ ekran: "portfoy" });
    expect(rotaCoz("#/portfoy")).toEqual({ ekran: "portfoy" });
  });
  it("izleme listesi adresi", () => {
    expect(rotaCoz("#/izleme")).toEqual({ ekran: "izleme" });
    expect(rotaCoz("#/alarmlar")).toEqual({ ekran: "alarmlar" });
  });
  it("hisse adresini sembolle çözer", () => {
    expect(rotaCoz("#/hisse/thyao")).toEqual({ ekran: "hisse", sembol: "THYAO" });
    expect(rotaCoz("#/hisse")).toEqual({ ekran: "hisse", sembol: null });
  });
  it("bilinmeyen adreste portföye döner", () => {
    expect(rotaCoz("#/bilinmeyen")).toEqual({ ekran: "portfoy" });
  });
  it("hisseAdresi", () => {
    expect(hisseAdresi("THYAO")).toBe("#/hisse/THYAO");
  });
});

import { tahminAdresi } from "../src/yonlendirme.js";
describe("tahmin rotası", () => {
  it("tahmin adresini sembolle çözer", () => {
    expect(rotaCoz("#/tahmin/asels")).toEqual({ ekran: "tahmin", sembol: "ASELS" });
    expect(rotaCoz("#/tahmin")).toEqual({ ekran: "tahmin", sembol: null });
    expect(tahminAdresi("THYAO")).toBe("#/tahmin/THYAO");
  });
});
