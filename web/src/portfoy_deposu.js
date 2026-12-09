// Portföy işlemleri telefonun tarayıcı hafızasında (IndexedDB) durur; ağa gönderilmez.
import { sembolTemizle } from "./hesap.js";
import { pozisyonlar, PortfoyHatasi } from "./portfoy.js";
import { GECERSIZ_SEMBOL } from "./izleme.js";

const TABLO = "islemler";
const YEDEK_UYGULAMA = "borsa-kaplani";

export function bugunIstanbul() {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Istanbul" }).format(new Date());
}

// "1.234" gibi yalnız noktalı, 3'lü gruplu yazım Türkçede binlik, İngilizcede ondalıktır.
const BINLIK_NOKTALI = /^\d{1,3}(\.\d{3})+$/;
const BELIRSIZ_FIYAT =
  "belirsiz: binlik mi ondalık mı anlaşılmıyor. Ondalık için virgül kullan (ör. 1,234), " +
  "binlik için noktasız yaz (ör. 1234).";

/** Fiyat: "1.234,5" → 1234.5, "301,5" → 301.5, "301.5" → 301.5; "1.234" belirsiz → NaN. */
export function sayiOku(girdi) {
  if (typeof girdi === "number") return girdi;
  let metin = String(girdi ?? "").trim().replace(/\s/g, "");
  if (metin.includes(",")) metin = metin.replace(/\./g, "").replace(",", ".");
  else if (BINLIK_NOKTALI.test(metin)) return NaN;
  return metin === "" ? NaN : Number(metin);
}

/** Adet tam sayıdır: "1.000" → 1000 (nokta binlik ayracı), "1,5" / "10.00" → NaN. */
export function adetOku(girdi) {
  if (typeof girdi === "number") return girdi;
  let metin = String(girdi ?? "").trim().replace(/\s/g, "");
  if (BINLIK_NOKTALI.test(metin)) metin = metin.replace(/\./g, "");
  return /^\d+$/.test(metin) ? Number(metin) : NaN;
}

function istek(r) {
  return new Promise((coz, reddet) => {
    r.onsuccess = () => coz(r.result);
    r.onerror = () => reddet(r.error);
  });
}

export function portfoyDeposu({ ad = "borsa-kaplani", bugun = bugunIstanbul } = {}) {
  let baglanti = null;
  const OKUNAMIYOR =
    "Portföy kayıtları okunamıyor: bu tarayıcıda kayıt alanı kapalı olabilir (ör. gizli sekme). " +
    "Uygulamayı Safari'nin normal sekmesinden ya da Ana Ekran'dan aç.";
  function ac() {
    if (!baglanti) {
      if (!globalThis.indexedDB) return Promise.reject(new PortfoyHatasi(OKUNAMIYOR));
      const r = indexedDB.open(ad, 1);
      r.onupgradeneeded = () => r.result.createObjectStore(TABLO, { keyPath: "id", autoIncrement: true });
      baglanti = istek(r).catch(() => {
        baglanti = null; // bir sonraki denemede yeniden açmayı dene
        throw new PortfoyHatasi(OKUNAMIYOR);
      });
      // Tarayıcıdan kayıtları silmemesini iste (iOS kullanılmayan sitelerin verisini silebilir).
      globalThis.navigator?.storage?.persist?.().catch(() => {});
    }
    return baglanti;
  }
  async function tablo(mod) {
    return (await ac()).transaction(TABLO, mod).objectStore(TABLO);
  }

  function dogrula(girdi, gecerliSemboller) {
    if (girdi.tur !== "alis" && girdi.tur !== "satis") throw new PortfoyHatasi("İşlem türü alış ya da satış olmalı.");
    const sembol = sembolTemizle(girdi.sembol);
    if (!sembol) throw new PortfoyHatasi(GECERSIZ_SEMBOL);
    if (gecerliSemboller && !gecerliSemboller.includes(sembol)) {
      throw new PortfoyHatasi(`${sembol} listede yok. Önce izlenecekler.txt dosyasına ekleyip veriyi üret.`);
    }
    const adet = adetOku(girdi.adet);
    if (!Number.isInteger(adet) || adet <= 0) throw new PortfoyHatasi("Adet 0'dan büyük tam sayı olmalı.");
    if (BINLIK_NOKTALI.test(String(girdi.fiyat ?? "").trim())) {
      throw new PortfoyHatasi(`Fiyat ${String(girdi.fiyat).trim()} ${BELIRSIZ_FIYAT}`);
    }
    const fiyat = sayiOku(girdi.fiyat);
    if (!Number.isFinite(fiyat) || fiyat <= 0) throw new PortfoyHatasi("Fiyat 0'dan büyük olmalı.");
    const komisyonMetni = String(girdi.komisyon ?? "").trim();
    const komisyon = komisyonMetni === "" ? 0 : sayiOku(komisyonMetni);
    if (!Number.isFinite(komisyon) || komisyon < 0) {
      throw new PortfoyHatasi("Komisyon boş bırakılabilir ya da 0 ve üstü bir tutar olmalı.");
    }
    const tarih = girdi.tarih ?? "";
    if (!/^\d{4}-\d{2}-\d{2}$/.test(tarih)) throw new PortfoyHatasi("Tarih seç.");
    if (tarih > bugun()) throw new PortfoyHatasi("Tarih bugünden sonra olamaz.");
    return { tur: girdi.tur, sembol, adet, fiyat, komisyon, tarih };
  }

  async function listele() {
    return istek((await tablo("readonly")).getAll());
  }

  return {
    listele,
    /** Doğrular, satışın eldeki adedi aşmadığını kontrol eder, kaydeder ve id döndürür. */
    async ekle(girdi, gecerliSemboller) {
      const kayit = dogrula(girdi, gecerliSemboller);
      pozisyonlar([...(await listele()), { ...kayit, id: Number.MAX_SAFE_INTEGER }]);
      return istek((await tablo("readwrite")).add(kayit));
    },
    /** Tüm işlemler JSON metni olarak (telefon değişir ya da kayıt silinirse diye yedek). */
    async disaAktar() {
      const islemler = (await listele()).sort((a, b) => a.id - b.id)
        .map(({ tur, sembol, adet, fiyat, komisyon, tarih }) => ({ tur, sembol, adet, fiyat, komisyon, tarih }));
      return JSON.stringify({ uygulama: YEDEK_UYGULAMA, surum: 1, tarih: bugun(), islemler }, null, 1);
    },
    /** Yedek metnini okur ve her işlemi doğrular; hiçbir şeyi değiştirmez. Doğrulanmış kayıtları döndürür. */
    async yedekOku(metin) {
      let veri;
      try {
        veri = JSON.parse(metin);
      } catch {
        throw new PortfoyHatasi("Yedek dosyası okunamadı: geçerli bir JSON değil.");
      }
      if (veri?.uygulama !== YEDEK_UYGULAMA || !Array.isArray(veri.islemler)) {
        throw new PortfoyHatasi("Bu dosya bir Borsa Kaplanı yedeği değil.");
      }
      const kayitlar = veri.islemler.map((g, i) => {
        try {
          return dogrula(g ?? {});
        } catch (hata) {
          throw new PortfoyHatasi(`Yedekteki ${i + 1}. işlem: ${hata.message}`);
        }
      });
      pozisyonlar(kayitlar.map((k, i) => ({ ...k, id: i + 1 })));
      return kayitlar;
    },
    /** Mevcut tüm işlemleri silip yedektekileri tek işlemde (ya hep ya hiç) yazar. */
    async yedektenYukle(kayitlar) {
      const t = (await ac()).transaction(TABLO, "readwrite");
      const bitti = new Promise((coz, reddet) => {
        t.oncomplete = () => coz();
        t.onerror = () => reddet(t.error);
        t.onabort = () => reddet(t.error ?? new PortfoyHatasi("Yedek yüklenemedi."));
      });
      const depo = t.objectStore(TABLO);
      depo.clear();
      for (const k of kayitlar) depo.add(k);
      await bitti;
      return kayitlar.length;
    },
    async sil(id) {
      const kalan = (await listele()).filter((k) => k.id !== id);
      try {
        pozisyonlar(kalan);
      } catch {
        throw new PortfoyHatasi("Bu alış silinirse sonraki bir satış geçersiz kalır; önce satış kaydını sil.");
      }
      await istek((await tablo("readwrite")).delete(id));
    },
  };
}
