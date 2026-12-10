# Beklenen % değişim – 20 BIST hissesinde geçmiş isabeti (2026-12-09)

Model: `src/tahmin/beklenen.py`, 14 teknik göstergeden Ridge regresyon. Walk-forward: 250 gün eğitim, 20 günde bir yeniden eğitim, son 2 yıl (502 işlem günü) değerlendirildi. Gerçek veri (yfinance), GitHub Actions'ta `python betikler/beklenen_backtest.py` ile çalıştırıldı; 20 hisse 11 saniye sürdü (BIST 100 için ~1 dakika).

Bir sayı ancak iki testi de geçerse "güvenilir" olur: yönü "hep çoğunluk yönünü söyle"den anlamlı sık tutmalı, ortalama hatası "değişmez" (%0) demekten anlamlı küçük olmalı. Bonferroni eşiği 0,05 / (20 × 8) = 0,000313.

| Ufuk | Güvenilir | Ort. yön doğruluğu | Hep çoğunluk yönü | Ort. hatası "değişmez"den küçük olan |
|---|---|---|---|---|
| 1 gün | 0 / 20 | %49,2 | %52,6 | 0 / 20 |
| 5 gün | 0 / 20 | %51,5 | %53,1 | 0 / 20 |

En iyi görünen THYAO 5 gün: yön %55,8 (çoğunluk %50,2), p = 0,14; anlamlı değil. Yirmi hissenin hiçbirinde modelin ortalama hatası "değişmez" demekten küçük çıkmadı; yani beklenen sayı, sıfır demekten daha kötü bir tahmin.

%80 aralık iyi ayarlı: 1 günde %75–82, 5 günde %71–86 tuttu; TUPRS (1 ve 5 gün) ve SISE (1 gün) aralığı biraz dar kaldı (güvenme işaretli).

**Sonuç:** Uygulama beklenen yüzdeyi Yavuz'un isteğiyle büyük yazıyor ama hemen altında kırmızı "Güvenilmez — yazı-turadan iyi değil" etiketi var. Bu sonuçla sayıya göre al-sat yapılmamalı; güvenilir olan tek şey %80 aralık (olası oynaklık).

Hisse listesi bugün işlem gören büyük hisseler (hayatta kalan yanlılığı): sonuçlar olsa olsa iyimser.

Bilgilendirme amaçlıdır, yatırım tavsiyesi değildir.
