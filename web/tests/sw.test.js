// Service worker (public/sw.js) ve derlemede sürüm damgası (denetim 2 #14):
// yayından sonra ilk açılışta yeni sürüm gelmeli, eski önbellekler silinmeli.
import { mkdtempSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { swSurumu } from "../surum_eklentisi.js";

const KOD = readFileSync(join(process.cwd(), "public", "sw.js"), "utf8");

function sahteOnbellekler(baslangic = {}) {
  const depolar = new Map(Object.entries(baslangic).map(([ad, ic]) => [ad, new Map(Object.entries(ic))]));
  const anahtar = (i) => (typeof i === "string" ? i : i.url);
  return {
    depolar,
    async open(ad) {
      if (!depolar.has(ad)) depolar.set(ad, new Map());
      const d = depolar.get(ad);
      return {
        match: async (i) => d.get(anahtar(i))?.clone(),
        put: async (i, c) => { d.set(anahtar(i), c); },
        addAll: async (l) => { for (const u of l) d.set(u, new Response(`ag:${u}`)); },
      };
    },
    keys: async () => [...depolar.keys()],
    delete: async (ad) => depolar.delete(ad),
  };
}

function swKur({ onbellekler = sahteOnbellekler(), ag = async (i) => new Response(`yeni:${i.url}`) } = {}) {
  const dinleyiciler = {};
  const self = { addEventListener: (a, f) => { dinleyiciler[a] = f; }, skipWaiting() {},
    clients: { claim: async () => {} } };
  new Function("self", "caches", "fetch", "location", KOD.replaceAll("__SURUM__", "t1"))(
    self, onbellekler, ag, { origin: "https://bk.test" });
  async function iste(url, mode = "cors") {
    let cevap;
    dinleyiciler.fetch({ request: { url, method: "GET", mode }, respondWith: (p) => { cevap = p; } });
    return cevap && (await cevap);
  }
  async function etkinlestir() {
    let is;
    dinleyiciler.activate({ waitUntil: (p) => { is = p; } });
    await is;
  }
  return { iste, etkinlestir, onbellekler };
}

const U = "https://bk.test";

describe("service worker", () => {
  it("sayfa (index.html) önce ağdan gelir: yayından sonraki ilk açılışta yeni sürüm", async () => {
    const onbellekler = sahteOnbellekler({ "bk-t1": { [`${U}/`]: new Response("eski sayfa") } });
    const { iste } = swKur({ onbellekler });
    expect(await (await iste(`${U}/`, "navigate")).text()).toBe(`yeni:${U}/`);
  });

  it("ağ yoksa sayfa önbellekten açılır", async () => {
    const onbellekler = sahteOnbellekler({ "bk-t1": { [`${U}/`]: new Response("eski sayfa") } });
    const { iste } = swKur({ onbellekler, ag: async () => { throw new TypeError("ağ yok"); } });
    expect(await (await iste(`${U}/`, "navigate")).text()).toBe("eski sayfa");
  });

  it("veri ağ yoksa önbellekten, çevrimdışı başlığıyla gelir", async () => {
    const onbellekler = sahteOnbellekler({ "bk-t1": { [`${U}/veri/ozet.json`]: new Response("{}") } });
    const { iste } = swKur({ onbellekler, ag: async () => { throw new TypeError("ağ yok"); } });
    const c = await iste(`${U}/veri/ozet.json`);
    expect(c.headers.get("x-bk-onbellek")).toBe("1");
  });

  it("e-posta girişi: giriş yönlendirmesi ve 401 önbelleğe girmez, olduğu gibi geçer", async () => {
    const onbellekler = sahteOnbellekler();
    const yonlendirme = { ok: false, status: 0, type: "opaqueredirect", clone() { return this; } };
    const { iste } = swKur({ onbellekler, ag: async (i) => (i.mode === "navigate"
      ? yonlendirme : new Response("", { status: 401 })) });
    expect(await iste(`${U}/`, "navigate")).toBe(yonlendirme);
    expect((await iste(`${U}/veri/ozet.json`)).status).toBe(401);
    expect(onbellekler.depolar.get("bk-t1").size).toBe(0);
  });

  it("anlık fiyat API'si (/api/) service worker'a hiç girmez: önbelleğe alınmaz", async () => {
    const onbellekler = sahteOnbellekler();
    const { iste } = swKur({ onbellekler });
    expect(await iste(`${U}/api/canli?s=THYAO.IS`)).toBeUndefined();
    expect([...(onbellekler.depolar.get("bk-t1") ?? new Map()).keys()]).toEqual([]);
  });

  it("etkinleşince eski sürümlerin önbelleklerini siler", async () => {
    const onbellekler = sahteOnbellekler({ "bk-v1": {}, "bk-eski": {}, "bk-t1": {} });
    const { etkinlestir } = swKur({ onbellekler });
    await etkinlestir();
    expect([...onbellekler.depolar.keys()]).toEqual(["bk-t1"]);
  });
});

describe("derlemede sürüm damgası", () => {
  it("dist/sw.js içindeki __SURUM__ her derlemede yeni değerle değişir", () => {
    const kok = mkdtempSync(join(tmpdir(), "bk-"));
    mkdirSync(join(kok, "dist"));
    writeFileSync(join(kok, "dist", "sw.js"), 'const SURUM = "__SURUM__";');
    const e = swSurumu("abc123");
    e.configResolved({ root: kok, build: { outDir: "dist" } });
    e.closeBundle();
    expect(readFileSync(join(kok, "dist", "sw.js"), "utf8")).toBe('const SURUM = "abc123";');
  });

  it("vite.config.js eklentiyi kullanır", () => {
    expect(readFileSync(join(process.cwd(), "vite.config.js"), "utf8")).toContain("swSurumu()");
  });
});
