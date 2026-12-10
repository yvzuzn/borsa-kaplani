// Uygulama tarafı bildirim istemcisi (src/bildirim.js): izin, abonelik, alarm eşitleme.
// Tarayıcı API'leri (Notification, PushManager, service worker) ve ağ sahte.
import { describe, expect, it, vi } from "vitest";
import { alarmDeposu } from "../src/alarm.js";
import { bildirimDestegi, bildirimIstemcisi } from "../src/bildirim.js";

function bellekDepo() {
  const m = new Map();
  return { oku: (k) => m.get(k) ?? null, yaz: (k, v) => m.set(k, v), m };
}

const ACIK = "BG0TOmtFvRqW_6e8z8P6IxHRiowRmnl0aQYOrW2E0_DrxhQOCuAuxgWiTpL4df9_C2fe7gyBiTw-W7EUK0CE-P8";

function sahteTarayici({ izin = "default", verilecek = "granted", mevcut = null } = {}) {
  const abonelik = {
    endpoint: "https://web.push.apple.com/abc",
    toJSON: () => ({ endpoint: "https://web.push.apple.com/abc", keys: { p256dh: "p", auth: "a" } }),
    options: { applicationServerKey: null },
    unsubscribe: vi.fn(async () => true),
  };
  const pushManager = {
    subscribe: vi.fn(async (o) => { abonelik.options = o; return abonelik; }),
    getSubscription: vi.fn(async () => mevcut),
  };
  const Notification = { permission: izin, requestPermission: vi.fn(async () => { Notification.permission = verilecek; return verilecek; }) };
  const pencere = {
    Notification, PushManager: function PushManager() {},
    navigator: { serviceWorker: { ready: Promise.resolve({ pushManager }) }, userAgent: "iPhone", standalone: true },
    matchMedia: () => ({ matches: true }),
  };
  return { pencere, pushManager, abonelik, Notification };
}

function sahteSunucu(baslangic = {}) {
  const durum = { alarmlar: [], ayarlar: { aksam: true }, abonelikler: [], ...baslangic };
  const istekler = [];
  const getir = vi.fn(async (url, s = {}) => {
    const yol = url.split("/api/bildirim/")[1];
    const m = s.method ?? "GET";
    const govde = s.body ? JSON.parse(s.body) : null;
    istekler.push(`${m} ${yol}`);
    const cevap = (x) => new Response(JSON.stringify(x), { status: 200 });
    if (yol === "anahtar") return cevap({ acik: ACIK });
    if (yol === "abonelik" && m === "POST") { durum.abonelikler.push(govde); return cevap({ tamam: true }); }
    if (yol === "abonelik" && m === "DELETE") { durum.abonelikler = []; return cevap({ tamam: true }); }
    if (yol === "alarmlar" && m === "GET") return cevap(durum.alarmlar);
    if (yol === "alarmlar" && m === "PUT") { durum.alarmlar = govde; return cevap(govde); }
    if (yol === "ayarlar" && m === "PUT") { durum.ayarlar = { ...durum.ayarlar, ...govde }; return cevap(durum.ayarlar); }
    if (yol === "ayarlar") return cevap(durum.ayarlar);
    if (yol === "dene") return cevap({ gonderilen: 1, abone: 1 });
    return new Response("{}", { status: 404 });
  });
  return { durum, istekler, getir };
}

describe("bildirimDestegi", () => {
  it("ana ekrandan açılmış iPhone uygulamasında var", () => {
    expect(bildirimDestegi(sahteTarayici().pencere)).toBe("var");
  });
  it("Safari sekmesinde (PushManager yok) önce ana ekrana eklemek gerekir", () => {
    const { pencere } = sahteTarayici();
    delete pencere.PushManager;
    pencere.matchMedia = () => ({ matches: false });
    pencere.navigator.standalone = false;
    expect(bildirimDestegi(pencere)).toBe("ana-ekran");
  });
  it("hiç desteklemeyen tarayıcı", () => {
    expect(bildirimDestegi({ navigator: { userAgent: "Windows" }, matchMedia: () => ({ matches: false }) })).toBe("yok");
  });
});

describe("bildirimIstemcisi", () => {
  it("ac: izin ister, VAPID anahtarıyla abone olur, sunucuya kaydeder ve alarmları yollar", async () => {
    const t = sahteTarayici();
    const s = sahteSunucu();
    const depo = bellekDepo();
    const alarmlar = alarmDeposu(depo);
    alarmlar.ekle({ sembol: "THYAO", olcu: "fiyat", yon: "ustune", esik: "300" });
    const b = bildirimIstemcisi({ getir: s.getir, depo, pencere: t.pencere, alarmlar });
    expect(b.durum()).toMatchObject({ destek: "var", acik: false, izin: "default" });
    await b.ac();
    expect(t.Notification.requestPermission).toHaveBeenCalled();
    expect(t.pushManager.subscribe.mock.calls[0][0].userVisibleOnly).toBe(true);
    expect(t.pushManager.subscribe.mock.calls[0][0].applicationServerKey).toHaveLength(65);
    expect(s.durum.abonelikler[0].endpoint).toBe("https://web.push.apple.com/abc");
    expect(s.durum.alarmlar.map((a) => a.sembol)).toEqual(["THYAO"]);
    expect(b.durum()).toMatchObject({ acik: true, izin: "granted" });
  });

  it("ac: izin verilmezse hata ve kapalı kalır", async () => {
    const t = sahteTarayici({ verilecek: "denied" });
    const s = sahteSunucu();
    const b = bildirimIstemcisi({ getir: s.getir, depo: bellekDepo(), pencere: t.pencere, alarmlar: alarmDeposu(bellekDepo()) });
    await expect(b.ac()).rejects.toThrow(/izni verilmedi/);
    expect(s.istekler).toEqual([]);
    expect(b.durum().acik).toBe(false);
  });

  it("esitle: kapalıyken ağa çıkmaz", async () => {
    const s = sahteSunucu();
    const b = bildirimIstemcisi({ getir: s.getir, depo: bellekDepo(), pencere: sahteTarayici().pencere, alarmlar: alarmDeposu(bellekDepo()) });
    expect(await b.esitle()).toBe(0);
    expect(s.istekler).toEqual([]);
  });

  it("esitle: sunucunun tetiklediği alarmı telefona alır, sonra listeyi yollar", async () => {
    const t = sahteTarayici({ izin: "granted" });
    const depo = bellekDepo();
    depo.yaz("bildirim", "acik");
    const alarmlar = alarmDeposu(depo);
    const a = alarmlar.ekle({ sembol: "THYAO", olcu: "fiyat", yon: "ustune", esik: "300" });
    const s = sahteSunucu({ alarmlar: [{ ...a, tetiklenme: { deger: 305, veriTarihi: "2026-12-10" } }] });
    const b = bildirimIstemcisi({ getir: s.getir, depo, pencere: t.pencere, alarmlar });
    expect(await b.esitle()).toBe(1);
    expect(alarmlar.gorulmemisler()).toHaveLength(1);
    expect(s.istekler).toEqual(["GET alarmlar", "PUT alarmlar"]);
    expect(s.durum.alarmlar[0].tetiklenme.deger).toBe(305);
  });

  it("kapat: aboneliği sunucudan ve tarayıcıdan siler", async () => {
    const t = sahteTarayici({ izin: "granted" });
    t.pushManager.getSubscription.mockResolvedValue(t.abonelik);
    const depo = bellekDepo();
    depo.yaz("bildirim", "acik");
    const s = sahteSunucu();
    const b = bildirimIstemcisi({ getir: s.getir, depo, pencere: t.pencere, alarmlar: alarmDeposu(depo) });
    await b.kapat();
    expect(s.istekler).toContain("DELETE abonelik");
    expect(t.abonelik.unsubscribe).toHaveBeenCalled();
    expect(b.durum().acik).toBe(false);
  });

  it("dene ve akşam ayarı", async () => {
    const s = sahteSunucu();
    const b = bildirimIstemcisi({ getir: s.getir, depo: bellekDepo(), pencere: sahteTarayici().pencere, alarmlar: alarmDeposu(bellekDepo()) });
    expect(await b.dene()).toMatchObject({ gonderilen: 1 });
    expect(await b.ayarKaydet({ aksam: false })).toMatchObject({ aksam: false });
    expect(await b.ayarlarGetir()).toMatchObject({ aksam: false });
  });

  it("sunucu hatası anlaşılır mesajla döner", async () => {
    const getir = async () => new Response(JSON.stringify({ hata: "Bildirim servisi henüz kurulmadı." }), { status: 503 });
    const b = bildirimIstemcisi({ getir, depo: bellekDepo(), pencere: sahteTarayici().pencere, alarmlar: alarmDeposu(bellekDepo()) });
    await expect(b.dene()).rejects.toThrow("Bildirim servisi henüz kurulmadı.");
  });
});
