import "fake-indexeddb/auto";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { portfoyDeposu, sayiOku, adetOku } from "../src/portfoy_deposu.js";

const GECERLI = ["THYAO", "ASELS"];
const BUGUN = "2026-12-09";
let depo;
let n = 0;

beforeEach(() => {
  depo = portfoyDeposu({ ad: `test-${++n}`, bugun: () => BUGUN });
  vi.spyOn(globalThis, "fetch").mockImplementation(() => { throw new Error("ağ yok"); });
});

const alis = (ek = {}) => ({ tur: "alis", sembol: "thyao", adet: 10, fiyat: 280, tarih: "2026-11-01", ...ek });

describe("portfoyDeposu", () => {
  it("sembolü düzeltip saklar, id döndürür, ağa çıkmaz", async () => {
    const id = await depo.ekle(alis({ sembol: " thyao.is " }), GECERLI);
    const kayitlar = await depo.listele();
    expect(kayitlar).toEqual([{ id, tur: "alis", sembol: "THYAO", adet: 10, fiyat: 280, komisyon: 0, tarih: "2026-11-01" }]);
    expect(fetch).not.toHaveBeenCalled();
  });

  it("Türkçe virgüllü sayıyı kabul eder", async () => {
    await depo.ekle(alis({ adet: "15", fiyat: "301,5" }), GECERLI);
    const [k] = await depo.listele();
    expect(k.adet).toBe(15);
    expect(k.fiyat).toBe(301.5);
  });

  it.each([
    [{ adet: 0 }, "Adet 0'dan büyük tam sayı olmalı."],
    [{ adet: 2.5 }, "Adet 0'dan büyük tam sayı olmalı."],
    [{ fiyat: 0 }, "Fiyat 0'dan büyük olmalı."],
    [{ fiyat: "abc" }, "Fiyat 0'dan büyük olmalı."],
    [{ sembol: "XXXXX" }, "XXXXX listede yok."],
    [{ sembol: "?" }, "Sembolü harf ve rakamla yaz, ör. THYAO."],
    [{ tarih: "2026-12-10" }, "Tarih bugünden sonra olamaz."],
    [{ tarih: "" }, "Tarih seç."],
    [{ tur: "hediye" }, "İşlem türü alış ya da satış olmalı."],
  ])("geçersiz girişi reddeder: %o", async (ek, mesaj) => {
    await expect(depo.ekle(alis(ek), GECERLI)).rejects.toThrow(mesaj);
    expect(await depo.listele()).toEqual([]);
  });

  it("eldekinden fazla satışı kaydetmez", async () => {
    await depo.ekle(alis(), GECERLI);
    await expect(depo.ekle({ tur: "satis", sembol: "THYAO", adet: 11, fiyat: 300, tarih: "2026-11-05" }, GECERLI))
      .rejects.toThrow("elde 10 adet var");
    expect(await depo.listele()).toHaveLength(1);
  });

  it("satışı kaydeder", async () => {
    await depo.ekle(alis(), GECERLI);
    await depo.ekle({ tur: "satis", sembol: "THYAO", adet: 4, fiyat: 300, tarih: "2026-11-05" }, GECERLI);
    expect((await depo.listele()).map((k) => k.tur)).toEqual(["alis", "satis"]);
  });

  it("siler; satışı geçersiz bırakacak alış silinemez", async () => {
    const a = await depo.ekle(alis(), GECERLI);
    const s = await depo.ekle({ tur: "satis", sembol: "THYAO", adet: 4, fiyat: 300, tarih: "2026-11-05" }, GECERLI);
    await expect(depo.sil(a)).rejects.toThrow("önce satış kaydını sil");
    await depo.sil(s);
    await depo.sil(a);
    expect(await depo.listele()).toEqual([]);
  });

  it("veri kalıcıdır: aynı adla yeni depo eski kayıtları görür", async () => {
    await depo.ekle(alis(), GECERLI);
    const ayni = portfoyDeposu({ ad: `test-${n}`, bugun: () => BUGUN });
    expect(await ayni.listele()).toHaveLength(1);
  });
});


describe("Türkçe sayı girişi (denetim #7)", () => {
  it.each([
    ["1.000", 1000], ["12.500", 12500], ["1.000.000", 1000000], ["250", 250], [" 1 000 ", 1000],
  ])("adet %s → %d (nokta binlik ayracı)", (girdi, beklenen) => {
    expect(adetOku(girdi)).toBe(beklenen);
  });

  it.each(["1,5", "1.5", "10.00", "abc", ""])("adet %s geçersiz", (girdi) => {
    expect(Number.isInteger(adetOku(girdi))).toBe(false);
  });

  it.each([
    ["301,5", 301.5], ["1.234,50", 1234.5], ["301.5", 301.5], ["301.25", 301.25], ["0.75", 0.75], ["280", 280],
  ])("fiyat %s → %d", (girdi, beklenen) => {
    expect(sayiOku(girdi)).toBe(beklenen);
  });

  it.each(["1.234", "12.500", "1.000.000"])("fiyat %s belirsiz (binlik mi ondalık mı?) → NaN", (girdi) => {
    expect(sayiOku(girdi)).toBeNaN();
  });

  it("adet '1.000' bin adet olarak kaydedilir", async () => {
    await depo.ekle(alis({ adet: "1.000" }), GECERLI);
    expect((await depo.listele())[0].adet).toBe(1000);
  });

  it("belirsiz fiyatta ne yazılacağını söyler", async () => {
    await expect(depo.ekle(alis({ fiyat: "1.234" }), GECERLI)).rejects.toThrow("virgül");
  });
});

describe("komisyon (denetim #11)", () => {
  it("komisyonu saklar, boşsa 0", async () => {
    await depo.ekle(alis({ komisyon: "12,40" }), GECERLI);
    await depo.ekle(alis({ komisyon: "" }), GECERLI);
    expect((await depo.listele()).map((k) => k.komisyon)).toEqual([12.4, 0]);
  });

  it("eksi komisyonu reddeder", async () => {
    await expect(depo.ekle(alis({ komisyon: "-1" }), GECERLI)).rejects.toThrow("Komisyon");
  });
});

describe("IndexedDB açılamazsa (denetim #14)", () => {
  it("anlaşılır hata verir ve sonraki denemede yeniden açmayı dener", async () => {
    const gercek = globalThis.indexedDB;
    const d = portfoyDeposu({ ad: "acilamaz", bugun: () => BUGUN });
    globalThis.indexedDB = undefined;
    await expect(d.listele()).rejects.toThrow("Portföy kayıtları okunamıyor");
    globalThis.indexedDB = gercek;
    expect(await d.listele()).toEqual([]);
  });
});

describe("yedek (denetim 2 #13)", () => {
  it("dışa aktarılan yedek geri yüklenince aynı işlemler gelir", async () => {
    await depo.ekle(alis(), GECERLI);
    await depo.ekle(alis({ tur: "satis", adet: 4, fiyat: "300,5", komisyon: "1,2", tarih: "2026-11-20" }), GECERLI);
    const yedek = await depo.disaAktar();
    const veri = JSON.parse(yedek);
    expect(veri.uygulama).toBe("borsa-kaplani");
    expect(veri.islemler).toHaveLength(2);

    const yeni = portfoyDeposu({ ad: `test-${++n}`, bugun: () => BUGUN });
    await yeni.ekle(alis({ sembol: "ASELS" }), GECERLI); // yükleme mevcutların yerine geçer
    const kayitlar = await yeni.yedekOku(yedek);
    expect(kayitlar).toHaveLength(2);
    await yeni.yedektenYukle(kayitlar);
    const sade = (l) => l.map(({ id, ...k }) => k);
    expect(sade(await yeni.listele())).toEqual(sade(await depo.listele()));
  });

  it.each([
    ["{bozuk", "okunamadı"],
    [JSON.stringify({ uygulama: "baska", islemler: [] }), "Borsa Kaplanı yedeği değil"],
    [JSON.stringify({ uygulama: "borsa-kaplani", islemler: [{ tur: "alis", sembol: "THYAO", adet: -1, fiyat: 1, tarih: "2026-01-01" }] }),
      "1. işlem: Adet"],
    [JSON.stringify({ uygulama: "borsa-kaplani", islemler: [{ tur: "satis", sembol: "THYAO", adet: 5, fiyat: 1, tarih: "2026-01-01" }] }),
      "elde"],
  ])("hatalı yedek yüklenmez ve mevcut kayıtlar silinmez: %s", async (metin, hata) => {
    await depo.ekle(alis(), GECERLI);
    await expect(depo.yedekOku(metin)).rejects.toThrow(hata);
    expect(await depo.listele()).toHaveLength(1);
  });
});
