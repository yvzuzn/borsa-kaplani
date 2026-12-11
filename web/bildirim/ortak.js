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

