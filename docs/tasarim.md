# Borsa Kaplanı – Tasarım (İlk Sürüm)

Tarih: 2026-12-09 · Durum: **Onaylandı** (Yavuz, 2026-12-09) · Sürüm 2: iPhone için ücretsiz web uygulaması (PWA) yapısına geçildi.

> **Uyarı:** Uygulamanın ürettiği tüm yorum, puan ve tahminler bilgilendirme amaçlıdır, **yatırım tavsiyesi değildir.** Bu metin uygulamanın her ekranında görünür.

## 1. Amaç ve neden

Yavuz kendi BIST portföyünü takip edip karar vermek ve yeni hisse keşfetmek istiyor. Kullanım ağırlığı yaklaşık **%70 portföy, %30 keşif**. Uygulama **iPhone 15'te**, telefona kurulmuş bir uygulama gibi kullanılacak. Her hisse için sonuç **kısa vade** ve **uzun vade** olarak iki ayrı başlıkta verilir. Gün içinde en çok yükselenler ayrıca gösterilir.

## 2. Hedefler, hedef dışı olanlar, kaçınılacaklar

**Hedefler (ilk sürüm, 3 özellik)**
1. **Portföy ekranı:** Adet ve alış fiyatıyla hisse ekleme/çıkarma, güncel değer, kâr/zarar (TL ve %), portföydeki ağırlık, günün en çok yükselenleri.
2. **Hisse detayı:** Fiyat grafiği, teknik göstergeler, kısa vade ve uzun vade yorumu ile gerekçeleri.
3. **Keşif taraması:** Borsa İstanbul'daki tüm Türk hisseleri taranır. Düşük hisse fiyatlı olanlar da dahildir ve filtrelenebilir.

**Hedef dışı (sonraki sürümler)**
- Haber, KAP bildirimi ve şirket gelişmesi takibi (2. sürüm adayı, PLAN Aşama 6)
- Bildirimler (iOS web bildirimi sonradan eklenebilir)
- Makine öğrenmesiyle tahmin
- App Store'da yayın, yerel (Swift) iOS uygulaması
- ABD piyasası, kripto, fon. Otomatik alım-satım. Anlık (saniyelik) fiyat akışı.

**Kaçınılacaklar (çalışsa bile başarısızlık sayılır)**
- **Ücretli bir hizmete bağımlılık.** Her parça ücretsiz katmanda çalışmalıdır (Yavuz'un şartı).
- Kesin emir gibi okunan dil ("AL", "SAT"). Yorumlar her zaman "olumlu / nötr / olumsuz görünüm" ve gerekçeleriyle verilir.
- Nedeni gösterilmeyen tahmin.
- Düşük fiyatlı ve düşük hacimli hisselerin, likidite uyarısı olmadan "fırsat" gibi listelenmesi.
- Portföy bilgisinin (adet, alış fiyatı) telefondan dışarı çıkması.

## 3. Kısıtlar

- **Maliyet sıfır:** GitHub (ücretsiz hesap, zamanlanmış çalıştırmalar), Cloudflare Pages (ücretsiz barındırma). Sunucu kiralanmaz.
- **Cihaz:** iPhone 15, Safari, "Ana Ekrana Ekle" ile kurulur. Ekranlar önce telefon boyutuna göre tasarlanır.
- **Veri:** yfinance, BIST verisini yaklaşık 15 dakika gecikmeli ve resmi olmayan bir yoldan verir. Ekranda "son güncelleme: SS:DD (≈15 dk gecikmeli)" yazar.
- **Zamanlama kayması:** GitHub'ın zamanlanmış çalıştırmaları 5-30 dakika gecikebilir. Ekranda her zaman verinin gerçek zamanı gösterilir.
- yfinance'ta BIST'in tam hisse listesi yoktur. Liste ayrı bir dosyada tutulur.
- Python tarafı proje kurallarına (`CLAUDE.md`) uyar: Python 3.11+, pandas, yfinance, SQLite, pytest. TDD uygulanır, testlerde ağ kullanılmaz.

## 4. Yaklaşımlar

### 4.1 Veri nasıl toplanır (ilk karar)

| | Nasıl | Artı | Eksi |
|---|---|---|---|
| A) Açınca çek | Uygulama açılınca veri çekilir | Basit | 500+ hisse dakikalar sürer |
| **B) Zamanlanmış toplayıcı** ✅ | Ayrı bir program belirli saatlerde veriyi toplar, puanları hesaplar | Hızlı ekran, şeffaf tahmin | İki parça |
| C) B + makine öğrenmesi | Tahmin eğitilmiş modelden gelir | "Akıllı" görünür | Fiyat tahmininde belirgin üstünlüğü yok, açıklamaz |

### 4.2 iPhone'da nasıl çalışır (ikinci karar)

| | Nasıl | Artı | Eksi |
|---|---|---|---|
| Streamlit web | Kiralık sunucuda Streamlit | Plan aynı kalır | Sunucu ücreti, sade görünüm |
| **Telefona uygun web uygulaması (PWA)** ✅ | Statik web uygulaması + ücretsiz zamanlanmış toplayıcı | Ücretsiz, uygulama gibi açılır, güncellemeler kendiliğinden gelir | Zamanlama kayabilir, portföy tek cihazda |
| Yerel iOS (Swift) | Xcode ile iOS uygulaması | En iyi deneyim | Mac şart, App Store için yıllık 99$, iş iki katı |

**Seçilen: B + PWA.** Yavuz seçti ve "sunucuya para vermek istemiyorum" dedi. Bu yüzden sunucusuz, tamamen ücretsiz yapı seçildi.

## 5. Yavuz'un verdiği kararlar

- Piyasa: Borsa İstanbul. Keşif evreni **Borsa İstanbul'daki tüm Türk hisseleri**.
- "Uygun fiyatlı" = **hisse fiyatı düşük olan**. Keşif sabit bir fiyat eşiğiyle (ör. 20 TL altı) sınırlanmaz.
- Portföyde adet ve alış fiyatı tutulur, kâr/zarar gösterilir.
- Güncelleme **günde 4 kez**: sabah açılış, öğle, öğleden sonra, kapanış.
- iPhone 15'te uygulama gibi kullanım. Tamamen ücretsiz. Kurulum adımlarını Claude sonra anlatacak.

## 6. Tasarım

### 6.1 Genel yapı

```
GitHub (ücretsiz)                          Cloudflare Pages (ücretsiz)          iPhone
┌──────────────────────────────┐          ┌───────────────────────────┐      ┌──────────────────────┐
│ Zamanlanmış çalıştırma 4×/gün │ ──yayın──▶ │ Web uygulaması (HTML/JS)  │ ───▶ │ Ana ekrandaki ikon    │
│ Python toplayıcı:            │          │ + veri/*.json dosyaları   │      │ Portföy: telefonun    │
│ yfinance → göstergeler →     │          └───────────────────────────┘      │ kendi hafızasında     │
│ puanlar → JSON dosyaları     │                                             └──────────────────────┘
│ Geçmiş: SQLite (önbellekte)  │
└──────────────────────────────┘
```

- **Toplayıcı (Python):** Veri çeker, göstergeleri ve kısa/uzun vade puanlarını hesaplar, sonucu JSON dosyaları olarak üretir. Geçmiş fiyatlar SQLite dosyasında tutulur. Bu dosya GitHub'ın çalıştırmalar arası önbelleğinde saklanır. Önbellek silinirse son 2 yıl yeniden indirilir.
- **Web uygulaması (PWA):** Statik HTML/JavaScript. JSON dosyalarını okur, ekranları çizer. Portföy ve kâr/zarar hesabı telefonda yapılır.
- **Yayın:** Toplayıcı her çalışmanın sonunda web uygulamasını ve güncel JSON'ları Cloudflare Pages'e yükler.

### 6.2 Klasörler

```
src/            Python toplayıcı (hisse_listesi, veri_kaynagi, veritabani, gostergeler, puanlama, disa_aktar, toplayici)
tests/          pytest testleri
web/            PWA (Vite + saf JavaScript), web/tests/ Vitest testleri
data/           Yerel SQLite ve hisse listesi CSV'si
.github/workflows/toplayici.yml   Zamanlanmış çalıştırma
```

### 6.3 Güncelleme zamanları (hafta içi)

GitHub saatleri UTC'dir. Türkiye UTC+3'tür ve yaz saati uygulaması yoktur.

| Ad | Türkiye | UTC (cron) | Ne yapar |
|---|---|---|---|
| Açılış | 10:15 | 07:15 | Gün içi son fiyatlar, günlük değişim, yükselenler |
| Öğle | 12:15 | 09:15 | Aynı |
| Öğleden sonra | 15:15 | 12:15 | Aynı |
| Kapanış | 18:30 | 15:30 | Kesinleşmiş kapanış + göstergelerin ve puanların yeniden hesaplanması |

- Tatil günü yeni veri gelmezse "veri yok" kaydedilir, hata sayılmaz ve son geçerli veri yayında kalır.
- Uygulamada **"Yenile"** butonu en son yayınlanan veriyi yeniden çeker. Toplayıcıyı elle çalıştırmak gerekirse GitHub'daki "Run workflow" kullanılır (uygulamaya GitHub anahtarı konmaz).
- Tek bir hisse hata verirse atlanır ve `meta.json`'da sayısı yazılır.

### 6.4 Yayınlanan veri dosyaları

- `veri/meta.json`: Güncelleme zamanı, türü, başarılı/hatalı hisse sayısı.
- `veri/ozet.json`: Tüm hisseler için tek satır: sembol, ad, fiyat, günlük değişim %, günlük hacim (TL), kısa puan ve görünüm, uzun puan ve görünüm, `dusuk_likidite`.
- `veri/hisse/<SEMBOL>.json`: Son 1 yılın günlük fiyatları ve göstergeleri, gerekçeler, beklenen aralık, bölünme bilgisi.

Bu dosyalar herkese açık adreste durur. Yalnızca piyasa verisi içerirler, kişisel bilgi içermezler.

### 6.5 Portföy telefonda

- Kayıtlar (sembol, adet, alış fiyatı, alış tarihi) telefonun tarayıcı hafızasında (IndexedDB) tutulur, sunucuya gönderilmez.
- Aynı hisseden birden fazla alım ortalama maliyetle birleştirilir.
- **Yedek:** "Dışa aktar" bir JSON dosyası verir, "İçe aktar" onu geri yükler.
- Uyarı: iOS, ana ekrana eklenmemiş sitelerin verisini bir süre kullanılmazsa silebilir. Bu yüzden ilk açılışta "Ana Ekrana Ekle" ipucu gösterilir.

### 6.6 Tahmin yöntemi (kural tabanlı, açıklanabilir)

Göstergeler Python'da pandas ile hesaplanır: RSI(14), MACD(12,26,9), SMA 20/50/200, Bollinger(20,2), 20 günlük ortalama hacim, ATR(14), 52 haftalık zirve/dip.

**Kısa vade (1–10 işlem günü):** RSI bölgesi, MACD kesişimi, fiyatın SMA20'ye göre konumu, Bollinger bandındaki yeri, hacim artışı.
**Uzun vade (3–12 ay):** SMA50 / SMA200 ilişkisi, fiyatın SMA200'e göre konumu, 6 ve 12 aylık getiri, 52 haftalık zirveye uzaklık. Varsa F/K ve PD/DD eklenir, yoksa "temel veri yok" yazılır.

Her kural puana + veya − katkı yapar ve bir gerekçe cümlesi üretir. Toplam puan −100 ile +100 arasındadır:
- +30 ve üstü: **Olumlu görünüm**
- −30 ile +30 arası: **Nötr**
- −30 ve altı: **Olumsuz görünüm**

Tek bir hedef fiyat verilmez. Kısa vade için ATR'ye dayalı **beklenen fiyat aralığı** gösterilir. Uzun vade için yön ve güç gösterilir. Geçmişte bu kuralların ne kadar tuttuğu (geriye dönük test) hisse detayında gösterilir.

### 6.7 Ekranlar (telefon, altta sekme çubuğu: Portföy · Keşif)

**Portföy**
```
┌─────────────────────────────┐
│ Borsa Kaplanı      ⟳ Yenile │
│ Son güncelleme 15:15 (≈15dk) │
│ 152.340 TL                   │
│ K/Z +12.480 TL (+%8,9)       │
├─────────────────────────────┤
│ THYAO   301,50  +%7,7        │
│ Kısa: Olumlu · Uzun: Nötr    │
│ ASELS   ...                  │
│ [+ Hisse ekle]               │
├─────────────────────────────┤
│ Günün yükselenleri           │
│ [Portföyümde] [Tüm BIST]     │
├─────────────────────────────┤
│ ⚠ Yatırım tavsiyesi değildir │
└─────────────────────────────┘
   [ Portföy ]   [ Keşif ]
```

**Hisse detayı** (bir hisseye dokununca açılır)
```
┌─────────────────────────────┐
│ ‹ THYAO – Türk Hava Yolları  │
│ 301,50 TL  +%2,1             │
│ [Mum grafik + SMA20/50/200]  │
│ [1A] [3A] [6A] [1Y]          │
│ Kısa vade: Olumlu (+42)      │
│ 5 günlük aralık 292–314 TL   │
│ + RSI 58, yükseliş bölgesinde│
│ − Hacim ortalamanın altında  │
│ Uzun vade: Nötr (+12)        │
│ + Fiyat 200g ort. üstünde    │
│ Geçmişte isabet: %58         │
│ [Portföye ekle]              │
│ ⚠ Yatırım tavsiyesi değildir │
└─────────────────────────────┘
```

**Keşif**
- Tüm hisseler listelenir, varsayılan olarak fiyat sınırı yoktur. Sıralama puana veya günlük değişime göre yapılır. Arama kutusu vardır.
- Filtreler: serbest fiyat aralığı, "Düşük fiyatlı" (o günkü tüm fiyatların en ucuz %25'i, sabit TL eşiği yok), minimum günlük hacim (**varsayılan açık**), görünüm.
- Düşük hacimli hisselerde "⚠ düşük likidite" etiketi gösterilir.

### 6.8 Güncellemelerin telefona gelmesi

- Uygulama bir "service worker" ile çevrimdışı da açılır (son veriyle).
- Yeni sürüm yayınlandığında, uygulama bir sonraki açılışta yeni sürümü indirir ve "Yeni sürüm yüklendi" der. Kullanıcının bir şey yapması gerekmez.

### 6.9 Hata durumları

- JSON alınamazsa son kayıtlı veri gösterilir ve "Çevrimdışı – son veri: SS:DD" yazılır.
- Yetersiz geçmiş verisi olan hissede ilgili gösterge "yetersiz veri" olarak işaretlenir ve puana katılmaz.
- Portföydeki bir hisse artık listede yoksa "fiyat bulunamadı" yazılır ve toplama katılmaz.

### 6.10 Testler

- Python: göstergeler, puanlama, JSON üretimi ve toplayıcı (yfinance mock'lanır).
- Web: kâr/zarar, filtreler ve biçimlendirme Vitest ile test edilir. Ekranlar sahte JSON ile jsdom'da test edilir.
- Son kontrol: Gerçek iPhone 15'te kurulum ve kullanım elle denenir.

## 7. Uygulayıcıya bırakılanlar (Claude'un kararları, Yavuz değiştirebilir)

- Web aracı: Vite + saf JavaScript (çerçeve yok), grafik için TradingView `lightweight-charts` (ücretsiz, açık kaynak), PWA için `vite-plugin-pwa`.
- Geçmiş verinin GitHub önbelleğinde tutulması (silinirse yeniden indirme).
- Puan ağırlıkları, ±30 eşikleri, "düşük fiyatlı" dilim oranı (%25), minimum hacim eşiği.
- Hisse listesi CSV'sinin ilk derlenmesi ve güncelleme yöntemi.
- GitHub deposunun gizli (private) olması önerilir. Ücretsiz katmandaki aylık 2000 dakika bu kullanım için yeterlidir (tahmini ~500 dk/ay).

## 8. Sonraki adım

`PLAN.md` bu sürüme göre güncellendi. Kod, Yavuz "başla" diyene kadar yazılmaz.
