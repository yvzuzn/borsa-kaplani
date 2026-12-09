// Toplanan hisselerin (BIST 100 + izlenenler) kısa şirket adları; hisse alanında isimle arama için.
// Kaynak: KAP şirket unvanları (9 Aralık 2026), aranırken bilinen kısa adlarla yazıldı.
// bist100.txt değişince buraya da ekle: tests/hisse_adlari.test.js eksik adı yakalar.
export const HISSE_ADLARI = {
  AEFES: "Anadolu Efes", AGHOL: "Anadolu Grubu Holding", AHGAZ: "Ahlatcı Doğal Gaz",
  AKBNK: "Akbank", AKCNS: "Akçansa Çimento", AKFYE: "Akfen Yenilenebilir Enerji",
  AKSA: "Aksa Akrilik", AKSEN: "Aksa Enerji", ALARK: "Alarko Holding", ALBRK: "Albaraka Türk",
  ALTNY: "Altınay Savunma Teknolojileri", ANHYT: "Anadolu Hayat Emeklilik", ANSGR: "Anadolu Sigorta",
  ARCLK: "Arçelik", ASELS: "Aselsan", ASTOR: "Astor Enerji", AYGAZ: "Aygaz", BERA: "Bera Holding",
  BIMAS: "BİM Birleşik Mağazalar", BINHO: "1000 Yatırımlar Holding", BRSAN: "Borusan Boru Sanayi",
  BRYAT: "Borusan Yatırım ve Pazarlama", BTCIM: "Batıçim Batı Anadolu Çimento", CANTE: "Çan2 Termik",
  CCOLA: "Coca-Cola İçecek", CIMSA: "Çimsa Çimento", CVKMD: "CVK Maden İşletmeleri",
  CWENE: "CW Enerji", DOAS: "Doğuş Otomotiv", DOHOL: "Doğan Holding", ECILC: "EİS Eczacıbaşı İlaç",
  ECZYT: "Eczacıbaşı Yatırım Holding", EGEEN: "Ege Endüstri", EGGUB: "Ege Gübre",
  EKGYO: "Emlak Konut GYO", ENERY: "Enerya Enerji", ENJSA: "Enerjisa Enerji", ENKAI: "Enka İnşaat",
  ENTRA: "IC Enterra Yenilenebilir Enerji", EREGL: "Ereğli Demir Çelik (Erdemir)",
  EUREN: "Europen Endüstri İnşaat", FENER: "Fenerbahçe Futbol", FROTO: "Ford Otosan",
  GARAN: "Garanti BBVA", GLRMK: "Gülermak Ağır Sanayi", GLYHO: "Global Yatırım Holding",
  GRSEL: "Gür-Sel Turizm Taşımacılık", GUBRF: "Gübre Fabrikaları", GWIND: "Galata Wind Enerji",
  HALKB: "Halkbank (Türkiye Halk Bankası)", HEKTS: "Hektaş", ISCTR: "İş Bankası",
  ISDMR: "İskenderun Demir Çelik", ISMEN: "İş Yatırım Menkul Değerler", IZFAS: "İzmir Fırça Sanayi",
  KARSN: "Karsan Otomotiv", KATMR: "Katmerciler Araç Üstü Ekipman", KCAER: "Kocaer Çelik",
  KCHOL: "Koç Holding", KORDS: "Kordsa Teknik Tekstil", KRDMD: "Kardemir Karabük Demir Çelik",
  LMKDC: "Limak Doğu Anadolu Çimento", MAVI: "Mavi Giyim", MGROS: "Migros",
  MPARK: "MLP Sağlık (Medical Park)", OBAMS: "Oba Makarnacılık", ODAS: "Odaş Elektrik",
  OTKAR: "Otokar", OYAKC: "Oyak Çimento", PAHOL: "Pasifik Holding", PETKM: "Petkim",
  PGSUS: "Pegasus Hava Taşımacılığı", RGYAS: "Rönesans Gayrimenkul Yatırım", RYSAS: "Reysaş Lojistik",
  SAHOL: "Sabancı Holding", SASA: "Sasa Polyester", SISE: "Şişecam", SNGYO: "Sinpaş GYO",
  SOKM: "Şok Marketler", TABGD: "TAB Gıda", TAVHL: "TAV Havalimanları", TCELL: "Turkcell",
  TCKRC: "Kıraç Galvaniz Telekomünikasyon", THYAO: "Türk Hava Yolları", TKFEN: "Tekfen Holding",
  TOASO: "Tofaş Türk Otomobil Fabrikası", TRALT: "Türk Altın İşletmeleri",
  TRENJ: "TR Doğal Enerji Kaynakları", TRGYO: "Torunlar GYO", TRMET: "TR Anadolu Metal Madencilik",
  TSKB: "Türkiye Sınai Kalkınma Bankası", TTKOM: "Türk Telekom", TTRAK: "Türk Traktör",
  TUKAS: "Tukaş Gıda", TUPRS: "Tüpraş", TURSG: "Türkiye Sigorta", ULKER: "Ülker Bisküvi",
  VAKBN: "Vakıfbank", VESTL: "Vestel Elektronik", YKBNK: "Yapı Kredi Bankası", ZOREN: "Zorlu Enerji",
};

const HARF = { ı: "i", i̇: "i", ş: "s", ğ: "g", ü: "u", ö: "o", ç: "c", â: "a", î: "i", û: "u" };

/** Aramada karşılaştırma için: küçük harf, Türkçe harfler sade ("Türk" → "turk"). */
export function sadelestir(metin) {
  return String(metin ?? "")
    .toLocaleLowerCase("tr-TR")
    .replace(/i̇|[ışğüöçâîû]/g, (h) => HARF[h])
    .replace(/\s+/g, " ")
    .trim();
}

/**
 * Hisse kodu ya da şirket adıyla arar: önce kodu sorguyla başlayanlar, sonra adının bir kelimesi
 * sorguyla başlayanlar, en son kodunda geçenler. Yalnız `liste`teki (toplanan) hisseler önerilir.
 * Döner: [{ sembol, ad }]
 */
export function hisseAra(liste, sorgu, sinir = 6, adlar = HISSE_ADLARI) {
  let s = sadelestir(sorgu);
  if (s.endsWith(".is")) s = s.slice(0, -3);
  if (!s) return [];
  const kodBas = [], adBas = [], kodIc = [];
  for (const sembol of liste) {
    const kod = sembol.toLowerCase();
    const ad = sadelestir(adlar[sembol]);
    if (kod.startsWith(s)) kodBas.push(sembol);
    else if (ad.startsWith(s) || ad.includes(` ${s}`) || ad.includes(`(${s}`)) adBas.push(sembol);
    else if (kod.includes(s)) kodIc.push(sembol);
  }
  return [...kodBas, ...adBas, ...kodIc].slice(0, sinir).map((sembol) => ({ sembol, ad: adlar[sembol] ?? "" }));
}
