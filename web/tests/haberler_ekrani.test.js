import { describe, expect, it, vi } from "vitest";
import { haberlerEkraniKur } from "../src/ekranlar/haberler.js";

const SIN = (yon, gecerli, yukari, asagi, n = 400) => ({ ad: "x", yon, gecerli, yukari_oran: yukari, asagi_oran: asagi, ort_getiri: 0.01, n, z: 3 });
const VERI = {
  tarih: "2026-12-10",
  zaman: "2026-12-10T19:05:00+03:00",
  yukari: [
    { sembol: "THYAO", fiyat: 330, degisim_yuzde: 4.2, hacim_kat: 3.1, sinyaller: ["hacimli_yukselis", "zirve_kirilimi"],
      olcum_sinyali: "zirve_kirilimi", oran: 31.5, taban: 18.2, ters_oran: 12.0, ters_taban: 10.5, ort_getiri: 2.1, ort_fazla: 1.4, n: 812,
      haberler: [{ baslik: "THY yeni uçak siparişi", zaman: "2026-12-10T09:00+03:00", kaynak: "AA",
        baglanti: "https://news.google.com/a", ton: "olumlu", neden: ["sipariş"] }] },
  ],
  asagi: [
    { sembol: "ASELS", fiyat: 95, degisim_yuzde: -6.1, hacim_kat: 2.4, sinyaller: ["sert_dusus"],
      olcum_sinyali: "sert_dusus", oran: 27.0, taban: 15.0, ters_oran: 20.0, ort_getiri: -0.5, n: 300, haberler: [] },
  ],
  haberler: [
    { sembol: "GARAN", baslik: "Garanti <b>temettü</b>", zaman: "2026-12-10T10:00+03:00", kaynak: "Dünya",
      baglanti: "https://evil.example/x", ton: "olumlu", neden: ["temettü"] },
  ],
  olcum: {
    ufuk_gun: 20, esik_yuzde: 10, hisse: 498, donem: { bas: "2021-12-10", son: "2026-12-10" },
    taban: { n: 500000, yukari_oran: 0.182, asagi_oran: 0.15, ort_getiri: 0.02 },
    sinyaller: {
      zirve_kirilimi: { ...SIN("yukari", true, 0.315, 0.12, 812), ad: "1 yıllık zirve kırılımı" },
      hacimli_yukselis: { ...SIN("yukari", false, 0.19, 0.16), ad: "Olağandışı hacimle yükseliş" },
      sert_dusus: { ...SIN("asagi", true, 0.2, 0.27, 300), ad: "Hacimli sert düşüş (%5+)" },
    },
  },
  not: "Sıralama haberle değil...",
  uyari: "Bu bir yatırım tavsiyesi değildir.",
};

async function kur(getir = vi.fn(async () => VERI)) {
  document.body.innerHTML = '<section id="h"></section>';
  const kok = document.getElementById("h");
  const ekran = await haberlerEkraniKur(kok, { radarGetir: getir });
  return { kok, ekran, getir };
}

describe("Haberler ekranı", () => {
  it("iki ayrı başlık: patlama ihtimali olanlar ve sert düşüş riski olanlar", async () => {
    const { kok } = await kur();
    const basliklar = [...kok.querySelectorAll("h2")].map((h) => h.textContent);
    expect(basliklar).toEqual(expect.arrayContaining(["Patlama ihtimali olanlar", "Sert düşüş riski olanlar", "Günün önemli haberleri"]));
    const yukari = [...kok.querySelectorAll('[data-alan="yukari"] [data-sembol]')].map((x) => x.dataset.sembol);
    const asagi = [...kok.querySelectorAll('[data-alan="asagi"] [data-sembol]')].map((x) => x.dataset.sembol);
    expect(yukari).toEqual(["THYAO"]);
    expect(asagi).toEqual(["ASELS"]);
  });

  it("kartta ölçülmüş oran, sıradan gün oranı, olay sayısı ve sinyaller yazar; karta basınca tahmin detayı", async () => {
    const { kok } = await kur();
    const kart = kok.querySelector('[data-alan="yukari"] [data-sembol="THYAO"]');
    expect(kart.getAttribute("href")).toBe("#/tahmin/THYAO");
    const metin = kart.closest("li").textContent;
    expect(metin).toContain("%31,5");
    expect(metin).toContain("%18,2");
    expect(metin).toContain("812");
    expect(metin).toContain("1 yıllık zirve kırılımı");
    expect(metin).toContain("Olağandışı hacimle yükseliş");
    expect(metin).toContain("3,1 kat");
    expect(metin).toContain("THY yeni uçak siparişi");
    expect(metin).toContain("%12,0"); // aynı sinyalden sonra %10+ düşenler de yazılır
    expect(metin).toContain("%10,5"); // ... ve sıradan gündeki düşen oranı
    expect(metin).toContain("+%1,4"); // piyasaya göre fazla getiri
    expect(kok.textContent).not.toMatch(/güvenilmez|güvenme/i);
  });

  it("günün haberlerinde başlık HTML işlenmez, bilinmeyen bağlantı açılmaz", async () => {
    const { kok } = await kur();
    const liste = kok.querySelector('[data-alan="haberler"]');
    expect(liste.querySelector("b")).toBeNull();
    expect(liste.textContent).toContain("Garanti <b>temettü</b>");
    expect(liste.querySelector('a[href^="https://evil"]')).toBeNull();
    expect(liste.textContent).toContain("GARAN");
  });

  it("ölçüm tablosu her sinyali geçerli/geçersiz olarak ve sıradan günü gösterir", async () => {
    const { kok } = await kur();
    const satirlar = [...kok.querySelectorAll('[data-alan="olcum"] tbody tr')];
    expect(satirlar.length).toBe(4); // sıradan gün + 3 sinyal
    expect(satirlar[0].textContent).toContain("Sıradan gün");
    const hacim = satirlar.find((s) => s.textContent.includes("Olağandışı hacimle yükseliş"));
    expect(hacim.dataset.gecerli).toBe("false");
  });

  it("bir yönde geçerli sinyal hiç yoksa bunu açıkça yazar", async () => {
    const veri = structuredClone(VERI);
    veri.asagi = [];
    veri.olcum.sinyaller.sert_dusus.gecerli = false;
    const { kok } = await kur(vi.fn(async () => veri));
    expect(kok.querySelector('[data-alan="asagi-bos"]').textContent).toContain("sıradan günden anlamlı");
  });

  it("veri yoksa mesaj gösterir", async () => {
    const { kok } = await kur(vi.fn(async () => null));
    expect(kok.querySelector('[data-alan="mesaj"]').hidden).toBe(false);
  });

  it("yenile veriyi tekrar okur", async () => {
    const { ekran, getir } = await kur();
    await ekran.yenile();
    expect(getir).toHaveBeenCalledTimes(2);
  });
});

describe("Haberler: KAP duyuruları", () => {
  it("kapGetir verilirse izlenen hisselerin KAP duyuruları en üstte listelenir", async () => {
    document.body.innerHTML = '<section id="h"></section>';
    const kok = document.getElementById("h");
    const kapGetir = vi.fn(async () => ({
      semboller: ["THYAO"], durum: { ok: true, zaman: "2026-12-11T08:05:00.000Z" },
      liste: [{ no: 1, semboller: ["THYAO"], konu: "Yeni İş İlişkisi", ozet: "Sözleşme", kategori: "Yeni iş / ihale",
        onemli: true, zaman: "2026-12-11T10:15:00+03:00", adres: "https://www.kap.org.tr/tr/Bildirim/1" }],
    }));
    await haberlerEkraniKur(kok, { radarGetir: async () => VERI, kapGetir });
    await vi.waitFor(() => expect(kok.querySelector('[data-alan="kap"]').textContent).toMatch(/Sözleşme/));
    expect(kok.querySelector('[data-alan="kap-bolum"]').hidden).toBe(false);
  });

  it("bildirim servisi yoksa bölüm sade bir notla kalır, ekran çalışır", async () => {
    document.body.innerHTML = '<section id="h"></section>';
    const kok = document.getElementById("h");
    await haberlerEkraniKur(kok, { radarGetir: async () => VERI, kapGetir: async () => { throw new Error("Bildirim servisi henüz kurulmadı."); } });
    await vi.waitFor(() => expect(kok.querySelector('[data-alan="kap"]').textContent).toMatch(/henüz kurulmadı/));
    expect(kok.querySelector('[data-alan="govde"]').hidden).toBe(false);
  });

  it("kapGetir yoksa KAP bölümü gizli", async () => {
    const { kok } = await kur();
    expect(kok.querySelector('[data-alan="kap-bolum"]').hidden).toBe(true);
  });
});
