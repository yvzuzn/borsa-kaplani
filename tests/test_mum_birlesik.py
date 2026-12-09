"""Birleşik mum analizi: formasyon + hacim + destek/direnç + trend + RSI/MACD."""
import numpy as np
import pandas as pd
import pytest

from src.tahmin.mum_birlesik import (
    KOMBINASYONLAR, baglamlar, birlesik_olaylar, iki_asamali_ozet, seyrelt,
)


def rastgele(n=400, tohum=4):
    rng = np.random.default_rng(tohum)
    k = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    o = k * np.exp(rng.normal(0, 0.01, n))
    return pd.DataFrame({
        "acilis": o, "en_yuksek": np.maximum(o, k) * 1.01, "en_dusuk": np.minimum(o, k) * 0.99,
        "kapanis": k, "hacim": rng.integers(1000, 2000, n).astype(float),
    }, index=pd.bdate_range("2023-01-02", periods=n))


def test_baglamlar_gelecegi_kullanmaz():
    df = rastgele()
    a = baglamlar(df)
    b = df.copy()
    b.iloc[300:] = b.iloc[300:] * 3
    pd.testing.assert_frame_equal(a.iloc[:300], baglamlar(b).iloc[:300])


def test_hacim_teyidi_onceki_20_gun_ortalamasinin_1_5_kati():
    df = rastgele(60)
    df["hacim"] = 1000.0
    df.iloc[-1, df.columns.get_loc("hacim")] = 1600.0
    b = baglamlar(df)
    assert bool(b["hacim"].iloc[-1]) is True
    assert bool(b["hacim"].iloc[-2]) is False


def test_destekte_onceki_20_gunun_dibine_yakin():
    df = rastgele(60)
    dip = df["en_dusuk"].iloc[-21:-1].min()
    df.iloc[-1, df.columns.get_loc("en_dusuk")] = dip * 1.01
    df.iloc[-1, df.columns.get_loc("acilis")] = max(df["acilis"].iloc[-1], dip * 1.01)
    assert bool(baglamlar(df)["destek"].iloc[-1]) is True
    df.iloc[-1, df.columns.get_loc("en_dusuk")] = dip * 1.10
    assert bool(baglamlar(df)["destek"].iloc[-1]) is False


def test_kombinasyon_listesi_yonlu_ve_tekil():
    adlar = [k.ad for k in KOMBINASYONLAR]
    assert len(adlar) == len(set(adlar))
    assert "cekic" in adlar and "cekic+hacim" in adlar and "cekic+hacim+destek" in adlar
    assert "yutan_ayi+direnc" in adlar
    assert all(k.yon in (1, -1) for k in KOMBINASYONLAR)
    # düşüş formasyonu destekle, yükseliş formasyonu dirençle eşleşmez
    assert "yutan_ayi+destek" not in adlar and "cekic+direnc" not in adlar


def test_seyrelt_ufuk_icindeki_tekrarlari_atar():
    gunler = pd.bdate_range("2025-01-01", periods=20)
    olay = pd.DataFrame({"kombinasyon": "cekic", "ileri_getiri": 0.01,
                         "beklenen_yon": 1, "sembol": "A"}, index=gunler[[0, 2, 6, 7, 12]])
    s = seyrelt(olay, ufuk=5)
    assert list(s.index) == [gunler[0], gunler[6], gunler[12]]


def test_birlesik_olaylar_sembol_ve_ileri_getiri_icerir():
    df = rastgele(600)
    o = birlesik_olaylar(df, "THYAO", ufuk=5)
    assert set(o.columns) >= {"kombinasyon", "beklenen_yon", "ileri_getiri", "sembol"}
    assert o["ileri_getiri"].notna().all()
    assert (o["sembol"] == "THYAO").all()


def _olaylar(isabet_kesif, isabet_dogrulama, n=200, ad="cekic+hacim"):
    rng = np.random.default_rng(0)
    gun = pd.bdate_range("2020-01-01", periods=2 * n * 6)[::6][: 2 * n]
    oran = np.r_[np.full(n, isabet_kesif), np.full(n, isabet_dogrulama)]
    getiri = np.where(rng.random(2 * n) < oran, 0.02, -0.02)
    return pd.DataFrame({"kombinasyon": ad, "beklenen_yon": 1, "ileri_getiri": getiri,
                         "sembol": "A"}, index=gun)


def _tum(index):
    return pd.Series(np.where(np.arange(len(index)) % 2, 0.01, -0.01), index=index)


def test_iki_asamada_da_tutarsa_ise_yariyor():
    o = _olaylar(0.75, 0.75)
    oz = iki_asamali_ozet(o, _tum(o.index), bolme=o.index[200])
    assert oz.loc["cekic+hacim", "sonuc"] == "İşe yarıyor"


def test_sadece_kesifte_tutarsa_dogrulamada_tutmadi():
    o = _olaylar(0.75, 0.45)
    oz = iki_asamali_ozet(o, _tum(o.index), bolme=o.index[200])
    assert oz.loc["cekic+hacim", "sonuc"] == "Doğrulamada tutmadı"


def test_rastgele_ise_yaramiyor():
    o = _olaylar(0.5, 0.5)
    oz = iki_asamali_ozet(o, _tum(o.index), bolme=o.index[200])
    assert oz.loc["cekic+hacim", "sonuc"].startswith("İşe yaramıyor")


def test_dogrulama_esigi_kesifi_gecen_sayisina_bolunur():
    a = _olaylar(0.75, 0.75, ad="cekic+hacim")
    b = _olaylar(0.75, 0.75, ad="cekic+rsi")
    o = pd.concat([a, b])
    oz = iki_asamali_ozet(o, _tum(a.index), bolme=a.index[200])
    assert oz.attrs["dogrulama_esigi"] == pytest.approx(0.05 / 2)
