// Cloudflare Pages Function: e-posta koduyla giriş (ücretsiz, kartsız).
// Her istek buradan geçer. Geçerli oturum çerezi yoksa sayfa yerine giriş ekranı (401) gelir.
// - GIRIS_EPOSTA virgülle ayrılmış izin listesidir; İLK adres Resend hesabının sahibidir.
//   Kod Resend ile (ücretsiz plan, ayda 3.000 mail) gönderilir. Resend'in deneme göndericisi
//   (onboarding@resend.dev) yalnız hesap sahibine mail atabildiği için listedeki diğer
//   kişilerin kodu da hesap sahibine gider ("X için giriş kodu"); o da kodu kişiye iletir
//   (yani her yeni cihaz girişini hesap sahibi onaylar).
// - Pro: liste sahibinden (ilk adres) başkası girince "misafir"dir; yalnız Piyasa verisi
//   (misafireAcik) gelir, gerisi 403. Kişiye özel Pro anahtarını (proAnahtari, gizli anahtardan
//   türer) girince bk_pro çerezi 1 yıl tam erişim verir. Sahip anahtarları uygulamada görür
//   (/api/giris/anahtarlar). İptal: wrangler.toml PRO_IPTAL listesine adres eklenir.
// - Sunucuda hiçbir şey saklanmaz: kod ve oturum, RESEND_API_KEY'den türeyen anahtarla
//   imzalanmış çerezlerde durur. Anahtar değişirse tüm oturumlar düşer (yeniden kod istenir).
// - RESEND_API_KEY (Cloudflare panelinde gizli değişken) ya da GIRIS_EPOSTA (wrangler.toml)
//   yoksa giriş kapalıdır ve site eskisi gibi açılır: yanlış ayar kimseyi dışarıda bırakmaz.

export const KOD_HANE = 8;
export const KOD_SN = 10 * 60;
export const OTURUM_SN = 365 * 24 * 3600;
const OTURUM = "bk_oturum";
const KOD = "bk_kod";
const PRO = "bk_pro";
// Pro anahtarı olmayan kullanıcı (misafir) yalnız Piyasa ekranının verisini alabilir.
// Kontrol burada, sunucuda: uygulama kodu değiştirilse de diğer veri gelmez.
const MISAFIR_VERI = new Set(["/veri/piyasa.json", "/veri/ozet.json", "/veri/karne.json", "/veri/meta.json"]);
const MISAFIR_API = new Set(["/api/canli", "/api/giris/ben", "/api/giris/pro", "/api/giris/cikis"]);

export function misafireAcik(yol) {
  if (yol.startsWith("/veri/")) return MISAFIR_VERI.has(yol);
  if (yol.startsWith("/api/")) return MISAFIR_API.has(yol);
  return true; // uygulama dosyaları (sayfa, JS, CSS, simgeler)
}
// Girişsiz de açılabilen dosyalar: ana ekran simgesi ve adı bunlardan gelir.
const ACIK = new Set([
  "/manifest.webmanifest", "/apple-touch-icon.png", "/ikon-192.png", "/ikon-512.png", "/ikon-maskable-512.png",
  "/acilis-1179x2556.png", "/acilis-1290x2796.png",
]);

const metin = new TextEncoder();
const b64url = (tampon) => btoa(String.fromCharCode(...new Uint8Array(tampon)))
  .replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "");

async function hmacAnahtari(env) {
  const tohum = await crypto.subtle.digest("SHA-256", metin.encode(`bk-giris|${env.RESEND_API_KEY}`));
  return crypto.subtle.importKey("raw", tohum, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
}

async function imzala(env, icerik) {
  return b64url(await crypto.subtle.sign("HMAC", await hmacAnahtari(env), metin.encode(icerik)));
}

function esitMi(a, b) {
  if (a.length !== b.length) return false;
  let fark = 0;
  for (let i = 0; i < a.length; i++) fark |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return fark === 0;
}

async function belirtec(env, tur, deger, bitis) {
  return `${bitis}.${await imzala(env, `${tur}|${deger}|${bitis}`)}`;
}

async function belirtecGecerli(env, tur, deger, b, simdi) {
  const [bitisYazi, imza] = String(b ?? "").split(".");
  const bitis = Number(bitisYazi);
  if (!imza || !Number.isInteger(bitis) || bitis <= simdi) return false;
  return esitMi(imza, await imzala(env, `${tur}|${deger}|${bitis}`));
}

function cerezler(istek) {
  const sonuc = {};
  for (const parca of (istek.headers.get("cookie") ?? "").split(";")) {
    const i = parca.indexOf("=");
    if (i > 0) sonuc[parca.slice(0, i).trim()] = parca.slice(i + 1).trim();
  }
  return sonuc;
}

const cerez = (ad, deger, sn) => `${ad}=${deger}; Max-Age=${sn}; Path=/; HttpOnly; Secure; SameSite=Lax`;

function json(veri, status = 200, setCookie = []) {
  const h = new Headers({ "content-type": "application/json; charset=utf-8", "cache-control": "no-store" });
  for (const c of setCookie) h.append("set-cookie", c);
  return new Response(JSON.stringify(veri), { status, headers: h });
}

const epostaDuzelt = (e) => String(e ?? "").trim().toLowerCase();
const izinListesi = (env) => String(env.GIRIS_EPOSTA ?? "").split(",").map(epostaDuzelt).filter(Boolean);

async function oturumSahibi(env, liste, b, simdi) {
  for (const e of liste) if (await belirtecGecerli(env, "oturum", e, b, simdi)) return e;
  return null;
}

/** Kişiye özel Pro anahtarı: gizli anahtardan türetilir, hiçbir yerde saklanmaz (XXXX-XXXX-XXXX). */
export async function proAnahtari(env, eposta) {
  const imza = await crypto.subtle.sign("HMAC", await hmacAnahtari(env), metin.encode(`pro-anahtar|${eposta}`));
  const hex = Array.from(new Uint8Array(imza).slice(0, 6), (b) => b.toString(16).padStart(2, "0")).join("").toUpperCase();
  return `${hex.slice(0, 4)}-${hex.slice(4, 8)}-${hex.slice(8, 12)}`;
}
const anahtarDuzelt = (a) => String(a ?? "").toUpperCase().replace(/[^0-9A-F]/g, "");

function kodUret() {
  const sayilar = crypto.getRandomValues(new Uint32Array(KOD_HANE));
  return Array.from(sayilar, (s) => String(s % 10)).join("");
}

const konu = (kod, icin, eposta) => (icin !== eposta
  ? `Borsa Kaplanı: ${icin} için giriş kodu ${kod}` : `Borsa Kaplanı giriş kodun: ${kod}`);
const govdeMetni = (kod, icin, eposta) => (icin !== eposta
  ? `${icin} uygulamaya girmek istiyor. Onaylıyorsan bu kodu ona ilet: ${kod}\n\nKod 10 dakika geçerli. Tanımıyorsan kodu kimseye verme.`
  : `Giriş kodun: ${kod}\n\nKod 10 dakika geçerli. Bu isteği sen yapmadıysan bu maili yok say.`);

/** Brevo (ücretsiz, günde 300 mail, kartsız): herkese gönderebilir. Gönderen, Brevo'da
 *  doğrulanmış sahip adresidir (Gmail adresi Brevo tarafından kendi alan adıyla yeniden yazılır). */
export async function brevoGonder({ eposta, kod, icin = eposta, gonderen }, env) {
  try {
    const c = await fetch("https://api.brevo.com/v3/smtp/email", {
      method: "POST",
      headers: { "api-key": env.BREVO_API_KEY, "content-type": "application/json", accept: "application/json" },
      body: JSON.stringify({
        sender: { name: "Borsa Kaplanı", email: gonderen },
        to: [{ email: eposta }],
        subject: konu(kod, icin, eposta),
        textContent: govdeMetni(kod, icin, eposta),
      }),
    });
    if (c.ok) return { ok: true };
    const j = await c.json().catch(() => ({}));
    return { ok: false, hata: `${c.status} ${j.code ?? ""}: ${j.message ?? ""}`.slice(0, 200) };
  } catch (h) {
    return { ok: false, hata: `bağlantı: ${h?.message ?? h}`.slice(0, 200) };
  }
}

export async function resendGonder({ eposta, kod, icin = eposta }, env) {
  try {
    const c = await fetch("https://api.resend.com/emails", {
      method: "POST",
      headers: { authorization: `Bearer ${env.RESEND_API_KEY}`, "content-type": "application/json" },
      body: JSON.stringify({
        from: "Borsa Kaplanı <onboarding@resend.dev>",
        to: [eposta],
        subject: konu(kod, icin, eposta),
        text: govdeMetni(kod, icin, eposta),
      }),
    });
    return { ok: c.ok };
  } catch {
    return { ok: false };
  }
}

async function govdeOku(istek) {
  try {
    return await istek.json();
  } catch {
    return {};
  }
}

const sayfaIstegi = (istek) => (istek.headers.get("accept") ?? "").includes("text/html");

/** Test edilebilir çekirdek: gönderici, saat ve bekleme dışarıdan verilebilir. */
export async function girisIsle(context, {
  gonder = resendGonder,
  brevo = brevoGonder,
  simdi = () => Math.floor(Date.now() / 1000),
  bekle = (ms) => new Promise((r) => setTimeout(r, ms)),
} = {}) {
  const { request: istek, env = {}, next } = context;
  const liste = izinListesi(env);
  if (!env.RESEND_API_KEY || !liste.length) return next();
  const sahip = liste[0];

  const yol = new URL(istek.url).pathname;
  const c = cerezler(istek);
  const t = simdi();

  if (yol === "/api/giris/kod" && istek.method === "POST") {
    const eposta = epostaDuzelt((await govdeOku(istek)).eposta);
    if (!liste.includes(eposta)) return json({ hata: "Bu e-posta adresiyle giriş izni yok." }, 403);
    const kod = kodUret();
    // Sahibin kodu Resend ile kendisine. Diğerleri: Brevo varsa kendi mailine; Brevo yoksa ya da
    // hata verirse (Resend kısıtı) kod sahibe gider, o iletir. Brevo'nun hatası cevaba eklenir.
    let kendine = eposta === sahip;
    let brevoHata;
    if (!kendine && env.BREVO_API_KEY) {
      const r = await brevo({ eposta, kod, icin: eposta, gonderen: sahip }, env);
      if (r?.ok) kendine = true;
      else brevoHata = r?.hata ?? "bilinmiyor";
    }
    if (!kendine || eposta === sahip) {
      const sonuc = await gonder({ eposta: sahip, kod, icin: eposta, gonderen: sahip }, env);
      if (!sonuc?.ok) return json({ hata: "Kod gönderilemedi. Biraz sonra tekrar dene.", brevo_hata: brevoHata }, 502);
    }
    const b = await belirtec(env, "kod", `${eposta}|${kod}`, t + KOD_SN);
    return json({ tamam: true, yoneticiye: !kendine, brevo_hata: brevoHata }, 200, [cerez(KOD, b, KOD_SN)]);
  }

  if (yol === "/api/giris/dogrula" && istek.method === "POST") {
    const kod = String((await govdeOku(istek)).kod ?? "").replace(/\D/g, "");
    let kim = null;
    if (kod.length === KOD_HANE) {
      for (const e of liste) if (await belirtecGecerli(env, "kod", `${e}|${kod}`, c[KOD], t)) kim = e;
    }
    if (kim) {
      const b = await belirtec(env, "oturum", kim, t + OTURUM_SN);
      return json({ tamam: true }, 200, [cerez(OTURUM, b, OTURUM_SN), cerez(KOD, "", 0)]);
    }
    await bekle(1000); // deneme-yanılmayı yavaşlatır
    return json({ hata: "Kod yanlış ya da süresi doldu. Yeni kod iste." }, 400);
  }

  if (yol === "/api/giris/cikis") {
    const h = new Headers({ location: "/", "cache-control": "no-store" });
    h.append("set-cookie", cerez(OTURUM, "", 0));
    h.append("set-cookie", cerez(PRO, "", 0));
    return new Response(null, { status: 302, headers: h });
  }

  const kim = await oturumSahibi(env, liste, c[OTURUM], t);
  if (kim) {
    const iptal = String(env.PRO_IPTAL ?? "").split(",").map(epostaDuzelt).filter(Boolean);
    const pro = kim === sahip || (!iptal.includes(kim) && await belirtecGecerli(env, "pro", kim, c[PRO], t));

    if (yol === "/api/giris/ben") return json({ eposta: kim, pro, sahip: kim === sahip });

    if (yol === "/api/giris/pro" && istek.method === "POST") {
      const girilen = anahtarDuzelt((await govdeOku(istek)).anahtar);
      const dogru = anahtarDuzelt(await proAnahtari(env, kim));
      if (kim !== sahip && !iptal.includes(kim) && girilen.length === dogru.length && esitMi(girilen, dogru)) {
        const b = await belirtec(env, "pro", kim, t + OTURUM_SN);
        return json({ tamam: true }, 200, [cerez(PRO, b, OTURUM_SN)]);
      }
      await bekle(1000);
      return json({ hata: "Pro anahtarı geçersiz." }, 400);
    }

    if (yol === "/api/giris/anahtarlar") {
      if (kim !== sahip) return json({ hata: "Yalnız uygulama sahibi görebilir." }, 403);
      const kullanicilar = [];
      for (const e of liste.slice(1)) {
        kullanicilar.push({ eposta: e, anahtar: await proAnahtari(env, e), iptal: iptal.includes(e) });
      }
      return json({ kullanicilar });
    }

    if (!pro && !misafireAcik(yol)) return json({ hata: "Bu bölüm için Pro anahtarı gerekli.", pro: false }, 403);
    // Bildirim servisi kayıtları kullanıcı başına tutar (functions/api/bildirim/[[yol]].js).
    if (context.data) context.data.kullanici = { eposta: kim, sahip: kim === sahip };
    return next();
  }
  if (ACIK.has(yol)) return next();

  if (sayfaIstegi(istek)) {
    return new Response(GIRIS_SAYFASI, {
      status: 401, // 401: service worker bu sayfayı önbelleğe almaz
      headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" },
    });
  }
  return json({ hata: "Giriş gerekli." }, 401);
}

export const onRequest = (context) => girisIsle(context);

export const GIRIS_SAYFASI = `<!doctype html>
<html lang="tr">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
<meta name="theme-color" content="#0D1620" />
<meta name="apple-mobile-web-app-capable" content="yes" />
<meta name="apple-mobile-web-app-title" content="Borsa Kaplanı" />
<link rel="manifest" href="/manifest.webmanifest" />
<link rel="apple-touch-icon" href="/apple-touch-icon.png" />
<title>Borsa Kaplanı · Giriş</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body { margin: 0; min-height: 100dvh; display: grid; place-items: center; padding: 24px;
    font: 17px/1.4 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; color: #E8EEF4;
    background: radial-gradient(120% 80% at 20% 0%, #3B2A78 0%, transparent 60%),
      radial-gradient(120% 80% at 100% 100%, #123E6B 0%, transparent 55%), #0D1620; }
  main { width: 100%; max-width: 360px; padding: 28px 24px; border-radius: 22px;
    background: rgba(255,255,255,.06); border: 1px solid rgba(255,255,255,.12);
    backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px); }
  img { display: block; width: 72px; height: 72px; border-radius: 18px; margin: 0 auto 12px; }
  h1 { font-size: 22px; text-align: center; margin: 0 0 4px; }
  p { margin: 0 0 18px; text-align: center; color: #A9B6C4; font-size: 15px; }
  label { display: block; font-size: 14px; color: #A9B6C4; margin-bottom: 6px; }
  input { width: 100%; font: inherit; padding: 14px; border-radius: 12px; color: inherit;
    border: 1px solid rgba(255,255,255,.18); background: rgba(0,0,0,.25); margin-bottom: 14px; }
  input#kod { letter-spacing: .3em; text-align: center; font-size: 22px; }
  button { width: 100%; font: inherit; font-weight: 600; padding: 14px; border: 0; border-radius: 12px;
    color: #fff; background: linear-gradient(135deg, #7B5CFF, #2F8CFF); }
  button[disabled] { opacity: .6; }
  .baglanti { background: none; color: #8FB4FF; font-weight: 400; margin-top: 10px; padding: 8px; }
  #mesaj { min-height: 1.4em; margin: 12px 0 0; color: #FF9B9B; }
  [hidden] { display: none !important; }
</style>
</head>
<body>
<main>
  <img src="/apple-touch-icon.png" alt="" />
  <h1>Borsa Kaplanı</h1>
  <form id="adim1">
    <p>E-posta adresine giriş kodu gönderelim.</p>
    <label for="eposta">E-posta</label>
    <input id="eposta" type="email" autocomplete="email" inputmode="email" required />
    <button>Kod gönder</button>
  </form>
  <form id="adim2" hidden>
    <p id="bilgi">Mailine gelen ${KOD_HANE} haneli kodu yaz.</p>
    <label for="kod">Kod</label>
    <input id="kod" inputmode="numeric" autocomplete="one-time-code" maxlength="${KOD_HANE}" required />
    <button>Giriş yap</button>
    <button type="button" class="baglanti" id="geri">Yeni kod iste</button>
  </form>
  <p id="mesaj" role="alert"></p>
</main>
<script>
  const $ = (s) => document.querySelector(s);
  const mesaj = (m) => { $("#mesaj").textContent = m || ""; };
  $("#eposta").value = localStorage.getItem("bk.eposta") || "";
  async function gonder(yol, veri) {
    const c = await fetch(yol, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(veri) });
    const j = await c.json().catch(() => ({}));
    if (!c.ok) throw new Error(j.hata || "Bir sorun oldu, tekrar dene.");
    return j;
  }
  async function isle(form, is) {
    const d = form.querySelector("button");
    d.disabled = true; mesaj("");
    try { await is(); } catch (h) { mesaj(h.message); } finally { d.disabled = false; }
  }
  $("#adim1").addEventListener("submit", (e) => { e.preventDefault(); isle(e.target, async () => {
    const eposta = $("#eposta").value.trim();
    const j = await gonder("/api/giris/kod", { eposta });
    localStorage.setItem("bk.eposta", eposta);
    $("#adim1").hidden = true; $("#adim2").hidden = false;
    $("#bilgi").textContent = j.yoneticiye
      ? "Kod uygulama sahibine gönderildi. Onaylayınca kodu sana iletecek; gelince buraya yaz."
      : eposta + " adresine kod gönderildi. Spam klasörüne de bak.";
    if (j.brevo_hata) $("#bilgi").textContent += " (Kendi mailine gönderilemedi: " + j.brevo_hata + ")";
    $("#kod").focus();
  }); });
  $("#adim2").addEventListener("submit", (e) => { e.preventDefault(); isle(e.target, async () => {
    await gonder("/api/giris/dogrula", { kod: $("#kod").value });
    location.reload();
  }); });
  $("#geri").addEventListener("click", () => { $("#adim2").hidden = true; $("#adim1").hidden = false; $("#kod").value = ""; mesaj(""); });
</script>
</body>
</html>`;
