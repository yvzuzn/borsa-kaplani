import { beforeEach, describe, expect, it, vi } from "vitest";
import { hisseEkraniKur } from "../src/ekran.js";
import { VeriYokHatasi } from "../src/veri.js";

function sahteHisse(sembol, adet = 400) {
  const gunler = [];
  const t = new Date("2025-01-01T00:00:00Z");
  for (let i = 0; i < adet; i++) {
    const k = 100 + i;
    gunler.push({
      tarih: t.toISOString().slice(0, 10),
      acilis: k - 0.5, en_yuksek: k + 1, en_dusuk: k - 1, kapanis: k, hacim: 1000,
      sma20: k - 9.5, sma50: k - 24.5, sma200: null,
      bb_ust: k, bb_orta: k - 9.5, bb_alt: k - 19,
      rsi14: 64.2, macd: 1.2, macd_sinyal: 1.0, macd_hist: 0.2,
    });
    t.setUTCDate(t.getUTCDate() + 1);
  }
  return {
    sembol,
    ozet: { tarih: gunler.at(-1).tarih, fiyat: 1301.5, degisim_yuzde: 2.13, rsi: 64.2, rsi_sinyal: "nötr" },
    gunler,
  };
}

function kur({ hisseler = { THYAO: sahteHisse("THYAO"), ASELS: sahteHisse("ASELS") }, depo = new Map() } = {}) {
  document.body.innerHTML = '<div id="uygulama"></div>';
  const grafik = { guncelle: vi.fn(), temaUygula: vi.fn(), yokEt: vi.fn() };
  const bagimliliklar = {
    listeGetir: vi.fn(async () => Object.keys(hisseler).sort()),
    hisseGetir: vi.fn(async (s) => {
      if (!hisseler[s]) throw new VeriYokHatasi(s);
      return hisseler[s];
    }),
    grafikOlustur: vi.fn(() => grafik),
    depo: { oku: (k) => depo.get(k) ?? null, yaz: (k, v) => depo.set(k, v) },
  };
  const kok = document.getElementById("uygulama");
  return { kok, grafik, bagimliliklar, depo, hazir: hisseEkraniKur(kok, bagimliliklar) };
}

const metin = (kok, secici) => kok.querySelector(secici)?.textContent.trim();

describe("hisse ekranı", () => {
  beforeEach(() => vi.clearAllMocks());

  it("ilk açılışta listedeki ilk hisseyi ve özet kartlarını gösterir", async () => {
    const { kok, hazir } = kur();
    await hazir;
    expect(metin(kok, "[data-alan=sembol]")).toBe("ASELS");
    expect(metin(kok, "[data-alan=fiyat]")).toBe("1.301,50 TL");
    expect(metin(kok, "[data-alan=degisim]")).toBe("+%2,1");
    expect(kok.querySelector("[data-alan=degisim]").dataset.ton).toBe("yukselis");
    expect(metin(kok, "[data-alan=rsi]")).toContain("64");
    expect(metin(kok, "[data-alan=rsi-sinyal]")).toBe("Nötr");
  });

  it("fiyat sınırını aşan sıçrama varsa uyarı gösterir, yoksa gizler", async () => {
    const izfas = sahteHisse("IZFAS");
    izfas.ozet.supheli_sicrama = [{ tarih: "2025-12-09", degisim_yuzde: 38.8 }];
    izfas.ozet.veri_baslangici = "2025-12-09";
    const { kok, hazir } = kur({ hisseler: { IZFAS: izfas, THYAO: sahteHisse("THYAO") } });
    await hazir;
    const uyari = kok.querySelector("[data-alan=sicrama]");
    expect(uyari.hidden).toBe(false);
    expect(uyari.textContent).toContain("9 Ara 2025");
    expect(uyari.textContent).toContain("+%38,8");
    expect(uyari.textContent).toContain("9 Ara 2025 öncesi kullanılmıyor");
    kok.querySelector("#ara").value = "THYAO";
    kok.querySelector("form").dispatchEvent(new Event("submit"));
    await vi.waitFor(() => expect(metin(kok, "[data-alan=sembol]")).toBe("THYAO"));
    expect(uyari.hidden).toBe(true);
  });

  it("son bakılan hisseyi ve aralığı hatırlar", async () => {
    const depo = new Map([["sembol", "THYAO"], ["aralik", "3A"]]);
    const { kok, grafik, hazir } = kur({ depo });
    await hazir;
    expect(metin(kok, "[data-alan=sembol]")).toBe("THYAO");
    expect(kok.querySelector('[data-aralik="3A"]').getAttribute("aria-pressed")).toBe("true");
    const verilen = grafik.guncelle.mock.calls.at(-1)[0];
    expect(verilen.length).toBeGreaterThan(85);
    expect(verilen.length).toBeLessThan(95);
  });

  it("aralık düğmesi grafiğe kesilmiş veriyi verir ve seçimi kaydeder", async () => {
    const { kok, grafik, depo, hazir } = kur();
    await hazir;
    kok.querySelector('[data-aralik="1A"]').click();
    const verilen = grafik.guncelle.mock.calls.at(-1)[0];
    expect(verilen.length).toBeLessThanOrEqual(32);
    expect(depo.get("aralik")).toBe("1A");
    kok.querySelector('[data-aralik="5Y"]').click();
    expect(grafik.guncelle.mock.calls.at(-1)[0]).toHaveLength(400);
  });

  it("aramada öneri gösterir, seçilince hisseyi yükler", async () => {
    const { kok, bagimliliklar, hazir } = kur();
    await hazir;
    const kutu = kok.querySelector("input[type=search]");
    kutu.value = "th";
    kutu.dispatchEvent(new Event("input"));
    const oneri = kok.querySelector("[data-oneri=THYAO]");
    expect(oneri).not.toBeNull();
    oneri.click();
    await vi.waitFor(() => expect(metin(kok, "[data-alan=sembol]")).toBe("THYAO"));
    expect(bagimliliklar.hisseGetir).toHaveBeenLastCalledWith("THYAO");
  });

  it("verisi olmayan sembolde anlaşılır mesaj verir", async () => {
    const { kok, hazir } = kur();
    await hazir;
    const form = kok.querySelector("form");
    kok.querySelector("input[type=search]").value = "kchol";
    form.dispatchEvent(new Event("submit", { cancelable: true }));
    await vi.waitFor(() => expect(metin(kok, "[data-alan=mesaj]")).toContain("KCHOL için veri yok"));
  });

  it("liste boşsa ne yapılacağını söyler", async () => {
    const { kok, hazir } = kur({ hisseler: {} });
    await hazir;
    expect(metin(kok, "[data-alan=mesaj]")).toContain("Henüz hisse verisi yok");
  });

  it("yatırım tavsiyesi uyarısı ekranda", async () => {
    const { kok, hazir } = kur();
    await hazir;
    expect(kok.textContent).toContain("yatırım tavsiyesi değildir");
  });
});

describe("hisse ekranı dışarıdan açma", () => {
  it("verilen sembolle açılır, ac() ile başka hisseye geçer", async () => {
    document.body.innerHTML = '<div id="uygulama"></div>';
    const hisseler = { THYAO: sahteHisse("THYAO"), ASELS: sahteHisse("ASELS") };
    const kok = document.getElementById("uygulama");
    const ekran = await hisseEkraniKur(kok, {
      listeGetir: async () => ["ASELS", "THYAO"],
      hisseGetir: async (s) => hisseler[s],
      grafikOlustur: () => ({ guncelle() {}, temaUygula() {} }),
      depo: { oku: () => "ASELS", yaz() {} },
      sembol: "THYAO",
    });
    expect(metin(kok, "[data-alan=sembol]")).toBe("THYAO");
    await ekran.ac("ASELS");
    expect(metin(kok, "[data-alan=sembol]")).toBe("ASELS");
  });
});

describe("hisse ekranı: başarısız yüklemede eski hisse kalmaz (denetim #28)", () => {
  it("yeni hisse yüklenemezse önceki hissenin sayıları gizlenir", async () => {
    const { kok, hazir } = kur();
    await hazir;
    const form = kok.querySelector("form");
    kok.querySelector("input[type=search]").value = "kchol";
    form.dispatchEvent(new Event("submit", { cancelable: true }));
    await vi.waitFor(() => expect(metin(kok, "[data-alan=mesaj]")).toContain("KCHOL için veri yok"));
    expect(metin(kok, "[data-alan=sembol]")).toBe("–");
    expect(metin(kok, "[data-alan=fiyat]")).toBe("–");
  });

  it("geçersiz sembol mesajı ortak metinden gelir", async () => {
    const { GECERSIZ_SEMBOL } = await import("../src/izleme.js");
    const { kok, hazir } = kur();
    await hazir;
    kok.querySelector("input[type=search]").value = "??";
    kok.querySelector("form").dispatchEvent(new Event("submit", { cancelable: true }));
    await vi.waitFor(() => expect(metin(kok, "[data-alan=mesaj]")).toBe(GECERSIZ_SEMBOL));
  });
});
