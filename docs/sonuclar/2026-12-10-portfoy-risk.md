# Portföy risk araçlarının ölçümü (2026-12-10)

Betik: `betikler/risk_olcumu.py` (GitHub Actions'ta, Yahoo verisiyle). Çıktı: `web/src/risk_verisi.js`.
Dönem: 1 Ocak 2014 – 10 Aralık 2026, BIST 500 + izlenen hisseler (501 sembol; 497'sinde Yahoo sektörü var,
19'unda 60 günlük ölçüm için yeterli geçmiş yok).

**Kötü dönem düşüşü** = 60 iş günlük getirilerin en kötü %5'lik dilimi. Günlük |getiri| > %25 içeren
pencereler (bölünme / veri hatası) atlanır. Yalnız bugün listede olan hisseler var (hayatta kalan yanlılığı:
gerçek kayıplar biraz daha kötü olabilir).

| Sepet | Kötü dönem düşüşü |
|---|---|
| Tek hisse (501 hissenin medyanı) | −%29,8 |
| 5 hisse, hepsi aynı sektörden (300 rastgele sepet ortalaması) | −%20,4 |
| 5 hisse, 5 farklı sektörden (300 rastgele sepet ortalaması) | −%19,5 |
| Bütün hisseler eşit ağırlıklı | −%12,5 |

## Sonuçlar ve uygulamaya etkisi

- **Tek hisseye yüklenmek gerçekten riskli:** tek hissenin kötü dönemi 5 hisselik sepetin ~1,5 katı.
  Portföyde sınırı aşan hisse için uyarı, o hissenin kendi kötü dönem düşüşüyle ve portföye etkisiyle verilir.
- **Sektör ayrıca uyarılmıyor:** aynı sektörden 5 hisse ile farklı sektörlerden 5 hisse arasında fark ~1 puan.
  BIST'te hisseler büyük ölçüde birlikte hareket ediyor; Yahoo'nun 11 sektörlük ayrımı da kaba. Ölçülmeyen
  bir riski uyarı olarak göstermek yerine çıkarıldı.
- **Zarar-kes varsayılanı %15:** `2026-12-10-buyuk-yatirimcilar.md` zarar-kes tablosu (O'Neil kırılımında en kötü
  %5'lik 60 günlük kayıp −%34,4 → −%19,8, ortalama +16,6 → +15,5; %8 sinyallerin %56'sında tetiklenip ortalamayı
  +13,1'e düşürdü).
- **İşlem başı risk %1 ve tek hisse sınırı %25** ölçüm değil, kullanıcı tercihi; ekranda değiştirilebilir.
