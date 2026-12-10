// @vitest-environment node
// Bildirim servisi (bildirim/worker.js): abonelik, alarm eşitleme, borsa saatinde alarm
// kontrolü ve akşam özeti. Ağ yok: KV bellekte, Yahoo ve push servisi sahte.
import { describe, expect, it } from "vitest";
import {
  alarmlariBirlestir, istekIsle, piyasaAcikMi, zamanlanmisIsle,
} from "../bildirim/worker.js";

function sahteKV(baslangic = {}) {
  const v = new Map(Object.entries(baslangic).map(([k, x]) => [k, JSON.stringify(x)]));
  return {
    yazimlar: 0,
    async get(k, tur) { const x = v.get(k) ?? null; return x !== null && tur === "json" ? JSON.parse(x) : x; },
    async put(k, x) { this.yazimlar++; v.set(k, x); },
    async delete(k) { v.delete(k); },
    oku: (k) => (v.has(k) ? JSON.parse(v.get(k)) : undefined),
  };
}

const ABONE = { endpoint: "https://web.push.apple.com/x1", keys: { p256dh: "p", auth: "a" } };

function istek(yol, method = "GET", govde) {
  return new Request(`https://borsa-kaplani.pages.dev/api/bildirim/${yol}`, {
    method, headers: { "content-type": "application/json" }, body: govde === undefined ? undefined : JSON.stringify(govde),
  });
}

function pushKaydi(cevap = { ok: true, durum: 201, gecersiz: false }) {
  const gidenler = [];
  const gonder = async (abonelik, yuk) => { gidenler.push({ abonelik, yuk }); return typeof cevap === "function" ? cevap(abonelik) : cevap; };
  return { gidenler, gonder };
}

// 2026-12-10 Perşembe. İstanbul = UTC+3.
const saat = (s, dk = 0, gun = 10) => new Date(Date.UTC(2026, 11, gun, s - 3, dk));

function yahoo(fiyatlar) {
  const istenen = [];
  const getir = async (url) => {
    const semboller = new URL(url).searchParams.get("symbols").split(",");
    istenen.push(...semboller);
    const govde = {};
    for (const s of semboller) {
      if (fiyatlar[s] !== undefined) {
        govde[s] = { close: [fiyatlar[s]], timestamp: [Math.floor(saat(14).getTime() / 1000)], fulldayChangePercent: 1 };
      }
    }
    return new Response(JSON.stringify(govde), { status: 200 });
  };
  return { getir, istenen };
}

describe("piyasaAcikMi", () => {
  it("hafta içi 10:00–18:30 İstanbul", () => {
    expect(piyasaAcikMi(saat(9, 55))).toBe(false);
    expect(piyasaAcikMi(saat(10, 0))).toBe(true);
    expect(piyasaAcikMi(saat(18, 25))).toBe(true);
    expect(piyasaAcikMi(saat(18, 35))).toBe(false);
    expect(piyasaAcikMi(saat(12, 0, 12))).toBe(false); // Cumartesi
  });
});

describe("alarmlariBirlestir", () => {
  const a = { id: "a", sembol: "THYAO", olcu: "fiyat", yon: "ustune", esik: 300, tetiklenme: null };
  it("sunucunun tetiklediği alarm, eski telefon listesiyle sıfırlanmaz", () => {
    const sunucu = [{ ...a, tetiklenme: { deger: 301, veriTarihi: "2026-12-10" } }];
    expect(alarmlariBirlestir(sunucu, [a])[0].tetiklenme.deger).toBe(301);
  });
  it("telefonda silinen alarm sunucudan da silinir, yeni eklenen gelir", () => {
    const b = { ...a, id: "b", sembol: "ASELS" };
    expect(alarmlariBirlestir([a], [b]).map((x) => x.id)).toEqual(["b"]);
  });
  it("geçersiz kayıtları atar", () => {
    const kotu = [{ ...a, sembol: "<img>" }, { ...a, id: "c", olcu: "hacim" }, { ...a, id: "d", esik: "x" }, null];
    expect(alarmlariBirlestir([], [...kotu, a]).map((x) => x.id)).toEqual(["a"]);
  });
});

describe("istekIsle", () => {
  it("anahtar: VAPID anahtarını ilk istekte üretip saklar, sonra aynısını verir", async () => {
    const KV = sahteKV();
    const c1 = await (await istekIsle(istek("anahtar"), { KV })).json();
    const c2 = await (await istekIsle(istek("anahtar"), { KV })).json();
    expect(c1.acik).toBeTruthy();
    expect(c2.acik).toBe(c1.acik);
    expect(KV.oku("vapid").ozel.d).toBeTruthy();
  });

  it("abonelik ekler, aynı adresi ikinci kez eklemez, siler", async () => {
    const KV = sahteKV();
    expect((await istekIsle(istek("abonelik", "POST", ABONE), { KV })).status).toBe(200);
    await istekIsle(istek("abonelik", "POST", ABONE), { KV });
    expect(KV.oku("abonelikler")).toHaveLength(1);
    await istekIsle(istek("abonelik", "DELETE", { endpoint: ABONE.endpoint }), { KV });
    expect(KV.oku("abonelikler")).toHaveLength(0);
  });

  it("https olmayan ya da anahtarsız aboneliği reddeder", async () => {
    const KV = sahteKV();
    const c = await istekIsle(istek("abonelik", "POST", { endpoint: "http://x", keys: {} }), { KV });
    expect(c.status).toBe(400);
  });

  it("alarmlar: PUT birleştirir, GET döndürür", async () => {
    const KV = sahteKV({ alarmlar: [{ id: "a", sembol: "THYAO", olcu: "fiyat", yon: "ustune", esik: 300, tetiklenme: { deger: 301 } }] });
    const yeni = [{ id: "a", sembol: "THYAO", olcu: "fiyat", yon: "ustune", esik: 300, tetiklenme: null }];
    await istekIsle(istek("alarmlar", "PUT", yeni), { KV });
    const geri = await (await istekIsle(istek("alarmlar"), { KV })).json();
    expect(geri[0].tetiklenme.deger).toBe(301);
  });

  it("ayarlar: akşam özeti varsayılan açık, kapatılabilir", async () => {
    const KV = sahteKV();
    expect(await (await istekIsle(istek("ayarlar"), { KV })).json()).toMatchObject({ aksam: true });
    await istekIsle(istek("ayarlar", "PUT", { aksam: false }), { KV });
    expect(await (await istekIsle(istek("ayarlar"), { KV })).json()).toMatchObject({ aksam: false });
  });

  it("dene: tüm aboneliklere deneme bildirimi yollar, geçersizleri siler", async () => {
    const ikinci = { ...ABONE, endpoint: "https://web.push.apple.com/eski" };
    const KV = sahteKV({ abonelikler: [ABONE, ikinci] });
    const p = pushKaydi((a) => (a.endpoint.endsWith("eski") ? { ok: false, durum: 410, gecersiz: true } : { ok: true, durum: 201, gecersiz: false }));
    const c = await (await istekIsle(istek("dene", "POST"), { KV }, { gonder: p.gonder })).json();
    expect(c).toMatchObject({ gonderilen: 1, abone: 2 });
    expect(p.gidenler[0].yuk.baslik).toMatch(/Borsa Kaplanı/);
    expect(KV.oku("abonelikler").map((a) => a.endpoint)).toEqual([ABONE.endpoint]);
  });

  it("bilinmeyen yol 404", async () => {
    expect((await istekIsle(istek("yok"), { KV: sahteKV() })).status).toBe(404);
  });
});

describe("zamanlanmisIsle: alarmlar", () => {
  const fiyatAlarmi = { id: "f", sembol: "THYAO", olcu: "fiyat", yon: "ustune", esik: 300, tetiklenme: null };
  const rsiAlarmi = { id: "r", sembol: "ASELS", olcu: "rsi", yon: "altina", esik: 30, tetiklenme: null };

  it("borsa açıkken eşiği geçen fiyat alarmını tetikler ve bildirim yollar", async () => {
    const KV = sahteKV({ alarmlar: [fiyatAlarmi], abonelikler: [ABONE] });
    const y = yahoo({ "THYAO.IS": 301.5 });
    const p = pushKaydi();
    const s = await zamanlanmisIsle({ KV }, { simdi: saat(14), getir: y.getir, gonder: p.gonder });
    expect(s.tetiklenen).toBe(1);
    expect(y.istenen).toEqual(["THYAO.IS"]);
    expect(p.gidenler).toHaveLength(1);
    expect(p.gidenler[0].yuk.baslik).toBe("THYAO alarmı");
    expect(p.gidenler[0].yuk.govde).toMatch(/THYAO fiyatı 300,00 TL üstüne çıktı: 301,50 TL/);
    expect(p.gidenler[0].yuk.adres).toBe("#/alarmlar");
    const kayit = KV.oku("alarmlar")[0];
    expect(kayit.tetiklenme).toMatchObject({ deger: 301.5, veriTarihi: "2026-12-10", goruldu: false });
  });

  it("tetiklenmiş alarm ikinci kez bildirilmez", async () => {
    const KV = sahteKV({ alarmlar: [{ ...fiyatAlarmi, tetiklenme: { deger: 301 } }], abonelikler: [ABONE] });
    const y = yahoo({ "THYAO.IS": 310 });
    const p = pushKaydi();
    await zamanlanmisIsle({ KV }, { simdi: saat(14), getir: y.getir, gonder: p.gonder });
    expect(p.gidenler).toHaveLength(0);
    expect(y.istenen).toEqual([]);
  });

  it("eşik dahil değil ve borsa kapalıyken fiyat sorulmaz", async () => {
    const KV = sahteKV({ alarmlar: [fiyatAlarmi], abonelikler: [ABONE] });
    const y = yahoo({ "THYAO.IS": 300 });
    const p = pushKaydi();
    await zamanlanmisIsle({ KV }, { simdi: saat(14), getir: y.getir, gonder: p.gonder });
    expect(p.gidenler).toHaveLength(0);
    const y2 = yahoo({ "THYAO.IS": 400 });
    await zamanlanmisIsle({ KV }, { simdi: saat(20), getir: y2.getir, gonder: p.gonder });
    expect(y2.istenen).toEqual([]);
  });

  it("RSI alarmı toplayıcının yüklediği günlük RSI ile kontrol edilir (akşam da)", async () => {
    const KV = sahteKV({
      alarmlar: [rsiAlarmi], abonelikler: [ABONE],
      piyasa_verisi: { rsi: { ASELS: { rsi: 28.44, tarih: "2026-12-10" } } },
    });
    const p = pushKaydi();
    await zamanlanmisIsle({ KV }, { simdi: saat(19), getir: yahoo({}).getir, gonder: p.gonder });
    expect(p.gidenler[0].yuk.govde).toMatch(/ASELS RSI 30 altına düştü: 28,4/);
  });

  it("çok sayıda sembol 20'lik parçalarla sorulur", async () => {
    const alarmlar = Array.from({ length: 45 }, (_, i) => ({ ...fiyatAlarmi, id: `x${i}`, sembol: `H${i}` }));
    const KV = sahteKV({ alarmlar, abonelikler: [ABONE] });
    const y = yahoo({});
    let cagri = 0;
    const getir = async (u) => { cagri++; return y.getir(u); };
    await zamanlanmisIsle({ KV }, { simdi: saat(14), getir, gonder: pushKaydi().gonder });
    expect(cagri).toBe(3);
  });

  it("tetiklenen alarm yoksa KV'ye yazılmaz (ücretsiz yazma kotası)", async () => {
    const KV = sahteKV({ alarmlar: [fiyatAlarmi] });
    await zamanlanmisIsle({ KV }, { simdi: saat(14), getir: yahoo({ "THYAO.IS": 250 }).getir, gonder: pushKaydi().gonder });
    expect(KV.yazimlar).toBe(0);
  });
});

describe("zamanlanmisIsle: akşam özeti", () => {
  const veri = { aksam: { tarih: "2026-12-10", baslik: "Akşam özeti · 10 Ara", govde: "Patlama adayları: THYAO", adres: "#/haberler" } };

  it("bugünün özetini bir kez yollar", async () => {
    const KV = sahteKV({ abonelikler: [ABONE], piyasa_verisi: veri });
    const p = pushKaydi();
    await zamanlanmisIsle({ KV }, { simdi: saat(19, 10), getir: yahoo({}).getir, gonder: p.gonder });
    await zamanlanmisIsle({ KV }, { simdi: saat(19, 15), getir: yahoo({}).getir, gonder: p.gonder });
    expect(p.gidenler).toHaveLength(1);
    expect(p.gidenler[0].yuk).toMatchObject({ baslik: "Akşam özeti · 10 Ara", adres: "#/haberler" });
  });

  it("dünün özetini ya da kapalı ayarı atlar", async () => {
    const p = pushKaydi();
    const eski = sahteKV({ abonelikler: [ABONE], piyasa_verisi: { aksam: { ...veri.aksam, tarih: "2026-12-09" } } });
    await zamanlanmisIsle({ KV: eski }, { simdi: saat(19, 10), getir: yahoo({}).getir, gonder: p.gonder });
    const kapali = sahteKV({ abonelikler: [ABONE], piyasa_verisi: veri, ayarlar: { aksam: false } });
    await zamanlanmisIsle({ KV: kapali }, { simdi: saat(19, 10), getir: yahoo({}).getir, gonder: p.gonder });
    expect(p.gidenler).toHaveLength(0);
  });
});
