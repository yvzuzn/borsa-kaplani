// @vitest-environment node
// KAP duyuru bildirimi (bildirim/kap.js): sınıflandırma, hisse eşleme, 5 dakikalık kontrol.
// Ağ yok: KAP cevabı 2026-12-11 Actions denemesinde görülen gerçek biçimde sahte.
import { describe, expect, it } from "vitest";
import {
  KAP_BILDIRIM_SINIRI, kapKategorisi, kapKontrolEt, kapSembolleri, kapZamani,
} from "../bildirim/kap.js";
import { istekIsle, zamanlanmisIsle } from "../bildirim/worker.js";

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
const saat = (s, dk = 0, gun = 11) => new Date(Date.UTC(2026, 11, gun, s - 3, dk));

function pushKaydi() {
  const gidenler = [];
  return { gidenler, gonder: async (abonelik, yuk) => { gidenler.push(yuk); return { ok: true, gecersiz: false }; } };
}

/** Gerçek KAP satırı biçimi (disclosure/members/byCriteria). */
function satir(no, konu, ek = {}) {
  return {
    publishDate: "11.12.2026 10:15:00", fundCode: null, kapTitle: "TÜRK HAVA YOLLARI A.O.", isOldKap: false,
    disclosureClass: "ODA", disclosureType: "ODA", disclosureCategory: "ODA", summary: "Kasım 2026 Trafik Sonuçları",
    subject: konu, relatedStocks: null, year: null, ruleType: "-", period: null, disclosureIndex: no,
    isLate: false, stockCodes: "THYAO", hasMultiLanguageSupport: true, attachmentCount: 2, modifyStatus: null,
    ...ek,
  };
}

function kap(satirlar, durum = 200) {
  const istekler = [];
  const getir = async (url, secenek) => {
    istekler.push({ url, govde: JSON.parse(secenek.body) });
    return new Response(JSON.stringify(satirlar), { status: durum });
  };
  return { getir, istekler };
}

const VERI = { kap_oid: { THYAO: "oid-thy", ASELS: "oid-asl", ISMEN: "oid-ism" } };

describe("kapKategorisi", () => {
  it("önemli konuları adıyla tanır", () => {
    expect(kapKategorisi(satir(1, "Kar Payı Dağıtım İşlemlerine İlişkin Bildirim"))).toMatchObject({ ad: "Temettü", onemli: true });
    expect(kapKategorisi(satir(1, "Sermaye Artırımı veya Azaltımı Bildirimi"))).toMatchObject({ ad: "Sermaye artırımı", onemli: true });
    expect(kapKategorisi(satir(1, "Yeni İş İlişkisi"))).toMatchObject({ ad: "Yeni iş / ihale", onemli: true });
    expect(kapKategorisi(satir(1, "İhale Süreci / Sonucu"))).toMatchObject({ ad: "Yeni iş / ihale", onemli: true });
    expect(kapKategorisi(satir(1, "Payların Geri Alınmasına İlişkin Bildirim"))).toMatchObject({ ad: "Pay geri alım", onemli: true });
    expect(kapKategorisi(satir(1, "Finansal Rapor", { disclosureClass: "FR" }))).toMatchObject({ ad: "Finansal rapor", onemli: true });
    expect(kapKategorisi(satir(1, "Finansal Duran Varlık Edinimi"))).toMatchObject({ ad: "Satın alma / birleşme", onemli: true });
    expect(kapKategorisi(satir(1, "Sermaye Piyasası Kurulu Tedbir Kararı"))).toMatchObject({ ad: "Dava / yaptırım", onemli: true });
    expect(kapKategorisi(satir(1, "Özel Durum Açıklaması (Genel)"))).toMatchObject({ ad: "Özel durum", onemli: true });
    expect(kapKategorisi(satir(1, "Pay Alım Satım Bildirimi"))).toMatchObject({ ad: "Ortak alım-satımı", onemli: true });
  });

  it("rutin bildirimler önemli sayılmaz", () => {
    expect(kapKategorisi(satir(1, "Şirket Genel Bilgi Formu"))).toMatchObject({ onemli: false });
    expect(kapKategorisi(satir(1, "Sorumluluk Beyanı", { disclosureClass: "FR" }))).toMatchObject({ onemli: false });
    expect(kapKategorisi(satir(1, "Pay Dışında Sermaye Piyasası Aracı İşlemlerine İlişkin Bildirim (Faiz İçeren)"))).toMatchObject({ onemli: false });
    expect(kapKategorisi(satir(1, "Pay Bazında Devre Kesici Bildirimi", { disclosureClass: "DKB" }))).toMatchObject({ ad: "Devre kesici", onemli: false });
  });
});

describe("kapSembolleri", () => {
  it("şirketin kodlarını ve kısa ilgili hisse listesini alır", () => {
    expect(kapSembolleri(satir(1, "x", { stockCodes: "ISMEN, IYM" }))).toEqual(["ISMEN", "IYM"]);
    expect(kapSembolleri(satir(1, "x", { stockCodes: null, relatedStocks: "ASELS" }))).toEqual(["ASELS"]);
    expect(kapSembolleri(satir(1, "x", { stockCodes: "SAHAR", relatedStocks: "ASELS" }))).toEqual(["SAHAR", "ASELS"]);
  });

  it("onlarca hisseyi sayan toplu duyurular hisseye bağlanmaz", () => {
    const uzun = Array.from({ length: 20 }, (_, i) => `H${i}`).join(", ");
    expect(kapSembolleri(satir(1, "x", { stockCodes: null, relatedStocks: uzun }))).toEqual([]);
  });
});

describe("kapZamani", () => {
  it("KAP'ın gg.aa.yyyy ss:dd:sn yazısını İstanbul saatli ISO'ya çevirir", () => {
    expect(kapZamani("11.12.2026 10:15:00")).toBe("2026-12-11T10:15:00+03:00");
    expect(kapZamani("bozuk")).toBe(null);
  });
});

describe("kapKontrolEt", () => {
  it("izlenen hisselerin şirket kodlarıyla son 3 günü tek istekte sorar", async () => {
    const KV = sahteKV({ kap_semboller: ["THYAO", "ASELS", "YOKSIRKET"], kap_son: 100, kap_gecmis: "ASELS,THYAO,YOKSIRKET" });
    const k = kap([]);
    await kapKontrolEt(KV, { simdi: saat(10), getir: k.getir, gonder: pushKaydi().gonder, veri: VERI });
    expect(k.istekler).toHaveLength(1);
    expect(k.istekler[0].url).toBe("https://www.kap.org.tr/tr/api/disclosure/members/byCriteria");
    expect(k.istekler[0].govde).toEqual({
      fromDate: "2026-12-08", toDate: "2026-12-11", mkkMemberOidList: ["oid-thy", "oid-asl"], subjectList: [],
    });
  });

  it("hisse listesi ilk kez ya da değişince son 30 günü doldurur, sonra 3 güne döner", async () => {
    const KV = sahteKV({ kap_semboller: ["THYAO"] });
    const k = kap([]);
    const bag = { simdi: saat(10), getir: k.getir, gonder: pushKaydi().gonder, veri: VERI };
    await kapKontrolEt(KV, bag);
    await kapKontrolEt(KV, bag);
    expect(k.istekler.map((i) => i.govde.fromDate)).toEqual(["2026-11-11", "2026-12-08"]);
    await KV.put("kap_semboller", JSON.stringify(["THYAO", "ASELS"]));
    await kapKontrolEt(KV, bag);
    expect(k.istekler.at(-1).govde.fromDate).toBe("2026-11-11");
  });

  it("izlenen hisse yoksa KAP'a gidilmez", async () => {
    const k = kap([]);
    await kapKontrolEt(sahteKV(), { simdi: saat(10), getir: k.getir, gonder: pushKaydi().gonder, veri: VERI });
    expect(k.istekler).toHaveLength(0);
  });

  it("ilk çalışmada eskiler bildirilmez, yalnız listeye girer", async () => {
    const KV = sahteKV({ kap_semboller: ["THYAO"], abonelikler: [ABONE] });
    const p = pushKaydi();
    const r = await kapKontrolEt(KV, { simdi: saat(10), getir: kap([satir(500, "Yeni İş İlişkisi")]).getir, gonder: p.gonder, veri: VERI });
    expect(r.bildirilen).toBe(0);
    expect(p.gidenler).toHaveLength(0);
    expect(KV.oku("kap_son")).toBe(500);
    expect(KV.oku("kap_liste")).toHaveLength(1);
  });

  it("yeni önemli duyuruyu hissenin adıyla bildirir, rutin olanı bildirmez ama listeler", async () => {
    const KV = sahteKV({ kap_semboller: ["THYAO"], kap_son: 499, abonelikler: [ABONE] });
    const p = pushKaydi();
    const satirlar = [
      satir(501, "Yeni İş İlişkisi", { summary: "Airbus ile 50 uçak sözleşmesi" }),
      satir(502, "Şirket Genel Bilgi Formu", { summary: null }),
      satir(499, "Özel Durum Açıklaması (Genel)"), // önceden görülmüş
    ];
    const r = await kapKontrolEt(KV, { simdi: saat(10), getir: kap(satirlar).getir, gonder: p.gonder, veri: VERI });
    expect(r.bildirilen).toBe(1);
    expect(p.gidenler).toEqual([{
      baslik: "THYAO · KAP: Yeni iş / ihale", govde: "Airbus ile 50 uçak sözleşmesi",
      adres: "#/haberler", etiket: "kap-501",
    }]);
    expect(KV.oku("kap_son")).toBe(502);
    expect(KV.oku("kap_liste").map((d) => d.no)).toEqual([502, 501, 499]);
    expect(KV.oku("kap_liste")[1]).toMatchObject({
      no: 501, semboller: ["THYAO"], sirket: "TÜRK HAVA YOLLARI A.O.", konu: "Yeni İş İlişkisi",
      ozet: "Airbus ile 50 uçak sözleşmesi", kategori: "Yeni iş / ihale", onemli: true,
      zaman: "2026-12-11T10:15:00+03:00", adres: "https://www.kap.org.tr/tr/Bildirim/501",
    });
  });

  it("ayar 'hepsi' ise rutin duyuru da, 'kapali' ise hiçbiri bildirilmez", async () => {
    for (const [kapAyari, beklenen] of [["hepsi", 1], ["kapali", 0]]) {
      const KV = sahteKV({ kap_semboller: ["THYAO"], kap_son: 1, abonelikler: [ABONE], ayarlar: { kap: kapAyari } });
      const p = pushKaydi();
      await kapKontrolEt(KV, { simdi: saat(10), getir: kap([satir(2, "Şirket Genel Bilgi Formu")]).getir, gonder: p.gonder, veri: VERI });
      expect(p.gidenler).toHaveLength(beklenen);
    }
  });

  it("izlenmeyen şirketin duyurusu atlanır; izleneni kısa ilgili listesinde anan duyuru kalır", async () => {
    const KV = sahteKV({ kap_semboller: ["ASELS"], kap_son: 1, abonelikler: [ABONE] });
    const p = pushKaydi();
    const satirlar = [
      satir(2, "Kurumsal Yönetim İlkelerine Uyum Derecelendirmesi", { stockCodes: "SAHAR", relatedStocks: "ASELS", kapTitle: "SAHA" }),
      satir(3, "Özel Durum Açıklaması (Genel)", { stockCodes: "KCHOL" }),
    ];
    await kapKontrolEt(KV, { simdi: saat(10), getir: kap(satirlar).getir, gonder: p.gonder, veri: VERI });
    expect(KV.oku("kap_liste").map((d) => [d.no, d.semboller])).toEqual([[2, ["ASELS"]]]);
  });

  it("çok sayıda yeni duyuru tek tek değil, sınırdan sonra tek özetle bildirilir", async () => {
    const KV = sahteKV({ kap_semboller: ["THYAO"], kap_son: 1, abonelikler: [ABONE] });
    const p = pushKaydi();
    const satirlar = Array.from({ length: KAP_BILDIRIM_SINIRI + 3 }, (_, i) => satir(10 + i, "Özel Durum Açıklaması (Genel)"));
    await kapKontrolEt(KV, { simdi: saat(10), getir: kap(satirlar).getir, gonder: p.gonder, veri: VERI });
    expect(p.gidenler).toHaveLength(KAP_BILDIRIM_SINIRI + 1);
    expect(p.gidenler.at(-1)).toMatchObject({ baslik: "KAP: 3 önemli duyuru daha", etiket: "kap-ozet" });
  });

  it("yeni bir şey yoksa KV'ye yazılmaz (ücretsiz yazma kotası)", async () => {
    const KV = sahteKV({ kap_semboller: ["THYAO"], kap_son: 501, kap_liste: [], kap_durum: { ok: true, saat: "2026-12-11T10" } });
    await kapKontrolEt(KV, { simdi: saat(10, 5), getir: kap([satir(501, "Yeni İş İlişkisi")]).getir, gonder: pushKaydi().gonder, veri: VERI });
    const yazim = KV.yazimlar; // ilk turda liste dolar
    await kapKontrolEt(KV, { simdi: saat(10, 10), getir: kap([satir(501, "Yeni İş İlişkisi")]).getir, gonder: pushKaydi().gonder, veri: VERI });
    expect(KV.yazimlar).toBe(yazim);
  });

  it("KAP hata verirse durum kaydedilir, iş çökmez", async () => {
    const KV = sahteKV({ kap_semboller: ["THYAO"], kap_son: 1 });
    const r = await kapKontrolEt(KV, { simdi: saat(10), getir: kap({ hata: 1 }, 429).getir, gonder: pushKaydi().gonder, veri: VERI });
    expect(r.hata).toMatch(/429/);
    expect(KV.oku("kap_durum")).toMatchObject({ ok: false, hata: "KAP 429 döndü." });
  });

  it("şirket kodları henüz yüklenmediyse anlaşılır durum yazar", async () => {
    const KV = sahteKV({ kap_semboller: ["THYAO"] });
    const k = kap([]);
    const r = await kapKontrolEt(KV, { simdi: saat(10), getir: k.getir, gonder: pushKaydi().gonder, veri: {} });
    expect(k.istekler).toHaveLength(0);
    expect(r.hata).toMatch(/şirket listesi/);
  });

  it("listede 30 günden eski ve 150'den fazla kayıt tutulmaz", async () => {
    const eski = { no: 1, semboller: ["THYAO"], zaman: "2026-11-01T10:00:00+03:00" };
    const KV = sahteKV({ kap_semboller: ["THYAO"], kap_son: 1, kap_liste: [eski] });
    await kapKontrolEt(KV, { simdi: saat(10), getir: kap([satir(2, "Yeni İş İlişkisi")]).getir, gonder: pushKaydi().gonder, veri: VERI });
    expect(KV.oku("kap_liste").map((d) => d.no)).toEqual([2]);
  });
});

describe("istekIsle: KAP uçları", () => {
  const istek = (yol, method = "GET", govde) => new Request(`https://x.pages.dev/api/bildirim/${yol}`, {
    method, headers: { "content-type": "application/json" }, body: govde === undefined ? undefined : JSON.stringify(govde),
  });

  it("kap/semboller: geçerli sembolleri saklar, aynıysa yeniden yazmaz", async () => {
    const KV = sahteKV();
    const c = await istekIsle(istek("kap/semboller", "PUT", ["THYAO", "asels", "<x>", "THYAO"]), { KV });
    expect(await c.json()).toEqual({ semboller: ["THYAO"] });
    expect(KV.oku("kap_semboller")).toEqual(["THYAO"]);
    const once = KV.yazimlar;
    await istekIsle(istek("kap/semboller", "PUT", ["THYAO"]), { KV });
    expect(KV.yazimlar).toBe(once);
  });

  it("kap: izlenen hisselerin duyurularını, durumu ve ayarı verir", async () => {
    const KV = sahteKV({
      kap_semboller: ["THYAO"],
      kap_liste: [{ no: 2, semboller: ["THYAO"] }, { no: 1, semboller: ["ASELS"] }],
      kap_durum: { ok: true, zaman: "2026-12-11T10:00:00.000Z" },
    });
    const j = await (await istekIsle(istek("kap"), { KV })).json();
    expect(j).toEqual({
      semboller: ["THYAO"], liste: [{ no: 2, semboller: ["THYAO"] }],
      durum: { ok: true, zaman: "2026-12-11T10:00:00.000Z" }, ayar: "onemli",
    });
  });

  it("ayarlar: KAP bildirimi varsayılan 'onemli', değiştirilebilir", async () => {
    const KV = sahteKV();
    expect((await (await istekIsle(istek("ayarlar"), { KV })).json()).kap).toBe("onemli");
    const j = await (await istekIsle(istek("ayarlar", "PUT", { kap: "hepsi" }), { KV })).json();
    expect(j).toEqual({ aksam: true, kap: "hepsi" });
    const j2 = await (await istekIsle(istek("ayarlar", "PUT", { kap: "boş" }), { KV })).json();
    expect(j2.kap).toBe("hepsi");
  });
});

describe("zamanlanmisIsle: KAP", () => {
  it("5 dakikalık turda KAP da kontrol edilir", async () => {
    const KV = sahteKV({ kap_semboller: ["THYAO"], kap_son: 1, abonelikler: [ABONE], piyasa_verisi: VERI });
    const p = pushKaydi();
    const r = await zamanlanmisIsle({ KV }, { simdi: saat(10), getir: kap([satir(2, "Yeni İş İlişkisi")]).getir, gonder: p.gonder });
    expect(r.kap).toMatchObject({ bildirilen: 1 });
  });
});
