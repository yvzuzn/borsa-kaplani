// Veri ne kadar eski? meta.json'daki son toplayıcı zamanına göre (denetim 2 #4).
// Toplayıcı hafta içi 10:15, 12:15, 15:15, 18:45'te çalışır (İstanbul).
import { tarihBicimle } from "./bicim.js";

/** Bugünün güncellenmiş sayılması için en geç bu saate kadar beklenir (ilk çalışma + gecikme). */
export const BUGUN_BEKLENEN_SAAT = 12;

const parcala = new Intl.DateTimeFormat("en-CA", {
  timeZone: "Europe/Istanbul", year: "numeric", month: "2-digit", day: "2-digit",
  hour: "2-digit", minute: "2-digit", hourCycle: "h23",
});

/** Bir anın İstanbul'daki tarih (YYYY-AA-GG), saat ve dakikası. */
function istanbul(an) {
  const p = Object.fromEntries(parcala.formatToParts(an).map((x) => [x.type, x.value]));
  return { tarih: `${p.year}-${p.month}-${p.day}`, saat: Number(p.hour), dakika: p.minute };
}

const gunNo = (iso) => Date.UTC(...iso.split("-").map((x, i) => Number(x) - (i === 1 ? 1 : 0))) / 86400000;
const isGunuMu = (no) => ![0, 6].includes(new Date(no * 86400000).getUTCDay());

/** Son güncellemeden bu yana veri gelmesi gereken ama gelmeyen iş günü sayısı.
 *  Resmî tatilleri bilmez: tatilde 1 gün fazla sayabilir (uyarı metni bunu söyler). */
export function eksikIsGunu(metaZaman, simdi = new Date()) {
  const son = istanbul(new Date(metaZaman));
  const su = istanbul(simdi);
  let eksik = 0;
  for (let g = gunNo(son.tarih) + 1; g <= gunNo(su.tarih); g++) {
    if (!isGunuMu(g)) continue;
    if (g === gunNo(su.tarih) && su.saat < BUGUN_BEKLENEN_SAAT) continue;
    eksik++;
  }
  return eksik;
}

/** Uyarı metni; veri güncelse null. */
export function tazelikMetni(meta, simdi = new Date()) {
  const zaman = meta?.zaman ? new Date(meta.zaman) : null;
  if (!zaman || Number.isNaN(zaman.getTime())) {
    return "Verilerin ne zaman güncellendiği bilinmiyor; fiyat ve tahminler eski olabilir.";
  }
  const eksik = eksikIsGunu(meta.zaman, simdi);
  if (eksik < 1) return null;
  const s = istanbul(zaman);
  return `Veriler eski: son güncelleme ${tarihBicimle(s.tarih)} ${String(s.saat).padStart(2, "0")}:${s.dakika}, ` +
    `${eksik} iş günüdür yeni veri yok (resmî tatil olabilir). Fiyat ve tahminlere bu tarihe göre bak.`;
}
