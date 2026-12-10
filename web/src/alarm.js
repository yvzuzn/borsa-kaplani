// Fiyat ve RSI alarmları. Telefonda (localStorage) saklanır, uygulama açıkken kontrol edilir.
// Alarm: { id, sembol, olcu: "fiyat"|"rsi", yon: "ustune"|"altina", esik, olusturma,
//          tetiklenme: null | { deger, veriTarihi, zaman, goruldu } }
import { sayiBicimle, tarihBicimle, tlBicimle } from "./bicim.js";
import { sembolTemizle } from "./hesap.js";
import { GECERSIZ_SEMBOL } from "./izleme.js";
import { sayiOku } from "./portfoy_deposu.js";

const ANAHTAR = "alarmlar";

export class AlarmHatasi extends Error {}

const yeniId = () =>
  globalThis.crypto?.randomUUID?.() ?? `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;

const olcuDegeri = (alarm, ozet) => (alarm.olcu === "rsi" ? ozet?.rsi : ozet?.fiyat) ?? null;

/** Eşik dahil değildir: "300'ün üstüne" 300,01'de tetiklenir, 300'de tetiklenmez. */
export function kosulSaglandi(alarm, ozet) {
  const deger = olcuDegeri(alarm, ozet);
  if (deger === null) return false;
  return alarm.yon === "ustune" ? deger > alarm.esik : deger < alarm.esik;
}

export const degerYazisi = (olcu, x) =>
  olcu === "rsi" ? sayiBicimle(x, Number.isInteger(x) ? 0 : 1) : tlBicimle(x);
const olcuAdi = (a) => (a.olcu === "rsi" ? "RSI" : "fiyatı");

export function alarmMetni(a) {
  return `${a.sembol} ${olcuAdi(a)} ${degerYazisi(a.olcu, a.esik)} ${a.yon === "ustune" ? "üstüne çıkarsa" : "altına düşerse"}`;
}

/** Tetiklenen değer: RSI tek ondalıkla (70'in altı 69,6 "70" diye yuvarlanmasın), fiyat TL. */
export const tetiklenmeDegeri = (a) =>
  a.olcu === "rsi" ? sayiBicimle(a.tetiklenme.deger, 1) : tlBicimle(a.tetiklenme.deger);

export function tetiklenmeMetni(a) {
  const tarih = a.tetiklenme.veriTarihi ? ` (${tarihBicimle(a.tetiklenme.veriTarihi)} kapanışı)` : "";
  return `${a.sembol} ${olcuAdi(a)} ${degerYazisi(a.olcu, a.esik)} ${a.yon === "ustune" ? "üstüne çıktı" : "altına düştü"}: ${tetiklenmeDegeri(a)}${tarih}`;
}

const gecerliKayit = (a) =>
  a !== null && typeof a === "object" && typeof a.sembol === "string" && sembolTemizle(a.sembol) === a.sembol &&
  (a.olcu === "fiyat" || a.olcu === "rsi") && (a.yon === "ustune" || a.yon === "altina") && Number.isFinite(a.esik);

export function alarmDeposu(depo, { simdi = () => new Date().toISOString(), degisti = () => {} } = {}) {
  function oku() {
    try {
      const veri = JSON.parse(depo.oku(ANAHTAR) ?? "[]");
      // Elle bozulmuş/eski kayıtlar atlanır: sembol ekrana HTML olarak yazılıyor.
      return Array.isArray(veri) ? veri.filter(gecerliKayit) : [];
    } catch {
      return [];
    }
  }
  // degisti: bildirimler açıksa liste sunucuya da gönderilir (src/bildirim.js).
  const sessizYaz = (liste) => depo.yaz(ANAHTAR, JSON.stringify(liste));
  const yaz = (liste) => { sessizYaz(liste); degisti(); };
  const guncelle = (id, fn) => yaz(oku().map((a) => (a.id === id ? fn(a) : a)));

  function dogrula(girdi) {
    const sembol = sembolTemizle(girdi.sembol);
    if (!sembol) throw new AlarmHatasi(GECERSIZ_SEMBOL);
    if (girdi.olcu !== "fiyat" && girdi.olcu !== "rsi") throw new AlarmHatasi("Ölçü fiyat ya da RSI olmalı.");
    if (girdi.yon !== "ustune" && girdi.yon !== "altina") throw new AlarmHatasi("Yön üstüne ya da altına olmalı.");
    const esik = sayiOku(girdi.esik);
    if (girdi.olcu === "rsi") {
      if (!Number.isFinite(esik) || esik <= 0 || esik >= 100) throw new AlarmHatasi("RSI eşiği 0 ile 100 arasında olmalı.");
    } else if (!Number.isFinite(esik) || esik <= 0) {
      throw new AlarmHatasi("Fiyat eşiği 0'dan büyük olmalı.");
    }
    return { sembol, olcu: girdi.olcu, yon: girdi.yon, esik };
  }

  return {
    oku,
    ekle(girdi) {
      const alarm = { id: yeniId(), ...dogrula(girdi), olusturma: simdi(), tetiklenme: null };
      yaz([...oku(), alarm]);
      return alarm;
    },
    sil: (id) => yaz(oku().filter((a) => a.id !== id)),
    // Yeni kimlik: sunucudaki eski tetiklenme yeniden kurulan alarma taşınmasın.
    yenidenKur: (id) => guncelle(id, (a) => ({ ...a, id: yeniId(), tetiklenme: null })),
    tetikle: (id, deger, veriTarihi) =>
      guncelle(id, (a) => ({ ...a, tetiklenme: { deger, veriTarihi, zaman: simdi(), goruldu: false } })),
    gorulmemisler: () => oku().filter((a) => a.tetiklenme && !a.tetiklenme.goruldu),
    gorulduIsaretle: (id) =>
      guncelle(id, (a) => (a.tetiklenme ? { ...a, tetiklenme: { ...a.tetiklenme, goruldu: true } } : a)),
    /** Sunucunun (uygulama kapalıyken) tetiklediği alarmları telefona alır. Yeni sayısını döndürür. */
    sunucuyuBirlestir(sunucu) {
      const tetiklenen = new Map((Array.isArray(sunucu) ? sunucu : [])
        .filter((a) => a?.tetiklenme && typeof a.tetiklenme === "object").map((a) => [a.id, a.tetiklenme]));
      let yeni = 0;
      const liste = oku().map((a) => {
        if (a.tetiklenme || !tetiklenen.has(a.id)) return a;
        yeni++;
        return { ...a, tetiklenme: { ...tetiklenen.get(a.id), goruldu: false } };
      });
      if (yeni) sessizYaz(liste);
      return yeni;
    },
  };
}

/** Bekleyen alarmları son özetlerle karşılaştırır; yeni tetiklenenleri döndürür. */
export function alarmKontrol(alarmlar, ozetler) {
  const yeniler = [];
  for (const a of alarmlar.oku()) {
    if (a.tetiklenme) continue;
    const ozet = ozetler?.[a.sembol];
    if (kosulSaglandi(a, ozet)) {
      alarmlar.tetikle(a.id, olcuDegeri(a, ozet), ozet.tarih);
      yeniler.push(a.id);
    }
  }
  return alarmlar.oku().filter((a) => yeniler.includes(a.id));
}
