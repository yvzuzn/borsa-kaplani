import { describe, expect, it, vi } from "vitest";
import { karneBolumuKur } from "../src/ekranlar/portfoy_karnesi.js";

const KIYAS = {
  zaman: "2026-03-02T18:45:00+03:00",
  seriler: {
    XU100: { ad: "BIST 100", aylik: false, noktalar: [["2026-01-02", 10000], ["2026-02-02", 11000], ["2026-03-02", 12000]] },
    USDTRY: { ad: "Dolar", aylik: false, noktalar: [["2026-01-02", 40], ["2026-03-02", 42]] },
    TUFE: { ad: "Enflasyon (TÜFE)", aylik: true, son_ay: "2026-02",
      noktalar: [["2025-12-31", 100], ["2026-01-31", 103], ["2026-02-28", 105]] },
  },
};
const ISLEMLER = [{ id: 1, tur: "alis", sembol: "THYAO", adet: 100, fiyat: 100, komisyon: 0, tarih: "2026-01-02" }];

function kur({ kiyas = KIYAS, hisseGetir = vi.fn(async () => ({ gunler: [
  { tarih: "2026-01-02", kapanis: 100 }, { tarih: "2026-02-02", kapanis: 105 }, { tarih: "2026-03-02", kapanis: 110 }] })) } = {}) {
  document.body.innerHTML = '<section id="k" hidden></section>';
  const kap = document.getElementById("k");
  const bolum = karneBolumuKur(kap, { kiyasGetir: async () => kiyas, hisseGetir });
  return { kap, bolum, hisseGetir };
}

const satir = (kap, kod) => kap.querySelector(`tr[data-kod="${kod}"]`);

describe("karne bölümü", () => {
  it("işlem yoksa gizli", async () => {
    const { kap, bolum } = kur();
    await bolum.ciz([], { deger: 0, fiyatsizlar: [] }, "2026-03-02");
    expect(kap.hidden).toBe(true);
  });

  it("senin portföyün ve her kıyas için bugünkü değer, kazanç ve fark", async () => {
    const { kap, bolum } = kur();
    await bolum.ciz(ISLEMLER, { deger: 11000, fiyatsizlar: [] }, "2026-03-02");
    expect(kap.hidden).toBe(false);
    expect(satir(kap, "PORTFOY").textContent).toContain("11.000,00");
    expect(satir(kap, "PORTFOY").textContent).toContain("+1.000,00");
    const x = satir(kap, "XU100").textContent;
    expect(x).toContain("BIST 100");
    expect(x).toContain("12.000,00");
    expect(x).toContain("1.000,00 TL geride");
    expect(satir(kap, "USDTRY").textContent).toContain("500,00 TL önde");
    // TÜFE: 2 Ocak'ta 100 × 1,03^(2/31), bugün (son açıklanan ay sonrası) 105
    const tufe = 10000 * 105 / (100 * 1.03 ** (2 / 31));
    expect(satir(kap, "TUFE").textContent).toContain(
      new Intl.NumberFormat("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(tufe));
    expect(kap.textContent).toContain("3 seçenekten 2 tanesini geçtin");
    expect(kap.textContent).toContain("Şub 2026"); // TÜFE'nin son açıklanan ayı
    expect(kap.textContent).toContain("2 Oca 2026");
  });

  it("fiyatı bilinmeyen hisse varsa karne hesaplanmaz, nedeni yazılır", async () => {
    const { kap, bolum } = kur();
    await bolum.ciz(ISLEMLER, { deger: null, fiyatsizlar: ["THYAO"] }, "2026-03-02");
    expect(kap.hidden).toBe(false);
    expect(kap.textContent).toContain("THYAO");
    expect(kap.querySelector("table")).toBeNull();
  });

  it("kıyas dosyası yoksa bölüm gizli", async () => {
    const { kap, bolum } = kur({ kiyas: null });
    await bolum.ciz(ISLEMLER, { deger: 11000, fiyatsizlar: [] }, "2026-03-02");
    expect(kap.hidden).toBe(true);
  });

  it("grafik açılınca işlem yapılan hisselerin geçmişini bir kez indirir ve çizgileri çizer", async () => {
    const { kap, bolum, hisseGetir } = kur();
    await bolum.ciz(ISLEMLER, { deger: 11000, fiyatsizlar: [] }, "2026-03-02");
    expect(hisseGetir).not.toHaveBeenCalled();
    const detay = kap.querySelector("details");
    detay.open = true;
    detay.dispatchEvent(new Event("toggle"));
    await vi.waitFor(() => expect(kap.querySelectorAll("svg polyline").length).toBe(4));
    expect(hisseGetir).toHaveBeenCalledTimes(1);
    expect(hisseGetir).toHaveBeenCalledWith("THYAO");
    expect(kap.querySelector(".karne-lejant").textContent).toContain("Portföyün");
  });

  it("hisse geçmişi alınamazsa portföy çizgisi yerine not", async () => {
    const { kap, bolum } = kur({ hisseGetir: async () => { throw new Error("yok"); } });
    await bolum.ciz(ISLEMLER, { deger: 11000, fiyatsizlar: [] }, "2026-03-02");
    const detay = kap.querySelector("details");
    detay.open = true;
    detay.dispatchEvent(new Event("toggle"));
    await vi.waitFor(() => expect(kap.textContent).toContain("THYAO geçmiş fiyatı alınamadı"));
  });
});
