import { describe, expect, it } from "vitest";
import { hisseEkraniKur } from "../src/ekran.js";
import { duyguEtiketi } from "../src/haber.js";

function sahteHisse(sembol) {
  return {
    sembol,
    ozet: { tarih: "2026-12-09", fiyat: 308.75, degisim_yuzde: 1, rsi: 50, rsi_sinyal: "nötr" },
    gunler: [{ tarih: "2026-12-09", acilis: 1, en_yuksek: 1, en_dusuk: 1, kapanis: 1, hacim: 1 }],
  };
}

function sahteHaber(sembol, bildirimler = null) {
  return {
    sembol,
    tarih: "2026-12-09",
    kaynak: "KAP (kap.org.tr) şirket bildirimleri",
    son_7_gun: { ortalama: 0.42, adet: 3 },
    gunluk: [],
    bildirimler: bildirimler ?? [
      { no: 2, zaman: "2026-12-09T10:15+03:00", konu: "Yeni İş İlişkisi",
        ozet: "450 milyon USD <b>bakım</b> sözleşmesi imzalandı.", skor: 0.81,
        baglanti: "https://www.kap.org.tr/tr/Bildirim/2" },
      { no: 1, zaman: "2026-12-08T19:00+03:00", konu: "Pay Alım Satım Bildirimi",
        ozet: "", skor: -0.05, baglanti: "https://www.kap.org.tr/tr/Bildirim/1" },
    ],
    not: "Skor −1 ile +1 arasıdır.",
    uyari: "Bu bir yatırım tavsiyesi değildir.",
  };
}

async function kur({ haberler = { THYAO: sahteHaber("THYAO") }, haberGetir } = {}) {
  document.body.innerHTML = '<div id="uygulama"></div>';
  const kok = document.getElementById("uygulama");
  await hisseEkraniKur(kok, {
    listeGetir: async () => ["ASELS", "THYAO"],
    hisseGetir: async (s) => sahteHisse(s),
    haberGetir: haberGetir ?? (async (s) => haberler[s] ?? null),
    grafikOlustur: () => ({ guncelle() {}, temaUygula() {} }),
    depo: { oku: () => null, yaz() {} },
    sembol: "THYAO",
  });
  await new Promise((r) => setTimeout(r, 0));
  return kok;
}

describe("duygu etiketi", () => {
  it("eşik ±0,2: olumlu, nötr, olumsuz eğilim", () => {
    expect(duyguEtiketi(0.42)).toEqual({ metin: "Olumlu eğilim", ton: "yukselis" });
    expect(duyguEtiketi(0.1)).toEqual({ metin: "Nötr", ton: "notr" });
    expect(duyguEtiketi(-0.2)).toEqual({ metin: "Olumsuz eğilim", ton: "dusus" });
    expect(duyguEtiketi(null)).toEqual({ metin: "Bildirim yok", ton: "notr" });
  });
});

describe("hisse ekranında KAP haber kartı", () => {
  it("7 günlük ortalamayı, bildirimleri ve kaynağı gösterir", async () => {
    const kok = await kur();
    const kart = kok.querySelector("[data-alan=haber]");
    expect(kart.hidden).toBe(false);
    expect(kart.textContent).toContain("+0,42");
    expect(kart.textContent).toContain("Olumlu eğilim");
    expect(kart.textContent).toContain("3 bildirim");
    expect(kart.querySelectorAll("li").length).toBe(2);
    expect(kart.textContent).toContain("Yeni İş İlişkisi");
    expect(kart.querySelector("a").getAttribute("href")).toBe("https://www.kap.org.tr/tr/Bildirim/2");
    expect(kart.textContent).toContain("KAP");
  });

  it("bildirim metnini HTML olarak işlemez", async () => {
    const kok = await kur();
    expect(kok.querySelector("[data-alan=haber] b")).toBeNull();
    expect(kok.querySelector("[data-alan=haber]").textContent).toContain("<b>bakım</b>");
  });

  it("haber dosyası yoksa kart gizli kalır, ekran bozulmaz", async () => {
    const kok = await kur({ haberler: {} });
    expect(kok.querySelector("[data-alan=haber]").hidden).toBe(true);
    expect(kok.querySelector("[data-alan=sembol]").textContent).toBe("THYAO");
  });

  it("haber alınırken hata olursa kart gizli kalır", async () => {
    const kok = await kur({ haberGetir: async () => { throw new Error("ağ"); } });
    expect(kok.querySelector("[data-alan=haber]").hidden).toBe(true);
  });

  it("hiç AL/SAT dili kullanmaz", async () => {
    const kok = await kur();
    expect(kok.querySelector("[data-alan=haber]").textContent).not.toMatch(/\b(AL|SAT)\b/);
  });
});

describe("haber kartı tarihi (denetim #28)", () => {
  it("'son 7 gün'ün hangi tarihe göre olduğunu yazar", async () => {
    const { haberKartiHtml } = await import("../src/haber.js");
    const html = haberKartiHtml({ tarih: "2026-12-09", son_7_gun: { ortalama: 0.3, adet: 2 }, bildirimler: [] });
    expect(html).toContain("9 Ara 2026");
  });
});
