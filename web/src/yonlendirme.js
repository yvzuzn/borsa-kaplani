// Adres çubuğundaki # kısmına göre hangi ekranın açılacağı.
import { sembolTemizle } from "./hesap.js";

export function rotaCoz(hash) {
  const parcalar = (hash ?? "").replace(/^#\/?/, "").split("/");
  if (parcalar[0] === "hisse") return { ekran: "hisse", sembol: sembolTemizle(parcalar[1] ?? "") };
  if (parcalar[0] === "tahmin") return { ekran: "tahmin", sembol: sembolTemizle(parcalar[1] ?? "") };
  if (parcalar[0] === "izleme") return { ekran: "izleme" };
  if (parcalar[0] === "alarmlar") return { ekran: "alarmlar" };
  if (parcalar[0] === "portfoy") return { ekran: "portfoy" };
  if (parcalar[0] === "deneme") return { ekran: "deneme" };
  if (parcalar[0] === "model") return { ekran: "model" };
  if (parcalar[0] === "asistan") return { ekran: "asistan" };
  if (parcalar[0] === "haberler") return { ekran: "haberler" };
  if (parcalar[0] === "performans") return { ekran: "performans" };
  return { ekran: "piyasa" }; // açılış ekranı (Yavuz, 2026-12-09)
}

export const hisseAdresi = (sembol) => `#/hisse/${sembol}`;
export const tahminAdresi = (sembol) => `#/tahmin/${sembol}`;

/** Uygulama açılırken gidilecek adres: her açılış Piyasa ile başlar (Yavuz, 2026-12-09).
 *  iPhone ana ekran simgesi, eklendiği andaki başlangıç adresini (eski: #/portfoy)
 *  sakladığı için bu düzeltme manifestten bağımsız yapılır. Sembollü hisse/tahmin
 *  bağlantıları (ör. bildirimden) olduğu gibi açılır. */
export function acilisRotasi(hash) {
  const rota = rotaCoz(hash);
  if ((rota.ekran === "hisse" || rota.ekran === "tahmin") && rota.sembol) return hash;
  return "#/piyasa";
}
