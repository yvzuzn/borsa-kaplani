# Programın kendini geliştirmesi: gerçek veri ölçümü (2026-12-15)

Veri: Actions önbelleğindeki gerçek geçmiş (`data/ogrenme`, 449 hisse; `data/borsa.db` fiyatları).
Bütün sonuçlar walk-forward: her ay, yalnız o ay başında sonucu belli olan günlerle eğitilip o ay
tahmin edildi. Getiriler komisyonsuz.

## 1. Neden devreye girmiyordu?

11–15 Aralık her akşam düzeltme modeli "görmediği aylarda ana modelden isabetli çıkmadı".
Asıl sorun ana modelin kendisi: ihtimal skoru (Brier) yarın 0,2537, 5 gün 0,2614; her güne
"%50" demek 0,25. Ana modelin söylediği yüzde, gerçekleşenden çok uzak:

| Söylenen (yarın) | Tahmin | Gerçekte yükselen |
|---|---|---|
| %25–35 | 15.235 | %44 |
| %55–65 | 24.031 | %48 |
| %65–75 | 2.762 | %54 |
| %75+ | 224 | %58 |

Hisselerin yükselip düşmesinin büyük kısmını o günün piyasası belirliyor (aynı gün hep birlikte).

## 2. Kalibrasyon (devreye girdi)

Ana modelin yüzdesi, geçmişte o yüzdeyi söylediğinde gerçekten yükselme oranına çevrilir
(izotonik, aylık walk-forward).

| | Ana model | Kalibrasyon | Hep aynı oran | Düzeltme modeli |
|---|---|---|---|---|
| Yarın Brier | 0,2537 | **0,2487** | 0,2484 | 0,2538 |
| 5 gün Brier | 0,2614 | **0,2510** | 0,2490 | 0,2682 |

p < 0,0001, iki yarıda da. Dürüst sonuç: kalibrasyon yüzdeleri gerçeğe çeker ama "hep aynı oranı
söylemek"ten iyi değil; tek tek hisselerin yönü tahmin edilemiyor. Kalibre yüzdeler çoğunlukla
%41–57 (yarın), %46–53 (5 gün): etiket çoğunlukla "Sabit kalacak". Kararlı (≥55/≤45) isabet:
yarın %53 → %57 (4.080 tahmin), 5 gün %51 → %47 (6.727 tahmin; az sayıda ve tutmuyor).

## 3. Piyasadan iyi gidecekler (devreye girdi)

Soru değişti: "yükselir mi?" yerine "bugün diğerlerinden iyi gider mi?". Hedef, akşam görülen
tahminle ertesi sabah açılışta alıp vade sonunda kapanışta satmak (alınabilir getiri).

| Her gün modelin ilk 10'u | Yarın | 5 iş günü |
|---|---|---|
| Test günü | 446 | 442 |
| İlk 10 ortalama getiri | %0,55 | %1,42 |
| Bütün hisseler | %-0,16 | %-0,15 |
| Fark (p) | **%0,71** (p < 0,0001) | **%1,58** (p < 0,0001) |
| İki yarı | %0,47 / %0,95 | %0,85 / %2,30 |
| İlk 10'un medyanı geçme oranı | %63 | %61 |
| İlk 10'dan artıda biten | %53 | %56 |

Sağlamlık (deneme betiğiyle): en likit %20 hissede de fark yarın %0,43, 5 gün %1,15 (t > 4);
ertesi gün tavanla açılan (alınamayan) hisseler çıkarılınca değişmiyor. Kapanıştan kapanışa
getiriyle daha büyük çıkıyordu (%0,9) ama o kısmı gece boşluğunda kazanılıyor, alınamaz; bu yüzden
açılıştan ölçüldü. En çok baktığı: 1 yıllık zirveye uzaklık, oynaklık, son günün getirisi, hacim.

Uyarı: piyasa düşerse ilk 10 da düşebilir (artıda biten payı %53–56). Komisyon ve alış-satış
farkı düşülmedi. Canlı karne (`karne.json` `ufuklar[u].goreli`) her akşam gerçek sonuçla ölçer;
canlıda anlamlı kötüleşirse model kendini kapatır.
