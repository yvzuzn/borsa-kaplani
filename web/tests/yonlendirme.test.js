import { describe, expect, it } from "vitest";
import { rotaCoz, hisseAdresi } from "../src/yonlendirme.js";

describe("rotaCoz", () => {
  it("boş adreste Piyasa açılır (Yavuz: ilk açılış ekranı piyasa)", () => {
    expect(rotaCoz("")).toEqual({ ekran: "piyasa" });
    expect(rotaCoz("#/")).toEqual({ ekran: "piyasa" });
    expect(rotaCoz("#/piyasa")).toEqual({ ekran: "piyasa" });
    expect(rotaCoz("#/portfoy")).toEqual({ ekran: "portfoy" });
    expect(rotaCoz("#/deneme")).toEqual({ ekran: "deneme" });
    expect(rotaCoz("#/model")).toEqual({ ekran: "model" });
  });
  it("izleme listesi adresi", () => {
    expect(rotaCoz("#/izleme")).toEqual({ ekran: "izleme" });
    expect(rotaCoz("#/alarmlar")).toEqual({ ekran: "alarmlar" });
    expect(rotaCoz("#/asistan")).toEqual({ ekran: "asistan" });
    expect(rotaCoz("#/haberler")).toEqual({ ekran: "haberler" });
    expect(rotaCoz("#/performans")).toEqual({ ekran: "performans" });
  });
  it("hisse adresini sembolle çözer", () => {
    expect(rotaCoz("#/hisse/thyao")).toEqual({ ekran: "hisse", sembol: "THYAO" });
    expect(rotaCoz("#/hisse")).toEqual({ ekran: "hisse", sembol: null });
  });
  it("bilinmeyen adreste Piyasa'ya döner", () => {
    expect(rotaCoz("#/bilinmeyen")).toEqual({ ekran: "piyasa" });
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

import { acilisRotasi } from "../src/yonlendirme.js";
describe("acilisRotasi (Yavuz: uygulama her açılışta Piyasa ile başlasın)", () => {
  it("boş, portföy, izleme ve alarm adresinde Piyasa'ya gider", () => {
    for (const h of ["", "#/", "#/portfoy", "#/izleme", "#/alarmlar", "#/hisse", "#/tahmin", "#/bilinmeyen"]) {
      expect(acilisRotasi(h)).toBe("#/piyasa");
    }
  });
  it("sembollü hisse ve tahmin bağlantısı olduğu gibi açılır", () => {
    expect(acilisRotasi("#/hisse/THYAO")).toBe("#/hisse/THYAO");
    expect(acilisRotasi("#/tahmin/ASELS")).toBe("#/tahmin/ASELS");
    expect(acilisRotasi("#/piyasa")).toBe("#/piyasa");
  });
});
