# THYAO.IS – LightGBM 5 günlük yön tahmini (2026-12-09)

Soru: 5 iş günü sonra kapanış bugünden yüksek mi? Dönem 2024-12-03 – 2026-12-02, 502 tahmin.
Walk-forward: 250 gün eğitim, 20 günde bir yeniden eğitim, eğitimden son 5 satır atılır.

| Ölçü | Değer |
|---|---|
| Yön doğruluğu | %53,4 |
| Fiyatın yükseldiği günler | %50,2 |
| Hep aynı yönü söylemek | %50,2 |
| Bağımsız örnek (502 / 5) | 100 |
| p değeri (%50'ye karşı, tek yönlü) | 0,309 |

**Sonuç: %50'yi anlamlı şekilde GEÇEMEDİ.** %53,4 yazı turadan ayırt edilemiyor.

Özellik önemleri (gain, %): sma200_uzaklik 13,9 · macd_oran 11,9 · oynaklik_20 11,3 · sma50_uzaklik 6,9 · getiri_10 6,9 · macd_hist_oran 6,9 · hacim_oran20 6,8 · getiri_5 6,5 · getiri_20 6,4 · bb_konum 5,5 · rsi14 4,4 · getiri_1 4,3 · hacim_degisim 4,3 · sma20_uzaklik 4,2.
Önem, modelin neye baktığını gösterir; işe yaradığını göstermez.

2026-12-09 için model çıktısı %19 (yükseliş olasılığı) — model anlamlı olmadığından güvenilmez.

Bilgilendirme amaçlıdır, yatırım tavsiyesi değildir.
