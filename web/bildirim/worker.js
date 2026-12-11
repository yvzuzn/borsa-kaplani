// Bildirim servisi: ayrı, ücretsiz bir Cloudflare Worker ("borsa-kaplani-bildirim").
// - İnternete açık adresi yok (workers_dev = false). Uygulama ona yalnız giriş yapılmış
//   Pages Function (functions/api/bildirim/[[yol]].js) üzerinden ulaşır.
// - Saklama: Workers KV (ücretsiz: günde 100.000 okuma, 1.000 yazma). Yalnız tetiklenme,
//   abonelik ve ayar değişince yazılır.
// - Zamanlayıcı (wrangler.toml crons): hafta içi 5 dakikada bir.
//   * Borsa açıkken (10:00–18:30 İstanbul) fiyat alarmları Yahoo'dan (~15 dk gecikmeli) kontrol edilir.
//   * RSI alarmları toplayıcının her çalışmada yüklediği günlük RSI ile kontrol edilir.
//   * Kapanış çalışmasının yüklediği akşam özeti bir kez gönderilir (ayarlardan kapatılabilir).
//   * Telefonun gönderdiği hisselerin (portföy + izleme) yeni KAP duyuruları bildirilir (kap.js).
// KV anahtarları: ortak vapid, piyasa_verisi (toplayıcı yazar), kullanicilar; kullanıcı başına abonelikler,
// alarmlar, ayarlar, aksam_gonderilen, kap_semboller, kap_son, kap_liste, kap_gecmis, kap_durum. Sahibin
// (Yavuz) kayıtları önekisiz, diğer girişli kullanıcılarınki "k:<kimlik>:" önekli (ortak.js kullaniciKV).
import { pushGonder } from "./webpush.js";
import {
  aboneliklerOku, ayarlarOku, herkeseGonder, KIMLIK, kullaniciKaydet, kullaniciKV, kullanicilarOku, vapidGetir,
} from "./ortak.js";
import { PARCA, satirAyikla } from "../functions/api/canli.js";
import { sayiBicimle, tlBicimle } from "../src/bicim.js";
import { KAP_AYARLARI, kapKontrolEt } from "./kap.js";

const IST_FARK_MS = 3 * 3600 * 1000; // Türkiye yaz saati uygulamıyor
const YAHOO = "https://query1.finance.yahoo.com/v8/finance/spark";
const EN_COK_ABONE = 5;
const EN_COK_ALARM = 200;
const EN_COK_KAP_SEMBOL = 300;
const SEMBOL = /^[A-Z0-9]{1,10}$/;

const istanbul = (t) => new Date(t.getTime() + IST_FARK_MS);
export const istanbulGunu = (t) => istanbul(t).toISOString().slice(0, 10);

/** Hafta içi 10:00–18:30 İstanbul (kapanış seansı + Yahoo'nun ~15 dk gecikmesi). */
export function piyasaAcikMi(t) {
  const i = istanbul(t);
  const gun = i.getUTCDay();
  const dk = i.getUTCHours() * 60 + i.getUTCMinutes();
  return gun >= 1 && gun <= 5 && dk >= 10 * 60 && dk <= 18 * 60 + 30;
}

const json = (veri, status = 200) => new Response(JSON.stringify(veri), {
  status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
});

const gecerliAlarm = (a) =>
  a !== null && typeof a === "object" && typeof a.id === "string" && a.id.length <= 64 &&
  typeof a.sembol === "string" && SEMBOL.test(a.sembol) &&
  (a.olcu === "fiyat" || a.olcu === "rsi") && (a.yon === "ustune" || a.yon === "altina") &&
  typeof a.esik === "number" && Number.isFinite(a.esik);

const alarmSadelestir = (a) => ({
  id: a.id, sembol: a.sembol, olcu: a.olcu, yon: a.yon, esik: a.esik,
  tetiklenme: a.tetiklenme && typeof a.tetiklenme === "object" ? a.tetiklenme : null,
});

/** Telefonun listesi esastır (ekleme/silme); ama sunucunun tetiklediği bir alarm, o
 *  tetiklenmeyi henüz görmemiş eski bir listeyle sıfırlanmaz. "Yeniden kur" yeni id verir. */
export function alarmlariBirlestir(sunucu, telefon) {
  const eski = new Map((Array.isArray(sunucu) ? sunucu : []).map((a) => [a?.id, a]));
  return (Array.isArray(telefon) ? telefon : []).filter(gecerliAlarm).slice(0, EN_COK_ALARM).map((a) => {
    const s = alarmSadelestir(a);
    return { ...s, tetiklenme: s.tetiklenme ?? eski.get(a.id)?.tetiklenme ?? null };
  });
}

async function govde(istek) {
  try { return await istek.json(); } catch { return null; }
}

const gecerliAbonelik = (a) =>
  typeof a?.endpoint === "string" && a.endpoint.startsWith("https://") && a.endpoint.length < 1000 &&
  typeof a?.keys?.p256dh === "string" && typeof a?.keys?.auth === "string";

export async function istekIsle(istek, env, { gonder = pushGonder } = {}) {
  // Kullanıcı başına kayıt (Pages köprüsü ekler; sahipte başlık yok).
  const kimlik = istek.headers.get("x-bk-kullanici");
  if (kimlik !== null && !KIMLIK.test(kimlik)) return json({ hata: "Geçersiz kullanıcı." }, 400);
  const KV = kullaniciKV(env.KV, kimlik);
  if (kimlik && istek.method !== "GET") await kullaniciKaydet(env.KV, kimlik);
  const yol = new URL(istek.url).pathname.replace(/\/+$/, "").split("/").pop();
  const m = istek.method;

  if (yol === "anahtar" && m === "GET") return json({ acik: (await vapidGetir(KV)).acik });

  if (yol === "abonelik" && m === "POST") {
    const a = await govde(istek);
    if (!gecerliAbonelik(a)) return json({ hata: "Geçersiz abonelik." }, 400);
    const yeni = { endpoint: a.endpoint, keys: { p256dh: a.keys.p256dh, auth: a.keys.auth } };
    const liste = (await aboneliklerOku(KV)).filter((x) => x.endpoint !== a.endpoint);
    await KV.put("abonelikler", JSON.stringify([...liste, yeni].slice(-EN_COK_ABONE)));
    return json({ tamam: true });
  }

  if (yol === "abonelik" && m === "DELETE") {
    const a = await govde(istek);
    const liste = await aboneliklerOku(KV);
    const kalan = liste.filter((x) => x.endpoint !== a?.endpoint);
    if (kalan.length !== liste.length) await KV.put("abonelikler", JSON.stringify(kalan));
    return json({ tamam: true });
  }

  if (yol === "alarmlar" && m === "GET") return json((await KV.get("alarmlar", "json")) ?? []);

  if (yol === "alarmlar" && m === "PUT") {
    const telefon = await govde(istek);
    if (!Array.isArray(telefon)) return json({ hata: "Liste bekleniyor." }, 400);
    const mevcut = (await KV.get("alarmlar", "json")) ?? [];
    const yeni = alarmlariBirlestir(mevcut, telefon);
    if (JSON.stringify(yeni) !== JSON.stringify(mevcut)) await KV.put("alarmlar", JSON.stringify(yeni));
    return json(yeni);
  }

  if (yol === "ayarlar" && m === "GET") return json(await ayarlarOku(KV));

  if (yol === "ayarlar" && m === "PUT") {
    const g = await govde(istek);
    const ayar = {
      ...(await ayarlarOku(KV)),
      ...(typeof g?.aksam === "boolean" ? { aksam: g.aksam } : {}),
      ...(KAP_AYARLARI.includes(g?.kap) ? { kap: g.kap } : {}),
    };
    await KV.put("ayarlar", JSON.stringify(ayar));
    return json(ayar);
  }

  // KAP duyuruları: telefon izlediği hisseleri (portföy + izleme listesi) bildirir.
  if (yol === "semboller" && m === "PUT" && /\/kap\/semboller$/.test(new URL(istek.url).pathname)) {
    const g = await govde(istek);
    if (!Array.isArray(g)) return json({ hata: "Liste bekleniyor." }, 400);
    const semboller = [...new Set(g.filter((s) => typeof s === "string" && SEMBOL.test(s)))].slice(0, EN_COK_KAP_SEMBOL);
    const eski = (await KV.get("kap_semboller", "json")) ?? [];
    if (JSON.stringify(eski) !== JSON.stringify(semboller)) await KV.put("kap_semboller", JSON.stringify(semboller));
    return json({ semboller });
  }

  if (yol === "kap" && m === "GET") {
    const semboller = (await KV.get("kap_semboller", "json")) ?? [];
    const izlenen = new Set(semboller);
    const liste = ((await KV.get("kap_liste", "json")) ?? []).filter((k) => k.semboller?.some((s) => izlenen.has(s)));
    return json({ semboller, liste, durum: await KV.get("kap_durum", "json"), ayar: (await ayarlarOku(KV)).kap });
  }

  if (yol === "dene" && m === "POST") {
    const s = await herkeseGonder(KV, {
      baslik: "Borsa Kaplanı", govde: "Bildirimler çalışıyor. Alarm tutunca buraya haber gelecek.",
      adres: "#/alarmlar", etiket: "deneme",
    }, gonder);
    return json(s);
  }

  return json({ hata: "Bulunamadı." }, 404);
}

// --- Zamanlanmış kontrol ------------------------------------------------------------

const olcuAdi = (a) => (a.olcu === "rsi" ? "RSI" : "fiyatı");
const degerYaz = (a, x) => (a.olcu === "rsi" ? sayiBicimle(x, Number.isInteger(x) ? 0 : 1) : tlBicimle(x));

export function bildirimMetni(a) {
  return `${a.sembol} ${olcuAdi(a)} ${degerYaz(a, a.esik)} ${a.yon === "ustune" ? "üstüne çıktı" : "altına düştü"}: ` +
    `${a.olcu === "rsi" ? sayiBicimle(a.tetiklenme.deger, 1) : tlBicimle(a.tetiklenme.deger)}`;
}

const kosul = (a, deger) => (a.yon === "ustune" ? deger > a.esik : deger < a.esik);

async function yahooFiyatlari(semboller, getir) {
  const fiyatlar = {};
  const parcalar = [];
  for (let i = 0; i < semboller.length; i += PARCA) parcalar.push(semboller.slice(i, i + PARCA));
  await Promise.all(parcalar.map(async (p) => {
    const url = `${YAHOO}?symbols=${p.map((s) => encodeURIComponent(`${s}.IS`)).join(",")}&range=1d&interval=1d`;
    try {
      const c = await getir(url, { headers: { "user-agent": "Mozilla/5.0" } });
      if (!c.ok) return;
      for (const [k, satir] of Object.entries((await c.json()) ?? {})) {
        const s = satirAyikla(satir);
        if (s && k.endsWith(".IS")) fiyatlar[k.slice(0, -3)] = s;
      }
    } catch { /* bir sonraki turda yeniden denenir */ }
  }));
  return fiyatlar;
}

async function alarmlariKontrolEt(KV, { simdi, getir, gonder, veri }) {
  const alarmlar = (await KV.get("alarmlar", "json")) ?? [];
  const bekleyen = alarmlar.filter((a) => !a.tetiklenme);
  if (!bekleyen.length) return 0;

  const acik = piyasaAcikMi(simdi);
  const fiyatSembolleri = acik ? [...new Set(bekleyen.filter((a) => a.olcu === "fiyat").map((a) => a.sembol))] : [];
  const fiyatlar = fiyatSembolleri.length ? await yahooFiyatlari(fiyatSembolleri, getir) : {};
  const rsiler = veri?.rsi ?? {};

  const yeniler = [];
  for (const a of bekleyen) {
    const kaynak = a.olcu === "rsi" ? rsiler[a.sembol] : fiyatlar[a.sembol];
    const deger = a.olcu === "rsi" ? kaynak?.rsi : kaynak?.fiyat;
    if (typeof deger !== "number" || !kosul(a, deger)) continue;
    const veriTarihi = a.olcu === "rsi" ? kaynak.tarih ?? null : istanbulGunu(new Date(kaynak.zaman * 1000));
    a.tetiklenme = { deger, veriTarihi, zaman: simdi.toISOString(), goruldu: false, kaynak: "sunucu" };
    yeniler.push(a);
  }
  if (!yeniler.length) return 0;

  await KV.put("alarmlar", JSON.stringify(alarmlar));
  for (const a of yeniler) {
    await herkeseGonder(KV, { baslik: `${a.sembol} alarmı`, govde: bildirimMetni(a), adres: "#/alarmlar", etiket: `alarm-${a.id}` }, gonder);
  }
  return yeniler.length;
}

async function aksamOzetiGonder(KV, { simdi, gonder, veri }) {
  const ozet = veri?.aksam;
  if (!ozet?.baslik || ozet.tarih !== istanbulGunu(simdi)) return false;
  if ((await KV.get("aksam_gonderilen")) === ozet.tarih) return false;
  if (!(await ayarlarOku(KV)).aksam) return false;
  await KV.put("aksam_gonderilen", ozet.tarih); // önce işaretle: hata olsa da iki kez gitmesin
  await herkeseGonder(KV, { baslik: ozet.baslik, govde: ozet.govde, adres: ozet.adres ?? "#/haberler", etiket: "aksam" }, gonder);
  return true;
}

async function kullaniciIcinIsle(KV, { simdi, getir, gonder, veri }) {
  const tetiklenen = await alarmlariKontrolEt(KV, { simdi, getir, gonder, veri });
  const aksam = await aksamOzetiGonder(KV, { simdi, gonder, veri });
  let kap;
  try {
    kap = await kapKontrolEt(KV, { simdi, getir, gonder, veri, ayar: (await ayarlarOku(KV)).kap });
  } catch (h) {
    kap = { bildirilen: 0, hata: String(h?.message ?? h) };
  }
  return { tetiklenen, aksam, kap };
}

/** Her kullanıcı (sahip + kayıtlı diğerleri) yalnız kendi alarm, özet ve KAP bildirimini alır. */
export async function zamanlanmisIsle(env, { simdi = new Date(), getir = fetch, gonder = pushGonder } = {}) {
  const veri = await env.KV.get("piyasa_verisi", "json");
  const sonuclar = {};
  for (const kimlik of ["", ...(await kullanicilarOku(env.KV))]) {
    try {
      sonuclar[kimlik || "sahip"] = await kullaniciIcinIsle(kullaniciKV(env.KV, kimlik), { simdi, getir, gonder, veri });
    } catch (h) {
      sonuclar[kimlik || "sahip"] = { hata: String(h?.message ?? h) }; // biri çökse diğerleri sürsün
    }
  }
  return { ...sonuclar.sahip, kullanicilar: sonuclar };
}

export default {
  fetch: (istek, env) => istekIsle(istek, env),
  scheduled: (olay, env, ctx) => ctx.waitUntil(zamanlanmisIsle(env, { simdi: new Date(olay.scheduledTime) })),
};
