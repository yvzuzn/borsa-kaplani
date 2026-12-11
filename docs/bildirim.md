# Telefona anlık bildirim

Alarm tutunca (ör. "THYAO fiyatı 300 TL üstüne çıkarsa") uygulama kapalıyken de iPhone'a bildirim gelir.
İstenirse her akşam kapanıştan sonra kısa bir özet de gelir. Hepsi ücretsiz; kart ya da ücretli hesap gerekmez.

## Telefonda bir kez yapılacak
1. Uygulamayı **ana ekrandaki simgeden** aç (Safari sekmesinde bildirim çalışmaz; iOS 16.4 ve sonrası).
2. **Alarmlar** sekmesi → **Bildirimlere izin ver** → iPhone'un sorusuna **İzin Ver**.
3. **Deneme bildirimi gönder**'e bas; birkaç saniyede bildirim gelmeli.
4. Akşam özeti istemezsen "Her akşam özet gönder" kutusunu kaldır.

## Nasıl çalışır
- Bildirimler açıksa alarm listesi Cloudflare'deki bildirim servisine (ayrı Worker `borsa-kaplani-bildirim`,
  Workers KV) de gönderilir. Portföy yalnız telefonda kalır.
- Servis hafta içi 5 dakikada bir çalışır. Borsa açıkken (10:00–18:30) fiyat alarmlarını Yahoo'dan (~15 dk
  gecikmeli) kontrol eder; RSI alarmları günde 4 kez güncellenen günlük RSI ile kontrol edilir.
- Tetiklenen alarm bir kez bildirilir ve uygulamayı açınca üstte de görünür. Yeniden kurmak için Alarmlar'da
  **Yeniden kur**.
- Akşam özeti: kapanış çalışmasından sonra (≈19:00–19:30) Haberler ekranındaki patlama ve sert düşüş adayları
  ile BIST 100'ün günlük değişimi.
- KAP duyuruları: uygulama portföyde elde kalan ve izleme listesindeki hisseleri servise gönderir. Servis hafta
  içi 10:00–24:00 arası 5 dakikada bir KAP'a (kap.org.tr, ücretsiz) bütün bu hisseler için TEK istek atar
  (hisse başına sorgu 429 alıyordu). Yeni duyuru önemliyse (temettü, sermaye artırımı/bedelsiz, yeni iş/ihale,
  pay geri alım, finansal rapor, satın alma/birleşme, dava/yaptırım, ortak alım-satımı, özel durum, genel kurul,
  kredi notu, haber ve söylenti) bildirim gelir. Önem KAP'ın kendi "konu" alanından; dil modeli yok. Rutin formlar
  (genel bilgi formu, tahvil işlemleri, devre kesici) yalnız Haberler ekranında listelenir. Alarmlar ekranından
  "Önemliler / Hepsi / Bildirme" seçilir. Son 6 saatten eski duyuru bildirilmez (yeni eklenen hissenin geçmişi
  yağmasın); bir turda en çok 5 bildirim, fazlası tek özet. KAP'ın şirket kimlikleri toplayıcının
  `src/kap_sirketler.py` adımıyla (açılış + kapanış, tek istek) gelir.
- Kullanıcı başına ayrı (2026-12-11): girişli her kişinin kendi telefon aboneliği, alarmları, ayarları ve KAP
  hisseleri var; herkes yalnız kendi bildirimini alır. Pages köprüsü e-postadan türeyen kimliği sunucuda ekler
  (istemci taklit edemez). Sahibin kayıtları eski yerinde kaldı, taşıma gerekmedi.
- Servisin internete açık adresi yok; uygulama ona yalnız e-posta koduyla giriş yapılmış oturumla ulaşır.

## Kurulum (otomatik)
Toplayıcı iş akışı her çalışmada KV ad alanını (yoksa) açar, Worker'ı kurar ve veriyi yükler. Var olan
`CLOUDFLARE_API_TOKEN` yeterlidir; anahtarda **Workers Scripts: Edit** ve **Workers KV Storage: Edit** izinleri
olmalı ("Edit Cloudflare Workers" şablonunda ikisi de var). Kurulamazsa site bildirimsiz yayınlanır ve iş kırmızı biter.

## Ücretsiz plan sınırları
Workers: hesapta en çok 5 zamanlayıcı (bu servis 1 tane kullanır), çalışma başı 10 ms işlemci.
KV: günde 100.000 okuma, 1.000 yazma; servis yalnız değişiklikte yazar (KAP durumu saatte en çok bir kez).
