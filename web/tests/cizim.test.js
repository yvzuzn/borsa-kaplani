// cizim.js: grafikteki yatay ve trend çizgilerinin saklanması (telefonda, hisse başına).
import { describe, expect, it } from "vitest";
import { cizimDeposu, gorunurTrendler } from "../src/cizim.js";

const bellek = () => {
  const m = new Map();
  return { m, oku: (k) => m.get(k) ?? null, yaz: (k, v) => m.set(k, v) };
};

describe("cizimDeposu", () => {
  it("boş hisse için boş çizim verir", () => {
    expect(cizimDeposu(bellek()).oku("THYAO")).toEqual({ yataylar: [], trendler: { gunici: [], gunluk: [] } });
  });

  it("yatay çizgi tüm aralıklarda ortak, trend çizgisi gün içi / günlük ayrı saklanır", () => {
    const d = bellek();
    const c = cizimDeposu(d);
    c.yatayEkle("THYAO", 312.5);
    c.trendEkle("THYAO", "gunici", { t1: 200, f1: 10, t2: 100, f2: 12 });
    c.trendEkle("THYAO", "gunluk", { t1: "2026-12-01", f1: 300, t2: "2026-12-08", f2: 310 });
    // Yeni bir depo örneği aynı veriyi okur (telefonda kalıcı).
    const tekrar = cizimDeposu(d).oku("THYAO");
    expect(tekrar.yataylar).toEqual([312.5]);
    // Noktalar zamana göre sıralanır (grafik artan zaman ister).
    expect(tekrar.trendler.gunici).toEqual([{ t1: 100, f1: 12, t2: 200, f2: 10 }]);
    expect(tekrar.trendler.gunluk).toHaveLength(1);
    expect(cizimDeposu(d).oku("ASELS").yataylar).toEqual([]);
  });

  it("aynı zamandaki iki nokta trend çizgisi olmaz", () => {
    const c = cizimDeposu(bellek());
    expect(c.trendEkle("THYAO", "gunici", { t1: 5, f1: 1, t2: 5, f2: 2 })).toBe(false);
    expect(c.oku("THYAO").trendler.gunici).toEqual([]);
  });

  it("geri al son eklenen çizimi siler, temizle hissenin tüm çizimlerini siler", () => {
    const c = cizimDeposu(bellek());
    c.yatayEkle("THYAO", 1);
    c.trendEkle("THYAO", "gunici", { t1: 1, f1: 1, t2: 2, f2: 2 });
    c.yatayEkle("THYAO", 3);
    c.geriAl("THYAO");
    expect(c.oku("THYAO").yataylar).toEqual([1]);
    c.geriAl("THYAO");
    expect(c.oku("THYAO").trendler.gunici).toEqual([]);
    c.temizle("THYAO");
    expect(c.oku("THYAO").yataylar).toEqual([]);
  });

  it("bozuk kayıt uygulamayı bozmaz", () => {
    const d = bellek();
    d.yaz("cizim.THYAO", "{bozuk");
    expect(cizimDeposu(d).oku("THYAO").yataylar).toEqual([]);
  });
});

describe("gorunurTrendler", () => {
  it("yalnız iki ucu da grafikteki veri aralığında olan çizgileri verir", () => {
    const t = [{ t1: 1, t2: 5 }, { t1: 3, t2: 9 }, { t1: 0, t2: 2 }];
    expect(gorunurTrendler(t, 1, 8)).toEqual([{ t1: 1, t2: 5 }]);
    expect(gorunurTrendler([{ t1: "2026-01-02", t2: "2026-02-01" }], "2026-01-01", "2026-03-01")).toHaveLength(1);
  });
});
