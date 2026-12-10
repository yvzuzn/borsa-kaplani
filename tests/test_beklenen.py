"""Beklenen yüzde değişim (src/tahmin/beklenen.py). Ağ yok."""
import numpy as np
import pandas as pd
import pytest

from src.tahmin import beklenen as bk


def ohlcv(getiriler, tohum=0):
    rng = np.random.default_rng(tohum)
    n = len(getiriler)
    k = 100 * np.cumprod(1 + np.asarray(getiriler))
    a = k * np.exp(rng.normal(0, 0.003, n))
    return pd.DataFrame({
        "acilis": a, "en_yuksek": np.maximum(a, k) * 1.005, "en_dusuk": np.minimum(a, k) * 0.995,
        "kapanis": k, "hacim": rng.integers(1e5, 1e6, n).astype(float),
    }, index=pd.bdate_range("2021-01-04", periods=n))


def rastgele_yuruyus(n=1100, tohum=1):
    return ohlcv(np.random.default_rng(tohum).normal(0, 0.02, n), tohum)


def ongorulebilir(n=1100, tohum=2, phi=0.5):
    """Bugünkü getiri yarınkini güçlü biçimde belirliyor: r_t = phi * r_{t-1} + e."""
    rng = np.random.default_rng(tohum)
    e = rng.normal(0, 0.015, n)
    r = np.zeros(n)
    for t in range(1, n):
        r[t] = phi * r[t - 1] + e[t]
    return ohlcv(r, tohum)


@pytest.fixture(scope="module")
def rw():
    return bk.beklenen_degisim(rastgele_yuruyus(), ufuk=1)


@pytest.fixture(scope="module")
def ar():
    return bk.beklenen_degisim(ongorulebilir(), ufuk=1)


def test_tahmin_edilemeyen_seride_guvenilmez_ve_yazi_tura_etiketi(rw):
    assert rw["guvenilir"] is False
    assert rw["etiket"] == "Güvenilmez — yazı-turadan iyi değil"
    assert rw["yon_dogrulugu"] < 60


def test_ongorulebilir_seride_guvenilir_ve_referanstan_iyi(ar):
    assert ar["guvenilir"] is True
    assert ar["etiket"] == "Geçmişte tuttu"
    assert ar["yon_dogrulugu"] > 60
    assert ar["mae"] < ar["mae_referans"]
    assert ar["yon_p"] < 0.05 and ar["mae_p"] < 0.05


def test_merkez_aralik_icinde_ve_fiyatlar_tutarli(rw):
    assert rw["alt_yuzde"] <= rw["yuzde"] <= rw["ust_yuzde"]
    son = rw["son_kapanis"]
    assert rw["fiyat"] == pytest.approx(son * (1 + rw["yuzde"] / 100))
    assert rw["alt"] == pytest.approx(son * (1 + rw["alt_yuzde"] / 100))
    assert rw["ust"] == pytest.approx(son * (1 + rw["ust_yuzde"] / 100))


def test_aralik_isabeti_seksene_yakin(rw):
    assert 70 <= rw["aralik_isabeti"] <= 90
    assert rw["aralik_ornek"] >= 100
    assert isinstance(rw["aralik_guvenilir"], bool)


def test_neden_metni_sayilari_soyler(rw):
    assert "yön" in rw["neden"] and "Ortalama hata" in rw["neden"]
    assert rw["ornek"] > 300  # son 2 yıl


def test_bes_gunluk_tarih_ve_ufuk():
    df = rastgele_yuruyus(900)
    b = bk.beklenen_degisim(df, ufuk=5)
    assert b["ufuk"] == 5
    from src.takvim import sonraki_is_gunleri
    assert b["tarih"] == sonraki_is_gunleri(df.index[-1], 5)[-1].isoformat()


def test_yetersiz_veride_none():
    assert bk.beklenen_degisim(rastgele_yuruyus(300), ufuk=1) is None


def test_walk_forward_gelecegi_gormez():
    df = rastgele_yuruyus(800)
    a = bk.walk_forward_getiri(df, ufuk=1)
    bozuk = df.copy()
    bozuk.iloc[-30:, :] = bozuk.iloc[-30:, :] * 3  # son 30 günü değiştir
    b = bk.walk_forward_getiri(bozuk, ufuk=1)
    ortak = a.index[a.index < df.index[-31 - 1]]
    pd.testing.assert_series_equal(a.loc[ortak, "tahmin"], b.loc[ortak, "tahmin"])


def test_walk_forward_gercek_ufuk_gun_sonraki_getiri():
    df = rastgele_yuruyus(700)
    s = bk.walk_forward_getiri(df, ufuk=5)
    k = df["kapanis"]
    t = s.index[10]
    i = df.index.get_loc(t)
    assert s.loc[t, "gercek"] == pytest.approx(k.iloc[i + 5] / k.iloc[i] - 1)
    assert s.index[-1] <= df.index[-6]  # sonucu belli olmayan günler yok


def test_ozet_bir_ve_bes_gun():
    o = bk.beklenen_ozeti(rastgele_yuruyus(900))
    assert [g["ufuk"] for g in o["gunler"]] == [1, 5]
    assert "Ridge" in o["model"]
    assert "yazı-tura" in o["aciklama"] or "referans" in o["aciklama"]


def test_kisa_ozet_izleme_icin():
    o = bk.beklenen_ozeti(rastgele_yuruyus(900))
    k = bk.kisa_ozet(o)
    assert set(k) == {"tarih", "yuzde", "guvenilir", "yon_dogrulugu", "yuzde_5", "guvenilir_5"}
    assert k["guvenilir"] is False
    assert bk.kisa_ozet(None) is None


def test_ayni_yonu_soyledigi_gunlerde_yukselis_orani(ar):
    d = ar
    assert 0 < d["ayni_yon_ornek"] <= d["ornek"]
    assert 0 <= d["ayni_yon_yukselis"] <= 100
    # öngörülebilir seride model yükseliş dediğinde çoğunlukla yükselir, düşüş dediğinde düşer
    if d["yuzde"] > 0:
        assert d["ayni_yon_yukselis"] > 50
    else:
        assert d["ayni_yon_yukselis"] < 50
