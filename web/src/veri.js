// Yayınlanan JSON dosyalarını okur.
import { VERI_KOKU } from "./ayarlar.js";

export class VeriYokHatasi extends Error {
  constructor(sembol) {
    super(`${sembol} için veri yok.`);
    this.sembol = sembol;
  }
}

export class BaglantiHatasi extends Error {}

/** E-posta girişinin (Cloudflare Access) oturumu bitti; sayfa yenilenince giriş ekranı gelir. */
export class OturumBittiHatasi extends BaglantiHatasi {
  constructor() {
    super("Oturum süresi doldu. E-posta koduyla yeniden giriş yapılıyor…");
  }
}

export class OzetOkunamadiHatasi extends Error {
  constructor() {
    super("Fiyat özeti (ozet.json) bulunamadı ya da bozuk; fiyatlar gösterilemiyor.");
  }
}

// Service worker ağ yokken son kaydedilen veriyi "x-bk-onbellek: 1" başlığıyla verir.
let cevrimdisi = false;
export const cevrimdisiMi = () => cevrimdisi;
function cevrimdisiAyarla(deger) {
  if (deger === cevrimdisi) return;
  cevrimdisi = deger;
  globalThis.dispatchEvent?.(new CustomEvent("bk-cevrimdisi", { detail: deger }));
}

async function jsonGetir(yol) {
  let cevap;
  try {
    // Bu başlık sayesinde Cloudflare Access, oturum bitince giriş sayfasına
    // yönlendirmek yerine 401 döner; uygulama da yeniden girişi başlatır.
    cevap = await fetch(`${VERI_KOKU}/${yol}`, {
      cache: "no-cache",
      headers: { "X-Requested-With": "XMLHttpRequest" },
    });
  } catch {
    throw new BaglantiHatasi("Veri alınamadı. İnternet bağlantını kontrol et.");
  }
  cevrimdisiAyarla(cevap.headers?.get?.("x-bk-onbellek") === "1");
  if (cevap.status === 401) {
    globalThis.dispatchEvent?.(new CustomEvent("bk-oturum-bitti"));
    throw new OturumBittiHatasi();
  }
  if (cevap.status === 404) return null;
  if (!cevap.ok) throw new BaglantiHatasi(`Veri alınamadı (hata ${cevap.status}).`);
  try {
    return await cevap.json();
  } catch {
    return null; // Vite geliştirme sunucusu olmayan dosyada index.html döndürür
  }
}

export async function listeGetir() {
  return (await jsonGetir("liste.json")) ?? [];
}

export async function hisseGetir(sembol) {
  const veri = await jsonGetir(`hisse/${sembol}.json`);
  if (!veri) throw new VeriYokHatasi(sembol);
  return veri;
}

/** Her hissenin son özeti: { THYAO: {tarih, fiyat, degisim_yuzde, rsi, rsi_sinyal}, ... }
 *  Dosya yoksa ya da bozuksa hata: boş özet "fiyat 0" gibi yanlış okunmasın. */
export async function ozetGetir() {
  const ozet = await jsonGetir("ozet.json");
  if (!ozet || typeof ozet !== "object") throw new OzetOkunamadiHatasi();
  return ozet;
}

/** Tahmin sayfası verisi: tahmin/<SEMBOL>.json (python -m src.tahmin_aktar üretir). */
export async function tahminGetir(sembol) {
  const veri = await jsonGetir(`tahmin/${sembol}.json`);
  if (!veri) throw new VeriYokHatasi(sembol);
  return veri;
}

/** Tüm mum formasyonları + BIST'teki geçmiş başarıları: mum_formasyonlari.json. Yoksa null. */
export async function mumKataloguGetir() {
  return await jsonGetir("mum_formasyonlari.json");
}

/** Şirketin son önemli gelişmeleri: gelisme/<SEMBOL>.json (python -m src.gelismeler). Yoksa null. */
export async function gelismeGetir(sembol) {
  return await jsonGetir(`gelisme/${sembol}.json`);
}

/** KAP bildirim duygusu: haber/<SEMBOL>.json (python -m src.haber_aktar üretir). Yoksa null. */
export async function haberGetir(sembol) {
  return await jsonGetir(`haber/${sembol}.json`);
}

/** Son toplayıcı çalışması: meta.json ({zaman, tur, adimlar}). Yoksa null. */
export async function metaGetir() {
  return await jsonGetir("meta.json");
}

/** Piyasa ekranı: piyasa.json ({zaman, kaynak, gostergeler, hisseler, eksik}). Yoksa null. */
export async function piyasaGetir() {
  const veri = await jsonGetir("piyasa.json");
  return veri && Array.isArray(veri.hisseler) ? veri : null;
}

/** Haberler ekranı: radar.json (python -m src.radar; patlama / sert düşüş adayları, günün haberleri). Yoksa null. */
export async function radarGetir() {
  const veri = await jsonGetir("radar.json");
  return veri && Array.isArray(veri.yukari) ? veri : null;
}

/** Performans karnesi: karne.json (python -m src.karne; tahminlerin gerçekleşenle puanı). Yoksa null. */
export async function karneGetir() {
  const veri = await jsonGetir("karne.json");
  return veri && veri.arsiv ? veri : null;
}

/** Hatalardan öğrenme: ogrenme.json (python -m src.ogrenme; düzeltme modeli, hata analizi, günlük). Yoksa null. */
export async function ogrenmeGetir() {
  const veri = await jsonGetir("ogrenme.json");
  return veri && veri.ufuklar ? veri : null;
}

/** Portföy karnesinin kıyas verisi: kiyas.json (python -m src.kiyas_aktar; BIST 100, dolar,
 *  gram altın günlük, TÜFE aylık). Yoksa null. */
export async function kiyasGetir() {
  const veri = await jsonGetir("kiyas.json");
  return veri && typeof veri.seriler === "object" ? veri : null;
}

/** Model (sanal) portföy: sanal_portfoy.json (python -m src.sanal_portfoy; kapanışta). Yoksa null. */
export async function sanalPortfoyGetir() {
  const veri = await jsonGetir("sanal_portfoy.json");
  return veri && veri.durum ? veri : null;
}
