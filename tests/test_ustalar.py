"""Büyük yatırımcıların fiyat/hacim kuralları (src.tahmin.ustalar)."""
import numpy as np
import pandas as pd

from src.tahmin import ustalar as u


def tablo(kapanis, hacim=None, yayilim=0.01):
    k = np.asarray(kapanis, dtype=float)
    n = len(k)
    return pd.DataFrame({
        "acilis": k, "en_yuksek": k * (1 + yayilim), "en_dusuk": k * (1 - yayilim),
        "kapanis": k, "hacim": np.full(n, 1e6) if hacim is None else np.asarray(hacim, float),
    }, index=pd.Index(pd.bdate_range("2020-01-01", periods=n).date, name="tarih"))


def test_trend_sablonu_istikrarli_yukseliste_dogru_dususte_yanlis():
    yukari = tablo(100 * 1.003 ** np.arange(400))
    asagi = tablo(100 * 0.997 ** np.arange(400))
    assert u.trend_sablonu(yukari).iloc[-1]
    assert not u.trend_sablonu(asagi).iloc[-1]
    # 200 günlük ortalama yokken sinyal yok
    assert not u.trend_sablonu(yukari).iloc[100]


def test_zirve_kirilimi_hacim_ister():
    k = np.r_[np.full(300, 100.0), 110.0]
    h = np.r_[np.full(300, 1e6), 1e6]
    assert not u.zirve_kirilimi(tablo(k, h, yayilim=0)).iloc[-1]
    h[-1] = 1.5e6
    assert u.zirve_kirilimi(tablo(k, h, yayilim=0)).iloc[-1]
    # 52 haftanın en yükseği aşılmadıysa yok
    k2 = k.copy()
    k2[50] = 200
    assert not u.zirve_kirilimi(tablo(k2, h, yayilim=0)).iloc[-1]


def test_kanal_kirilimi_turtle():
    k = np.r_[np.full(60, 100.0), 101.0]
    t = tablo(k, yayilim=0)
    assert u.kanal_kirilimi(t, 20).iloc[-1]
    assert u.kanal_kirilimi(t, 55).iloc[-1]
    assert not u.kanal_kirilimi(t, 20).iloc[-2]


def test_darvas_dar_kutu_ve_hacim():
    rng = np.random.default_rng(1)
    kutu = 100 + rng.uniform(-3, 3, 40)
    k = np.r_[kutu, 106.0]
    h = np.r_[np.full(40, 1e6), 2e6]
    assert u.darvas_kirilimi(tablo(k, h, yayilim=0)).iloc[-1]
    # geniş aralık (kutu değil) → yok
    genis = np.r_[100 + rng.uniform(-20, 20, 40), 125.0]
    assert not u.darvas_kirilimi(tablo(genis, h, yayilim=0)).iloc[-1]
    # hacimsiz çıkış → yok
    assert not u.darvas_kirilimi(tablo(k, np.full(41, 1e6), yayilim=0)).iloc[-1]


def test_weinstein_ikinci_evre():
    assert u.weinstein_2_evre(tablo(100 * 1.002 ** np.arange(300))).iloc[-1]
    assert not u.weinstein_2_evre(tablo(100 * 0.998 ** np.arange(300))).iloc[-1]


def test_goreli_guc_puani_son_ceyregi_iki_kat_sayar():
    n = 300
    t = tablo(np.r_[np.full(n - 63, 100.0), np.full(63, 100.0) * 1.0])
    assert u.goreli_guc_puani(t).iloc[-1] == 0
    yukari = tablo(100 * 1.002 ** np.arange(n))
    p = u.goreli_guc_puani(yukari).iloc[-1]
    r = lambda g: 1.002 ** g - 1  # noqa: E731
    assert np.isclose(p, 0.4 * r(63) + 0.2 * r(126) + 0.2 * r(189) + 0.2 * r(252))
    assert np.isnan(u.goreli_guc_puani(yukari).iloc[100])


def test_yuzdelik_sira_gunluk_kesit():
    p = pd.DataFrame({"A": [1.0, 3.0], "B": [2.0, 2.0], "C": [3.0, np.nan]})
    s = u.yuzdelik_sira(p)
    assert s.loc[0, "C"] == 1.0 and s.loc[0, "A"] == 1 / 3
    assert s.loc[1, "A"] == 1.0 and np.isnan(s.loc[1, "C"])


def test_kurallar_hepsini_dondurur():
    d = u.kurallar(tablo(100 * 1.002 ** np.arange(300)))
    assert set(d.columns) == set(u.KURAL_ADLARI)
    assert d.dtypes.map(lambda x: x == bool).all()


def test_zarar_kes_getirisi():
    # giriş 100; 3. gün 91 (≤ %8 zarar) → orada çıkılır, sonraki yükseliş sayılmaz
    k = pd.Series([100, 95, 91, 120, 130.0])
    assert np.isclose(u.zarar_kesli_getiri(k, 0, 4, 0.08), -0.09)
    assert np.isclose(u.zarar_kesli_getiri(k, 0, 1, 0.08), -0.05)
    k2 = pd.Series([100, 99, 98, 120, 130.0])
    assert np.isclose(u.zarar_kesli_getiri(k2, 0, 4, 0.08), 0.30)
