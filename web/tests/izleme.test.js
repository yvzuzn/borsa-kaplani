import { describe, expect, it, vi } from "vitest";
import { izlemeListesi, izlemeSatirlari } from "../src/izleme.js";
import { izlemeEkraniKur } from "../src/ekranlar/izleme.js";

function bellekDepo(baslangic = {}) {
  const m = new Map(Object.entries(baslangic));
  return { oku: (k) => m.get(k) ?? null, yaz: (k, v) => m.set(k, v), ham: m };
}

describe("izlemeListesi", () => {
  it("başta boş, eklenen sembolü düzeltip saklar", () => {
    const depo = bellekDepo();
    const liste = izlemeListesi(depo);
    expect(liste.oku()).toEqual([]);
    expect(liste.ekle(" thyao.is ")).toBe("THYAO");
    expect(liste.oku()).toEqual(["THYAO"]);
    expect(JSON.parse(depo.ham.get("izleme"))).toEqual(["THYAO"]);
    // Yeni nesne aynı depodan okur (uygulama yeniden açılınca).
    expect(izlemeListesi(depo).oku()).toEqual(["THYAO"]);
  });

  it("aynı hisseyi iki kez eklemez, sırayı korur", () => {
    const liste = izlemeListesi(bellekDepo());
    liste.ekle("ASELS");
    liste.ekle("THYAO");
    liste.ekle("asels");
    expect(liste.oku()).toEqual(["ASELS", "THYAO"]);
  });

  it("geçersiz sembolde anlaşılır hata verir", () => {
    const liste = izlemeListesi(bellekDepo());
    expect(() => liste.ekle("")).toThrow("Sembolü harf ve rakamla yaz");
    expect(() => liste.ekle("TH YAO")).toThrow("Sembolü harf ve rakamla yaz");
  });

  it("çıkarır, olmayanı çıkarmak hata vermez", () => {
    const liste = izlemeListesi(bellekDepo());
    liste.ekle("ASELS");
    liste.ekle("THYAO");
    liste.cikar("asels");
    liste.cikar("GARAN");
    expect(liste.oku()).toEqual(["THYAO"]);
  });

  it("bozuk kayıtta boş liste ile devam eder", () => {
    expect(izlemeListesi(bellekDepo({ izleme: "{bozuk" })).oku()).toEqual([]);
    expect(izlemeListesi(bellekDepo({ izleme: '"THYAO"' })).oku()).toEqual([]);
  });
});

describe("izlemeSatirlari", () => {
  it("özeti olanı doldurur, olmayanı veri yok olarak işaretler", () => {
    const ozetler = { THYAO: { tarih: "2026-12-09", fiyat: 301.5, degisim_yuzde: 2.1, rsi: 58, rsi_sinyal: "nötr" } };
    expect(izlemeSatirlari(["THYAO", "KCHOL"], ozetler)).toEqual([
      { sembol: "THYAO", veriVar: true, fiyat: 301.5, degisim_yuzde: 2.1, rsi: 58, rsi_sinyal: "nötr", ertesi_gun: null, beklenen: null },
      { sembol: "KCHOL", veriVar: false, fiyat: null, degisim_yuzde: null, rsi: null, rsi_sinyal: null, ertesi_gun: null, beklenen: null },
    ]);
  });
});

// --- Ekran -------------------------------------------------------------------

const OZETLER = {
  THYAO: { tarih: "2026-12-09", fiyat: 301.5, degisim_yuzde: 2.13, rsi: 58.2, rsi_sinyal: "nötr",
           ertesi_gun: { tarih: "2026-12-10", alt_yuzde: -2.13, ust_yuzde: 2.31, isabet: 78.6 },
           beklenen: { tarih: "2026-12-10", yuzde: 0.83, guvenilir: false, yon_dogrulugu: 50.4, yuzde_5: -1.2, guvenilir_5: false } },
  ASELS: { tarih: "2026-12-09", fiyat: 67.96, degisim_yuzde: -1.13, rsi: 74.1, rsi_sinyal: "aşırı alım" },
};

async function kur(baslangic = { izleme: '["THYAO","ASELS"]' }) {
  document.body.innerHTML = '<div id="k"></div>';
  const kok = document.getElementById("k");
  const hisseAc = vi.fn();
  const depo = bellekDepo(baslangic);
  const ekran = await izlemeEkraniKur(kok, { ozetGetir: async () => OZETLER, depo, hisseAc });
  return { kok, hisseAc, depo, ekran };
}

const satirlar = (kok) => [...kok.querySelectorAll("tbody tr")];
const hucreler = (tr) => [...tr.querySelectorAll("td")].map((td) => td.textContent.trim());

describe("izleme ekranı", () => {
  it("her hisse için son fiyat, günlük % ve RSI sinyalini tabloda gösterir", async () => {
    const { kok } = await kur();
    const basliklar = [...kok.querySelectorAll("thead th")].map((th) => th.textContent.trim());
    expect(basliklar.slice(0, 4)).toEqual(["Hisse", "Son fiyat", "Günlük", "RSI"]);
    const [thyao, asels] = satirlar(kok);
    expect(hucreler(thyao).slice(0, 4)).toEqual(["THYAO", "301,50", "+%2,1", "Nötr"]);
    expect(hucreler(asels).slice(0, 4)).toEqual(["ASELS", "67,96", "-%1,1", "Aşırı alım"]);
    expect(asels.querySelector("[data-ton=dusus]")).not.toBeNull();
  });

  it("ertesi gün %80 aralığını gösterir, yoksa tire koyar", async () => {
    const { kok } = await kur();
    const basliklar = [...kok.querySelectorAll("thead th")].map((th) => th.textContent.trim());
    expect(basliklar[4]).toBe("Yarın (%80)");
    const [thyao, asels] = satirlar(kok);
    expect(hucreler(thyao)[4]).toMatch(/^-%2,1 \/ \+%2,3/);
    expect(hucreler(asels)[4]).toBe("–");
  });

  it("beklenen yarınki değişimi gösterir, güvenilmez yazmaz, yoksa tire koyar", async () => {
    const { kok } = await kur();
    const basliklar = [...kok.querySelectorAll("thead th")].map((th) => th.textContent.trim());
    expect(basliklar[5]).toBe("Beklenen");
    const [thyao, asels] = satirlar(kok);
    expect(hucreler(thyao)[5]).toMatch(/^\+%0,8/);
    expect(hucreler(thyao)[5]).not.toMatch(/güven/i);
    expect(hucreler(asels)[5]).toBe("–");
  });

  it("hisse ekler ve kalıcı saklar", async () => {
    const { kok, depo } = await kur({});
    expect(kok.textContent).toContain("Listen boş");
    kok.querySelector("input").value = "garan";
    kok.querySelector("form").dispatchEvent(new Event("submit", { cancelable: true }));
    await vi.waitFor(() => expect(satirlar(kok)).toHaveLength(1));
    expect(hucreler(satirlar(kok)[0])[0]).toBe("GARAN");
    expect(hucreler(satirlar(kok)[0])[1]).toBe("Veri yok");
    expect(JSON.parse(depo.ham.get("izleme"))).toEqual(["GARAN"]);
    expect(kok.querySelector("input").value).toBe("");
  });

  it("geçersiz girişte mesaj gösterir, listeyi değiştirmez", async () => {
    const { kok } = await kur();
    kok.querySelector("input").value = "?!";
    kok.querySelector("form").dispatchEvent(new Event("submit", { cancelable: true }));
    expect(kok.querySelector("[data-alan=mesaj]").textContent).toContain("Sembolü harf ve rakamla yaz");
    expect(satirlar(kok)).toHaveLength(2);
  });

  it("Çıkar düğmesi hisseyi listeden siler, grafiği açmaz", async () => {
    const { kok, hisseAc, depo } = await kur();
    kok.querySelector('[data-cikar="THYAO"]').click();
    expect(satirlar(kok).map((tr) => hucreler(tr)[0])).toEqual(["ASELS"]);
    expect(JSON.parse(depo.ham.get("izleme"))).toEqual(["ASELS"]);
    expect(hisseAc).not.toHaveBeenCalled();
  });

  it("satıra dokununca grafik o hisseyle açılır", async () => {
    const { kok, hisseAc } = await kur();
    satirlar(kok)[1].querySelector("td").click();
    expect(hisseAc).toHaveBeenCalledWith("ASELS");
  });

  it("satıra klavyeyle de ulaşılır", async () => {
    const { kok, hisseAc } = await kur();
    const baglanti = satirlar(kok)[0].querySelector("a");
    expect(baglanti.getAttribute("href")).toBe("#/hisse/THYAO");
  });
});

describe("izleme ekranı: eski fiyat uyarısı (denetim #6)", () => {
  it("fiyatı en yeni tarihten eski olan hissede tarihini yazar", async () => {
    document.body.innerHTML = '<div id="k"></div>';
    const kok = document.getElementById("k");
    const ozetler = { ...OZETLER, ASELS: { ...OZETLER.ASELS, tarih: "2026-12-04" } };
    await izlemeEkraniKur(kok, { ozetGetir: async () => ozetler, depo: bellekDepo({ izleme: '["THYAO","ASELS"]' }), hisseAc: vi.fn() });
    const [thyao, asels] = [...kok.querySelectorAll("tbody tr")];
    expect(asels.querySelector(".sembol").textContent).toContain("4 Ara 2026 fiyatı");
    expect(thyao.querySelector(".sembol").textContent).not.toContain("fiyatı");
    expect(kok.querySelector("[data-alan=dipnot]").textContent).toContain("ASELS");
  });
});

describe("izleme ekranı: yarın aralığının geçmiş isabeti (denetim #21)", () => {
  it("aralığın geçmişte ne kadar tuttuğunu hücrede yazar, güvenme uyarısı yazmaz", async () => {
    document.body.innerHTML = '<div id="k"></div>';
    const kok = document.getElementById("k");
    const ozetler = {
      THYAO: { ...OZETLER.THYAO, ertesi_gun: { ...OZETLER.THYAO.ertesi_gun, guvenilir: true } },
      ASELS: { ...OZETLER.ASELS, ertesi_gun: { tarih: "2026-12-10", alt_yuzde: -3, ust_yuzde: 3, isabet: 74.0, guvenilir: false } },
    };
    await izlemeEkraniKur(kok, { ozetGetir: async () => ozetler, depo: bellekDepo({ izleme: '["THYAO","ASELS"]' }), hisseAc: vi.fn() });
    const [thyao, asels] = [...kok.querySelectorAll("tbody tr")];
    expect(thyao.querySelector(".yarin").textContent).toContain("tuttu %79");
    expect(asels.querySelector(".yarin").textContent).toContain("tuttu %74");
    expect(asels.querySelector(".yarin").textContent).not.toMatch(/güven/i);
  });
});

describe("izleme listesi: bozuk kayıt (denetim #28)", () => {
  it("telefondaki listede geçersiz sembol varsa atlar (HTML olarak işlemez)", () => {
    const d = bellekDepo({ izleme: '["THYAO","<img src=x onerror=alert(1)>",5]' });
    expect(izlemeListesi(d).oku()).toEqual(["THYAO"]);
  });
});

describe("izleme ekranı: anlık fiyat", () => {
  it("fiyatlar canlıysa dipnot kapanış yerine son işlem saatini yazar", async () => {
    document.body.innerHTML = '<div id="k"></div>';
    const kok = document.getElementById("k");
    const ozetler = { ...OZETLER, THYAO: { ...OZETLER.THYAO, tarih: "2026-12-10", canli_zaman: 1796903160 }, ASELS: { ...OZETLER.ASELS, tarih: "2026-12-10", canli_zaman: 1796903160 - 60 } };
    await izlemeEkraniKur(kok, { ozetGetir: async () => ozetler, depo: bellekDepo({ izleme: '["THYAO","ASELS"]' }), hisseAc: vi.fn() });
    const dipnot = kok.querySelector("[data-alan=dipnot]").textContent;
    expect(dipnot).toContain("Anlık fiyatlar, son işlem 10 Ara 2026, 14:46 (~15 dk gecikmeli)");
    expect(dipnot).not.toContain("kapanışı");
  });
});
