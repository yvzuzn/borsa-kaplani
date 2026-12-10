# Tüm mum formasyonları – BIST 500 geçmiş başarısı (2026-12-10)

Gerçek veri (GitHub Actions'ta yfinance), izlenenler + BIST 500'den yeterli verisi olan **496 hisse**, 13.12.2021 – 03.12.2026. Formasyondan **5 iş günü sonra** kapanışa bakıldı.
Komut: `python betikler/mum_tum_testi.py` → `src/tahmin/mum_istatistik.json` (uygulama bu dosyayı okur).

**Yöntem.** 86 formasyon (Yavuz'un listesi + TA-Lib kapsamı; tanımlar `src/tahmin/mum_katalog.py`). Aynı hissede 5 gün içinde tekrar eden olay tek sayıldı; aynı gün birçok hissede görülen formasyon tek gözlem sayıldı (o günün piyasa hareketi ortak). Tarihlerin ilk %60'ı keşif, son %40'ı (06.12.2024 sonrası) doğrulama. Keşifte 65 yönlü formasyon test edildi, Bonferroni eşiği p < 0,00077; keşfi geçen 5 formasyon doğrulamada p < 0,01 ile yeniden test edildi. "İsabet / baz": formasyonun beklediği yöne gitme oranı / herhangi bir günün o yöne gitme oranı.

**Sonuç: 5 formasyon iki aşamayı da geçti.** 60'ı işe yaramadı, 16'sı çok nadir (yetersiz örnek), 5'inin yön iddiası yok (doji türleri, topaç).

| İşe yarayan | Doğrulamada olay | 5 gün sonra yükselen | Aynı dönemde tüm günler | Ort. 5 gün getiri (tüm dönem) |
|---|---|---|---|---|
| Yükselen Pencere (yukarı boşluk, yükselişte) | 395 | %55,7 | %46,6 | +%2,24 |
| Kapanış Marubozu (boğa) | 495 | %53,3 | %46,6 | +%1,10 |
| Hikkake (boğa) | 494 | %53,2 | %46,6 | +%0,87 |
| Boğa Marubozu | 478 | %52,7 | %46,6 | +%1,54 |
| Düşen Pencere (aşağı boşluk, düşüşte) | 294 | %33,0 | %46,6 | −%3,58 |

Dikkat çekenler:
- Kitaplarda en ünlü dönüş formasyonları (çekiç, sabah yıldızı, üç beyaz asker, yutan boğa, akşam yıldızı) BIST'te rastgele bir günden iyi çıkmadı. BIST'te işe yarayanlar **momentum** formasyonları: güçlü kapanan yeşil mum ve trend yönündeki boşluk.
- Asılan adam ve kayan yıldız beklenenin tersine daha sık yükseldi (%58). Ters yön önceden test edilmediği için (sonradan ters çevirmek veri kurcalaması olur) puana katılmadı.
- Aynı gün iki çalıştırmada Yahoo verisi çok az değişti; Yükselen Pencere keşif eşiğinin sınırında (p 0,0003 – 0,0008 arası) olduğu için bir çalıştırmada geçti, diğerinde geçmedi. Sınırda bir sonuçtur.
- Fark küçük: işe yarayan formasyonlar yükselme oranını taban orana göre 6–9 puan artırıyor; tek başına yatırım kararı için yeterli değil.

**Uygulamaya etkisi.** Mum puanı (10 üzerinden) = 10 × doğrulama döneminde ölçülen yükselme oranı. Bugünkü mumda işe yarayan formasyon yoksa puan aynı dönemde tüm günlerin oranıdır (4,7). İşe yaramayan formasyonun ağırlığı sıfırdır. Puan, Tahmin ekranındaki "Analiz özeti"nde diğer etkenlerle (yön modelleri, beklenen değişim, göstergeler; her biri aynı biçimde 10 × gerçekleşen yükselme oranı) yan yana ve ortalamayla gösterilir.

Test edilen hisseler bugün işlem gören hisseler; batan ya da borsadan çıkanlar yok (hayatta kalan yanlılığı), bu da sonuçları iyimser yapabilir.

## Tam tablo

| Formasyon | Yön | Olay | 5 gün sonra yükselen (%) | İsabet / baz (%) | Doğrulama olay | Doğrulama isabet / baz (%) | p (doğrulama) | Sonuç |
|---|---|---|---|---|---|---|---|---|
| **Tekli mum formasyonları** | | | | | | | | |
| Çekiç (Hammer) | ↑ | 950 | 49,3 | 49,3 / 50,0 | 410 | 45,4 / 46,6 | 0,7121 | İşe yaramıyor |
| Ters Çekiç (Inverted Hammer) | ↑ | 1124 | 53,0 | 53,0 / 50,0 | 475 | 48,6 / 46,6 | 0,2030 | İşe yaramıyor |
| Asılan Adam (Hanging Man) | ↓ | 1047 | 58,3 | 41,5 / 49,1 | 443 | 45,6 / 52,5 | 0,9984 | İşe yaramıyor |
| Kayan Yıldız (Shooting Star) | ↓ | 1164 | 58,1 | 41,6 / 49,1 | 483 | 46,0 / 52,5 | 0,9982 | İşe yaramıyor |
| Boğa Marubozu | ↑ | 1147 | 56,7 | 56,7 / 50,0 | 478 | 52,7 / 46,6 | 0,0044 | İşe yarıyor |
| Ayı Marubozu | ↓ | 1053 | 47,1 | 52,9 / 49,1 | 467 | 57,4 / 52,5 | 0,0185 | İşe yaramıyor |
| Kapanış Marubozu (boğa) | ↑ | 1212 | 58,0 | 58,0 / 50,0 | 495 | 53,3 / 46,6 | 0,0016 | İşe yarıyor |
| Kapanış Marubozu (ayı) | ↓ | 1177 | 49,2 | 50,7 / 49,1 | 496 | 58,3 / 52,5 | 0,0054 | İşe yaramıyor |
| Kemeri Tutma (boğa, Belt Hold) | ↑ | 1069 | 57,4 | 57,4 / 50,0 | 461 | 55,5 / 46,6 | 0,0001 | İşe yaramıyor |
| Kemeri Tutma (ayı, Belt Hold) | ↓ | 1104 | 53,2 | 46,8 / 49,1 | 462 | 50,2 / 52,5 | 0,8450 | İşe yaramıyor |
| Tıraşlı Tepe (Shaven Head) | ↑ | 1181 | 54,6 | 54,6 / 50,0 | 488 | 50,8 / 46,6 | 0,0351 | İşe yaramıyor |
| Tıraşlı Dip (Shaven Bottom) | ↓ | 1204 | 53,1 | 46,9 / 49,1 | 493 | 52,5 / 52,5 | 0,5061 | İşe yaramıyor |
| Topaç (Spinning Top) | – | 1246 | 60,9 | – | 500 | – | – | Yön iddiası yok |
| Yüksek Dalga (High Wave) | – | 755 | 47,3 | – | 339 | – | – | Yön iddiası yok |
| Standart Doji | – | 1246 | 61,2 | – | 500 | – | – | Yön iddiası yok |
| Uzun Bacaklı Doji (Rickshaw Man) | – | 913 | 53,1 | – | 391 | – | – | Yön iddiası yok |
| Yusufçuk Doji (Dragonfly Doji) | ↑ | 496 | 49,6 | 49,6 / 50,0 | 229 | 48,5 / 46,6 | 0,3103 | İşe yaramıyor |
| Mezar Taşı Doji (Gravestone Doji) | ↓ | 823 | 52,7 | 46,8 / 49,1 | 366 | 52,2 / 52,5 | 0,5639 | İşe yaramıyor |
| Dört Fiyat Doji (Four-Price Doji) | – | 587 | 55,0 | – | 252 | – | – | Yön iddiası yok |
| **İkili mum formasyonları** | | | | | | | | |
| Boğa Yutan (Bullish Engulfing) | ↑ | 1096 | 54,9 | 54,9 / 50,0 | 472 | 52,3 / 46,6 | 0,0074 | İşe yaramıyor |
| Ayı Yutan (Bearish Engulfing) | ↓ | 1182 | 54,2 | 45,8 / 49,1 | 484 | 51,2 / 52,5 | 0,7213 | İşe yaramıyor |
| Boğa Hamile (Bullish Harami) | ↑ | 752 | 54,4 | 54,4 / 50,0 | 357 | 52,1 / 46,6 | 0,0218 | İşe yaramıyor |
| Ayı Hamile (Bearish Harami) | ↓ | 873 | 54,0 | 45,9 / 49,1 | 369 | 52,6 / 52,5 | 0,5046 | İşe yaramıyor |
| Hamile Haç (boğa, Harami Cross) | ↑ | 631 | 53,6 | 53,6 / 50,0 | 313 | 52,7 / 46,6 | 0,0178 | İşe yaramıyor |
| Hamile Haç (ayı, Harami Cross) | ↓ | 595 | 52,4 | 47,1 / 49,1 | 266 | 46,6 / 52,5 | 0,9756 | İşe yaramıyor |
| Delen Mum (Piercing Line) | ↑ | 172 | 49,4 | 49,4 / 50,0 | 86 | 51,2 / 46,6 | 0,2308 | İşe yaramıyor |
| Kara Bulut Örtüsü (Dark Cloud Cover) | ↓ | 622 | 49,7 | 50,2 / 49,1 | 260 | 57,7 / 52,5 | 0,0518 | İşe yaramıyor |
| Cımbız Dip (Tweezer Bottom) | ↑ | 1095 | 56,7 | 56,7 / 50,0 | 457 | 54,3 / 46,6 | 0,0006 | İşe yaramıyor |
| Cımbız Tepe (Tweezer Top) | ↓ | 1122 | 56,7 | 43,3 / 49,1 | 458 | 48,5 / 52,5 | 0,9606 | İşe yaramıyor |
| Tekmeleme (boğa, Bullish Kicking) | ↑ | 2 | 50,0 | 50,0 / 50,0 | 0 | – / 46,6 | 1,0000 | Yetersiz örnek |
| Tekmeleme (ayı, Bearish Kicking) | ↓ | 0 | – | – / 49,1 | 0 | – / 52,5 | 1,0000 | Yetersiz örnek |
| Karşı Saldırı (boğa, Counterattack) | ↑ | 24 | 37,5 | 37,5 / 50,0 | 13 | 30,8 / 46,6 | 0,9251 | Yetersiz örnek |
| Karşı Saldırı (ayı, Counterattack) | ↓ | 68 | 47,1 | 52,9 / 49,1 | 27 | 70,4 / 52,5 | 0,0459 | İşe yaramıyor |
| Güvercin Yuvası (Homing Pigeon) | ↑ | 557 | 49,2 | 49,2 / 50,0 | 272 | 49,3 / 46,6 | 0,2083 | İşe yaramıyor |
| İnen Şahin (Descending Hawk) | ↓ | 393 | 48,9 | 50,6 / 49,1 | 193 | 54,4 / 52,5 | 0,3207 | İşe yaramıyor |
| Eşleşen Dip (Matching Low) | ↑ | 1042 | 53,8 | 53,8 / 50,0 | 443 | 50,6 / 46,6 | 0,0533 | İşe yaramıyor |
| Eşleşen Tepe (Matching High) | ↓ | 803 | 52,6 | 46,7 / 49,1 | 361 | 47,4 / 52,5 | 0,9768 | İşe yaramıyor |
| Ayrılan Çizgiler (boğa, Separating Lines) | ↑ | 649 | 51,6 | 51,6 / 50,0 | 259 | 45,6 / 46,6 | 0,6571 | İşe yaramıyor |
| Ayrılan Çizgiler (ayı, Separating Lines) | ↓ | 294 | 45,6 | 54,4 / 49,1 | 158 | 52,5 / 52,5 | 0,5258 | İşe yaramıyor |
| Boyun Üstü (On-Neck) | ↓ | 159 | 54,7 | 44,7 / 49,1 | 97 | 48,5 / 52,5 | 0,8142 | İşe yaramıyor |
| Boyun İçi (In-Neck) | ↓ | 183 | 59,0 | 39,3 / 49,1 | 111 | 40,5 / 52,5 | 0,9955 | İşe yaramıyor |
| İtme (Thrusting) | ↓ | 284 | 50,7 | 49,3 / 49,1 | 157 | 45,9 / 52,5 | 0,9588 | İşe yaramıyor |
| Yükselen Pencere (Rising Window) | ↑ | 1005 | 58,3 | 58,3 / 50,0 | 395 | 55,7 / 46,6 | 0,0002 | İşe yarıyor |
| Düşen Pencere (Falling Window) | ↓ | 630 | 36,2 | 63,5 / 49,1 | 294 | 66,7 / 52,5 | 0,0000 | İşe yarıyor |
| Doji Yıldızı (boğa, Doji Star) | ↑ | 318 | 49,7 | 49,7 / 50,0 | 182 | 50,0 / 46,6 | 0,2008 | İşe yaramıyor |
| Doji Yıldızı (ayı, Doji Star) | ↓ | 868 | 56,6 | 43,0 / 49,1 | 354 | 46,9 / 52,5 | 0,9843 | İşe yaramıyor |
| **Üçlü ve çoklu dönüş formasyonları** | | | | | | | | |
| Hikkake (boğa) | ↑ | 1215 | 58,2 | 58,2 / 50,0 | 494 | 53,2 / 46,6 | 0,0019 | İşe yarıyor |
| Hikkake (ayı) | ↓ | 1201 | 61,6 | 38,3 / 49,1 | 490 | 44,9 / 52,5 | 0,9997 | İşe yaramıyor |
| Sabah Yıldızı (Morning Star) | ↑ | 116 | 44,8 | 44,8 / 50,0 | 69 | 46,4 / 46,6 | 0,5632 | İşe yaramıyor |
| Akşam Yıldızı (Evening Star) | ↓ | 245 | 44,9 | 54,7 / 49,1 | 103 | 59,2 / 52,5 | 0,1010 | İşe yaramıyor |
| Sabah Doji Yıldızı | ↑ | 71 | 47,9 | 47,9 / 50,0 | 38 | 52,6 / 46,6 | 0,2805 | İşe yaramıyor |
| Akşam Doji Yıldızı | ↓ | 244 | 48,0 | 52,0 / 49,1 | 99 | 49,5 / 52,5 | 0,7560 | İşe yaramıyor |
| Terk Edilmiş Bebek (boğa, Abandoned Baby) | ↑ | 2 | 100,0 | 100,0 / 50,0 | 2 | 100,0 / 46,6 | 0,2174 | Yetersiz örnek |
| Terk Edilmiş Bebek (ayı, Abandoned Baby) | ↓ | 0 | – | – / 49,1 | 0 | – / 52,5 | 1,0000 | Yetersiz örnek |
| Üç Beyaz Asker (Three White Soldiers) | ↑ | 242 | 48,3 | 48,3 / 50,0 | 132 | 49,2 / 46,6 | 0,3026 | İşe yaramıyor |
| Üç Kara Karga (Three Black Crows) | ↓ | 662 | 47,1 | 52,0 / 49,1 | 314 | 55,7 / 52,5 | 0,1351 | İşe yaramıyor |
| Özdeş Üç Karga (Identical Three Crows) | ↓ | 712 | 48,5 | 51,4 / 49,1 | 332 | 51,8 / 52,5 | 0,6166 | İşe yaramıyor |
| Üç İçten Yukarı (Three Inside Up) | ↑ | 364 | 54,4 | 54,4 / 50,0 | 175 | 54,9 / 46,6 | 0,0176 | İşe yaramıyor |
| Üç İçten Aşağı (Three Inside Down) | ↓ | 328 | 53,7 | 46,3 / 49,1 | 151 | 51,7 / 52,5 | 0,6111 | İşe yaramıyor |
| Üç Dıştan Yukarı (Three Outside Up) | ↑ | 909 | 53,6 | 53,6 / 50,0 | 398 | 55,0 / 46,6 | 0,0005 | İşe yaramıyor |
| Üç Dıştan Aşağı (Three Outside Down) | ↓ | 1117 | 53,9 | 46,1 / 49,1 | 467 | 52,7 / 52,5 | 0,4826 | İşe yaramıyor |
| Üçlü Yıldız (boğa, Tri-Star) | ↑ | 15 | 46,7 | 46,7 / 50,0 | 9 | 66,7 / 46,6 | 0,1921 | Yetersiz örnek |
| Üçlü Yıldız (ayı, Tri-Star) | ↓ | 27 | 55,6 | 44,4 / 49,1 | 16 | 43,8 / 52,5 | 0,8285 | Yetersiz örnek |
| İlerleme Bloğu (Advance Block) | ↓ | 81 | 58,0 | 40,7 / 49,1 | 35 | 40,0 / 52,5 | 0,9503 | İşe yaramıyor |
| Duraksama (Deliberation / Stalled Pattern) | ↓ | 495 | 55,2 | 44,0 / 49,1 | 210 | 49,0 / 52,5 | 0,8557 | İşe yaramıyor |
| Çubuk Sandviç (Stick Sandwich) | ↑ | 266 | 40,6 | 40,6 / 50,0 | 130 | 43,1 / 46,6 | 0,8155 | İşe yaramıyor |
| Eşsiz Üç Nehir Dibi (Unique Three River Bottom) | ↑ | 2 | 50,0 | 50,0 / 50,0 | 1 | 0,0 / 46,6 | 1,0000 | Yetersiz örnek |
| Yukarı Boşluklu İki Karga (Upside Gap Two Crows) | ↓ | 194 | 57,2 | 42,3 / 49,1 | 72 | 52,8 / 52,5 | 0,5267 | İşe yaramıyor |
| İki Karga (Two Crows) | ↓ | 242 | 50,4 | 49,6 / 49,1 | 88 | 58,0 / 52,5 | 0,1778 | İşe yaramıyor |
| Güneyde Üç Yıldız (Three Stars in the South) | ↑ | 0 | – | – / 50,0 | 0 | – / 46,6 | 1,0000 | Yetersiz örnek |
| Kırlangıç Yavrusunu Gizleme (Concealing Baby Swallow) | ↑ | 0 | – | – / 50,0 | 0 | – / 46,6 | 1,0000 | Yetersiz örnek |
| Kopuş (boğa, Breakaway) | ↑ | 9 | 33,3 | 33,3 / 50,0 | 5 | 60,0 / 46,6 | 0,4369 | Yetersiz örnek |
| Kopuş (ayı, Breakaway) | ↓ | 12 | 33,3 | 66,7 / 49,1 | 10 | 70,0 / 52,5 | 0,2153 | Yetersiz örnek |
| Merdiven Dip (Ladder Bottom) | ↑ | 167 | 50,9 | 50,9 / 50,0 | 83 | 53,0 / 46,6 | 0,1454 | İşe yaramıyor |
| Merdiven Tepe (Ladder Top) | ↓ | 64 | 39,1 | 60,9 / 49,1 | 35 | 74,3 / 52,5 | 0,0069 | İşe yaramıyor |
| **Çoklu trend devam formasyonları** | | | | | | | | |
| Yükselen Üç Metod (Rising Three Methods) | ↑ | 1 | 0,0 | 0,0 / 50,0 | 0 | – / 46,6 | 1,0000 | Yetersiz örnek |
| Düşen Üç Metod (Falling Three Methods) | ↓ | 0 | – | – / 49,1 | 0 | – / 52,5 | 1,0000 | Yetersiz örnek |
| Mat Tutma (Mat Hold) | ↑ | 86 | 60,5 | 60,5 / 50,0 | 30 | 56,7 / 46,6 | 0,1788 | İşe yaramıyor |
| Yukarı Boşluklu Tasuki (Upside Tasuki Gap) | ↑ | 313 | 47,9 | 47,9 / 50,0 | 126 | 41,3 / 46,6 | 0,9025 | İşe yaramıyor |
| Aşağı Boşluklu Tasuki (Downside Tasuki Gap) | ↓ | 187 | 48,1 | 51,3 / 49,1 | 97 | 52,6 / 52,5 | 0,5325 | İşe yaramıyor |
| Yan Yana Beyaz Çizgiler (yukarı) | ↑ | 41 | 39,0 | 39,0 / 50,0 | 24 | 41,7 / 46,6 | 0,7541 | Yetersiz örnek |
| Yan Yana Beyaz Çizgiler (aşağı) | ↓ | 11 | 45,5 | 54,5 / 49,1 | 4 | 50,0 / 52,5 | 0,7236 | Yetersiz örnek |
| Üç Çizgili Vuruş (boğa, Three-Line Strike) | ↑ | 286 | 38,5 | 38,5 / 50,0 | 141 | 36,2 / 46,6 | 0,9952 | İşe yaramıyor |
| Üç Çizgili Vuruş (ayı, Three-Line Strike) | ↓ | 252 | 51,6 | 48,0 / 49,1 | 113 | 53,1 / 52,5 | 0,4847 | İşe yaramıyor |
| Yukarı Boşluklu Üç Metod (Upside Gap Three Methods) | ↑ | 565 | 49,2 | 49,2 / 50,0 | 240 | 44,2 / 46,6 | 0,7960 | İşe yaramıyor |
| Aşağı Boşluklu Üç Metod (Downside Gap Three Methods) | ↓ | 421 | 49,4 | 50,1 / 49,1 | 197 | 55,8 / 52,5 | 0,1906 | İşe yaramıyor |

Bilgilendirme amaçlıdır, yatırım tavsiyesi değildir.
