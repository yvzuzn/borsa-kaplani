// Portföy hesapları: ortalama maliyet yöntemi, kâr/zarar ve ağırlıklar.
// İşlem: { id, tur: "alis" | "satis", sembol, adet, fiyat, komisyon?, tarih: "YYYY-MM-DD" }
// komisyon: aracı kurum komisyonu + BSMV, TL (eski kayıtlarda yok → 0).
// Alışta maliyete eklenir, satışta gelirden düşülür.

export class PortfoyHatasi extends Error {}

// Kuruş altı kayan nokta artıklarını temizler (0.1 × 3 + 0.2 × 3 → 0.9).
const yuvarla = (x) => Math.round(x * 1e6) / 1e6;

const sirala = (islemler) =>
  [...islemler].sort((a, b) => (a.tarih === b.tarih ? (a.id ?? 0) - (b.id ?? 0) : a.tarih < b.tarih ? -1 : 1));

/**
 * İşlemleri tarih sırasıyla işler. Her hisse için kalan adet, kalan maliyet,
 * ortalama maliyet ve satışlardan gerçekleşen kâr/zararı döndürür.
 * Satış ortalama maliyeti değiştirmez; satılan adet ortalama maliyetten düşülür.
 */
export function pozisyonlar(islemler) {
  const sonuc = new Map();
  for (const i of sirala(islemler)) {
    const p = sonuc.get(i.sembol) ?? { sembol: i.sembol, adet: 0, maliyet: 0, ortMaliyet: 0, gerceklesenKz: 0 };
    if (i.tur === "alis") {
      p.adet += i.adet;
      p.maliyet = yuvarla(p.maliyet + i.adet * i.fiyat + (i.komisyon ?? 0));
    } else {
      if (i.adet > p.adet) {
        throw new PortfoyHatasi(
          `${i.sembol}: ${i.tarih} tarihinde elde ${p.adet} adet var, ${i.adet} adet satılamaz.`
        );
      }
      const dusen = yuvarla((p.maliyet * i.adet) / p.adet);
      p.gerceklesenKz = yuvarla(p.gerceklesenKz + i.adet * i.fiyat - (i.komisyon ?? 0) - dusen);
      p.adet -= i.adet;
      p.maliyet = p.adet === 0 ? 0 : yuvarla(p.maliyet - dusen);
    }
    p.ortMaliyet = p.adet === 0 ? 0 : yuvarla(p.maliyet / p.adet);
    sonuc.set(i.sembol, p);
  }
  return sonuc;
}

/**
 * Elde kalan hisseler için satırlar (değere göre büyükten küçüğe, fiyatsızlar sonda)
 * ve portföy toplamı. Fiyatı bilinmeyen hisse toplama ve ağırlığa katılmaz.
 */
export function portfoyOzeti(islemler, ozetler) {
  const hepsi = [...pozisyonlar(islemler).values()];
  const satirlar = hepsi
    .filter((p) => p.adet > 0)
    .map((p) => {
      const guncel = ozetler?.[p.sembol]?.fiyat ?? null;
      const deger = guncel === null ? null : yuvarla(p.adet * guncel);
      const kzTl = deger === null ? null : yuvarla(deger - p.maliyet);
      return {
        sembol: p.sembol, adet: p.adet, ortMaliyet: p.ortMaliyet, maliyet: p.maliyet,
        guncel, deger, kzTl, kzYuzde: kzTl === null ? null : (kzTl / p.maliyet) * 100,
        gerceklesenKz: p.gerceklesenKz, agirlik: null,
        fiyatTarihi: guncel === null ? null : ozetler[p.sembol].tarih ?? null, eskiFiyat: false,
      };
    });

  const fiyatli = satirlar.filter((s) => s.deger !== null);
  // Fiyat tarihleri: en yeni tarihten eski olan satır, güncellenemeyen hissedir.
  const fiyatTarihi = fiyatli.reduce((t, s) => (s.fiyatTarihi && (!t || s.fiyatTarihi > t) ? s.fiyatTarihi : t), null);
  for (const s of fiyatli) s.eskiFiyat = Boolean(fiyatTarihi && s.fiyatTarihi && s.fiyatTarihi < fiyatTarihi);

  // Elde hisse var ama hiçbirinin fiyatı yoksa toplam bilinmiyor; 0 TL göstermek yanıltır.
  const bilinmiyor = satirlar.length > 0 && fiyatli.length === 0;
  const deger = bilinmiyor ? null : yuvarla(fiyatli.reduce((t, s) => t + s.deger, 0));
  const maliyet = yuvarla(fiyatli.reduce((t, s) => t + s.maliyet, 0));
  for (const s of fiyatli) s.agirlik = deger > 0 ? s.deger / deger : 0;
  satirlar.sort((a, b) => (b.deger ?? -1) - (a.deger ?? -1));

  const kzTl = bilinmiyor ? null : yuvarla(deger - maliyet);
  return {
    satirlar,
    toplam: {
      deger, maliyet, kzTl,
      kzYuzde: maliyet > 0 && kzTl !== null ? (kzTl / maliyet) * 100 : null,
      gerceklesenKz: yuvarla(hepsi.reduce((t, p) => t + p.gerceklesenKz, 0)),
      fiyatsizlar: satirlar.filter((s) => s.deger === null).map((s) => s.sembol),
      fiyatTarihi,
      eskiFiyatlilar: fiyatli.filter((s) => s.eskiFiyat).map((s) => s.sembol),
    },
  };
}
