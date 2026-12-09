import { describe, expect, it } from "vitest";
import { pozisyonlar, portfoyOzeti, PortfoyHatasi } from "../src/portfoy.js";

let sayac = 0;
const alis = (sembol, adet, fiyat, tarih = "2026-01-10") => ({ id: ++sayac, tur: "alis", sembol, adet, fiyat, tarih });
const satis = (sembol, adet, fiyat, tarih = "2026-06-10") => ({ id: ++sayac, tur: "satis", sembol, adet, fiyat, tarih });
const ozet = (fiyat) => ({ tarih: "2026-12-09", fiyat, degisim_yuzde: 0, rsi: 50, rsi_sinyal: "nötr" });

describe("pozisyonlar – ortalama maliyet", () => {
  it("aynı hisseyi farklı fiyatlardan alınca ağırlıklı ortalama alır", () => {
    const p = pozisyonlar([alis("THYAO", 100, 280), alis("THYAO", 100, 300)]).get("THYAO");
    expect(p.adet).toBe(200);
    expect(p.ortMaliyet).toBe(290);
    expect(p.maliyet).toBe(58000);
  });

  it("farklı adetlerle ağırlıklı ortalama", () => {
    // 10 × 100 + 30 × 120 = 4600 → 4600 / 40 = 115
    const p = pozisyonlar([alis("ASELS", 10, 100), alis("ASELS", 30, 120)]).get("ASELS");
    expect(p.ortMaliyet).toBe(115);
  });

  it("kısmi satış adedi düşürür, ortalama maliyeti değiştirmez, kârı gerçekleşmiş sayar", () => {
    const p = pozisyonlar([
      alis("THYAO", 100, 280), alis("THYAO", 100, 300), satis("THYAO", 50, 310),
    ]).get("THYAO");
    expect(p.adet).toBe(150);
    expect(p.ortMaliyet).toBe(290);
    expect(p.maliyet).toBe(43500);
    expect(p.gerceklesenKz).toBe(1000); // (310 − 290) × 50
  });

  it("zararına kısmi satış eksi gerçekleşen K/Z verir", () => {
    const p = pozisyonlar([alis("GARAN", 100, 50), satis("GARAN", 40, 45)]).get("GARAN");
    expect(p.adet).toBe(60);
    expect(p.gerceklesenKz).toBe(-200);
  });

  it("satıştan sonra yeni alım ortalamayı kalan maliyetle birlikte hesaplar", () => {
    // 100 × 280 + 100 × 300 → 200 @ 290; 150 sat → 50 @ 290; 50 × 330 al → 100 @ 310
    const p = pozisyonlar([
      alis("THYAO", 100, 280), alis("THYAO", 100, 300),
      satis("THYAO", 150, 320, "2026-03-01"), alis("THYAO", 50, 330, "2026-04-01"),
    ]).get("THYAO");
    expect(p.adet).toBe(100);
    expect(p.ortMaliyet).toBe(310);
    expect(p.gerceklesenKz).toBe(4500); // (320 − 290) × 150
  });

  it("tamamı satılınca adet sıfır, sonraki alım yeni ortalamayla başlar", () => {
    const p = pozisyonlar([
      alis("BIMAS", 10, 400, "2026-01-01"), satis("BIMAS", 10, 450, "2026-02-01"),
      alis("BIMAS", 5, 500, "2026-03-01"),
    ]).get("BIMAS");
    expect(p.adet).toBe(5);
    expect(p.ortMaliyet).toBe(500);
    expect(p.gerceklesenKz).toBe(500);
  });

  it("işlemleri girilme sırasına değil tarihe göre işler", () => {
    const p = pozisyonlar([
      satis("EREGL", 5, 60, "2026-05-01"), alis("EREGL", 10, 50, "2026-01-01"),
    ]).get("EREGL");
    expect(p.adet).toBe(5);
    expect(p.gerceklesenKz).toBe(50);
  });

  it("eldekinden fazla satışta anlaşılır hata verir", () => {
    expect(() => pozisyonlar([alis("THYAO", 10, 100), satis("THYAO", 11, 120)]))
      .toThrow(new PortfoyHatasi("THYAO: 2026-06-10 tarihinde elde 10 adet var, 11 adet satılamaz."));
  });

  it("alıştan önceki tarihli satışı reddeder", () => {
    expect(() => pozisyonlar([alis("THYAO", 10, 100, "2026-05-01"), satis("THYAO", 5, 120, "2026-04-01")]))
      .toThrow(PortfoyHatasi);
  });

  it("kuruşlu fiyatlarda yuvarlama hatası birikmez", () => {
    const p = pozisyonlar([alis("SASA", 3, 0.1), alis("SASA", 3, 0.2)]).get("SASA");
    expect(p.maliyet).toBe(0.9);
    expect(p.ortMaliyet).toBe(0.15);
  });
});

describe("portfoyOzeti", () => {
  it("güncel değer ve kâr/zarar (TL ve %)", () => {
    const { satirlar } = portfoyOzeti(
      [alis("THYAO", 100, 280), alis("THYAO", 100, 300)],
      { THYAO: ozet(301.5) }
    );
    const s = satirlar[0];
    expect(s.sembol).toBe("THYAO");
    expect(s.deger).toBe(60300);
    expect(s.kzTl).toBe(2300);
    expect(s.kzYuzde).toBeCloseTo(3.966, 2);
  });

  it("kısmi satıştan sonra kalan adetle değerler ve toplam gerçekleşen K/Z", () => {
    const { satirlar, toplam } = portfoyOzeti(
      [alis("THYAO", 100, 280), alis("THYAO", 100, 300), satis("THYAO", 50, 310)],
      { THYAO: ozet(301.5) }
    );
    expect(satirlar[0].adet).toBe(150);
    expect(satirlar[0].kzTl).toBe(1725); // (301,5 − 290) × 150
    expect(toplam.gerceklesenKz).toBe(1000);
  });

  it("ağırlıkların toplamı 1, satırlar değere göre büyükten küçüğe", () => {
    const { satirlar } = portfoyOzeti(
      [alis("THYAO", 10, 100), alis("ASELS", 10, 100), alis("GARAN", 10, 100)],
      { THYAO: ozet(100), ASELS: ozet(300), GARAN: ozet(100) }
    );
    expect(satirlar.map((s) => s.sembol)).toEqual(["ASELS", "THYAO", "GARAN"]);
    expect(satirlar[0].agirlik).toBeCloseTo(0.6);
    expect(satirlar.reduce((t, s) => t + s.agirlik, 0)).toBeCloseTo(1);
  });

  it("fiyatı olmayan hisse toplamda atlanır, fiyatsızlar listesine girer", () => {
    const { satirlar, toplam } = portfoyOzeti(
      [alis("THYAO", 10, 100), alis("KCHOL", 10, 200)],
      { THYAO: ozet(110) }
    );
    const kchol = satirlar.find((s) => s.sembol === "KCHOL");
    expect(kchol.guncel).toBeNull();
    expect(kchol.kzTl).toBeNull();
    expect(kchol.agirlik).toBeNull();
    expect(toplam).toMatchObject({
      deger: 1100, maliyet: 1000, kzTl: 100, kzYuzde: 10, gerceklesenKz: 0, fiyatsizlar: ["KCHOL"],
    });
  });

  it("tamamen satılan hisse satırlarda yok, gerçekleşen K/Z toplamda var", () => {
    const { satirlar, toplam } = portfoyOzeti(
      [alis("BIMAS", 10, 400, "2026-01-01"), satis("BIMAS", 10, 450, "2026-02-01")],
      { BIMAS: ozet(500) }
    );
    expect(satirlar).toEqual([]);
    expect(toplam.gerceklesenKz).toBe(500);
    expect(toplam.deger).toBe(0);
    expect(toplam.kzYuzde).toBeNull();
  });
});


describe("komisyon (denetim #11)", () => {
  it("alış komisyonu maliyete eklenir, satış komisyonu gelirden düşülür", () => {
    const p = pozisyonlar([
      { ...alis("THYAO", 100, 280), komisyon: 20 },
      { ...satis("THYAO", 50, 300), komisyon: 10 },
    ]).get("THYAO");
    expect(p.ortMaliyet).toBe(280.2);           // (28000 + 20) / 100
    expect(p.gerceklesenKz).toBe(980);          // 50 × 300 − 10 − 50 × 280,2
  });

  it("komisyon alanı olmayan eski kayıtlar 0 sayılır", () => {
    expect(pozisyonlar([alis("THYAO", 10, 100)]).get("THYAO").maliyet).toBe(1000);
  });
});

describe("fiyat tarihleri (denetim #6) ve fiyat yokken toplam (denetim #8)", () => {
  it("her satır kendi fiyat tarihini taşır, en yeni tarihten eskiyse işaretlenir", () => {
    const o = portfoyOzeti([alis("THYAO", 10, 100), alis("ASELS", 10, 50)], {
      THYAO: ozet(110), ASELS: { ...ozet(60), tarih: "2026-12-04" },
    });
    const thy = o.satirlar.find((s) => s.sembol === "THYAO");
    const asl = o.satirlar.find((s) => s.sembol === "ASELS");
    expect(thy.fiyatTarihi).toBe("2026-12-09");
    expect(thy.eskiFiyat).toBe(false);
    expect(asl.eskiFiyat).toBe(true);
    expect(o.toplam.fiyatTarihi).toBe("2026-12-09");
    expect(o.toplam.eskiFiyatlilar).toEqual(["ASELS"]);
  });

  it("elde hisse var ama hiç fiyat yoksa toplam 0 değil, bilinmiyor (null)", () => {
    const o = portfoyOzeti([alis("THYAO", 10, 100)], {});
    expect(o.toplam.deger).toBeNull();
    expect(o.toplam.kzTl).toBeNull();
  });

  it("portföy boşsa toplam 0", () => {
    expect(portfoyOzeti([], {}).toplam.deger).toBe(0);
  });
});
