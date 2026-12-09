// İzleme listesi: telefonda (localStorage) saklanan sembol listesi.
import { sembolTemizle } from "./hesap.js";

const ANAHTAR = "izleme";
export const GECERSIZ_SEMBOL = "Sembolü harf ve rakamla yaz, ör. THYAO.";

export function izlemeListesi(depo) {
  function oku() {
    try {
      const veri = JSON.parse(depo.oku(ANAHTAR) ?? "[]");
      // Elle bozulmuş kayıt HTML'e girmesin: yalnız geçerli semboller.
      return Array.isArray(veri)
        ? veri.filter((s) => typeof s === "string" && sembolTemizle(s) === s)
        : [];
    } catch {
      return [];
    }
  }
  const yaz = (liste) => depo.yaz(ANAHTAR, JSON.stringify(liste));

  return {
    oku,
    /** Sembolü ekler ve düzeltilmiş halini döndürür. */
    ekle(girdi) {
      const sembol = sembolTemizle(girdi);
      if (!sembol) throw new Error(GECERSIZ_SEMBOL);
      const liste = oku();
      if (!liste.includes(sembol)) yaz([...liste, sembol]);
      return sembol;
    },
    cikar(girdi) {
      const sembol = sembolTemizle(girdi);
      yaz(oku().filter((s) => s !== sembol));
    },
  };
}

/** Tablo satırları: özet.json'da olmayan hisse "veri yok" olarak döner. */
export function izlemeSatirlari(liste, ozetler) {
  return liste.map((sembol) => {
    const o = ozetler?.[sembol];
    return {
      sembol,
      veriVar: Boolean(o),
      fiyat: o?.fiyat ?? null,
      degisim_yuzde: o?.degisim_yuzde ?? null,
      rsi: o?.rsi ?? null,
      rsi_sinyal: o?.rsi_sinyal ?? null,
      ertesi_gun: o?.ertesi_gun ?? null,
      beklenen: o?.beklenen ?? null,
    };
  });
}
