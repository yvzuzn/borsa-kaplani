# THYAO.IS – model karşılaştırması (2026-12-09)

Dönem: 2024-12-10 – 2026-12-09, 502 işlem günü, 1 gün sonrası tahmini.
Walk-forward: 250 gün eğitim, 20 günde bir yeniden eğitim. Yavuz'un bilgisayarında çalıştırıldı (Python 3.15.3, 106 test geçti).

| Model | MAE (TL) | MAPE (%) | Yön doğruluğu (%) | %80 aralık isabeti (%) | MAE farkı (%) | Sonuç |
|---|---|---|---|---|---|---|
| Referans (yarın = bugün) | 4.37 | 1.47 | 1.39 | 78.69 | 0.00 | Kıyas çizgisi |
| ARIMA(1,1,1) | 4.38 | 1.47 | 51.00 | 84.66 | +0.02 | Referansı geçemedi |
| Prophet | 22.55 | 7.50 | 45.62 | 33.27 | +415.50 | Referansı geçemedi |

Hiçbir model referanstan iyi değil. Yükselen gün oranı %48,4.

## Referans model, çeyrek bazında

| Dönem | Gün | MAE (TL) | MAPE (%) | %80 aralık isabeti (%) | Yükselen gün (%) |
|---|---|---|---|---|---|
| 2024 Ç4 | 16 | 2.47 | 0.87 | 87.50 | 43.75 |
| 2025 Ç1 | 62 | 4.72 | 1.57 | 74.19 | 51.61 |
| 2025 Ç2 | 59 | 5.27 | 1.88 | 74.58 | 44.07 |
| 2025 Ç3 | 65 | 3.90 | 1.26 | 84.62 | 60.00 |
| 2025 Ç4 | 65 | 3.11 | 1.09 | 90.77 | 41.54 |
| 2026 Ç1 | 62 | 4.85 | 1.60 | 79.03 | 51.61 |
| 2026 Ç2 | 59 | 4.67 | 1.52 | 74.58 | 44.07 |
| 2026 Ç3 | 65 | 4.72 | 1.53 | 72.31 | 44.62 |
| 2026 Ç4 | 49 | 4.37 | 1.52 | 75.51 | 51.02 |
| TOPLAM | 502 | 4.37 | 1.47 | 78.69 | 48.41 |

Bilgilendirme amaçlıdır, yatırım tavsiyesi değildir.
