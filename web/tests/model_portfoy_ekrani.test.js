import { describe, expect, it, vi } from "vitest";
import { modelPortfoyEkraniKur, karsilastirmaSvg } from "../src/ekranlar/model_portfoy.js";

const VERI = {
  durum: {
    baslangic: "2026-12-11", son_gun: "2026-12-15", nakit: 60123.45,
    pozisyonlar: [
      { sembol: "THYAO", adet: 60, alis_fiyati: 330, alis_tarihi: "2026-12-14", maliyet: 19839.6, son_fiyat: 340, son_tarih: "2026-12-15" },
      { sembol: "ASELS", adet: 200, alis_fiyati: 100, alis_tarihi: "2026-12-14", maliyet: 20040, son_fiyat: 95, son_tarih: "2026-12-15" },
    ],
    emirler: [
      { tur: "satis", sembol: "ASELS", karar: "2026-12-15", neden: "Zarar kes: alış fiyatının %15 altına indi" },
      { tur: "alis", sembol: "GARAN", karar: "2026-12-15", neden: "Öneri listesinde" },
    ],
    islemler: [
      { tarih: "2026-12-14", tur: "alis", sembol: "THYAO", adet: 60, fiyat: 330, tutar: 19839.6, neden: "Öneri listesinde" },
      { tarih: "2026-12-15", tur: "satis", sembol: "EREGL", adet: 10, fiyat: 50, tutar: 499, kz: -12.5, neden: "x" },
    ],
    iptaller: [],
    gunluk: [
      { tarih: "2026-12-11", deger: 100000, endeks: 10000 },
      { tarih: "2026-12-14", deger: 100500, endeks: 10050 },
      { tarih: "2026-12-15", deger: 101000, endeks: 9900 },
    ],
  },
  ozet: { baslangic: "2026-12-11", son_gun: "2026-12-15", deger: 101000, nakit: 60123.45, getiri_yuzde: 1,
    endeks_yuzde: -1, fark_puan: 2, satis_sayisi: 1, kazanan: 0 },
  kurallar: ["Başlangıç: 100.000 TL sanal nakit", "En çok 5 hisse"],
};

async function kur(veri = VERI) {
  document.body.innerHTML = '<div id="k"></div>';
  const kok = document.getElementById("k");
  const getir = vi.fn(async () => veri);
  const ekran = await modelPortfoyEkraniKur(kok, { sanalPortfoyGetir: getir });
  return { kok, getir, ekran };
}
const metin = (kok, alan) => kok.querySelector(`[data-alan="${alan}"]`).textContent.replace(/\s+/g, " ").trim();

describe("model portföy ekranı", () => {
  it("değer, getiri ve BIST 100 farkını gösterir", async () => {
    const { kok } = await kur();
    expect(metin(kok, "deger")).toBe("101.000,00 TL");
    expect(metin(kok, "getiri")).toBe("+%1,0");
    expect(metin(kok, "endeks")).toBe("-%1,0");
    expect(metin(kok, "fark")).toContain("BIST 100'ü 2,0 puan geçti");
    expect(metin(kok, "donem")).toContain("11 Ara 2026");
    expect(kok.querySelector("[data-alan=grafik] svg")).not.toBeNull();
  });

  it("eldeki hisseleri K/Z ile, yarınki emirleri ve işlemleri listeler", async () => {
    const { kok } = await kur();
    const satirlar = [...kok.querySelectorAll("[data-alan=hisseler] tbody tr")];
    expect(satirlar.map((s) => s.dataset.sembol)).toEqual(["THYAO", "ASELS"]);
    expect(satirlar[0].textContent).toContain("60 adet");
    expect(satirlar[0].querySelector("[data-ton]").dataset.ton).toBe("yukselis");
    expect(satirlar[1].querySelector("[data-ton]").dataset.ton).toBe("dusus");
    const emirler = metin(kok, "emirler");
    expect(emirler).toContain("Sat ASELS");
    expect(emirler).toContain("Zarar kes");
    expect(emirler).toContain("Al GARAN");
    const islemler = [...kok.querySelectorAll("[data-alan=islemler] li")].map((l) => l.textContent);
    expect(islemler[0]).toContain("EREGL"); // en yeni önce
    expect(metin(kok, "kurallar")).toContain("En çok 5 hisse");
  });

  it("henüz başlamadıysa ne zaman başlayacağını söyler", async () => {
    const { kok } = await kur(null);
    expect(metin(kok, "mesaj")).toContain("ilk kapanış çalışmasında başlar");
    expect(kok.querySelector("[data-alan=govde]").hidden).toBe(true);
  });

  it("ilk gün: hisse yok, yarın alınacaklar görünür, endeks yoksa tire", async () => {
    const veri = { ...VERI, durum: { ...VERI.durum, pozisyonlar: [], islemler: [], gunluk: [VERI.durum.gunluk[0]] },
      ozet: { ...VERI.ozet, deger: 100000, getiri_yuzde: 0, endeks_yuzde: null, fark_puan: null } };
    const { kok } = await kur(veri);
    expect(metin(kok, "hisseler-bos")).toContain("Henüz hisse yok");
    expect(metin(kok, "endeks")).toBe("–");
    expect(kok.querySelector("[data-alan=grafik]").hidden).toBe(true);
  });

  it("yenile verıyı yeniden okur", async () => {
    const { ekran, getir } = await kur();
    await ekran.yenile();
    expect(getir).toHaveBeenCalledTimes(2);
  });
});

describe("karşılaştırma grafiği", () => {
  it("iki çizgi: portföy ve BIST 100 (başlangıç = 100)", () => {
    const svg = karsilastirmaSvg(VERI.durum.gunluk);
    expect(svg).toContain('data-cizim="portfoy"');
    expect(svg).toContain('data-cizim="endeks"');
  });
  it("endeksi eksik günler çizgiyi bozmaz", () => {
    const svg = karsilastirmaSvg([{ tarih: "a", deger: 100000, endeks: null }, { tarih: "b", deger: 101000, endeks: null }]);
    expect(svg).toContain('data-cizim="portfoy"');
    expect(svg).not.toContain('data-cizim="endeks"');
    expect(svg).not.toContain("NaN");
  });
});
