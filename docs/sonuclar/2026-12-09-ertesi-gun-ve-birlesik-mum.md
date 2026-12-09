# Ertesi gün kartı ve birleşik mum analizi (2026-12-09)

Gerçek veri, Yavuz'un bilgisayarında (yfinance), son 5 yıl. Tarih: 10.12.2026 için.

## Ertesi gün %80 aralığı ve 1 günlük yön

Aralık: son 250 günün günlük getirilerinin %10–%90 dilimi. İsabet: son 500 işlem gününde her gün yalnız o güne kadarki veriyle kurulan aralığın tutma oranı (hedef %80).

| Hisse | Yarın aralığı | İsabet | 1 gün yön doğruluğu | p | Hüküm |
|---|---|---|---|---|---|
| THYAO | −%2,25 / +%2,14 | %79,8 | %48,0 | 0,83 | Yön güvenilmez |
| ASELS | −%3,64 / +%4,70 | %75,0 | %48,6 | 0,75 | Yön güvenilmez |
| GARAN | −%2,33 / +%2,69 | %82,0 | %50,2 | 0,48 | Yön güvenilmez |
| BIMAS | −%2,41 / +%2,96 | %80,4 | %50,6 | 0,41 | Yön güvenilmez |
| EREGL | −%2,75 / +%3,15 | %77,6 | %52,0 | 0,20 | Yön güvenilmez |

Aralık oynaklığı doğru ölçüyor (ASELS biraz dar kalıyor, %75). Yön tahmini yazı turadan ayırt edilemiyor.

## Birleşik mum (20 hisse, 5 gün sonrası)

Keşif: 09.12.2021–05.12.2024, doğrulama: sonrası. 32 kombinasyon, Bonferroni eşiği p < 0,00156.
Sonuç: işe yarayan 0, doğrulamada tutmadı 1. (Eski özetteki "yetersiz örnek 16, işe yaramıyor 31" sayıları toplamı 32'yi aştığı için tutarsızdı; doğru dağılım için test yeniden çalıştırılmalı.)

> **Denetim notu (2026-12-09):** Bu sonuçlar eski yöntemle alındı. Artık aynı hissede `ufuk` gün içinde tekrar eden olaylar seyreltiliyor, aynı gün birden çok hissedeki olay tek gözlem sayılıyor ve doğrulama eşiği de Bonferroni ile düzeltiliyor. Bu yüzden p değerleri büyüyebilir; "işe yarayan 0" sonucu değişmez ama tablo bilgisayarda `betikler/mum_birlesik_testi.py` ile yenilenmeli. Hisse listesi bugün işlem gören 20 büyük hisseden oluşuyor (hayatta kalan yanlılığı): sonuçlar iyimser olabilir.

| Kombinasyon | Keşif olay | İsabet / baz | p (keşif) | Doğrulama | Sonuç |
|---|---|---|---|---|---|
| Çekiç + yükselen trend | 75 | %74,7 / %57,1 | 0,0012 | 36 olay, %55,6 / %49,6, p 0,29 | Doğrulamada tutmadı |
| Çekiç + destek | 60 | %73,3 / %57,1 | 0,0069 | – | İşe yaramıyor |
| Çekiç | 118 | %66,1 / %57,1 | 0,029 | – | İşe yaramıyor |
| Ters çekiç + destek | 65 | %67,7 / %57,1 | 0,053 | 41 olay, %78,0, p 0,0002 | Keşifte geçemedi; izlenmeye değer, kanıt değil |

## LightGBM: fiyat özellikleri vs fiyat + mum özellikleri (son 2 yıl)

| Hisse | 1 gün | p | 5 gün | p |
|---|---|---|---|---|
| THYAO | %48,0 → %49,4 | 0,18 | %53,4 → %52,6 | 0,81 |
| ASELS | %48,6 → %48,0 | 0,72 | %57,0 → %56,4 | 0,81 |
| GARAN | %50,2 → %50,2 | 0,55 | %55,2 → %56,4 | 0,50 |
| BIMAS | %50,6 → %51,8 | 0,25 | %53,4 → %56,2 | 0,25 |
| EREGL | %52,0 → %51,2 | 0,77 | %47,2 → %49,2 | 0,36 |

Hiçbiri anlamlı değil. Mum özellikleri modele eklendi ama tahmini iyileştirmedi.

## F/K

yfinance THYAO için yalnız ~6 çeyreklik gelir tablosu veriyor (en eskisi 2025-06), güncel trailingPE bile boş. 5 yıllık geçmiş F/K ücretsiz yok → F/K backtest edilemez, yalnız güncel bilgi olarak gösterilebilir.
