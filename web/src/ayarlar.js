// Web tarafındaki sabitler yalnızca burada tanımlanır.
export const VERI_KOKU = "./veri";

// Tarih aralıkları: kod, düğme yazısı, kaç ay geriye gidileceği.
export const ARALIKLAR = [
  { kod: "1A", ad: "1 ay", ay: 1 },
  { kod: "3A", ad: "3 ay", ay: 3 },
  { kod: "1Y", ad: "1 yıl", ay: 12 },
  { kod: "5Y", ad: "5 yıl", ay: 60 },
];
export const VARSAYILAN_ARALIK = "3A";

export const RSI_ALT = 30;
export const RSI_UST = 70;

export const UYARI_METNI =
  "Bu uygulamadaki yorum ve tahminler bilgilendirme amaçlıdır, yatırım tavsiyesi değildir.";

// Tahmin sayfası
export const TAHMIN_GUNLERI = [5, 10, 20];
export const VARSAYILAN_TAHMIN_GUNU = 10;
export const TAHMIN_UYARISI = "Bu bir yatırım tavsiyesi değildir.";
