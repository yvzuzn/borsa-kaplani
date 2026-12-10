// @vitest-environment node
// Web Push çekirdeği: VAPID imzası ve RFC 8291 (aes128gcm) şifrelemesi.
// Şifreli yük, tarayıcının yapacağı çözme adımlarıyla (aşağıdaki coz) geri açılır.
import { describe, expect, it } from "vitest";
import {
  b64url, b64urlCoz, pushGonder, sifrele, vapidAnahtariUret, vapidBasligi,
} from "../bildirim/webpush.js";

const metin = new TextEncoder();

async function aboneUret() {
  const cift = await crypto.subtle.generateKey({ name: "ECDH", namedCurve: "P-256" }, true, ["deriveBits"]);
  const acik = new Uint8Array(await crypto.subtle.exportKey("raw", cift.publicKey));
  const auth = crypto.getRandomValues(new Uint8Array(16));
  return { cift, abonelik: { endpoint: "https://web.push.apple.com/abc", keys: { p256dh: b64url(acik), auth: b64url(auth) } } };
}

async function hkdf(salt, ikm, info, uzunluk) {
  const k = await crypto.subtle.importKey("raw", ikm, "HKDF", false, ["deriveBits"]);
  return new Uint8Array(await crypto.subtle.deriveBits({ name: "HKDF", hash: "SHA-256", salt, info }, k, uzunluk * 8));
}

const birlestir = (...p) => {
  const s = new Uint8Array(p.reduce((t, x) => t + x.length, 0));
  let i = 0;
  for (const x of p) { s.set(x, i); i += x.length; }
  return s;
};

/** Tarayıcı tarafı (RFC 8291 §3.4 + RFC 8188): şifreli gövdeyi açar. */
async function coz(govde, cift, auth) {
  const salt = govde.slice(0, 16);
  const idlen = govde[20];
  const asAcik = govde.slice(21, 21 + idlen);
  const sifreli = govde.slice(21 + idlen);
  const asAnahtar = await crypto.subtle.importKey("raw", asAcik, { name: "ECDH", namedCurve: "P-256" }, false, []);
  const ecdh = new Uint8Array(await crypto.subtle.deriveBits({ name: "ECDH", public: asAnahtar }, cift.privateKey, 256));
  const uaAcik = new Uint8Array(await crypto.subtle.exportKey("raw", cift.publicKey));
  const ikm = await hkdf(auth, ecdh, birlestir(metin.encode("WebPush: info\0"), uaAcik, asAcik), 32);
  const cek = await hkdf(salt, ikm, metin.encode("Content-Encoding: aes128gcm\0"), 16);
  const nonce = await hkdf(salt, ikm, metin.encode("Content-Encoding: nonce\0"), 12);
  const k = await crypto.subtle.importKey("raw", cek, "AES-GCM", false, ["decrypt"]);
  const acik = new Uint8Array(await crypto.subtle.decrypt({ name: "AES-GCM", iv: nonce }, k, sifreli));
  let son = acik.length - 1;
  while (acik[son] === 0) son--;
  expect(acik[son]).toBe(2); // son kayıt ayıracı
  return new TextDecoder().decode(acik.slice(0, son));
}

describe("base64url", () => {
  it("gidip gelir, dolgu ve +/ içermez", () => {
    const veri = new Uint8Array([251, 255, 191, 0, 1]);
    const y = b64url(veri);
    expect(y).not.toMatch(/[+/=]/);
    expect([...b64urlCoz(y)]).toEqual([...veri]);
  });
});

describe("sifrele", () => {
  it("tarayıcının açabileceği aes128gcm gövdesi üretir", async () => {
    const { cift, abonelik } = await aboneUret();
    const yuk = JSON.stringify({ baslik: "THYAO alarmı", govde: "Fiyat 300 TL üstüne çıktı" });
    const govde = await sifrele(abonelik, yuk);
    expect(new DataView(govde.buffer).getUint32(16)).toBe(4096); // kayıt boyu
    expect(govde[20]).toBe(65); // gönderenin açık anahtarı
    expect(await coz(govde, cift, b64urlCoz(abonelik.keys.auth))).toBe(yuk);
  });

  it("her gönderimde farklı tuz ve anahtar kullanır", async () => {
    const { abonelik } = await aboneUret();
    const a = await sifrele(abonelik, "x");
    const b = await sifrele(abonelik, "x");
    expect(b64url(a.slice(0, 16))).not.toBe(b64url(b.slice(0, 16)));
  });
});

describe("VAPID", () => {
  it("anahtar çifti üretir; açık anahtar 65 bayt ham P-256", async () => {
    const v = await vapidAnahtariUret();
    expect(b64urlCoz(v.acik)).toHaveLength(65);
    expect(v.ozel.kty).toBe("EC");
    expect(v.ozel.d).toBeTruthy();
  });

  it("push servisinin kökü için imzalı, 24 saatten kısa JWT verir", async () => {
    const v = await vapidAnahtariUret();
    const simdi = 1_800_000_000;
    const baslik = await vapidBasligi(v, "https://web.push.apple.com/abc/def", { simdi, konu: "https://ornek.pages.dev" });
    const [, jwt, k] = baslik.match(/^vapid t=([^,]+), k=(.+)$/);
    expect(k).toBe(v.acik);
    const [h, p, imza] = jwt.split(".");
    expect(JSON.parse(new TextDecoder().decode(b64urlCoz(h)))).toEqual({ typ: "JWT", alg: "ES256" });
    const govde = JSON.parse(new TextDecoder().decode(b64urlCoz(p)));
    expect(govde.aud).toBe("https://web.push.apple.com");
    expect(govde.sub).toBe("https://ornek.pages.dev");
    expect(govde.exp - simdi).toBeLessThanOrEqual(24 * 3600);
    expect(govde.exp - simdi).toBeGreaterThan(3600);
    const acik = await crypto.subtle.importKey("raw", b64urlCoz(v.acik), { name: "ECDSA", namedCurve: "P-256" }, false, ["verify"]);
    const dogru = await crypto.subtle.verify({ name: "ECDSA", hash: "SHA-256" }, acik, b64urlCoz(imza), metin.encode(`${h}.${p}`));
    expect(dogru).toBe(true);
  });
});

describe("pushGonder", () => {
  it("şifreli gövdeyi gerekli başlıklarla POST eder", async () => {
    const { abonelik } = await aboneUret();
    const v = await vapidAnahtariUret();
    let istek;
    const getir = async (url, secenek) => { istek = { url, ...secenek }; return new Response(null, { status: 201 }); };
    const sonuc = await pushGonder(abonelik, { baslik: "a" }, v, { getir, konu: "https://ornek.pages.dev" });
    expect(sonuc).toEqual({ ok: true, durum: 201, gecersiz: false });
    expect(istek.url).toBe(abonelik.endpoint);
    expect(istek.method).toBe("POST");
    expect(istek.headers["content-encoding"]).toBe("aes128gcm");
    expect(Number(istek.headers.ttl)).toBeGreaterThan(0);
    expect(istek.headers.urgency).toBe("high");
    expect(istek.headers.authorization).toMatch(/^vapid t=/);
  });

  it("404/410 aboneliği geçersiz sayar", async () => {
    const { abonelik } = await aboneUret();
    const v = await vapidAnahtariUret();
    for (const durum of [404, 410]) {
      const s = await pushGonder(abonelik, {}, v, { getir: async () => new Response("", { status: durum }) });
      expect(s).toMatchObject({ ok: false, gecersiz: true });
    }
    const s = await pushGonder(abonelik, {}, v, { getir: async () => new Response("", { status: 500 }) });
    expect(s).toMatchObject({ ok: false, gecersiz: false });
  });

  it("ağ hatasında çökmez", async () => {
    const { abonelik } = await aboneUret();
    const v = await vapidAnahtariUret();
    const s = await pushGonder(abonelik, {}, v, { getir: async () => { throw new Error("ağ yok"); } });
    expect(s).toMatchObject({ ok: false, gecersiz: false });
  });
});
