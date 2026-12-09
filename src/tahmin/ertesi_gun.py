"""Ertesi işlem günü için %80 olasılıklı yüzde aralığı ve bu yöntemin geçmiş isabeti.

Aralık: son `pencere` günün 1 günlük yüzde değişimlerinin %10 ve %90 dilimleri.
İsabet: geçmişteki her gün için aralık yalnızca o günden ÖNCEKİ `pencere` günle
hesaplanır ve o günün gerçek değişimi aralığa düştü mü diye bakılır. İsabet %80'den
anlamlı derecede saparsa (iki yönlü binom) `guvenilir` False olur.
"""
import numpy as np
import pandas as pd

from src.tahmin.backtest import GUVEN
from src.tahmin.dogrulama import kapsama_hukmu
from src.takvim import sonraki_is_gunu


def ertesi_gun_araligi(df: pd.DataFrame, pencere: int = 250, test_gun: int = 500) -> dict | None:
    k = df["kapanis"].astype(float)
    r = (k / k.shift(1) - 1).to_numpy()[1:]
    if len(r) < pencere + 1:
        return None
    kuyruk = (1 - GUVEN) / 2
    alt_q, ust_q = np.quantile(r[-pencere:], [kuyruk, 1 - kuyruk])

    bas = max(pencere, len(r) - test_gun)
    icinde = []
    for i in range(bas, len(r)):
        q1, q2 = np.quantile(r[i - pencere:i], [kuyruk, 1 - kuyruk])
        icinde.append(q1 - 1e-12 <= r[i] <= q2 + 1e-12)  # kayan nokta payı

    son = float(k.iloc[-1])
    hukum = kapsama_hukmu(int(np.sum(icinde)), len(icinde))
    return {
        "tarih": sonraki_is_gunu(df.index[-1]).isoformat(),
        "alt_yuzde": float(alt_q * 100), "ust_yuzde": float(ust_q * 100),
        "alt": son * (1 + float(alt_q)), "ust": son * (1 + float(ust_q)),
        "isabet": float(np.mean(icinde) * 100), "gun_sayisi": len(icinde),
        **{k: hukum[k] for k in ("guvenilir", "neden")}, "p_degeri_kapsama": hukum["p_degeri"],
    }
