# Büyük yatırımcıların kuralları – BIST 500 backtest'i (2026-12-10)

Soru (Yavuz): "En büyük borsacıların kitaplarını oku, taktiklerine bak, önerilerde etkili olsun."
Kurallar: `src/tahmin/ustalar.py`. Hesap: `betikler/ustalar_testi.py` (GitHub Actions'ta gerçek Yahoo verisiyle; bulut ortamında Yahoo kapalı).

## Kısa sonuç

| Yatırımcı / kural | Sonuç | Uygulamada |
|---|---|---|
| **William O'Neil (CANSLIM): 52 haftalık zirveyi hacimle (≥ 1,4 kat) kırma** | **İşe yarıyor (20 iş günü):** ortalama hisseden %5,9 fazla (uçlar kırpılınca %3,7), iki dönemde de (+%5,6 / +%6,1) | Kısa vade puanına +20 |
| **Mark Minervini: trend şablonu** | **İşe yarıyor ama küçük (5 iş günü):** %0,22 fazla, iki dönemde de pozitif | Kısa vade puanına +5 |
| Minervini tam (şablon + göreli güç ≥ 70) | 5 günde işe yarıyor (%0,26); şablondan anlamlı farkı yok | Göreli güç tüm hisseleri gerektirdiği için şablon tek başına kullanıldı |
| O'Neil tam (zirve kırılımı + göreli güç ≥ 80) | Eşiğin hemen dışında (p = 0,0025); tek başına kırılımdan iyi değil | Eklenmedi |
| Kırılım son 5 gün içinde olduysa (günü kaçırınca almak) | İşe yaramıyor (uçlar kırpılınca p = 0,003) | Eklenmedi: sinyal yalnız kırılım günü |
| Turtle 55 günlük kırılım | Ertesi gün açılışta alınca anlamlılığı kayboldu (20 günde p = 0,0035, uçlar kırpılınca 0,014) | Eklenmedi |
| Turtle 20 günlük kırılım | İşe yaramıyor | – |
| Nicolas Darvas kutusu | İşe yaramıyor (ortalama ≈ 0) | – |
| Stan Weinstein 2. evre | İşe yaramıyor (aşırı uçlar kırpılınca etkisi yok) | – |
| Göreli güç (en iyi %20) tek başına | İşe yaramıyor | – |
| O'Neil piyasa yönü ("M"): BIST 100 200 günlük ortalamanın üstündeyken al | Fark tutarsız (Turtle kırılımları düşen piyasada daha iyi, Minervini yükselen piyasada); örnek az | Eklenmedi |
| O'Neil %8 zarar kes | BIST'te çok dar: sinyallerin %56'sında tetiklendi, ortalamayı ~3,4 puan düşürdü (medyan −%8) | – |
| **%15 zarar kes** | En kötü %5'lik 60 günlük kaybı −%34'ten −%20'ye indirdi, ortalamayı yalnız ~1,1 puan düşürdü | O'Neil sinyalinin yanında zarar kes fiyatı yazılır |
| Turtle 2N (2 × ATR) zarar kes | %8'e benzer: çok sık tetikleniyor, ortalamayı ~3 puan düşürüyor | – |
| Graham, Buffett, Lynch (F/K, PD/DD, borç, kâr büyümesi, PEG) | **Test edilemedi:** geçmiş tarihli BIST bilançosu ücretsiz kaynaklarda yok (Yahoo yalnız bugünkü oranları veriyor; bugünkü oranla geçmişi sınamak geleceğe bakmak olur) | Eklenmedi. Not: uzun vade puanındaki mevcut F/K ve PD/DD kuralı da aynı nedenle hiç test edilmedi |

**Önemli:** İşe yarayan kurallarda bile sinyallerin çoğu (%57) ortalama hisseden kötü gitti; ortalamayı birkaç büyük yükseliş taşıyor (her sinyalde "medyan" fazla getiri negatif). Bu, O'Neil ve Minervini'nin kitaplarında söylediğiyle aynı: kazananı bulmak için birçok küçük kayıp kabul edilir, bu yüzden zarar kes şarttır.

## Uygulamada işe yaramayanlar da görünür (Yavuz: "diğerlerini de es geçme")

Hisse detayındaki kısa vade gerekçelerinde Darvas, Turtle 20/55, Weinstein ve göreli güç için "bugün var/yok" ve yukarıdaki ölçülmüş sonuç yazılır; puana katılmaz. Uzun vade gerekçelerinde Graham (F/K, PD/DD, F/K × PD/DD ≤ 22,5), Buffett (özsermaye kârlılığı) ve Lynch (PEG; kâr büyümesi verisi yok) bugünkü değerleriyle yazılır; test edilemedikleri için puana katılmaz (önceki F/K ve PD/DD puan katkısı kaldırıldı; zaten veri hiç çekilmediği için hiç çalışmamıştı). Veri: Yahoo fiyat özeti (v7/finance/quote). Bilançosunu başka para biriminde raporlayan şirketlerde (ör. THYAO, USD) Yahoo'nun oranları yanlış (2026-12-10: THYAO PD/DD 18,6), gösterilmez. Piyasa yönü filtresi tüm hisseler için aynı olduğundan yalnız bu raporda.

## Yöntem

- 462 BIST 500 hissesi (Yahoo'da en az ~1,25 yıl verisi olanlar), 2014-11 – 2026-12.
- Sinyal akşam görülür, **ertesi gün açılışta** alınır; sinyal gününden h iş günü sonraki kapanışa kadar getiri.
- Fazla getiri = hisse getirisi − aynı gün tüm hisselerin ortalaması (TL enflasyonu ve piyasa yönü çıkar).
- Her gün sinyal verenlerin ortalaması; örtüşmesin diye yalnız her h. gün (bağımsız örnek); tek örneklem t testi.
- "İşe yarıyor": p < Bonferroni eşiği (0,05 / 30 test = 0,0017), aşırı uçlar (%1–%99) kırpılınca da p < eşik, ilk ve ikinci yarı dönemde (2014–2020 / 2020–2026) ortalama > 0.
- Günlük |getiri| > %25 olan pencereler atlandı (bölünme/veri hatası).
- Hayatta kalan yanlılığı: yalnız bugün BIST 500'de olan hisseler var (batanlar yok); sonuçlar iyimser olabilir.

## Tüm sonuçlar

Hisse sayısı: 462, Bonferroni eşiği: 0.0017.

| Kural | Ufuk (gün) | Olay | Bağımsız örnek | Fazla getiri (%) | Uçlar kırpık (%) | Medyan (%) | Fazla > 0 (%) | Her hisse fazla > 0 (%) | p | p (kırpık) | İlk yarı (%) | İkinci yarı (%) | Sonuç |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Minervini trend şablonu | 5 | 248030 | 616 | +0,22 | +0,20 | -0,67 | 44,9 | 42,8 | 0.0005 | 0.0003 | +0,09 | +0,34 | İşe yarıyor |
| Minervini trend şablonu | 20 | 247397 | 154 | +0,50 | +0,38 | -1,93 | 43,5 | 40,6 | 0.0337 | 0.0559 | +0,04 | +0,96 | İşe yaramıyor |
| Minervini trend şablonu | 60 | 245230 | 51 | +2,45 | +0,27 | -5,06 | 41,3 | 37,9 | 0.0589 | 0.3752 | +2,59 | +2,31 | İşe yaramıyor |
| O'Neil: 52 haftalık zirveyi hacimle kırma | 5 | 14408 | 516 | +0,61 | +0,71 | -0,98 | 45,1 | 42,8 | 0.0509 | 0.0064 | +0,55 | +0,67 | İşe yaramıyor |
| O'Neil: 52 haftalık zirveyi hacimle kırma | 20 | 14378 | 128 | +5,86 | +3,71 | -2,76 | 42,9 | 40,6 | 0.0010 | 0.0013 | +5,62 | +6,10 | İşe yarıyor |
| O'Neil: 52 haftalık zirveyi hacimle kırma | 60 | 14271 | 40 | +15,74 | +6,74 | -7,77 | 38,9 | 37,9 | 0.1025 | 0.0579 | +23,42 | +8,06 | İşe yaramıyor |
| Darvas kutusu kırılımı | 5 | 7432 | 404 | -0,02 | -0,12 | -0,85 | 41,3 | 42,8 | 0.5230 | 0.6949 | +0,20 | -0,23 | İşe yaramıyor |
| Darvas kutusu kırılımı | 20 | 7426 | 107 | +0,26 | +0,13 | -2,19 | 39,9 | 40,6 | 0.3951 | 0.4440 | +2,86 | -2,29 | İşe yaramıyor |
| Darvas kutusu kırılımı | 60 | 7412 | 36 | -1,23 | -1,21 | -4,67 | 38,6 | 37,9 | 0.6822 | 0.6852 | -1,65 | -0,82 | İşe yaramıyor |
| Turtle: 20 günlük zirve kırılımı | 5 | 66832 | 643 | -0,04 | -0,10 | -0,98 | 43,5 | 42,8 | 0.5999 | 0.7904 | -0,08 | +0,00 | İşe yaramıyor |
| Turtle: 20 günlük zirve kırılımı | 20 | 66633 | 162 | +1,91 | +0,74 | -2,56 | 41,7 | 40,6 | 0.0133 | 0.0950 | +1,26 | +2,56 | İşe yaramıyor |
| Turtle: 20 günlük zirve kırılımı | 60 | 66220 | 54 | +11,93 | +3,08 | -6,51 | 38,7 | 37,9 | 0.0989 | 0.1371 | +20,59 | +3,27 | İşe yaramıyor |
| Turtle: 55 günlük zirve kırılımı | 5 | 44242 | 620 | +0,56 | +0,41 | -0,80 | 45,3 | 42,8 | 0.0061 | 0.0062 | +0,62 | +0,50 | İşe yaramıyor |
| Turtle: 55 günlük zirve kırılımı | 20 | 44192 | 159 | +3,09 | +1,53 | -2,31 | 43,1 | 40,6 | 0.0035 | 0.0136 | +2,65 | +3,53 | İşe yaramıyor |
| Turtle: 55 günlük zirve kırılımı | 60 | 43931 | 53 | +10,36 | +2,52 | -6,57 | 39,4 | 37,9 | 0.1330 | 0.1873 | +4,52 | +15,98 | İşe yaramıyor |
| Weinstein 2. evre | 5 | 490034 | 626 | +0,09 | +0,06 | -0,74 | 43,6 | 42,8 | 0.0065 | 0.0360 | +0,06 | +0,13 | İşe yaramıyor |
| Weinstein 2. evre | 20 | 488786 | 156 | +0,34 | +0,06 | -2,23 | 41,8 | 40,6 | 0.0400 | 0.3390 | +0,08 | +0,59 | İşe yaramıyor |
| Weinstein 2. evre | 60 | 484987 | 52 | +0,35 | -0,67 | -5,52 | 39,5 | 37,9 | 0.2811 | 0.8465 | -0,20 | +0,91 | İşe yaramıyor |
| O'Neil/Minervini göreli güç (BIST'in en iyi %20'si) | 5 | 190422 | 609 | +0,11 | +0,09 | -0,66 | 45,5 | 42,8 | 0.0357 | 0.0494 | +0,09 | +0,14 | İşe yaramıyor |
| O'Neil/Minervini göreli güç (BIST'in en iyi %20'si) | 20 | 188565 | 152 | +0,55 | +0,18 | -2,17 | 43,3 | 40,6 | 0.0272 | 0.2101 | +0,60 | +0,49 | İşe yaramıyor |
| O'Neil/Minervini göreli güç (BIST'in en iyi %20'si) | 60 | 183661 | 50 | +1,60 | -0,18 | -6,27 | 40,2 | 37,9 | 0.1116 | 0.6001 | +2,66 | +0,54 | İşe yaramıyor |
| Minervini tam (trend şablonu + RS ≥ 70) | 5 | 155033 | 609 | +0,26 | +0,22 | -0,56 | 46,0 | 42,8 | 0.0002 | 0.0002 | +0,14 | +0,39 | İşe yarıyor |
| Minervini tam (trend şablonu + RS ≥ 70) | 20 | 154550 | 152 | +0,72 | +0,50 | -1,75 | 44,5 | 40,6 | 0.0116 | 0.0301 | +0,41 | +1,03 | İşe yaramıyor |
| Minervini tam (trend şablonu + RS ≥ 70) | 60 | 152857 | 50 | +3,22 | +0,53 | -4,80 | 42,3 | 37,9 | 0.0398 | 0.2871 | +4,57 | +1,87 | İşe yaramıyor |
| O'Neil tam (hacimli zirve kırılımı + RS ≥ 80) | 5 | 8629 | 499 | +0,59 | +0,83 | -0,62 | 47,2 | 42,8 | 0.0728 | 0.0049 | +0,40 | +0,79 | İşe yaramıyor |
| O'Neil tam (hacimli zirve kırılımı + RS ≥ 80) | 20 | 8602 | 123 | +5,64 | +3,52 | -2,37 | 44,5 | 40,6 | 0.0025 | 0.0043 | +5,62 | +5,67 | İşe yaramıyor |
| O'Neil tam (hacimli zirve kırılımı + RS ≥ 80) | 60 | 8532 | 39 | +16,77 | +7,21 | -7,96 | 40,0 | 37,9 | 0.0979 | 0.0715 | +28,40 | +5,72 | İşe yaramıyor |
| O'Neil: hacimli zirve kırılımı son 5 iş gününde | 5 | 49124 | 594 | +0,05 | +0,13 | -0,85 | 44,9 | 42,8 | 0.4091 | 0.1943 | -0,09 | +0,18 | İşe yaramıyor |
| O'Neil: hacimli zirve kırılımı son 5 iş gününde | 20 | 49009 | 149 | +3,61 | +2,08 | -2,52 | 43,1 | 40,6 | 0.0011 | 0.0029 | +3,30 | +3,92 | İşe yaramıyor |
| O'Neil: hacimli zirve kırılımı son 5 iş gününde | 60 | 48591 | 49 | +13,19 | +5,25 | -6,84 | 39,5 | 37,9 | 0.0943 | 0.0476 | +21,47 | +5,24 | İşe yaramıyor |

Dönem: 2014-11-05 – 2026-12-01; ikinci yarı 2020-10-14 itibarıyla.

### Piyasa yönü (O'Neil 'M'), 20 günlük HAM getiri (%)

| Kural | BIST 100 | Sinyal | Tüm hisseler | Örnek |
|---|---|---|---|---|
| Minervini trend şablonu | yükselişte | +4,37 | +3,36 | 111 |
| Minervini trend şablonu | düşüşte | +2,63 | +2,74 | 42 |
| O'Neil: 52 haftalık zirveyi hacimle kırma | yükselişte | +4,40 | +3,36 | 97 |
| O'Neil: 52 haftalık zirveyi hacimle kırma | düşüşte | +3,13 | +2,74 | 30 |
| Darvas kutusu kırılımı | yükselişte | +4,25 | +3,36 | 69 |
| Darvas kutusu kırılımı | düşüşte | +3,34 | +2,74 | 28 |
| Turtle: 20 günlük zirve kırılımı | yükselişte | +4,50 | +3,36 | 111 |
| Turtle: 20 günlük zirve kırılımı | düşüşte | +5,31 | +2,74 | 49 |
| Turtle: 55 günlük zirve kırılımı | yükselişte | +4,54 | +3,36 | 108 |
| Turtle: 55 günlük zirve kırılımı | düşüşte | +6,41 | +2,74 | 46 |
| Weinstein 2. evre | yükselişte | +3,57 | +3,36 | 112 |
| Weinstein 2. evre | düşüşte | +3,35 | +2,74 | 44 |
| O'Neil/Minervini göreli güç (BIST'in en iyi %20'si) | yükselişte | +3,89 | +3,36 | 109 |
| O'Neil/Minervini göreli güç (BIST'in en iyi %20'si) | düşüşte | +3,76 | +2,74 | 42 |
| Minervini tam (trend şablonu + RS ≥ 70) | yükselişte | +4,48 | +3,36 | 109 |
| Minervini tam (trend şablonu + RS ≥ 70) | düşüşte | +2,65 | +2,74 | 42 |
| O'Neil tam (hacimli zirve kırılımı + RS ≥ 80) | yükselişte | +3,14 | +3,36 | 94 |
| O'Neil tam (hacimli zirve kırılımı + RS ≥ 80) | düşüşte | +3,41 | +2,74 | 30 |
| O'Neil: hacimli zirve kırılımı son 5 iş gününde | yükselişte | +5,19 | +3,36 | 108 |
| O'Neil: hacimli zirve kırılımı son 5 iş gününde | düşüşte | +6,88 | +2,74 | 40 |

### Zarar kes kuralları (60 gün tutma, HAM getiri %)

| Kural | Zarar kes | Olay | Ortalama | Medyan | En kötü %5 | Zarar kesle çıkılan (%) |
|---|---|---|---|---|---|---|
| Minervini trend şablonu | yok | 16489 | +14,70 | +4,67 | -32,11 | 0,0 |
| Minervini trend şablonu | %8 (O'Neil) | 16489 | +11,39 | -8,24 | -13,21 | 55,0 |
| Minervini trend şablonu | %15 | 16489 | +13,17 | +0,91 | -19,56 | 35,2 |
| Minervini trend şablonu | 2N (Turtle, 2×ATR20) | 16489 | +11,64 | -6,06 | -17,19 | 54,7 |
| O'Neil: 52 haftalık zirveyi hacimle kırma | yok | 5635 | +16,57 | +5,95 | -34,37 | 0,0 |
| O'Neil: 52 haftalık zirveyi hacimle kırma | %8 (O'Neil) | 5635 | +13,13 | -8,29 | -13,91 | 55,9 |
| O'Neil: 52 haftalık zirveyi hacimle kırma | %15 | 5635 | +15,46 | +0,91 | -19,84 | 37,4 |
| O'Neil: 52 haftalık zirveyi hacimle kırma | 2N (Turtle, 2×ATR20) | 5635 | +13,15 | -6,51 | -15,68 | 57,0 |
| Darvas kutusu kırılımı | yok | 5455 | +10,10 | +3,38 | -22,10 | 0,0 |
| Darvas kutusu kırılımı | %8 (O'Neil) | 5455 | +7,98 | -2,89 | -11,58 | 45,7 |
| Darvas kutusu kırılımı | %15 | 5455 | +9,45 | +2,59 | -17,44 | 21,5 |
| Darvas kutusu kırılımı | 2N (Turtle, 2×ATR20) | 5455 | +6,66 | -4,47 | -9,43 | 62,1 |
| Turtle: 20 günlük zirve kırılımı | yok | 20267 | +14,32 | +4,31 | -30,12 | 0,0 |
| Turtle: 20 günlük zirve kırılımı | %8 (O'Neil) | 20267 | +11,38 | -8,13 | -12,72 | 53,0 |
| Turtle: 20 günlük zirve kırılımı | %15 | 20267 | +13,45 | +1,69 | -18,74 | 31,5 |
| Turtle: 20 günlük zirve kırılımı | 2N (Turtle, 2×ATR20) | 20267 | +11,05 | -5,56 | -14,42 | 58,5 |
| Turtle: 55 günlük zirve kırılımı | yok | 12904 | +15,33 | +4,96 | -31,56 | 0,0 |
| Turtle: 55 günlük zirve kırılımı | %8 (O'Neil) | 12904 | +12,27 | -8,18 | -13,07 | 54,1 |
| Turtle: 55 günlük zirve kırılımı | %15 | 12904 | +14,31 | +1,35 | -19,05 | 34,0 |
| Turtle: 55 günlük zirve kırılımı | 2N (Turtle, 2×ATR20) | 12904 | +12,03 | -5,85 | -14,88 | 58,2 |
| Weinstein 2. evre | yok | 27900 | +12,99 | +3,54 | -30,65 | 0,0 |
| Weinstein 2. evre | %8 (O'Neil) | 27900 | +9,80 | -8,20 | -13,04 | 54,8 |
| Weinstein 2. evre | %15 | 27900 | +11,38 | +0,18 | -19,27 | 34,5 |
| Weinstein 2. evre | 2N (Turtle, 2×ATR20) | 27900 | +10,00 | -5,78 | -17,20 | 54,4 |
| O'Neil/Minervini göreli güç (BIST'in en iyi %20'si) | yok | 12071 | +13,09 | +2,43 | -37,90 | 0,0 |
| O'Neil/Minervini göreli güç (BIST'in en iyi %20'si) | %8 (O'Neil) | 12071 | +10,60 | -8,42 | -13,73 | 59,5 |
| O'Neil/Minervini göreli güç (BIST'in en iyi %20'si) | %15 | 12071 | +12,21 | -2,24 | -20,02 | 40,0 |
| O'Neil/Minervini göreli güç (BIST'in en iyi %20'si) | 2N (Turtle, 2×ATR20) | 12071 | +10,79 | -7,20 | -18,98 | 56,2 |
| Minervini tam (trend şablonu + RS ≥ 70) | yok | 11114 | +14,42 | +3,96 | -35,77 | 0,0 |
| Minervini tam (trend şablonu + RS ≥ 70) | %8 (O'Neil) | 11114 | +11,47 | -8,33 | -13,44 | 57,5 |
| Minervini tam (trend şablonu + RS ≥ 70) | %15 | 11114 | +13,16 | -0,20 | -19,78 | 37,5 |
| Minervini tam (trend şablonu + RS ≥ 70) | 2N (Turtle, 2×ATR20) | 11114 | +11,68 | -6,61 | -18,03 | 55,7 |
| O'Neil tam (hacimli zirve kırılımı + RS ≥ 80) | yok | 3372 | +17,68 | +5,95 | -38,74 | 0,0 |
| O'Neil tam (hacimli zirve kırılımı + RS ≥ 80) | %8 (O'Neil) | 3372 | +13,65 | -8,43 | -14,62 | 58,9 |
| O'Neil tam (hacimli zirve kırılımı + RS ≥ 80) | %15 | 3372 | +16,31 | -0,89 | -20,33 | 40,8 |
| O'Neil tam (hacimli zirve kırılımı + RS ≥ 80) | 2N (Turtle, 2×ATR20) | 3372 | +13,95 | -7,49 | -16,44 | 58,7 |
| O'Neil: hacimli zirve kırılımı son 5 iş gününde | yok | 5994 | +16,49 | +5,81 | -34,43 | 0,0 |
| O'Neil: hacimli zirve kırılımı son 5 iş gününde | %8 (O'Neil) | 5994 | +13,19 | -8,28 | -13,94 | 55,7 |
| O'Neil: hacimli zirve kırılımı son 5 iş gününde | %15 | 5994 | +15,45 | +0,94 | -19,97 | 37,3 |
| O'Neil: hacimli zirve kırılımı son 5 iş gününde | 2N (Turtle, 2×ATR20) | 5994 | +13,28 | -6,47 | -15,87 | 56,5 |

Bilgilendirme amaçlıdır, yatırım tavsiyesi değildir.
