"""Seans içi tahmin (src/seans_ici.py): Yavuz günlük al-sat yapıyor, ertesi gün tahmini her iş
günü 16.30'da hazır olmalı. Seans 18.00'de bittiği için tahmin o günün seans içi son fiyatıyla
(geçici gün mumu) yapılır; akşam kesin kapanışla yenilenir. Ağ yok."""
from datetime import date, datetime

import pandas as pd
import pytest

from src import seans_ici as si
from src.ayarlar import IST

BUGUN = date(2026, 12, 15)  # salı
SAAT_1530 = datetime(2026, 12, 15, 15, 30, tzinfo=IST)


def _ozet(zaman=SAAT_1530, **ek):
    return {"regularMarketPrice": 101.0, "regularMarketTime": int(zaman.timestamp()),
            "regularMarketOpen": 98.0, "regularMarketDayHigh": 102.0, "regularMarketDayLow": 97.5,
            "regularMarketVolume": 123456, **ek}


def _df(son=date(2026, 12, 14)):
    gunler = pd.bdate_range(end=son, periods=3).date
    return pd.DataFrame({"acilis": [1.0] * 3, "en_yuksek": [1.0] * 3, "en_dusuk": [1.0] * 3,
                         "kapanis": [1.0, 2.0, 3.0], "hacim": [10.0] * 3},
                        index=pd.Index(gunler, name="tarih"))


def test_bugunun_fiyat_ozetinden_gecici_gun_mumu():
    mumlar = si.seans_ici_mumlari(["THYAO.IS"], SAAT_1530, ozetci=lambda s: {"THYAO.IS": _ozet()})
    m = mumlar["THYAO.IS"]
    assert m["tarih"] == BUGUN
    assert m["satir"] == {"acilis": 98.0, "en_yuksek": 102.0, "en_dusuk": 97.5,
                          "kapanis": 101.0, "hacim": 123456}
    assert m["zaman"] == "2026-12-15T15:30:00+03:00"


def test_dunku_ya_da_eksik_ozet_kullanilmaz():
    dun = datetime(2026, 12, 14, 18, 5, tzinfo=IST)
    ozetler = {"ESKI.IS": _ozet(zaman=dun), "EKSIK.IS": {**_ozet(), "regularMarketPrice": None},
               "ACILISSIZ.IS": {k: v for k, v in _ozet().items() if k != "regularMarketOpen"}}
    assert si.seans_ici_mumlari(list(ozetler), SAAT_1530, ozetci=lambda s: ozetler) == {}


def test_getirici_gecici_mumu_yalniz_bellekte_ekler():
    mumlar = si.seans_ici_mumlari(["THYAO.IS"], SAAT_1530, ozetci=lambda s: {"THYAO.IS": _ozet()})
    getir = si.seans_ici_getirici(mumlar, lambda s: _df())
    df = getir("THYAO.IS")
    assert df.index[-1] == BUGUN and len(df) == 4
    assert df["kapanis"].iloc[-1] == 101.0
    assert list(df.columns) == ["acilis", "en_yuksek", "en_dusuk", "kapanis", "hacim"]
    # Fiyatı alınamayan hisse veritabanındaki kesin kapanışlarla kalır.
    assert len(getir("ASELS.IS")) == 3


def test_veritabaninda_bugun_zaten_varsa_eklemez():
    mumlar = si.seans_ici_mumlari(["THYAO.IS"], SAAT_1530, ozetci=lambda s: {"THYAO.IS": _ozet()})
    df = si.seans_ici_getirici(mumlar, lambda s: _df(son=BUGUN))("THYAO.IS")
    assert len(df) == 3 and df["kapanis"].iloc[-1] == 3.0


@pytest.mark.parametrize("saat,dk", [((15, 30), 40), ((16, 0), 10), ((16, 8), 30), ((17, 0), 30)])
def test_sure_16_10da_biter_gec_baslarsa_yarim_saat(saat, dk):
    # 16.10'da yeni hisse başlatılmaz → yayın ~16.15–16.20; geç başlayan çalışma 30 dk alır.
    simdi = datetime(2026, 12, 15, *saat, tzinfo=IST)
    assert si.tahmin_suresi_dk(simdi) == dk


@pytest.mark.parametrize("zaman,uygun", [
    (datetime(2026, 12, 15, 15, 30, tzinfo=IST), True),
    (datetime(2026, 12, 15, 9, 0, tzinfo=IST), False),     # seans açılmadan
    (datetime(2026, 12, 15, 18, 0, tzinfo=IST), False),    # seans bitti: akşam çalışması yapar
    (datetime(2026, 12, 19, 15, 30, tzinfo=IST), False),   # cumartesi
    (datetime(2027, 1, 1, 15, 30, tzinfo=IST), False),     # resmî tatil
])
def test_seans_ici_tahmin_yalniz_islem_gunu_seans_icinde(zaman, uygun):
    assert si.seans_acik_mi(zaman) is uygun
