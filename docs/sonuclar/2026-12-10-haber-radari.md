# Haberler ekranı sinyalleri – gerçek veri ölçümü (2026-12-10)

Veri: toplayıcı veritabanı (GitHub Actions önbelleği), 501 hisse (izlenenler + BIST 500),
~5 yıl günlük kapanış, son gün 10 Aralık 2026. Düzeltilmemiş bölünme şüphesi olan hisselerde
son sıçramadan önceki veri atıldı. Komut: `python -m src.radar --dosya bist500.txt`.

Sonuç ölçüsü: sinyal gününden sonraki 20 iş gününde kapanışın en az bir kez %10 yukarı / aşağı
gitmesi. Sıradan gün (bütün hisse-günleri): %10+ yükselen **%43,7**, %10+ düşen **%32,8**.
"Fazla": 20 günlük getirinin aynı gün bütün hisselerin ortalamasından farkı; t, aynı güne düşen
olaylar tek gözlem sayılarak (gün ortalamaları) hesaplandı.

| Sinyal | Olay | %10+ yükselen | %10+ düşen | Fazla | t | İlk / ikinci yarı | Sonuç |
|---|---:|---:|---:|---:|---:|---|---|
| Olağandışı hacimle yükseliş | 26.116 | 47,2 | 37,4 | -0,59 | -4,83 | -0,92 / -0,55 | Geçersiz (yükselişten sonra piyasanın gerisinde kalıyor) |
| 1 yıllık zirve kırılımı | 16.196 | 52,0 | 39,2 | +2,01 | 5,82 | +1,75 / +2,17 | **Geçerli** |
| Hacimli zirve kırılımı | 3.183 | 51,2 | 45,1 | +1,13 | 1,94 | +1,61 / +0,78 | Geçersiz (eşiğin hemen altında) |
| Hacimli sert yükseliş (%5+) | 17.678 | 50,1 | 40,4 | -0,19 | -1,29 | 0,00 / -0,54 | Geçersiz |
| Olağandışı hacimle düşüş | 10.944 | 41,1 | 43,8 | -2,75 | -11,09 | -3,39 / -2,18 | **Geçerli** (düşüş) |
| 1 yıllık dip kırılımı | 8.815 | 34,9 | 49,0 | -0,85 | -4,07 | -2,71 / -1,50 | **Geçerli** (düşüş) |
| Hacimli dip kırılımı | 544 | 38,4 | 55,9 | -0,65 | -2,97 | -6,05 / -1,23 | **Geçerli** (düşüş) |
| Hacimli sert düşüş (%5+) | 6.461 | 38,2 | 52,1 | -2,62 getiri / -4,16 fazla | -12,97 | -5,76 / -4,57 | **Geçerli** (düşüş) |

Önemli gözlemler:
- Yalnız "%10+ yükselme oranı" bakılsaydı bütün yükseliş sinyalleri geçerli görünürdü (ilk
  ölçüm böyleydi). Ama aynı sinyallerden sonra %10+ düşme oranı da yükseliyor: bunlar yön
  değil oynaklık sinyali. Bu yüzden ölçüt piyasaya göre fazla getiri istiyor.
- Yükseliş tarafında yalnız **1 yıllık zirve kırılımı** dayanıyor (+%2 fazla, iki yarıda da).
  Hacim patlamasıyla yükselen hisseler sonraki 20 günde piyasanın biraz gerisinde kalıyor.
- Düşüş tarafı daha güçlü: hacimli sert düşüşten sonra hisse 20 günde piyasadan ortalama
  ~%4 kötü gidiyor ve yarısından fazlası %10+ daha düşüyor.
- 10 Aralık için: 1 patlama adayı (ENERY, zirve kırılımı), 30 sert düşüş adayı.

Sınırlar: bugün işlem gören hisseler ölçüldü (borsadan çıkanlar yok, iyimser olabilir);
kurallar önceden sabitlendi (veriye göre ayarlanmadı) ama aynı dönemde ölçüldü; haberler
ölçülemedi (geçmiş haber arşivi yok), sıraya girmez.
