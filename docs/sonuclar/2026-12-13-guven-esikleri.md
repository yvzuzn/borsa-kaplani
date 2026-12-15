# Güven eşiğine göre isabet (2026-12-13)

Soru (Yavuz): tahmin tutturma oranı ne zaman %70'e çıkar? Model "çok eminim" dediğinde daha mı çok tutuyor?

Veri: GitHub Actions önbelleğindeki gerçek geçmiş (`data/ogrenme`, 448 hisse, 2025-02-06 – 2026-12-10,
462 işlem günü). Her günün ihtimali yalnız o gün sonucu belli olan önceki tahminlerden (walk-forward).
Aralık: gün kümeli %95 güven aralığı (aynı gün hisseler birlikte hareket eder). Hesap: `src/karne.py`
`gecmis_guven`, Performans ekranı → "Ne kadar emin olunca ne kadar tuttu?" → Geçmiş test.

## Yarın (1 gün) tahminleri — tüm tahminlerin %46,3'ü yükseldi

| Eşik | Yükselecek dediklerimiz | Düşecek dediklerimiz |
|---|---|---|
| ≥55 / ≤45 | %47,8 (46,0–49,6) · 41.413 | %54,7 (52,5–56,9) · 81.462 |
| ≥60 / ≤40 | %48,8 (47,1–50,6) · 16.522 | %54,6 (52,3–56,9) · 41.820 |
| ≥65 / ≤35 | %51,4 (49,5–53,4) · 5.420 | %55,7 (53,2–58,2) · 15.816 |
| ≥70 / ≤30 | %54,4 (51,8–57,1) · 1.598 | %57,1 (54,1–60,1) · 4.211 |
| ≥75 / ≤25 | %59,2 (54,8–63,7) · 444 | %57,7 (53,2–62,2) · 766 |
| ≥80 / ≤20 | %55,7 (44,4–67,0) · 79 | %64,6 (56,0–73,1) · 144 |

## 5 iş günü tahminleri — tüm tahminlerin %46,9'u yükseldi

| Eşik | Yükselecek dediklerimiz | Düşecek dediklerimiz |
|---|---|---|
| ≥55 / ≤45 | %47,4 · 60.915 | %53,5 · 75.348 |
| ≥65 / ≤35 | %49,5 · 19.082 | %52,9 · 25.972 |
| ≥70 / ≤30 | %50,6 · 8.963 | %53,4 · 12.641 |
| ≥75 / ≤25 | %53,3 (51,2–55,5) · 3.692 | %53,6 · 5.569 |
| ≥80 / ≤20 | %57,0 (54,2–59,9) · 1.427 | %52,5 · 2.097 |

## Sonuç

- Hiçbir eşikte yeterli örnekle %65 isabete ulaşılmadı; %70 hiç görülmedi.
- Eşik yükseldikçe isabet gerçekten artıyor (yarın "yükselecek": %48 → %59), yani ihtimal sırası anlamlı
  ama düzeyi abartılı: "%75 ihtimal" dediğimizde gerçekleşen ~%59.
- "Düşecek" tarafının %54–57'si büyük ölçüde dönemin düşüş ağırlığından (tahminlerin %54'ünde fiyat düşmüş).
- En iyi dilim yarın ≥75 (%59, yılda ~444 tahmin, ~1 tahmin/gün). ≤20 dilimi %65 ama 144 tahminle aralık %56–73.
- Canlı karnede 13 Aralık itibarıyla 1 günlük sonuç var (451 tahmin); isabet 10 gün dolunca gösterilecek.
