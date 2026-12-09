"""Ertesi gün %80 aralığı ve geçmiş isabeti (src/tahmin/ertesi_gun.py)."""
import numpy as np
import pandas as pd
import pytest

from src.tahmin.ertesi_gun import ertesi_gun_araligi


def seri(getiriler, bas=100.0):
    k = bas * np.cumprod(np.r_[1.0, 1 + np.asarray(getiriler, dtype=float)])
    return pd.DataFrame({"kapanis": k}, index=pd.bdate_range("2024-01-01", periods=len(k)))


def test_aralik_son_250_gunluk_getirilerin_yuzdeliklerinden():
    df = seri([0.01, -0.01] * 300)
    a = ertesi_gun_araligi(df)
    assert a["alt_yuzde"] == pytest.approx(-1.0)
    assert a["ust_yuzde"] == pytest.approx(1.0)
    son = df["kapanis"].iloc[-1]
    assert a["alt"] == pytest.approx(son * 0.99)
    assert a["ust"] == pytest.approx(son * 1.01)
    assert a["tarih"] == (df.index[-1] + pd.offsets.BDay(1)).date().isoformat()


def test_isabet_aralik_icinde_kalan_gunlerin_orani():
    a = ertesi_gun_araligi(seri([0.01, -0.01] * 400), test_gun=300)
    assert a["isabet"] == pytest.approx(100.0)
    assert a["gun_sayisi"] == 300


def test_isabet_rastgele_seride_yaklasik_yuzde_80():
    rng = np.random.default_rng(1)
    a = ertesi_gun_araligi(seri(rng.normal(0, 0.02, 1500)), test_gun=1000)
    assert 75 <= a["isabet"] <= 85


def test_isabet_gelecegi_kullanmaz():
    # Son günü büyük bir sıçramaya çevirmek, o güne kadarki bantları değiştirmemeli:
    # isabet yalnızca son günün kendi sonucu kadar değişebilir.
    g = list(np.random.default_rng(2).normal(0, 0.02, 700))
    a = ertesi_gun_araligi(seri(g), test_gun=400)
    g[-1] = 0.5
    b = ertesi_gun_araligi(seri(g), test_gun=400)
    assert abs(a["isabet"] - b["isabet"]) <= 100 / 400 + 1e-9


def test_yetersiz_veride_none():
    assert ertesi_gun_araligi(seri([0.01] * 100)) is None


def test_ertesi_gun_tarihi_resmi_tatili_atlar():
    g = list(np.random.default_rng(9).normal(0, 0.01, 400))
    k = 100 * np.cumprod(np.r_[1.0, 1 + np.asarray(g)])
    gunler = pd.bdate_range(end="2026-10-28", periods=len(k))
    a = ertesi_gun_araligi(pd.DataFrame({"kapanis": k}, index=gunler))
    assert a["tarih"] == "2026-10-30"  # 29 Ekim tatil


def test_kapsama_hukmu_aralikla_birlikte_doner():
    a = ertesi_gun_araligi(seri([0.01, -0.01] * 400), test_gun=300)
    assert a["guvenilir"] is False  # %100 tutuyor → olması gerekenden geniş
    assert "geniş" in a["neden"]
