"""Mum formasyonu tanıma ve geçmiş başarı testleri (src/tahmin/mum.py)."""
import numpy as np
import pandas as pd
import pytest
from scipy.stats import binomtest

from src.tahmin.mum import FORMASYONLAR, formasyon_olaylari, formasyon_ozeti, formasyonlar


def mumlar(satirlar):
    """[(acilis, en_yuksek, en_dusuk, kapanis), ...] → OHLCV tablosu."""
    df = pd.DataFrame(satirlar, columns=["acilis", "en_yuksek", "en_dusuk", "kapanis"],
                      dtype=float)
    df["hacim"] = 1000.0
    df.index = pd.bdate_range("2026-01-05", periods=len(df))
    return df


def normal_mum(kapanis, yon):
    """Gövdesi 2, gölgeleri 0.5 olan sıradan bir mum. yon=+1 yükselen, -1 düşen."""
    acilis = kapanis - 2 * yon
    return (acilis, max(acilis, kapanis) + 0.5, min(acilis, kapanis) - 0.5, kapanis)


DUSUS = [normal_mum(120 - 3 * i, -1) for i in range(7)]   # 120 → 102
YUKSELIS = [normal_mum(100 + 3 * i, +1) for i in range(7)]  # 100 → 118


def son_gun(satirlar):
    f = formasyonlar(mumlar(satirlar)).iloc[-1]
    return {ad for ad in FORMASYONLAR if f[ad]}


# --- Tanıma -------------------------------------------------------------------

def test_formasyon_listesi():
    assert set(FORMASYONLAR) == {
        "doji", "cekic", "asili_adam", "ters_cekic", "kayan_yildiz", "yutan_boga", "yutan_ayi",
    }


def test_doji_govde_araligin_onda_birinden_kucuk():
    assert "doji" in son_gun(DUSUS + [(100, 103, 97, 100.2)])
    assert "doji" not in son_gun(DUSUS + [(100, 103, 97, 101.5)])


def test_cekic_dususten_sonra_uzun_alt_golge():
    # Gövde 1 (100→101), alt gölge 5, üst gölge 0.1
    assert son_gun(DUSUS + [(100, 101.1, 95, 101)]) == {"cekic"}


def test_ayni_mum_yukselisten_sonra_asili_adam():
    assert son_gun(YUKSELIS + [(118, 119.1, 113, 119)]) == {"asili_adam"}


def test_ters_cekic_ve_kayan_yildiz():
    # Gövde 1, üst gölge 5, alt gölge 0.1
    assert son_gun(DUSUS + [(100, 106, 99.9, 101)]) == {"ters_cekic"}
    assert son_gun(YUKSELIS + [(118, 124, 117.9, 119)]) == {"kayan_yildiz"}


def test_yutan_boga_onceki_dusen_govdeyi_yutar():
    satirlar = DUSUS[:-1] + [(105, 105.5, 101.5, 102), (101.5, 106.5, 101, 106)]
    assert son_gun(satirlar) == {"yutan_boga"}


def test_yutan_ayi_onceki_yukselen_govdeyi_yutar():
    satirlar = YUKSELIS[:-1] + [(115, 118.5, 114.5, 118), (118.5, 119, 113.5, 114)]
    assert son_gun(satirlar) == {"yutan_ayi"}


def test_sirdan_mumda_formasyon_yok():
    assert son_gun(DUSUS) == set()


def test_formasyonlar_gelecegi_gormez():
    rng = np.random.default_rng(1)
    k = 100 + np.cumsum(rng.normal(0, 1, 200))
    a = k + rng.normal(0, 0.5, 200)
    df = mumlar([(a[i], max(a[i], k[i]) + abs(rng.normal()), min(a[i], k[i]) - abs(rng.normal()),
                  k[i]) for i in range(200)])
    tam = formasyonlar(df)
    for kesim in (20, 100, 150):
        pd.testing.assert_frame_equal(formasyonlar(df.iloc[:kesim]), tam.iloc[:kesim])


# --- Olaylar ve özet ------------------------------------------------------------

def test_olaylar_ileri_getiri_ve_son_gunler_haric():
    satirlar = DUSUS + [(100, 101.1, 95, 101)] + [normal_mum(101 + i, +1) for i in range(1, 6)]
    olay = formasyon_olaylari(mumlar(satirlar), ufuk=5)
    cekic = olay[olay["formasyon"] == "cekic"].iloc[0]
    assert cekic["beklenen_yon"] == 1
    assert cekic["ileri_getiri"] == pytest.approx(106 / 101 - 1)
    # Ufku dolmayan son 5 günün olayları alınmaz.
    assert olay.index.max() <= mumlar(satirlar).index[-6]


def test_ozet_isabeti_baz_oranla_kiyaslar():
    # Çekiç 10 kez görülmüş, 8'inde 5 gün sonra fiyat yükselmiş.
    # Bütün günlerde yükseliş oranı %50.
    olaylar = pd.DataFrame({
        "formasyon": ["cekic"] * 10, "beklenen_yon": [1] * 10,
        "ileri_getiri": [0.02] * 8 + [-0.01] * 2,
    })
    tum_getiriler = pd.Series([0.01, -0.01] * 50)
    oz = formasyon_ozeti(olaylar, tum_getiriler)
    s = oz.loc["cekic"]
    assert s["olay"] == 10
    assert s["isabet"] == pytest.approx(80.0)
    assert s["baz_oran"] == pytest.approx(50.0)
    assert s["ort_getiri"] == pytest.approx((0.02 * 8 - 0.02) / 10 * 100)
    assert s["p_degeri"] == pytest.approx(binomtest(8, 10, 0.5, alternative="greater").pvalue)


def test_ozet_coklu_test_duzeltmesi_ve_az_olay():
    # p ≈ 0.055 > 0.05: işe yaramıyor sayılır. 5'ten az olayda "yetersiz örnek".
    olaylar = pd.DataFrame({
        "formasyon": ["cekic"] * 10 + ["doji"] * 3,
        "beklenen_yon": [1] * 10 + [0] * 3,
        "ileri_getiri": [0.02] * 8 + [-0.01] * 2 + [0.01, -0.01, 0.0],
    })
    oz = formasyon_ozeti(olaylar, pd.Series([0.01, -0.01] * 50))
    assert oz.loc["cekic", "sonuc"] == "İşe yaramıyor (fark rastlantı sınırında)"
    assert oz.loc["doji", "sonuc"] == "Yetersiz örnek"


# --- Denetim #10: çakışan olaylar bağımsız sayılmaz -------------------------------

def test_ayni_formasyon_ufuk_icinde_tekrar_ederse_bir_kez_sayilir():
    # Art arda doji günleri: 5 günlük ileri getiriler örtüşür, tek olay sayılmalı.
    doji = [(100, 101, 99, 100.02)] * 8
    df = mumlar(DUSUS + doji + [normal_mum(100 + i, +1) for i in range(1, 8)])
    olay = formasyon_olaylari(df, ufuk=5)
    d = olay[olay["formasyon"] == "doji"]
    konumlar = [df.index.get_loc(t) for t in d.index]
    assert all(b - a >= 5 for a, b in zip(konumlar, konumlar[1:]))


def test_ayni_gun_farkli_hisselerdeki_olay_tek_gozlem_sayilir():
    # Aynı gün 10 hissede çekiç: piyasa hareketi ortak, 10 bağımsız deneme değildir.
    gun = pd.bdate_range("2026-01-05", periods=3)
    olaylar = pd.DataFrame({
        "formasyon": ["cekic"] * 12, "beklenen_yon": [1] * 12,
        "ileri_getiri": [0.02] * 10 + [0.01, -0.01],
        "sembol": [f"H{i}" for i in range(10)] + ["A", "B"],
    }, index=[gun[0]] * 10 + [gun[1], gun[2]])
    oz = formasyon_ozeti(olaylar, pd.Series([0.01, -0.01] * 50))
    assert oz.loc["cekic", "olay"] == 3


def test_ozet_hic_olay_yokken_cokmez():
    bos = pd.DataFrame(columns=["formasyon", "beklenen_yon", "ileri_getiri"])
    oz = formasyon_ozeti(bos, pd.Series([0.01, -0.01] * 10))
    assert oz.empty
