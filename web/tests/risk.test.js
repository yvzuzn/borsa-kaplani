import { describe, expect, it } from "vitest";
import {
  RISK_VARSAYILAN, riskAyarlari, zararKesDurumu, zararKesUyarilari, pozisyonBuyuklugu, yuklenmeUyarilari,
} from "../src/risk.js";
import { RISK_OLCUMU } from "../src/risk_verisi.js";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const bellekDepo = () => {
  const m = new Map();
  return { oku: (k) => m.get(k) ?? null, yaz: (k, v) => m.set(k, v) };
};

describe("zarar-kes", () => {
  it("ortalama maliyetin %15 altını zarar-kes fiyatı sayar", () => {
    const d = zararKesDurumu({ ortMaliyet: 100, guncel: 90 }, 15);
    expect(d.fiyat).toBeCloseTo(85);
    expect(d.mesafeYuzde).toBeCloseTo(((90 - 85) / 90) * 100);
    expect(d.tetiklendi).toBe(false);
  });

  it("fiyat zarar-kesin altına inince tetiklenir", () => {
    expect(zararKesDurumu({ ortMaliyet: 100, guncel: 85 }, 15).tetiklendi).toBe(true);
    expect(zararKesDurumu({ ortMaliyet: 100, guncel: 70 }, 15).tetiklendi).toBe(true);
  });

  it("fiyatı bilinmeyen hissede karar vermez", () => {
    const d = zararKesDurumu({ ortMaliyet: 100, guncel: null }, 15);
    expect(d.fiyat).toBeCloseTo(85);
    expect(d.tetiklendi).toBe(false);
    expect(d.mesafeYuzde).toBeNull();
  });

  it("uyarı listesi yalnız tetiklenen hisseleri döndürür", () => {
    const satirlar = [
      { sembol: "A", ortMaliyet: 100, guncel: 80, adet: 10 },
      { sembol: "B", ortMaliyet: 100, guncel: 120, adet: 10 },
    ];
    const u = zararKesUyarilari(satirlar, 15);
    expect(u.map((x) => x.sembol)).toEqual(["A"]);
    expect(u[0].zararKes).toBeCloseTo(85);
  });
});

describe("pozisyon büyüklüğü", () => {
  it("risk tutarını zarar-kes mesafesine bölerek adet bulur", () => {
    // 100.000 TL, %1 risk = 1.000 TL; fiyat 50, %15 zarar-kes = hisse başı 7,5 TL risk → 133 adet
    const p = pozisyonBuyuklugu({ sermaye: 100000, riskYuzde: 1, fiyat: 50, zararKesYuzde: 15 });
    expect(p.adet).toBe(133);
    expect(p.tutar).toBeCloseTo(6650);
    expect(p.riskTl).toBeCloseTo(997.5);
    expect(p.zararKesFiyati).toBeCloseTo(42.5);
    expect(p.agirlikYuzde).toBeCloseTo(6.65);
    expect(p.sermayeSiniri).toBe(false);
  });

  it("sermayeyi aşan adet önermez", () => {
    const p = pozisyonBuyuklugu({ sermaye: 10000, riskYuzde: 5, fiyat: 100, zararKesYuzde: 2 });
    expect(p.adet).toBe(100);
    expect(p.sermayeSiniri).toBe(true);
  });

  it("eksik ya da geçersiz girdide null döner", () => {
    expect(pozisyonBuyuklugu({ sermaye: 0, riskYuzde: 1, fiyat: 50, zararKesYuzde: 15 })).toBeNull();
    expect(pozisyonBuyuklugu({ sermaye: 1000, riskYuzde: 1, fiyat: NaN, zararKesYuzde: 15 })).toBeNull();
    expect(pozisyonBuyuklugu({ sermaye: 1000, riskYuzde: 1, fiyat: 50, zararKesYuzde: 0 })).toBeNull();
  });
});

describe("fazla yüklenme", () => {
  const olcum = { hisseler: { A: { sektor: "Finans", kotu60: -30 }, D: { sektor: null, kotu60: null } } };
  const satirlar = (agirliklar) =>
    Object.entries(agirliklar).map(([sembol, agirlik]) => ({ sembol, agirlik, deger: agirlik * 1000 }));

  it("sınırı aşan hisseyi ve kötü dönemdeki portföy etkisini verir", () => {
    const u = yuklenmeUyarilari(satirlar({ A: 0.5, C: 0.3, D: 0.2 }), olcum, { hisseSiniri: 40 });
    expect(u).toHaveLength(1);
    expect(u[0]).toMatchObject({ sembol: "A", agirlikYuzde: 50, kotu60: -30 });
    expect(u[0].portfoyEtkisi).toBeCloseTo(-15);
  });

  it("ölçümü olmayan hissede etkiyi boş bırakır, fiyatsızı atlar", () => {
    const u = yuklenmeUyarilari([...satirlar({ D: 0.6 }), { sembol: "E", agirlik: null }], olcum, { hisseSiniri: 40 });
    expect(u).toEqual([{ sembol: "D", agirlikYuzde: 60, kotu60: null, portfoyEtkisi: null }]);
  });
});

describe("ayarlar", () => {
  it("varsayılanlarla başlar, değişiklik telefonda kalır", () => {
    const depo = bellekDepo();
    const a = riskAyarlari(depo);
    expect(a.oku()).toEqual(RISK_VARSAYILAN);
    a.yaz({ zararKesYuzde: 10 });
    expect(riskAyarlari(depo).oku()).toEqual({ ...RISK_VARSAYILAN, zararKesYuzde: 10 });
  });

  it("bozuk ya da aralık dışı değeri varsayılana çevirir", () => {
    const depo = bellekDepo();
    depo.yaz("risk", '{"zararKesYuzde": -5, "riskYuzde": "x", "hisseSiniri": 250}');
    expect(riskAyarlari(depo).oku()).toEqual(RISK_VARSAYILAN);
    depo.yaz("risk", "{bozuk");
    expect(riskAyarlari(depo).oku()).toEqual(RISK_VARSAYILAN);
  });

  it("zarar-kes varsayılanı BIST backtest'indeki %15", () => {
    expect(RISK_VARSAYILAN.zararKesYuzde).toBe(15);
  });
});

describe("ölçüm verisi", () => {
  it("BIST 500 ve izlenen her hissenin kaydı var", () => {
    const semboller = ["bist500.txt", "izlenecekler.txt"].flatMap((d) =>
      readFileSync(resolve(process.cwd(), "..", d), "utf8").split("\n")
        .map((s) => s.split("#")[0].trim().toUpperCase()).filter(Boolean));
    const eksik = semboller.filter((s) => !(s in RISK_OLCUMU.hisseler));
    expect(eksik).toEqual([]);
  });
});
