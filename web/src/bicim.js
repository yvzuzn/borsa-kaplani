// Sayı ve tarihleri Türkçe biçimde yazar.
const bos = (x) => x === null || x === undefined || Number.isNaN(x);

const tl = new Intl.NumberFormat("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const yuzde = new Intl.NumberFormat("tr-TR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

export function tlBicimle(sayi) {
  return bos(sayi) ? "–" : `${tl.format(sayi)} TL`;
}

export function yuzdeBicimle(sayi) {
  if (bos(sayi)) return "–";
  const yuvarlak = Math.round(sayi * 10) / 10;
  const isaret = yuvarlak > 0 ? "+" : yuvarlak < 0 ? "-" : "";
  return `${isaret}%${yuzde.format(Math.abs(yuvarlak))}`;
}

export function sayiBicimle(sayi, ondalik = 2) {
  if (bos(sayi)) return "–";
  return new Intl.NumberFormat("tr-TR", {
    minimumFractionDigits: ondalik,
    maximumFractionDigits: ondalik,
  }).format(sayi);
}

const AYLAR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"];

export function tarihBicimle(iso) {
  if (!iso) return "–";
  const [y, a, g] = iso.split("-").map(Number);
  return `${g} ${AYLAR[a - 1]} ${y}`;
}

/** Metni HTML içine güvenle koymak için özel karakterleri kaçırır. */
export const htmlKac = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
}[c]));

/** Sayının işaretine göre renk tonu: yukselis / dusus / notr. */
export const tonu = (x) => (x > 0 ? "yukselis" : x < 0 ? "dusus" : "notr");
