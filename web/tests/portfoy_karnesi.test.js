import { describe, expect, it } from "vitest";
import { karneHesapla, karneSerisi, seriDegeri } from "../src/portfoy_karnesi.js";

const gunluk = (noktalar) => ({ ad: "x", aylik: false, noktalar });
const aylik = (noktalar, son_ay) => ({ ad: "TÜFE", aylik: true, son_ay, noktalar });

describe("seriDegeri", () => {
  const s = gunluk([["2026-01-05", 100], ["2026-01-06", 110], ["2026-01-08", 120]]);
  it("o gün ya da öncesindeki son kapanışı verir", () => {
    expect(seriDegeri(s, "2026-01-06")).toBe(110);
    expect(seriDegeri(s, "2026-01-07")).toBe(110); // tatil: önceki kapanış
    expect(seriDegeri(s, "2026-03-01")).toBe(120);
  });
  it("seri başlamadan önceki gün için null", () => {
    expect(seriDegeri(s, "2026-01-04")).toBeNull();
  });
  it("aylık seride ay sonları arasında günlere bileşik dağıtır, son açıklanan aydan sonra sabit", () => {
    const t = aylik([["2026-01-31", 100], ["2026-02-28", 102]], "2026-02");
    expect(seriDegeri(t, "2026-01-31")).toBe(100);
    expect(seriDegeri(t, "2026-02-14")).toBeCloseTo(100 * 1.02 ** (14 / 28), 9);
    expect(seriDegeri(t, "2026-02-28")).toBe(102);
    expect(seriDegeri(t, "2026-03-20")).toBe(102);
    expect(seriDegeri(t, "2026-01-30")).toBeNull();
  });
});

const kiyas = {
  zaman: "2026-03-01T18:45:00+03:00",
  seriler: {
    XU100: { ...gunluk([["2026-01-02", 10000], ["2026-02-02", 11000], ["2026-03-02", 12000]]), ad: "BIST 100" },
    USDTRY: { ...gunluk([["2026-01-02", 40], ["2026-02-02", 40], ["2026-03-02", 42]]), ad: "Dolar" },
  },
};

describe("karneHesapla", () => {
  it("tek alış: aynı parayla endeks ve dolar ne olurdu", () => {
    const islemler = [{ id: 1, tur: "alis", sembol: "THYAO", adet: 100, fiyat: 100, komisyon: 0, tarih: "2026-01-02" }];
    const k = karneHesapla(islemler, 11000, kiyas, "2026-03-02");
    expect(k.yatirilan).toBe(10000);
    expect(k.cekilen).toBe(0);
    expect(k.deger).toBe(11000);
    expect(k.kazanc).toBe(1000);
    expect(k.getiri).toBeCloseTo(10, 9);
    const x = k.kiyaslar.find((s) => s.kod === "XU100");
    expect(x.deger).toBeCloseTo(12000, 9); // 1 birim endeks
    expect(x.kazanc).toBeCloseTo(2000, 9);
    expect(x.getiri).toBeCloseTo(20, 9);
    expect(x.fark).toBeCloseTo(-1000, 9); // sen endeksin 1.000 TL gerisindesin
    const d = k.kiyaslar.find((s) => s.kod === "USDTRY");
    expect(d.deger).toBeCloseTo(10500, 9);
    expect(d.fark).toBeCloseTo(500, 9);
  });

  it("komisyon alışta yatırılan paraya eklenir, satışta alınandan düşülür; satışla çekilen para kıyasta da çekilir", () => {
    const islemler = [
      { id: 1, tur: "alis", sembol: "A", adet: 100, fiyat: 100, komisyon: 20, tarih: "2026-01-02" },
      { id: 2, tur: "satis", sembol: "A", adet: 50, fiyat: 110, komisyon: 10, tarih: "2026-02-02" },
    ];
    // Kalan 50 adet bugün 120 TL → 6.000
    const k = karneHesapla(islemler, 6000, kiyas, "2026-03-02");
    expect(k.yatirilan).toBe(10020);
    expect(k.cekilen).toBe(5490);
    expect(k.kazanc).toBeCloseTo(6000 + 5490 - 10020, 9);
    const x = k.kiyaslar.find((s) => s.kod === "XU100");
    // 10.020 / 10.000 birim alındı, 5.490 / 11.000 birim çekildi; kalan × 12.000
    const birim = 10020 / 10000 - 5490 / 11000;
    expect(x.deger).toBeCloseTo(birim * 12000, 9);
    expect(x.kazanc).toBeCloseTo(birim * 12000 + 5490 - 10020, 9);
    expect(x.fark).toBeCloseTo(6000 - birim * 12000, 9);
  });

  it("getiri dönem içi para ağırlıklı (Modified Dietz): geç yatırılan para daha az ağırlık alır", () => {
    const islemler = [
      { id: 1, tur: "alis", sembol: "A", adet: 10, fiyat: 100, tarih: "2026-01-02" },
      { id: 2, tur: "alis", sembol: "A", adet: 10, fiyat: 100, tarih: "2026-02-01" },
    ];
    // Dönem 2026-01-02 → 2026-03-03: 60 gün; ikinci alış 30. gün, ağırlığı 30/60
    const k = karneHesapla(islemler, 2300, kiyas, "2026-03-03");
    expect(k.getiri).toBeCloseTo((300 / (1000 + 1000 * 0.5)) * 100, 9);
  });

  it("işlem kıyas verisinden eskiyse o kıyas hesaplanmaz, nedeni yazılır", () => {
    const islemler = [{ id: 1, tur: "alis", sembol: "A", adet: 1, fiyat: 100, tarih: "2025-12-01" }];
    const k = karneHesapla(islemler, 120, kiyas, "2026-03-02");
    const x = k.kiyaslar.find((s) => s.kod === "XU100");
    expect(x.deger).toBeNull();
    expect(x.eksik).toMatch(/2 Oca 2026/);
  });

  it("işlem yoksa null", () => {
    expect(karneHesapla([], 0, kiyas, "2026-03-02")).toBeNull();
  });

  it("güncel değer bilinmiyorsa (fiyat yok) kazanç ve fark hesaplanmaz", () => {
    const islemler = [{ id: 1, tur: "alis", sembol: "A", adet: 1, fiyat: 100, tarih: "2026-01-02" }];
    const k = karneHesapla(islemler, null, kiyas, "2026-03-02");
    expect(k.kazanc).toBeNull();
    expect(k.kiyaslar[0].fark).toBeNull();
    expect(k.kiyaslar[0].deger).toBeCloseTo(120, 9); // kıyasın kendisi yine hesaplanır
  });
});

describe("karneSerisi", () => {
  it("her işlem gününde portföy ve kıyas değerleri; son nokta bugünkü değer", () => {
    const islemler = [
      { id: 1, tur: "alis", sembol: "A", adet: 10, fiyat: 1000, tarih: "2026-01-02" },
      { id: 2, tur: "satis", sembol: "A", adet: 5, fiyat: 1100, tarih: "2026-02-02" },
    ];
    const gecmisler = { A: [["2026-01-02", 1000], ["2026-02-02", 1100], ["2026-03-02", 1150]] };
    const s = karneSerisi(islemler, kiyas, gecmisler, "2026-03-03", 6000);
    expect(s.tarihler).toEqual(["2026-01-02", "2026-02-02", "2026-03-02", "2026-03-03"]);
    expect(s.portfoy).toEqual([10000, 5500, 5750, 6000]);
    // Endeks: 1 birim alındı, 5.500/11.000 = 0,5 birim çekildi
    expect(s.kiyaslar.XU100[0]).toBeCloseTo(10000, 9);
    expect(s.kiyaslar.XU100[1]).toBeCloseTo(0.5 * 11000, 9);
    expect(s.kiyaslar.XU100[3]).toBeCloseTo(0.5 * 12000, 9);
  });

  it("hissenin o günkü fiyatı yoksa portföy noktası boş (null)", () => {
    const islemler = [{ id: 1, tur: "alis", sembol: "A", adet: 1, fiyat: 100, tarih: "2026-01-02" }];
    const s = karneSerisi(islemler, kiyas, { A: [["2026-02-02", 110]] }, "2026-03-02", 120);
    expect(s.portfoy).toEqual([null, 110, 120]);
  });

  it("uzun dönemde en fazla N nokta, ilk ve son nokta korunur", () => {
    const noktalar = Array.from({ length: 1000 }, (_, i) =>
      [new Date(Date.UTC(2023, 0, 1) + i * 86400000).toISOString().slice(0, 10), 100 + i]);
    const k2 = { seriler: { XU100: { ad: "BIST 100", aylik: false, noktalar } } };
    const islemler = [{ id: 1, tur: "alis", sembol: "A", adet: 1, fiyat: 100, tarih: "2023-01-01" }];
    const s = karneSerisi(islemler, k2, { A: noktalar }, "2025-09-27", 1099, 120);
    expect(s.tarihler.length).toBeLessThanOrEqual(120);
    expect(s.tarihler[0]).toBe("2023-01-01");
    expect(s.tarihler.at(-1)).toBe("2025-09-27");
  });
});
