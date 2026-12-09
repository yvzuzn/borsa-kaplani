// Ekrandan bağımsız, saf hesaplar.
import { ARALIKLAR } from "./ayarlar.js";

function aylarCikar(iso, ay) {
  const [y, a, g] = iso.split("-").map(Number);
  const hedef = new Date(Date.UTC(y, a - 1 - ay, 1));
  const ayinSonGunu = new Date(Date.UTC(hedef.getUTCFullYear(), hedef.getUTCMonth() + 1, 0)).getUTCDate();
  hedef.setUTCDate(Math.min(g, ayinSonGunu));
  return hedef.toISOString().slice(0, 10);
}

/** Günleri son tarihten geriye, seçilen aralık kadar keser. */
export function araligaKes(gunler, kod) {
  if (!gunler.length) return [];
  const aralik = ARALIKLAR.find((a) => a.kod === kod);
  if (!aralik) return gunler.slice();
  const baslangic = aylarCikar(gunler.at(-1).tarih, aralik.ay);
  return gunler.filter((g) => g.tarih >= baslangic);
}

/** " thyao.is " → "THYAO". Geçersizse null. */
export function sembolTemizle(girdi) {
  if (typeof girdi !== "string") return null;
  let metin = girdi.trim().toLocaleUpperCase("en-US");
  if (metin.endsWith(".IS")) metin = metin.slice(0, -3);
  return /^[A-Z0-9]{1,10}$/.test(metin) ? metin : null;
}

/** Başı eşleşenler önce, sonra içinde geçenler. */
export function aramaOnerileri(liste, sorgu, sinir = 6) {
  const s = (sorgu ?? "").trim().toLocaleUpperCase("en-US");
  if (!s) return [];
  const bas = liste.filter((x) => x.startsWith(s));
  const ic = liste.filter((x) => !x.startsWith(s) && x.includes(s));
  return [...bas, ...ic].slice(0, sinir);
}

/** RSI sinyalini ekrandaki renk tonuna çevirir. Uçlar dikkat çeker, yön söylemez. */
export function rsiTonu(sinyal) {
  return sinyal === "aşırı alım" || sinyal === "aşırı satım" ? "dikkat" : "notr";
}
