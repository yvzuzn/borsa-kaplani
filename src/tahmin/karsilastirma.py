"""Backtest sonuçlarını referans modelle dürüstçe karşılaştırır.

Bir modelin "referansı geçti" sayılması için iki şart var:
1. MAE'si referanstan düşük olmalı,
2. fark rastlantı olmamalı: aynı günlerdeki mutlak hataların farkı için
   Diebold–Mariano t istatistiği (HAC varyanslı) −1,96'dan küçük olmalı (~%95 güven;
   çoklu test düzeltmesinde eşik daha sıkı).
"""
import numpy as np
import pandas as pd
from scipy.stats import norm

from src.tahmin.backtest import metrikler

KRITIK_T = 1.96


def kritik_deger(esik: float = 0.05) -> float:
    """İki yönlü `esik` için normal kritik değer (0,05 → 1,96)."""
    return float(norm.ppf(1 - esik / 2))


def _t_istatistigi(fark: pd.Series, gecikme: int | None = None) -> float:
    """Günlük kayıp farkının ortalamasının t değeri (negatif = model daha iyi).

    Diebold–Mariano: varyans Newey–West (HAC) ile hesaplanır, çünkü hata farkları
    oynaklık kümelenmesi yüzünden birbirine bağımlıdır; bağımsız sayan klasik t
    farkı olduğundan anlamlı gösterir. Gecikme: n^(1/3). Küçük örnek için
    Harvey–Leybourne–Newbold düzeltmesi uygulanır.
    """
    x = fark.to_numpy(dtype=float)
    n = len(x)
    ortalama = x.mean()
    if n < 2 or np.allclose(x, x[0]):
        return 0.0 if ortalama == 0 else float(np.copysign(np.inf, ortalama))
    L = int(n ** (1 / 3)) if gecikme is None else gecikme
    m = x - ortalama
    varyans = m @ m / n
    for k in range(1, min(L, n - 1) + 1):
        varyans += 2 * (1 - k / (L + 1)) * (m[k:] @ m[:-k]) / n
    if varyans <= 0:
        varyans = m @ m / n
    t = ortalama / np.sqrt(varyans / n)
    hln = np.sqrt((n + 1 - 2 * (L + 1) + (L + 1) * L / n) / n) if n > 2 * (L + 1) else 1.0
    return float(t * hln)


def karsilastir(sonuclar: dict[str, pd.DataFrame], referans: str = "Referans",
                esik: float = 0.05) -> pd.DataFrame:
    """`{model adı: walk_forward sonucu}` → karşılaştırma tablosu (referans ilk satır).

    `esik`: çoklu test düzeltmesi yapılmış anlamlılık eşiği (varsayılan 0,05 → t < −1,96).
    """
    kritik = kritik_deger(esik)
    ref = sonuclar[referans]
    for ad, s in sonuclar.items():
        if not s.index.equals(ref.index):
            raise ValueError(
                f"'{ad}' referansla aynı günlerde test edilmemiş; karşılaştırma için "
                "bütün modeller aynı günler üzerinde çalıştırılmalı."
            )
    ref_hata = (ref["gercek"] - ref["tahmin"]).abs()
    ref_mae = ref_hata.mean()

    satirlar = {}
    for ad in [referans, *(a for a in sonuclar if a != referans)]:
        s = sonuclar[ad]
        m = metrikler(s)
        if ad == referans:
            sonuc = "Kıyas çizgisi"
        else:
            t = _t_istatistigi((s["gercek"] - s["tahmin"]).abs() - ref_hata)
            if m["mae"] >= ref_mae:
                sonuc = "Referansı geçemedi"
            elif t < -kritik:
                sonuc = "Referansı geçti"
            else:
                sonuc = "Referansı geçemedi (fark rastlantı sınırında)"
        satirlar[ad] = {
            "MAE (TL)": m["mae"],
            "MAPE (%)": m["mape"],
            "Yön doğruluğu (%)": m["yon_dogrulugu"],
            "%80 aralık isabeti (%)": m["aralik_isabeti"],
            "MAE farkı (%)": (m["mae"] / ref_mae - 1) * 100,
            "Sonuç": sonuc,
        }
    return pd.DataFrame(satirlar).T.astype({
        "MAE (TL)": float, "MAPE (%)": float, "Yön doğruluğu (%)": float,
        "%80 aralık isabeti (%)": float, "MAE farkı (%)": float,
    })
