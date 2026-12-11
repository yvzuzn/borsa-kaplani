// Hisse ekranı: gün içi grafik (1G/5G), mum seçimi ve çizim araçları.
import { beforeEach, describe, expect, it, vi } from "vitest";
import { hisseEkraniKur } from "../src/ekran.js";

function sahteHisse(sembol) {
  const gunler = [];
  const t = new Date("2026-01-01T00:00:00Z");
  for (let i = 0; i < 300; i++) {
    gunler.push({ tarih: t.toISOString().slice(0, 10), acilis: 1, en_yuksek: 2, en_dusuk: 1, kapanis: 1.5, rsi14: 50 });
    t.setUTCDate(t.getUTCDate() + 1);
  }
  return { sembol, ozet: { tarih: gunler.at(-1).tarih, fiyat: 314, degisim_yuzde: 1, rsi: 50, rsi_sinyal: "nötr" }, gunler };
}

// 10 Aralık 2026 10:00 ve 18:00 (İstanbul) = 07:00 ve 15:00 UTC
const MUMLAR = [
  { t: 1796886000, a: 310, y: 312.25, d: 309.75, k: 311.25, h: 1162167 },
  { t: 1796914800, a: 314, y: 314, d: 314, k: 314, h: 0 },
];

function sahteGrafik() {
  let dinleyici = null;
  return {
    guncelle: vi.fn(), temaUygula: vi.fn(), yokEt: vi.fn(),
    cizim: { tiklandiginda: vi.fn((f) => { dinleyici = f; }), goster: vi.fn() },
    dokun: (n) => dinleyici?.(n),
  };
}

function kur({ depo = new Map(), gunIciGetir } = {}) {
  document.body.innerHTML = '<div id="uygulama"></div>';
  const gunluk = sahteGrafik();
  const gunici = sahteGrafik();
  const b = {
    listeGetir: async () => ["THYAO"],
    hisseGetir: async (s) => sahteHisse(s),
    grafikOlustur: vi.fn(() => gunluk),
    gunIciGrafikOlustur: vi.fn(() => gunici),
    gunIciGetir: gunIciGetir ?? vi.fn(async (s, aralik, mum) => ({ sembol: s, aralik, mum_dk: mum, mumlar: MUMLAR, kaynak: "Yahoo Finance, ~15 dk gecikmeli" })),
    depo: { oku: (k) => depo.get(k) ?? null, yaz: (k, v) => depo.set(k, v) },
  };
  const kok = document.getElementById("uygulama");
  return { kok, b, gunluk, gunici, depo, hazir: hisseEkraniKur(kok, b) };
}
const $ = (kok, alan) => kok.querySelector(`[data-alan="${alan}"]`);

describe("gün içi grafik", () => {
  beforeEach(() => vi.clearAllMocks());

  it("1G ve 5G düğmeleri günlük aralıklardan önce gelir", async () => {
    const { kok, hazir } = kur();
    await hazir;
    expect([...kok.querySelectorAll("[data-aralik]")].map((d) => d.dataset.aralik)).toEqual(["1G", "5G", "1A", "3A", "1Y", "5Y"]);
    expect($(kok, "mum-secimi").hidden).toBe(true);
  });

  it("1G seçilince 5 dk mumları gerçek veriden çizer, kaynağı ve son mum saatini yazar", async () => {
    const { kok, b, gunici, depo, hazir } = kur();
    await hazir;
    kok.querySelector('[data-aralik="1G"]').click();
    await vi.waitFor(() => expect(gunici.guncelle).toHaveBeenCalledWith(MUMLAR));
    expect(b.gunIciGetir).toHaveBeenCalledWith("THYAO", "1G", 5);
    expect($(kok, "grafik").hidden).toBe(true);
    expect($(kok, "gunici-grafik").hidden).toBe(false);
    expect($(kok, "lejant").hidden).toBe(true);
    const not = $(kok, "gunici-not").textContent;
    expect(not).toContain("Yahoo Finance, ~15 dk gecikmeli");
    expect(not).toContain("5 dk mum");
    expect(not).toContain("10 Ara 18:00");
    expect(depo.get("aralik")).toBe("1G");
    // Mum seçimi: 1G'de 5 dk, 1 dk, 15 dk
    expect([...kok.querySelectorAll("[data-mum]")].map((d) => d.dataset.mum)).toEqual(["5", "1", "15"]);
  });

  it("mum süresi değişince yeniden ister ve seçimi aralık başına hatırlar", async () => {
    const { kok, b, depo, hazir } = kur();
    await hazir;
    kok.querySelector('[data-aralik="5G"]').click();
    await vi.waitFor(() => expect(b.gunIciGetir).toHaveBeenLastCalledWith("THYAO", "5G", 15));
    kok.querySelector('[data-mum="60"]').click();
    await vi.waitFor(() => expect(b.gunIciGetir).toHaveBeenLastCalledWith("THYAO", "5G", 60));
    expect(depo.get("mum.5G")).toBe("60");
    kok.querySelector('[data-aralik="3A"]').click();
    expect($(kok, "grafik").hidden).toBe(false);
    expect($(kok, "mum-secimi").hidden).toBe(true);
  });

  it("veri alınamazsa mesaj gösterir, eski mumları yeni hisseninmiş gibi bırakmaz", async () => {
    const gunIciGetir = vi.fn(async () => { throw new Error("Yahoo gün içi veriyi vermedi (500)."); });
    const { kok, gunici, hazir } = kur({ gunIciGetir });
    await hazir;
    kok.querySelector('[data-aralik="1G"]').click();
    await vi.waitFor(() => expect($(kok, "mesaj").textContent).toContain("Yahoo gün içi veriyi vermedi"));
    expect(gunici.guncelle).toHaveBeenCalledWith([]);
  });

  it("boş gün içi veride (seans yok) açıklama yazar", async () => {
    const { kok, hazir } = kur({ gunIciGetir: async () => ({ mumlar: [], mum_dk: 5, kaynak: "Yahoo" }) });
    await hazir;
    kok.querySelector('[data-aralik="1G"]').click();
    await vi.waitFor(() => expect($(kok, "mesaj").textContent).toContain("gün içi mum yok"));
  });
});

describe("çizim araçları", () => {
  it("yatay çizgi: araç seçilip grafiğe dokununca o fiyatta çizgi kalır ve saklanır", async () => {
    const { kok, gunluk, depo, hazir } = kur({ depo: new Map([["aralik", "3A"]]) });
    await hazir;
    kok.querySelector('[data-arac="yatay"]').click();
    expect(kok.querySelector('[data-arac="yatay"]').getAttribute("aria-pressed")).toBe("true");
    gunluk.dokun({ zaman: "2026-10-01", fiyat: 312.3456 });
    const son = gunluk.cizim.goster.mock.calls.at(-1)[0];
    expect(son.yataylar).toEqual([312.35]);
    expect(JSON.parse(depo.get("cizim.THYAO")).yataylar).toEqual([312.35]);
    // Araç tek kullanımlık: ikinci dokunuş çizim eklemez.
    gunluk.dokun({ zaman: "2026-10-02", fiyat: 300 });
    expect(gunluk.cizim.goster.mock.calls.at(-1)[0].yataylar).toEqual([312.35]);
    expect(kok.querySelector('[data-arac="yatay"]').getAttribute("aria-pressed")).toBe("false");
  });

  it("trend çizgisi iki dokunuşla çizilir; gün içi çizgiler ayrı tutulur; yatay çizgi her yerde görünür", async () => {
    const { kok, gunici, gunluk, hazir } = kur();
    await hazir;
    kok.querySelector('[data-aralik="1G"]').click();
    await vi.waitFor(() => expect(gunici.guncelle).toHaveBeenCalled());
    kok.querySelector('[data-arac="trend"]').click();
    gunici.dokun({ zaman: 300, fiyat: 312 });
    expect($(kok, "cizim-ipucu").textContent).toContain("İkinci");
    gunici.dokun({ zaman: 100, fiyat: 310 });
    expect(gunici.cizim.goster.mock.calls.at(-1)[0].trendler).toEqual([{ t1: 100, f1: 310, t2: 300, f2: 312 }]);
    kok.querySelector('[data-arac="yatay"]').click();
    gunici.dokun({ zaman: 100, fiyat: 311 });
    kok.querySelector('[data-aralik="1A"]').click();
    const g = gunluk.cizim.goster.mock.calls.at(-1)[0];
    expect(g.yataylar).toEqual([311]);
    expect(g.trendler).toEqual([]);
  });

  it("geri al ve temizle", async () => {
    const { kok, gunluk, hazir } = kur({ depo: new Map([["aralik", "3A"]]) });
    await hazir;
    for (const f of [1, 2]) {
      kok.querySelector('[data-arac="yatay"]').click();
      gunluk.dokun({ zaman: "2026-10-01", fiyat: f });
    }
    kok.querySelector('[data-islem="geri"]').click();
    expect(gunluk.cizim.goster.mock.calls.at(-1)[0].yataylar).toEqual([1]);
    kok.querySelector('[data-islem="temizle"]').click();
    expect(gunluk.cizim.goster.mock.calls.at(-1)[0].yataylar).toEqual([]);
  });
});
