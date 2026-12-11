// Bildirim servisinin ortak parçaları: VAPID anahtarı, abonelikler, herkese gönderim.
import { vapidAnahtariUret } from "./webpush.js";

export async function vapidGetir(KV) {
  let v = await KV.get("vapid", "json");
  if (!v?.ozel?.d) {
    v = await vapidAnahtariUret();
    await KV.put("vapid", JSON.stringify(v));
  }
  return v;
}

export const aboneliklerOku = async (KV) => (await KV.get("abonelikler", "json")) ?? [];
export const ayarlarOku = async (KV) => ({ aksam: true, kap: "onemli", ...((await KV.get("ayarlar", "json")) ?? {}) });

/** Tüm abonelere yollar; kalıcı olarak geçersizleşenleri (404/410) siler. */
export async function herkeseGonder(KV, yuk, gonder) {
  const abonelikler = await aboneliklerOku(KV);
  if (!abonelikler.length) return { gonderilen: 0, abone: 0 };
  const vapid = await vapidGetir(KV);
  const sonuclar = await Promise.all(abonelikler.map((a) => gonder(a, yuk, vapid)));
  const kalan = abonelikler.filter((_, i) => !sonuclar[i].gecersiz);
  if (kalan.length !== abonelikler.length) await KV.put("abonelikler", JSON.stringify(kalan));
  return { gonderilen: sonuclar.filter((s) => s.ok).length, abone: abonelikler.length };
}


// Kullanıcı başına kayıt: sahip (eski kayıtlar) önekisiz, diğerleri "k:<kimlik>:" önekiyle.
// VAPID anahtarı, toplayıcının verisi ve kullanıcı listesi ortaktır.
const ORTAK_ANAHTARLAR = new Set(["vapid", "piyasa_verisi", "kullanicilar"]);
export const KIMLIK = /^[0-9a-f]{24}$/;
export const EN_COK_KULLANICI = 20;

export function kullaniciKV(KV, kimlik) {
  if (!kimlik) return KV;
  const ad = (k) => (ORTAK_ANAHTARLAR.has(k) ? k : `k:${kimlik}:${k}`);
  return {
    get: (k, tur) => KV.get(ad(k), tur),
    put: (k, deger) => KV.put(ad(k), deger),
    delete: (k) => KV.delete(ad(k)),
  };
}

export const kullanicilarOku = async (KV) =>
  ((await KV.get("kullanicilar", "json")) ?? []).filter((k) => KIMLIK.test(k)).slice(0, EN_COK_KULLANICI);

export async function kullaniciKaydet(KV, kimlik) {
  if (!kimlik) return;
  const liste = await kullanicilarOku(KV);
  if (!liste.includes(kimlik) && liste.length < EN_COK_KULLANICI) {
    await KV.put("kullanicilar", JSON.stringify([...liste, kimlik]));
  }
}
