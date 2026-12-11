# Bilanço ve temel analiz kuralları: BIST backtest'i (2026-12-11)

Soru (Yavuz): bilanço ve temel analiz; Graham, Buffett, Lynch gibi kuralları geçmişte dene, tutanlar uzun vade puanına girsin.

## Veri
- Bilanço: İş Yatırım'ın ücretsiz mali tabloları (`src/bilanco.py`), 2009'dan bugüne çeyrek çeyrek, TL. Sanayi şirketleri XI_29, bankalar UFRS biçimi. BIST 500 listesindeki 501 hisseden 491'i toplandı (10'unda zaman aşımı, sonraki gece toplanır); 11'inde (faktoring, leasing gibi farklı tablo biçimi) veri yok. Fiyatı ve bilançosu olan 477 hisse backtest'e girdi.
- Piyasa değeri: aynı kaynak, o günkü düzeltilmemiş kapanış × sermaye. Getiri: temettü ve bedelsize göre düzeltilmiş kapanış.
- Enflasyon: TÜİK TÜFE (TCMB sitesi). Büyüme reel; enflasyon muhasebesi (TMS 29, sanayide 2023/12'den beri) öncesindeki ve bankalardaki özsermaye kârlılığı reele çevrildi.

## Yöntem
- 2010-04'ten 2026-09'a her ay sonu (201 ay), her hisse için o gün BİLİNEN son bilanço: dönem sonu + 60 gün (3 ve 9 ay), + 75 gün (6 ay), + 100 gün (yıllık). Yasal son günlere göre temkinli; ileriye bakma yok.
- Kuralı sağlayan hisselerin 3, 6, 12 ay sonraki getirisi, aynı ay bilançosu olan tüm hisselerin eşit ağırlıklı ortalamasıyla kıyaslandı (fazla getiri). Enflasyon ve piyasa yönü çıkar.
- Her ay bir ölçüm (en az 5 hisse). Aylar örtüştüğü için Newey-West standart hatası, iki yönlü t testi; 11 kural × 3 ufuk = 33 test, Bonferroni eşiği p < 0,0015.
- "İşe yarıyor" için: eşik geçilmeli, aşırı uçlar (%1–%99) kırpılınca da geçilmeli ve iki yarı dönemde aynı yönde olmalı.
- Uyarı: yalnız bugün BIST 500'de olan şirketler (batanlar yok, hayatta kalan yanlılığı); sonuçlar iyimser olabilir.

## Sonuç
**Hiçbir kural şans eşiğini geçemedi.** En yakınlar: Greenblatt 3 ayda +%1,1 (p = 0,015), net borç/FAVÖK < 1 6 ayda +%1,6 (p = 0,032), Graham savunmacı 6 ayda +%2,9 (p = 0,033). Hepsinde ortalamayı birkaç dev yükseliş taşıyor: aşırı uçlar kırpılınca fark sıfıra yaklaşıyor ve kuralı sağlayan hisselerin yalnız %33–43'ü ortalamayı geçiyor. Buffett 12 ayda +%6,2 ile en büyük fark ama ayda ortalama 16 hisse ve p = 0,28.

Bu yüzden temel analiz kuralları uzun vade puanına **girmedi**; hisse detayında oranlar, kural durumu ve bu ölçülen sonuçlar bilgi olarak gösteriliyor. Kurallar her kapanışta arşivleniyor; canlı sonuçları aylar içinde Performans ekranında izleniyor (`src/temel_karne.py`). Yeni çeyrekler geldikçe backtest yeniden çalıştırılabilir (`python betikler/temel_testi.py --klasor bilanco`).

### 3 ay sonra

| Kural | Ay | Ort. hisse | Fazla getiri % | Kırpık % | Ortalamayı geçen % | p | 1. yarı % | 2. yarı % | Sonuç |
|---|---|---|---|---|---|---|---|---|---|
| Graham: F/K ≤ 15 ve F/K × PD/DD ≤ 22,5 | 198 | 92 | +0,50 | -0,22 | 41,4 | 0,284 | +0,99 | +0,01 | anlamsız |
| Graham savunmacı (+ cari oran ≥ 2) | 198 | 30 | +0,93 | -0,18 | 40,9 | 0,197 | +2,26 | -0,41 | anlamsız |
| Buffett: reel ROE 2 yıl ≥ %15, düşük borç | 157 | 17 | +1,37 | +0,29 | 40,1 | 0,263 | +3,61 | -0,84 | anlamsız |
| Lynch: PEG < 1 | 186 | 77 | +0,33 | -0,31 | 40,4 | 0,476 | -0,05 | +0,70 | anlamsız |
| Piotroski F ≥ 7/8 | 116 | 32 | +0,47 | -0,18 | 40,8 | 0,568 | +0,21 | +0,73 | anlamsız |
| Greenblatt sihirli formül (en iyi %20) | 198 | 52 | +1,12 | +0,45 | 42,2 | 0,015 | +1,70 | +0,55 | anlamsız |
| En düşük F/K %20 | 198 | 42 | +0,85 | +0,11 | 42,2 | 0,185 | +1,41 | +0,29 | anlamsız |
| En düşük PD/DD %20 | 198 | 55 | +0,06 | -0,42 | 38,8 | 0,920 | +0,82 | -0,71 | anlamsız |
| Net borç/FAVÖK < 1 | 198 | 140 | +0,55 | -0,18 | 40,0 | 0,051 | +0,61 | +0,49 | anlamsız |
| Reel net kâr büyümesi > %20 | 186 | 72 | +0,29 | -0,37 | 40,2 | 0,527 | -0,28 | +0,87 | anlamsız |
| Son 12 ayda zarar | 198 | 74 | -0,41 | -1,33 | 35,3 | 0,468 | -0,81 | -0,01 | anlamsız |

### 6 ay sonra

| Kural | Ay | Ort. hisse | Fazla getiri % | Kırpık % | Ortalamayı geçen % | p | 1. yarı % | 2. yarı % | Sonuç |
|---|---|---|---|---|---|---|---|---|---|
| Graham: F/K ≤ 15 ve F/K × PD/DD ≤ 22,5 | 195 | 92 | +0,50 | -0,61 | 39,8 | 0,609 | +1,67 | -0,65 | anlamsız |
| Graham savunmacı (+ cari oran ≥ 2) | 195 | 30 | +2,86 | +0,79 | 39,4 | 0,033 | +4,76 | +0,98 | anlamsız |
| Buffett: reel ROE 2 yıl ≥ %15, düşük borç | 154 | 17 | +3,77 | +1,71 | 40,8 | 0,148 | +8,94 | -1,40 | anlamsız |
| Lynch: PEG < 1 | 183 | 77 | -0,08 | -1,55 | 37,5 | 0,939 | -1,18 | +1,02 | anlamsız |
| Piotroski F ≥ 7/8 | 113 | 32 | -0,99 | -2,18 | 36,7 | 0,439 | +0,89 | -2,84 | anlamsız |
| Greenblatt sihirli formül (en iyi %20) | 195 | 52 | +2,00 | +0,50 | 40,2 | 0,072 | +3,38 | +0,63 | anlamsız |
| En düşük F/K %20 | 195 | 42 | +1,01 | -0,27 | 39,8 | 0,456 | +2,11 | -0,07 | anlamsız |
| En düşük PD/DD %20 | 195 | 55 | +0,07 | -0,86 | 37,6 | 0,962 | +2,32 | -2,16 | anlamsız |
| Net borç/FAVÖK < 1 | 195 | 138 | +1,55 | -0,07 | 38,6 | 0,032 | +1,55 | +1,54 | anlamsız |
| Reel net kâr büyümesi > %20 | 183 | 72 | -0,06 | -1,66 | 37,1 | 0,956 | -1,41 | +1,27 | anlamsız |
| Son 12 ayda zarar | 195 | 73 | -0,40 | -2,35 | 34,3 | 0,728 | -1,39 | +0,57 | anlamsız |

### 12 ay sonra

| Kural | Ay | Ort. hisse | Fazla getiri % | Kırpık % | Ortalamayı geçen % | p | 1. yarı % | 2. yarı % | Sonuç |
|---|---|---|---|---|---|---|---|---|---|
| Graham: F/K ≤ 15 ve F/K × PD/DD ≤ 22,5 | 189 | 91 | +0,16 | -1,33 | 38,7 | 0,949 | +3,09 | -2,74 | anlamsız |
| Graham savunmacı (+ cari oran ≥ 2) | 189 | 30 | +5,90 | +2,39 | 39,9 | 0,066 | +9,55 | +2,29 | anlamsız |
| Buffett: reel ROE 2 yıl ≥ %15, düşük borç | 148 | 16 | +6,22 | +4,33 | 41,0 | 0,278 | +9,23 | +3,21 | anlamsız |
| Lynch: PEG < 1 | 177 | 77 | -3,43 | -5,49 | 34,0 | 0,117 | -5,32 | -1,56 | anlamsız |
| Piotroski F ≥ 7/8 | 107 | 32 | +1,75 | -1,87 | 36,2 | 0,750 | +13,77 | -10,04 | anlamsız |
| Greenblatt sihirli formül (en iyi %20) | 189 | 51 | +4,14 | +1,61 | 39,3 | 0,128 | +7,80 | +0,53 | anlamsız |
| En düşük F/K %20 | 189 | 41 | +0,85 | -1,01 | 38,1 | 0,764 | +3,86 | -2,13 | anlamsız |
| En düşük PD/DD %20 | 189 | 54 | +1,82 | +0,04 | 37,9 | 0,527 | +5,12 | -1,44 | anlamsız |
| Net borç/FAVÖK < 1 | 189 | 135 | +3,42 | +0,28 | 37,8 | 0,174 | +2,99 | +3,85 | anlamsız |
| Reel net kâr büyümesi > %20 | 177 | 72 | -2,97 | -5,22 | 33,5 | 0,224 | -5,71 | -0,25 | anlamsız |
| Son 12 ayda zarar | 189 | 69 | +1,04 | -2,45 | 32,8 | 0,687 | -1,95 | +4,01 | anlamsız |
