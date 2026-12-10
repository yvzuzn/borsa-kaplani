import { describe, expect, it } from "vitest";
import { alarmDeposu, alarmKontrol, alarmMetni, kosulSaglandi } from "../src/alarm.js";

function bellekDepo() {
  const m = new Map();
  return { oku: (k) => m.get(k) ?? null, yaz: (k, v) => m.set(k, v), ham: m };
}
const ozet = (fiyat, rsi = 50, tarih = "2026-12-09") => ({ tarih, fiyat, degisim_yuzde: 0, rsi, rsi_sinyal: "nötr" });
const SIMDI = () => "2026-12-09T15:20:00+03:00";

describe("kosulSaglandi", () => {
  it("fiyat üstüne çıkınca (eşik dahil değil)", () => {
    const a = { olcu: "fiyat", yon: "ustune", esik: 300 };
    expect(kosulSaglandi(a, ozet(300.01))).toBe(true);
    expect(kosulSaglandi(a, ozet(300))).toBe(false);
    expect(kosulSaglandi(a, ozet(250))).toBe(false);
  });
  it("RSI altına düşünce", () => {
    const a = { olcu: "rsi", yon: "altina", esik: 30 };
    expect(kosulSaglandi(a, ozet(100, 29.9))).toBe(true);
    expect(kosulSaglandi(a, ozet(100, 30))).toBe(false);
  });
  it("veri yoksa ya da değer boşsa tetiklenmez", () => {
    expect(kosulSaglandi({ olcu: "rsi", yon: "altina", esik: 30 }, ozet(100, null))).toBe(false);
    expect(kosulSaglandi({ olcu: "fiyat", yon: "ustune", esik: 1 }, undefined)).toBe(false);
  });
});

describe("alarmMetni", () => {
  it("alarmı cümle olarak yazar", () => {
    expect(alarmMetni({ sembol: "THYAO", olcu: "fiyat", yon: "ustune", esik: 300 }))
      .toBe("THYAO fiyatı 300,00 TL üstüne çıkarsa");
    expect(alarmMetni({ sembol: "ASELS", olcu: "rsi", yon: "altina", esik: 30 }))
      .toBe("ASELS RSI 30 altına düşerse");
  });
});

describe("alarmDeposu", () => {
  it("alarm ekler, sembolü düzeltir, virgüllü eşiği okur ve saklar", () => {
    const depo = bellekDepo();
    const alarmlar = alarmDeposu(depo, { simdi: SIMDI });
    const a = alarmlar.ekle({ sembol: " thyao ", olcu: "fiyat", yon: "ustune", esik: "300,5" });
    expect(a).toMatchObject({ sembol: "THYAO", olcu: "fiyat", yon: "ustune", esik: 300.5, tetiklenme: null });
    expect(typeof a.id).toBe("string");
    expect(alarmDeposu(depo).oku()).toHaveLength(1);
  });

  it.each([
    [{ sembol: "" }, "Sembolü harf ve rakamla yaz"],
    [{ esik: "0" }, "Fiyat eşiği 0'dan büyük olmalı."],
    [{ esik: "abc" }, "Fiyat eşiği 0'dan büyük olmalı."],
    [{ olcu: "rsi", esik: "120" }, "RSI eşiği 0 ile 100 arasında olmalı."],
    [{ olcu: "hacim" }, "Ölçü fiyat ya da RSI olmalı."],
    [{ yon: "yana" }, "Yön üstüne ya da altına olmalı."],
  ])("geçersiz alarmı reddeder: %o", (ek, mesaj) => {
    const alarmlar = alarmDeposu(bellekDepo());
    expect(() => alarmlar.ekle({ sembol: "THYAO", olcu: "fiyat", yon: "ustune", esik: "300", ...ek })).toThrow(mesaj);
    expect(alarmlar.oku()).toEqual([]);
  });

  it("siler ve yeniden kurar", () => {
    const alarmlar = alarmDeposu(bellekDepo(), { simdi: SIMDI });
    const a = alarmlar.ekle({ sembol: "THYAO", olcu: "fiyat", yon: "ustune", esik: "300" });
    const b = alarmlar.ekle({ sembol: "ASELS", olcu: "rsi", yon: "altina", esik: "30" });
    alarmKontrol(alarmlar, { THYAO: ozet(310) });
    expect(alarmlar.oku()[0].tetiklenme).not.toBeNull();
    alarmlar.yenidenKur(a.id);
    expect(alarmlar.oku()[0].tetiklenme).toBeNull();
    alarmlar.sil(b.id);
    expect(alarmlar.oku().map((x) => x.sembol)).toEqual(["THYAO"]);
  });

  it("bozuk kayıtta boş liste", () => {
    const depo = bellekDepo();
    depo.yaz("alarmlar", "{bozuk");
    expect(alarmDeposu(depo).oku()).toEqual([]);
  });
});

describe("alarmKontrol", () => {
  it("koşulu sağlayan alarmı bir kez tetikler, değer ve tarihi yazar", () => {
    const alarmlar = alarmDeposu(bellekDepo(), { simdi: SIMDI });
    alarmlar.ekle({ sembol: "THYAO", olcu: "fiyat", yon: "ustune", esik: "300" });
    alarmlar.ekle({ sembol: "ASELS", olcu: "rsi", yon: "altina", esik: "30" });

    const yeni = alarmKontrol(alarmlar, { THYAO: ozet(301.5), ASELS: ozet(60, 45) });
    expect(yeni.map((a) => a.sembol)).toEqual(["THYAO"]);
    expect(yeni[0].tetiklenme).toEqual({ deger: 301.5, veriTarihi: "2026-12-09", zaman: SIMDI(), goruldu: false });

    // İkinci kontrolde aynı alarm yeniden tetiklenmez.
    expect(alarmKontrol(alarmlar, { THYAO: ozet(305), ASELS: ozet(60, 45) })).toEqual([]);
  });

  it("verisi olmayan hisse bekler", () => {
    const alarmlar = alarmDeposu(bellekDepo());
    alarmlar.ekle({ sembol: "KCHOL", olcu: "fiyat", yon: "altina", esik: "100" });
    expect(alarmKontrol(alarmlar, {})).toEqual([]);
  });

  it("görülmemiş tetiklenenler listelenir, görüldü işaretlenince listeden çıkar", () => {
    const alarmlar = alarmDeposu(bellekDepo(), { simdi: SIMDI });
    const a = alarmlar.ekle({ sembol: "THYAO", olcu: "fiyat", yon: "ustune", esik: "300" });
    alarmKontrol(alarmlar, { THYAO: ozet(310) });
    expect(alarmlar.gorulmemisler().map((x) => x.id)).toEqual([a.id]);
    alarmlar.gorulduIsaretle(a.id);
    expect(alarmlar.gorulmemisler()).toEqual([]);
    expect(alarmlar.oku()[0].tetiklenme.goruldu).toBe(true);
  });
});

describe("tetiklenme metni (denetim #20)", () => {
  it("verinin tarihini ve RSI'ı ondalıkla yazar", async () => {
    const { tetiklenmeMetni } = await import("../src/alarm.js");
    const a = { sembol: "THYAO", olcu: "rsi", esik: 70, yon: "altina",
      tetiklenme: { deger: 69.6, veriTarihi: "2026-12-08", zaman: "x", goruldu: false } };
    const m = tetiklenmeMetni(a);
    expect(m).toContain("69,6");
    expect(m).toContain("8 Ara 2026 kapanışı");
  });
});

describe("bozuk kayıtlar (denetim 28)", () => {
  it("geçersiz sembollü ya da eksik alarmlar okunurken atlanır (HTML'e sızmasın)", () => {
    const d = bellekDepo();
    const depo = alarmDeposu(d, { simdi: SIMDI });
    depo.ekle({ sembol: "THYAO", olcu: "fiyat", yon: "ustune", esik: "300" });
    const [anahtar] = [...d.ham.keys()];
    const kayitlar = JSON.parse(d.oku(anahtar));
    kayitlar.push({ id: 99, sembol: '<img src=x onerror="alert(1)">', olcu: "fiyat", yon: "ustune", esik: 1 });
    kayitlar.push({ id: 98, sembol: "ASELS", olcu: "zzz", yon: "ustune", esik: 1 });
    d.yaz(anahtar, JSON.stringify(kayitlar));
    expect(depo.oku().map((a) => a.sembol)).toEqual(["THYAO"]);
  });
});

describe("sunucuyla eşitleme (telefona bildirim)", () => {
  const SIMDI = () => "2026-12-10T14:00:00+03:00";

  it("her değişiklikte degisti çağrılır", () => {
    let sayac = 0;
    const alarmlar = alarmDeposu(bellekDepo(), { simdi: SIMDI, degisti: () => { sayac++; } });
    const a = alarmlar.ekle({ sembol: "THYAO", olcu: "fiyat", yon: "ustune", esik: "300" });
    alarmlar.tetikle(a.id, 301, "2026-12-10");
    alarmlar.yenidenKur(a.id);
    alarmlar.sil(alarmlar.oku()[0].id);
    expect(sayac).toBe(4);
  });

  it("yeniden kurulan alarm yeni kimlik alır (sunucudaki eski tetiklenme taşınmasın)", () => {
    const alarmlar = alarmDeposu(bellekDepo(), { simdi: SIMDI });
    const a = alarmlar.ekle({ sembol: "THYAO", olcu: "fiyat", yon: "ustune", esik: "300" });
    alarmlar.tetikle(a.id, 301, "2026-12-10");
    alarmlar.yenidenKur(a.id);
    const [b] = alarmlar.oku();
    expect(b.id).not.toBe(a.id);
    expect(b).toMatchObject({ sembol: "THYAO", esik: 300, tetiklenme: null });
  });

  it("sunucunun tetiklediği alarmı telefona alır, degisti çağırmaz", () => {
    let sayac = 0;
    const alarmlar = alarmDeposu(bellekDepo(), { simdi: SIMDI, degisti: () => { sayac++; } });
    const a = alarmlar.ekle({ sembol: "THYAO", olcu: "fiyat", yon: "ustune", esik: "300" });
    sayac = 0;
    const t = { deger: 305, veriTarihi: "2026-12-10", zaman: "x", goruldu: false };
    const yeni = alarmlar.sunucuyuBirlestir([{ ...a, tetiklenme: t }, { id: "baska", tetiklenme: t }]);
    expect(yeni).toBe(1);
    expect(alarmlar.oku()[0].tetiklenme).toEqual(t);
    expect(alarmlar.gorulmemisler()).toHaveLength(1);
    expect(sayac).toBe(0);
    expect(alarmlar.sunucuyuBirlestir([{ ...a, tetiklenme: t }])).toBe(0);
    expect(alarmlar.sunucuyuBirlestir(null)).toBe(0);
  });
});
