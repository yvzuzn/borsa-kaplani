// Web Push gönderimi (ücretsiz, paket yok): yalnız WebCrypto ile.
// - Yük şifrelemesi: RFC 8291 (Message Encryption for Web Push) + RFC 8188 (aes128gcm).
// - Sunucu kimliği: RFC 8292 (VAPID), ES256 imzalı JWT.
// iPhone'da ana ekrana eklenen uygulamalar (iOS 16.4+) bu standartla bildirim alır;
// Apple hesabı ya da ücret gerekmez.

const metin = new TextEncoder();
export const KAYIT_BOYU = 4096;
export const TTL_SN = 6 * 3600; // telefon kapalıysa bildirim 6 saat bekletilir
const JWT_SURE_SN = 12 * 3600; // Apple: en çok 24 saat

export function b64url(veri) {
  const b = veri instanceof Uint8Array ? veri : new Uint8Array(veri);
  let s = "";
  for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode(...b.subarray(i, i + 0x8000));
  return btoa(s).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "");
}

export function b64urlCoz(yazi) {
  const s = String(yazi).replaceAll("-", "+").replaceAll("_", "/");
  const ham = atob(s + "=".repeat((4 - (s.length % 4)) % 4));
  return Uint8Array.from(ham, (c) => c.charCodeAt(0));
}

const birlestir = (...parcalar) => {
  const sonuc = new Uint8Array(parcalar.reduce((t, p) => t + p.length, 0));
  let i = 0;
  for (const p of parcalar) { sonuc.set(p, i); i += p.length; }
  return sonuc;
};

async function hkdf(salt, ikm, info, uzunluk) {
  const k = await crypto.subtle.importKey("raw", ikm, "HKDF", false, ["deriveBits"]);
  return new Uint8Array(await crypto.subtle.deriveBits({ name: "HKDF", hash: "SHA-256", salt, info }, k, uzunluk * 8));
}

/** RFC 8291: abonenin (tarayıcının) anahtarlarıyla yükü şifreler; gövdenin tamamını döndürür. */
export async function sifrele(abonelik, yuk) {
  const uaAcik = b64urlCoz(abonelik.keys.p256dh);
  const auth = b64urlCoz(abonelik.keys.auth);
  const ua = await crypto.subtle.importKey("raw", uaAcik, { name: "ECDH", namedCurve: "P-256" }, false, []);
  const as = await crypto.subtle.generateKey({ name: "ECDH", namedCurve: "P-256" }, true, ["deriveBits"]);
  const asAcik = new Uint8Array(await crypto.subtle.exportKey("raw", as.publicKey));
  const ecdh = new Uint8Array(await crypto.subtle.deriveBits({ name: "ECDH", public: ua }, as.privateKey, 256));

  const ikm = await hkdf(auth, ecdh, birlestir(metin.encode("WebPush: info\0"), uaAcik, asAcik), 32);
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const cek = await hkdf(salt, ikm, metin.encode("Content-Encoding: aes128gcm\0"), 16);
  const nonce = await hkdf(salt, ikm, metin.encode("Content-Encoding: nonce\0"), 12);

  const acik = birlestir(typeof yuk === "string" ? metin.encode(yuk) : yuk, new Uint8Array([2]));
  const anahtar = await crypto.subtle.importKey("raw", cek, "AES-GCM", false, ["encrypt"]);
  const sifreli = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv: nonce }, anahtar, acik));

  const baslik = new Uint8Array(21);
  baslik.set(salt, 0);
  new DataView(baslik.buffer).setUint32(16, KAYIT_BOYU);
  baslik[20] = asAcik.length;
  return birlestir(baslik, asAcik, sifreli);
}

/** Yeni VAPID anahtar çifti: { acik: ham açık anahtar (base64url), ozel: JWK }. */
export async function vapidAnahtariUret() {
  const cift = await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign", "verify"]);
  const acik = b64url(await crypto.subtle.exportKey("raw", cift.publicKey));
  const ozel = await crypto.subtle.exportKey("jwk", cift.privateKey);
  return { acik, ozel: { kty: ozel.kty, crv: ozel.crv, x: ozel.x, y: ozel.y, d: ozel.d } };
}

/** "Authorization" başlığı: push servisinin kökü (aud) için imzalı JWT + açık anahtar. */
export async function vapidBasligi(vapid, endpoint, { simdi = Math.floor(Date.now() / 1000), konu } = {}) {
  const aud = new URL(endpoint).origin;
  const bas = b64url(metin.encode(JSON.stringify({ typ: "JWT", alg: "ES256" })));
  const govde = b64url(metin.encode(JSON.stringify({ aud, exp: simdi + JWT_SURE_SN, sub: konu })));
  const anahtar = await crypto.subtle.importKey("jwk", { ...vapid.ozel, ext: true }, { name: "ECDSA", namedCurve: "P-256" }, false, ["sign"]);
  const imza = await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, anahtar, metin.encode(`${bas}.${govde}`));
  return `vapid t=${bas}.${govde}.${b64url(imza)}, k=${vapid.acik}`;
}

/** Tek aboneliğe bildirim yollar. gecersiz: abonelik silinmeli (uygulama kaldırıldı/izin kapandı). */
export async function pushGonder(abonelik, yuk, vapid, { getir = fetch, konu = "https://borsa-kaplani.pages.dev", simdi } = {}) {
  try {
    const govde = await sifrele(abonelik, JSON.stringify(yuk));
    const c = await getir(abonelik.endpoint, {
      method: "POST",
      headers: {
        authorization: await vapidBasligi(vapid, abonelik.endpoint, { konu, simdi }),
        "content-encoding": "aes128gcm",
        "content-type": "application/octet-stream",
        ttl: String(TTL_SN),
        urgency: "high",
      },
      body: govde,
    });
    return { ok: c.ok, durum: c.status, gecersiz: c.status === 404 || c.status === 410 };
  } catch {
    return { ok: false, durum: 0, gecersiz: false };
  }
}
