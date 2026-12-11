// @vitest-environment node
// Bildirimler kullanıcı başına ayrı (Yavuz, 2026-12-11): her girişli kullanıcının kendi push
// aboneliği, alarmları, ayarları ve KAP hisseleri olur; herkes yalnız kendininkini alır.
// Sahip (Yavuz) eski anahtarları önekisiz kullanmaya devam eder; diğerleri "k:<kimlik>:" önekiyle.
import { describe, expect, it } from "vitest";
import { istekIsle, zamanlanmisIsle } from "../bildirim/worker.js";
import { kullaniciKimligi, onRequest } from "../functions/api/bildirim/[[yol]].js";

function sahteKV(baslangic = {}) {
  const v = new Map(Object.entries(baslangic).map(([k, x]) => [k, JSON.stringify(x)]));
  return {
    async get(k, tur) { const x = v.get(k) ?? null; return x !== null && tur === "json" ? JSON.parse(x) : x; },
    async put(k, x) { v.set(k, x); },
    async delete(k) { v.delete(k); },
    oku: (k) => (v.has(k) ? JSON.parse(v.get(k)) : undefined),
    anahtarlar: () => [...v.keys()],
  };
}

const ARKADAS = "a".repeat(24);
const istek = (yol, method = "GET", govde, kim = null) => new Request(`https://x.dev/api/bildirim/${yol}`, {
  method,
  headers: { "content-type": "application/json", ...(kim ? { "x-bk-kullanici": kim } : {}) },
  body: govde === undefined ? undefined : JSON.stringify(govde),
});
const abone = (n) => ({ endpoint: `https://web.push.apple.com/${n}`, keys: { p256dh: "p", auth: "a" } });
const saat = (s, dk = 0) => new Date(Date.UTC(2026, 11, 11, s - 3, dk));

describe("istekIsle: kullanıcı başına kayıt", () => {
  it("sahip eski anahtarları kullanır, arkadaş kendi önekli anahtarlarını", async () => {
    const KV = sahteKV({ abonelikler: [abone("yavuz")], kap_semboller: ["THYAO"] });
    await istekIsle(istek("abonelik", "POST", abone("arkadas"), ARKADAS), { KV });
    await istekIsle(istek("kap/semboller", "PUT", ["SASA"], ARKADAS), { KV });
    expect(KV.oku("abonelikler").map((a) => a.endpoint)).toEqual(["https://web.push.apple.com/yavuz"]);
    expect(KV.oku("kap_semboller")).toEqual(["THYAO"]);
    expect(KV.oku(`k:${ARKADAS}:abonelikler`).map((a) => a.endpoint)).toEqual(["https://web.push.apple.com/arkadas"]);
    expect(KV.oku(`k:${ARKADAS}:kap_semboller`)).toEqual(["SASA"]);
    expect(KV.oku("kullanicilar")).toEqual([ARKADAS]);
  });

  it("alarmlar ve ayarlar da ayrı; VAPID anahtarı ortak", async () => {
    const KV = sahteKV();
    await istekIsle(istek("alarmlar", "PUT", [{ id: "a1", sembol: "SASA", olcu: "fiyat", yon: "ustune", esik: 5 }], ARKADAS), { KV });
    await istekIsle(istek("ayarlar", "PUT", { aksam: false }, ARKADAS), { KV });
    expect(await (await istekIsle(istek("alarmlar"), { KV })).json()).toEqual([]);
    expect((await (await istekIsle(istek("ayarlar"), { KV })).json()).aksam).toBe(true);
    const a1 = (await (await istekIsle(istek("anahtar"), { KV })).json()).acik;
    const a2 = (await (await istekIsle(istek("anahtar", "GET", undefined, ARKADAS), { KV })).json()).acik;
    expect(a1).toBe(a2);
  });

  it("bozuk kimlik başlığı reddedilir", async () => {
    const c = await istekIsle(istek("alarmlar", "GET", undefined, "../vapid"), { KV: sahteKV() });
    expect(c.status).toBe(400);
  });
});

describe("zamanlanmisIsle: her kullanıcı yalnız kendi bildirimini alır", () => {
  it("KAP duyurusu yalnız o hisseyi izleyenin telefonuna gider", async () => {
    const KV = sahteKV({
      abonelikler: [abone("yavuz")], kap_semboller: ["THYAO"], kap_son: 1, kap_gecmis: "THYAO",
      kullanicilar: [ARKADAS],
      [`k:${ARKADAS}:abonelikler`]: [abone("arkadas")], [`k:${ARKADAS}:kap_semboller`]: ["SASA"],
      [`k:${ARKADAS}:kap_son`]: 1, [`k:${ARKADAS}:kap_gecmis`]: "SASA",
      piyasa_verisi: { kap_oid: { THYAO: "oid-thy", SASA: "oid-sasa" } },
    });
    const satir = (no, kod) => ({ disclosureIndex: no, publishDate: "11.12.2026 10:15:00", stockCodes: kod,
      relatedStocks: null, subject: "Yeni İş İlişkisi", summary: `${kod} sözleşme`, disclosureClass: "ODA", kapTitle: kod });
    const getir = async (url, s) => {
      const oid = JSON.parse(s.body).mkkMemberOidList;
      return new Response(JSON.stringify(oid.includes("oid-thy") ? [satir(10, "THYAO")] : [satir(11, "SASA")]));
    };
    const gidenler = [];
    const gonder = async (a, yuk) => { gidenler.push([a.endpoint.split("/").pop(), yuk.govde]); return { ok: true }; };
    await zamanlanmisIsle({ KV }, { simdi: saat(10), getir, gonder });
    expect(gidenler.sort()).toEqual([["arkadas", "SASA sözleşme"], ["yavuz", "THYAO sözleşme"]]);
  });

  it("akşam özeti her kullanıcıya kendi ayarına göre bir kez", async () => {
    const KV = sahteKV({
      abonelikler: [abone("yavuz")], kullanicilar: [ARKADAS],
      [`k:${ARKADAS}:abonelikler`]: [abone("arkadas")], [`k:${ARKADAS}:ayarlar`]: { aksam: false },
      piyasa_verisi: { aksam: { tarih: "2026-12-11", baslik: "Akşam özeti", govde: "x" } },
    });
    const gidenler = [];
    const gonder = async (a) => { gidenler.push(a.endpoint.split("/").pop()); return { ok: true }; };
    await zamanlanmisIsle({ KV }, { simdi: saat(19), getir: async () => new Response("[]"), gonder });
    await zamanlanmisIsle({ KV }, { simdi: saat(19, 5), getir: async () => new Response("[]"), gonder });
    expect(gidenler).toEqual(["yavuz"]);
  });
});

describe("Pages köprüsü: kimlik sunucuda eklenir", () => {
  it("sahip için başlık yok, diğerine e-postadan türeyen sabit kimlik; istemcinin yolladığı başlık silinir", async () => {
    let giden;
    const env = { BILDIRIM: { fetch: async (i) => { giden = i; return new Response("{}"); } } };
    const sahte = new Request("https://bk.test/api/bildirim/alarmlar", { headers: { "x-bk-kullanici": ARKADAS } });
    await onRequest({ request: sahte, env, data: { kullanici: { eposta: "yavuz@x.com", sahip: true } } });
    expect(giden.headers.get("x-bk-kullanici")).toBe(null);
    await onRequest({ request: sahte, env, data: { kullanici: { eposta: "dost@x.com", sahip: false } } });
    const kimlik = await kullaniciKimligi("dost@x.com");
    expect(kimlik).toMatch(/^[0-9a-f]{24}$/);
    expect(giden.headers.get("x-bk-kullanici")).toBe(kimlik);
    await onRequest({ request: sahte, env, data: {} }); // giriş kapalı: sahip sayılır
    expect(giden.headers.get("x-bk-kullanici")).toBe(null);
  });
});
