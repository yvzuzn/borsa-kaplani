import { describe, expect, it } from "vitest";
import { goreliEtiketi, ihtimalEtiketi, tahminSiralamasi } from "../src/siralama.js";

const ozetler = {
  AAA: { fiyat: 10, degisim_yuzde: 1, beklenen: { yuzde: 0.2, yuzde_5: 1.0, ihtimal_1: 52, ihtimal_1_ornek: 40, ihtimal_5: 58, ihtimal_5_ornek: 40 } },
  BBB: { fiyat: 20, degisim_yuzde: -1, beklenen: { yuzde: 0.5, yuzde_5: -0.4, ihtimal_1: 66, ihtimal_1_ornek: 40, ihtimal_5: 41, ihtimal_5_ornek: 40 } },
  CCC: { fiyat: 30, degisim_yuzde: 0, beklenen: { yuzde: 0.1, yuzde_5: 2.0 } },              // eski özet: ihtimal yok
  DDD: { fiyat: 40, degisim_yuzde: 0 },                                                     // tahmini yok
  EEE: { fiyat: 50, degisim_yuzde: 0, beklenen: { yuzde: 0.3, yuzde_5: 1.5, ihtimal_5: 58, ihtimal_5_ornek: 40 } },
};

describe("tahmin sıralaması", () => {
  it("5 günde yükselme ihtimali en yüksekten en düşüğe; eşitlikte beklenen % büyük olan önce", () => {
    const s = tahminSiralamasi(ozetler, 5, { AAA: "A Şirketi" });
    expect(s.map((r) => r.sembol)).toEqual(["EEE", "AAA", "BBB", "CCC"]);
    expect(s[1]).toMatchObject({ sembol: "AAA", ad: "A Şirketi", fiyat: 10, ihtimal: 58, ornek: 40, beklenen: 1.0 });
  });

  it("yarın seçilince 1 günlük ihtimal ve beklenenle sıralar", () => {
    const s = tahminSiralamasi(ozetler, 1);
    expect(s.map((r) => r.sembol)).toEqual(["BBB", "AAA", "EEE", "CCC"]);
    expect(s[0]).toMatchObject({ ihtimal: 66, beklenen: 0.5 });
  });

  it("tahmini olmayan hisse listeye girmez; ihtimali olmayanlar sona, beklenene göre", () => {
    const s = tahminSiralamasi(ozetler, 5);
    expect(s.find((r) => r.sembol === "DDD")).toBeUndefined();
    expect(s.at(-1)).toMatchObject({ sembol: "CCC", ihtimal: null });
  });

  it("eski tarihli tahminler güncellerin arkasına, eski diye işaretli", () => {
    const o = {
      YENI: { fiyat: 1, beklenen: { yuzde_5: 0.1, ihtimal_5: 50, ihtimal_5_ornek: 40, tarih: "2026-12-10" } },
      ESKI: { fiyat: 1, beklenen: { yuzde_5: 0.1, ihtimal_5: 70, ihtimal_5_ornek: 40, tarih: "2026-12-08" } },
      TARIHSIZ: { fiyat: 1, beklenen: { yuzde_5: 0.1, ihtimal_5: 60, ihtimal_5_ornek: 40 } },
    };
    const s = tahminSiralamasi(o, 5);
    expect(s.map((r) => r.sembol)).toEqual(["YENI", "ESKI", "TARIHSIZ"]);
    expect(s[0].eski).toBe(false);
    expect(s[1]).toMatchObject({ eski: true, tarih: "2026-12-08" });
    expect(s[2].eski).toBe(true);
  });

  it("hiçbir satırda tarih yoksa hiçbiri eski sayılmaz", () => {
    expect(tahminSiralamasi(ozetler, 5).every((r) => r.eski === false)).toBe(true);
  });

  it("boş ya da bozuk özette boş liste", () => {
    expect(tahminSiralamasi(null, 5)).toEqual([]);
    expect(tahminSiralamasi({}, 5)).toEqual([]);
  });
});

describe("ihtimal etiketi", () => {
  it("ölçülmüş yükselme oranına göre dört etiket", () => {
    expect(ihtimalEtiketi(70).metin).toBe("Yükselecek");
    expect(ihtimalEtiketi(65).metin).toBe("Yükselecek");
    expect(ihtimalEtiketi(60).metin).toBe("Büyük ihtimalle yükselecek");
    expect(ihtimalEtiketi(55).metin).toBe("Büyük ihtimalle yükselecek");
    expect(ihtimalEtiketi(50).metin).toBe("Sabit kalacak");
    expect(ihtimalEtiketi(45).metin).toBe("Düşecek");
    expect(ihtimalEtiketi(30)).toEqual({ metin: "Düşecek", ton: "dusus" });
    expect(ihtimalEtiketi(70).ton).toBe("yukselis");
    expect(ihtimalEtiketi(50).ton).toBe("notr");
    expect(ihtimalEtiketi(null)).toBeNull();
  });
});

describe("piyasadan iyi gidecekler sıralaması (src/goreli.py)", () => {
  const o = {
    AAA: { beklenen: { ihtimal_1: 52, goreli_1: 58.1, goreli_sira_1: 2 } },
    BBB: { beklenen: { ihtimal_1: 66, goreli_1: 61.4, goreli_sira_1: 1 } },
    CCC: { beklenen: { ihtimal_1: 70 } },                     // göreli yok → sonda
    DDD: { beklenen: { ihtimal_1: 48, ihtimal_1_ham: 62, goreli_1: 50.0, goreli_sira_1: 3 } },
  };

  it("göreli ölçüt seçilince piyasadan iyi gitme ihtimaline göre sıralar", () => {
    const s = tahminSiralamasi(o, 1, {}, "goreli");
    expect(s.map((r) => r.sembol)).toEqual(["BBB", "AAA", "DDD", "CCC"]);
    expect(s[0]).toMatchObject({ goreli: 61.4, goreli_sira: 1 });
    expect(s[3].goreli).toBeNull();
  });

  it("varsayılan ölçüt yükselme ihtimali; düzeltilmiş ihtimal işaretlenir", () => {
    const s = tahminSiralamasi(o, 1);
    expect(s.map((r) => r.sembol)).toEqual(["CCC", "BBB", "AAA", "DDD"]);
    expect(s.find((r) => r.sembol === "DDD").duzeltildi).toBe(true);
    expect(s.find((r) => r.sembol === "AAA").duzeltildi).toBe(false);
  });

  it("göreli etiket: üst dilimler 'Piyasadan iyi', diğerleri yok", () => {
    expect(goreliEtiketi(61)).toMatchObject({ metin: "Piyasadan iyi gidebilir" });
    expect(goreliEtiketi(50)).toBeNull();
    expect(goreliEtiketi(null)).toBeNull();
  });
});
