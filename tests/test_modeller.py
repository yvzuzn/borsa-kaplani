"""ARIMA ve Prophet modellerinin testleri (src/tahmin/modeller.py).

Gerçek kütüphaneler çalışır (mock yok); seriler sabit tohumla üretilir.
"""
import numpy as np
import pandas as pd
import pytest

from src.tahmin.backtest import Tahmin, metrikler, walk_forward
from src.tahmin.modeller import ArimaModel, ProphetModel


def tablo(kapanislar, baslangic="2025-01-01"):
    gunler = pd.bdate_range(baslangic, periods=len(kapanislar))
    return pd.DataFrame({"kapanis": [float(x) for x in kapanislar]}, index=gunler)


def rastgele_yuruyus(n, tohum=7, oynaklik=2.0):
    adimlar = np.random.default_rng(tohum).normal(0, oynaklik, n)
    return tablo(100 + np.cumsum(adimlar))


# --- ARIMA -------------------------------------------------------------------

def test_arima_tahmin_ve_araligi_dondurur():
    df = rastgele_yuruyus(250)
    model = ArimaModel()
    model.fit(df)
    t = model.predict(df)
    assert isinstance(t, Tahmin)
    assert t.alt < t.deger < t.ust


def test_arima_yeniden_egitilmeden_son_kapanisi_hesaba_katar():
    # Eğitimden sonra gelen günler predict'e verilince tahmin onlara göre kayar.
    df = rastgele_yuruyus(250)
    model = ArimaModel()
    model.fit(df)
    sicrama = pd.concat([df, tablo([df["kapanis"].iloc[-1] + 50], "2026-01-01")])
    t = model.predict(sicrama)
    assert abs(t.deger - sicrama["kapanis"].iloc[-1]) < 10


def test_arima_yuzde80_araligi_rastgele_yuruyuste_yaklasik_yuzde80_tutar():
    # 150 tahminde isabet %80 civarında olmalı (rastlantı payıyla 68–92).
    sonuc = walk_forward(rastgele_yuruyus(400), ArimaModel(), egitim_gun=250, adim=50)
    assert 68 <= metrikler(sonuc)["aralik_isabeti"] <= 92


# --- Prophet -----------------------------------------------------------------

def test_prophet_dogrusal_egilimi_bir_sonraki_is_gunune_tasir():
    # 100, 100.5, 101, ... → 250. iş günü 224.5, sonraki gün 225.0
    df = tablo(100 + 0.5 * np.arange(250))
    model = ProphetModel()
    model.fit(df)
    t = model.predict(df)
    assert isinstance(t, Tahmin)
    assert t.deger == pytest.approx(225.0, abs=0.5)
    assert t.alt <= t.deger <= t.ust


def test_prophet_gurultulu_seride_aralik_acilir():
    df = rastgele_yuruyus(250)
    model = ProphetModel()
    model.fit(df)
    t = model.predict(df)
    assert t.ust - t.alt > 1.0


def test_prophet_hafta_sonundan_sonra_pazartesiyi_tahmin_eder():
    # Cuma'da biten geçmiş → tahmin günü Pazartesi olmalı (hafta sonu atlanır).
    model = ProphetModel()
    df = tablo(100 + 0.5 * np.arange(250))
    model.fit(df)
    assert model.sonraki_gun(pd.Timestamp("2026-12-04")) == pd.Timestamp("2026-12-07")


# --- Ortak arayüz ------------------------------------------------------------

@pytest.mark.parametrize("model_sinifi", [ArimaModel, ProphetModel])
def test_modeller_walk_forward_ile_calisir(model_sinifi):
    sonuc = walk_forward(rastgele_yuruyus(270), model_sinifi(), egitim_gun=250, adim=10)
    assert len(sonuc) == 20
    assert not sonuc.isna().any().any()
    assert (sonuc["alt"] <= sonuc["ust"]).all()


def test_arima_cok_gunluk_ileri_tahmin_araligi_genisler():
    df = rastgele_yuruyus(250)
    model = ArimaModel()
    model.fit(df)
    yol = model.ileri(df, ufuk=20)
    assert len(yol) == 20
    assert all(isinstance(t, Tahmin) and t.alt < t.deger < t.ust for t in yol)
    assert (yol[-1].ust - yol[-1].alt) > (yol[0].ust - yol[0].alt)
    assert yol[0] == pytest.approx(model.predict(df))


def test_prophet_genel_rastgele_durumu_bozmaz_ve_tekrarlanabilir():
    """Denetim 28: np.random.seed(0) bütün programın rastgeleliğini sıfırlıyordu."""
    df = rastgele_yuruyus(250)
    np.random.seed(123)
    beklenen = np.random.random()
    np.random.seed(123)
    a, b = ProphetModel(), ProphetModel()
    a.fit(df)
    ta = a.predict(df)
    b.fit(df)
    tb = b.predict(df)
    assert np.random.random() == beklenen
    assert (ta.alt, ta.ust) == (tb.alt, tb.ust)


def test_prophet_resmi_tatili_atlar():
    # 2026-10-29 Perşembe Cumhuriyet Bayramı → 28 Ekim'den sonra 30 Ekim.
    assert ProphetModel.sonraki_gun(pd.Timestamp("2026-10-28")) == pd.Timestamp("2026-10-30")
