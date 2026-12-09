"""Yön modeli için özellik ve hedef testleri (src/tahmin/ozellikler.py)."""
import numpy as np
import pandas as pd
import pytest

from src.tahmin.ozellikler import OZELLIKLER, hedef, ozellik_tablosu


def ohlcv(kapanislar, hacimler=None):
    k = np.asarray(kapanislar, dtype=float)
    h = np.asarray(hacimler if hacimler is not None else [1000.0] * len(k), dtype=float)
    return pd.DataFrame(
        {"acilis": k, "en_yuksek": k * 1.01, "en_dusuk": k * 0.99, "kapanis": k, "hacim": h},
        index=pd.bdate_range("2024-01-01", periods=len(k)),
    )


def rastgele(n=300, tohum=3):
    rng = np.random.default_rng(tohum)
    k = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    h = rng.integers(500, 5000, n)
    return ohlcv(k, h)


def test_ozellik_kolonlari_sabit_listede():
    X = ozellik_tablosu(rastgele())
    assert list(X.columns) == OZELLIKLER
    for ad in ["rsi14", "macd_hist_oran", "bb_konum", "sma20_uzaklik",
               "getiri_1", "getiri_5", "getiri_20", "hacim_degisim", "hacim_oran20"]:
        assert ad in OZELLIKLER


def test_getiri_ve_hacim_ozellikleri_elle():
    # Kapanış 100 → 110: 1 günlük getiri %10. Hacim 1000 → 1500: değişim %50.
    X = ozellik_tablosu(ohlcv([100] * 30 + [110], [1000] * 30 + [1500]))
    son = X.iloc[-1]
    assert son["getiri_1"] == pytest.approx(0.10)
    assert son["getiri_5"] == pytest.approx(0.10)
    assert son["hacim_degisim"] == pytest.approx(0.50)
    # Son 20 günün hacim ortalaması (19×1000 + 1500)/20 = 1025
    assert son["hacim_oran20"] == pytest.approx(1500 / 1025 - 1)


def test_ozellikler_yalnizca_gecmisten_hesaplanir():
    # t gününün özellikleri, t'den sonraki veri hiç yokken de aynı çıkmalı.
    df = rastgele(300)
    tam = ozellik_tablosu(df)
    for k in (60, 150, 250):
        kesik = ozellik_tablosu(df.iloc[:k])
        pd.testing.assert_frame_equal(kesik, tam.iloc[:k])


def test_hedef_bes_gun_sonra_yuksek_mi():
    df = ohlcv([10, 11, 9, 12, 8, 10, 12, 9])
    y = hedef(df, ufuk=5)
    # gün0: 10 → gün5: 10 (yüksek değil) = 0; gün1: 11 → 12 = 1; gün2: 9 → 9 = 0
    assert list(y.iloc[:3]) == [0.0, 1.0, 0.0]
    assert y.iloc[3:].isna().all()  # son 5 günün sonucu henüz belli değil


# --- Haber duygusu özellikleri ---------------------------------------------
from datetime import date as _date

from src.tahmin.ozellikler import DUYGU_OZELLIKLERI, duygu_ozelligi


def _fiyat_gunleri():
    return pd.Index([_date(2026, 12, d) for d in (7, 8, 9, 10, 11, 14)], name="tarih")


def _gunluk(satirlar):
    return pd.DataFrame(
        {"ortalama": [s[1] for s in satirlar], "adet": [s[2] for s in satirlar]},
        index=pd.Index([s[0] for s in satirlar], name="tarih"),
    )


def test_duygu_ozelligi_bildirimsiz_gunlerde_sifir():
    X = duygu_ozelligi(_fiyat_gunleri(), _gunluk([(_date(2026, 12, 9), 0.5, 2)]))
    assert list(X.columns) == DUYGU_OZELLIKLERI
    assert X.loc[_date(2026, 12, 8), "duygu_1"] == 0.0
    assert X.loc[_date(2026, 12, 9), "duygu_1"] == pytest.approx(0.5)
    assert X.loc[_date(2026, 12, 9), "bildirim_5"] == 2


def test_duygu_5_adet_agirlikli_ve_5_gunden_eskiyi_unutur():
    X = duygu_ozelligi(_fiyat_gunleri(), _gunluk([
        (_date(2026, 12, 7), 1.0, 1), (_date(2026, 12, 9), -0.5, 3)]))
    # 9 Aralık: son 5 gün = 7,8,9 → (1*1 + -0.5*3) / 4
    assert X.loc[_date(2026, 12, 9), "duygu_5"] == pytest.approx(-0.125)
    # 14 Aralık: son 5 işlem günü 8–14 → 7 Aralık düşer
    assert X.loc[_date(2026, 12, 14), "duygu_5"] == pytest.approx(-0.5)
    assert X.loc[_date(2026, 12, 14), "bildirim_5"] == 3


def test_tatile_denk_gelen_skor_sonraki_islem_gunune_kayar():
    # 12 Aralık fiyat tablosunda yok (ör. tatil) → 14 Aralık'a yazılır, öncesine asla
    X = duygu_ozelligi(_fiyat_gunleri(), _gunluk([(_date(2026, 12, 12), 0.4, 1)]))
    assert X.loc[_date(2026, 12, 11), "duygu_1"] == 0.0
    assert X.loc[_date(2026, 12, 14), "duygu_1"] == pytest.approx(0.4)


def test_ozellik_tablosu_duygu_verilince_kolon_ekler():
    df = rastgele()  # DatetimeIndex; günlük duygu tablosu date index'li
    gunluk = _gunluk([(df.index[-1].date(), 0.3, 1)])
    X = ozellik_tablosu(df, duygu=gunluk)
    assert list(X.columns) == OZELLIKLER + DUYGU_OZELLIKLERI
    assert X["duygu_1"].iloc[-1] == pytest.approx(0.3)
    assert X["duygu_1"].iloc[:-1].eq(0).all()
    assert list(ozellik_tablosu(df).columns) == OZELLIKLER


# --- Mum + bağlam özellikleri -------------------------------------------------
from src.tahmin.ozellikler import MUM_OZELLIKLERI, mum_ozelligi


def test_mum_ozellikleri_kolonlari_ve_gelecege_bakmama():
    df = rastgele(400)
    X = mum_ozelligi(df)
    assert list(X.columns) == MUM_OZELLIKLERI
    b = df.copy()
    b.iloc[350:] = b.iloc[350:] * 2
    pd.testing.assert_frame_equal(X.iloc[:350], mum_ozelligi(b).iloc[:350])


def test_mum_yonu_formasyonlarin_beklenen_yon_toplami():
    df = rastgele(400)
    X = mum_ozelligi(df)
    assert set(X["mum_yonu"].dropna().unique()) <= {-2, -1, 0, 1, 2}
    assert X["destek_uzaklik"].dropna().ge(-1).all()


def test_ozellik_tablosu_mum_secenegi():
    df = rastgele()
    X = ozellik_tablosu(df, mum=True)
    assert list(X.columns) == OZELLIKLER + MUM_OZELLIKLERI
