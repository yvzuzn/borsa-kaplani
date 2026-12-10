"""betikler/ altındaki deney betiklerinin hesap fonksiyonları (denetim #24).

docs/sonuclar içindeki sayılar bu fonksiyonlardan çıkar; ağ olmadan sentetik veriyle
çalıştıkları ve beklenen biçimde sonuç döndürdükleri sınanır.
"""
import importlib.util
from pathlib import Path

import numpy as np
import pytest
import pandas as pd

KOK = Path(__file__).resolve().parents[1]


def betik(ad):
    spec = importlib.util.spec_from_file_location(f"betik_{ad}", KOK / "betikler" / f"{ad}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def ohlcv(n=800, tohum=3):
    rng = np.random.default_rng(tohum)
    k = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.02, n)))
    a = k * np.exp(rng.normal(0, 0.006, n))
    return pd.DataFrame({
        "acilis": a, "en_yuksek": np.maximum(a, k) * 1.012, "en_dusuk": np.minimum(a, k) * 0.988,
        "kapanis": k, "hacim": rng.integers(1e5, 1e6, n).astype(float),
    }, index=pd.Index(pd.bdate_range("2023-01-02", periods=n).date, name="tarih"))


def test_backtest_referans_sonuc_tablosu():
    t = betik("backtest_referans").sonuc_tablosu(ohlcv())
    assert not t.empty


def test_model_karsilastir_tablosu_ve_donemi(capsys):
    m = betik("model_karsilastir")
    m.MODELLER = {k: v for k, v in m.MODELLER.items() if "Prophet" not in k}  # hız için
    t = m.karsilastirma_yap(ohlcv())
    assert t.index[0] == "Referans"
    bas, son, gun = t.attrs["aralik"]
    assert gun > 100 and bas < son
    m.yazdir("THYAO", t)
    assert "yatırım tavsiyesi değildir" in capsys.readouterr().out


def test_yon_tahmini_raporu(capsys):
    m = betik("yon_tahmini")
    sonuc, d, onemler, olasilik, gun = m.yon_raporu(ohlcv())
    assert 0 <= olasilik <= 1
    assert {"dogruluk", "p_degeri", "anlamli"} <= set(d)
    m.yazdir("THYAO", sonuc, d, onemler, olasilik, gun)
    assert "çoğunluğa karşı" in capsys.readouterr().out


def test_mum_testi_raporu(capsys):
    m = betik("mum_testi")
    oz = m.mum_raporu({"A": ohlcv(tohum=1), "B": ohlcv(tohum=2)})
    assert list(oz.columns) == ["Olay", "İsabet (%)", "Herhangi bir gün (%)", "Ort. getiri (%)",
                                "p değeri", "Sonuç"]
    m.yazdir(oz, ["A", "B"])
    assert "hayatta kalan" in capsys.readouterr().out


def test_mum_birlesik_raporlari():
    m = betik("mum_birlesik_testi")
    oz, bolme, bas, son = m.kombinasyon_raporu({"A": ohlcv(tohum=1), "B": ohlcv(tohum=2)})
    assert bas < bolme < son
    assert "dogrulama_esigi" in oz.attrs
    k, onemler = m.lightgbm_kiyas(ohlcv(), ufuk=5)
    assert len(onemler) > 0


def test_haber_backtest_calistir():
    m = betik("haber_backtest")
    df = ohlcv()
    gunler = pd.to_datetime(pd.Index(df.index[::7]))
    gunluk = pd.DataFrame({"ortalama": np.linspace(-0.5, 0.5, len(gunler)), "adet": 1},
                          index=pd.Index(gunler.date, name="tarih"))
    s = m.calistir(df, gunluk)
    assert set(s) == {"Fiyat özellikleri", "Fiyat + haber duygusu"}


def test_duygu_modeli_dene_sinif_esigi():
    m = betik("duygu_modeli_dene")
    assert [m.sinif(x) for x in (-0.5, -0.1, 0.0, 0.19, 0.3)] == [-1, 0, 0, 0, 1]


def test_beklenen_backtest_satirlari():
    s = betik("beklenen_backtest").satirlar(ohlcv(), "DENEME", 0.05)
    assert [r["Ufuk"] for r in s] == [1, 5]
    assert all(r["Hüküm"] for r in s)


def test_ustalar_testi_tablosu_ve_raporu():
    m = betik("ustalar_testi")
    veriler = {f"H{i}": ohlcv(n=900, tohum=i) for i in range(40)}
    p = m.panel_kur(veriler)
    # fazla getiri her gün kesitte ~0 ortalamalı
    assert abs(p["fazla20"].mean(axis=1).dropna()).max() < 1e-12
    t = m.tablo(p)
    assert set(t["kural"]) == set(m.SINANAN) and set(t["ufuk"]) == set(m.UFUKLAR)
    assert t["sonuc"].isin(["İşe yarıyor", "İşe yaramıyor", "Ters çalışıyor"]).all()
    endeks = veriler["H0"]["kapanis"]
    mm = m.piyasa_yonu(p, endeks)
    z = [r for ad in m.SINANAN for r in m.zarar_kes_olcumu(p, ad)]
    assert z and all(r["ort"] >= -1 and r["kesilen"] <= 1 for r in z)
    assert {r["zarar_kes"] for r in z} == {"yok", *m.ZARAR_KESLER}
    metin = m.rapor(t, mm, z, len(veriler))
    assert "Minervini" in metin and "yatırım tavsiyesi değildir" in metin


def test_mum_tum_testi_istatistik_ve_tablo():
    m = betik("mum_tum_testi")
    veriler = {"AAA": ohlcv(tohum=1), "BBB": ohlcv(tohum=2)}
    ist = m.rapor(veriler)
    assert ist["hisse_sayisi"] == 2
    assert ist["tum_gun"] > 0
    tablo = m.markdown_tablo(ist)
    assert "| Formasyon |" in tablo and "Çekiç (Hammer)" in tablo


# --- Risk ölçümü (portföy risk araçlarının varsayılanları) ---

def test_risk_kotu_donem_getirisi_bozuk_pencereyi_atlar():
    m = betik("risk_olcumu")
    k = pd.Series(np.linspace(100, 70, 200))  # düzenli %30 düşüş
    p5 = m.kotu_donem_getirisi(k, gun=60, yuzdelik=0.05)
    assert -0.15 < p5 < -0.10
    bozuk = k.copy()
    bozuk.iloc[100:] = bozuk.iloc[100:] * 0.5  # bölünme benzeri tek günlük -%50
    assert m.kotu_donem_getirisi(bozuk, gun=60) == pytest.approx(p5, abs=0.02)


def test_risk_sepet_esit_agirlikli_gunluk_ortalama():
    m = betik("risk_olcumu")
    df = pd.DataFrame({"A": [100, 110, 121], "B": [100, 90, 81]}, dtype=float)
    s = m.sepet_kapanisi(df)
    assert list(s.round(6)) == [1.0, 1.0, 1.0]


def test_risk_sektor_turkce():
    m = betik("risk_olcumu")
    assert m.sektor_tr("Financial Services") == "Finans"
    assert m.sektor_tr(None) is None
    assert m.sektor_tr("Bilinmeyen Şey") == "Bilinmeyen Şey"


def test_risk_ayni_sektor_sepeti_daha_kotu():
    m = betik("risk_olcumu")
    rng = np.random.default_rng(1)
    n = 600
    ortak = {"X": rng.normal(0, 0.03, n), "Y": rng.normal(0, 0.03, n)}
    kol, sektor = {}, {}
    for i in range(10):
        sek = "X" if i < 5 else "Y"
        r = ortak[sek] + rng.normal(0, 0.005, n)
        kol[f"H{i}"] = 100 * np.exp(np.cumsum(r))
        sektor[f"H{i}"] = sek
    df = pd.DataFrame(kol)
    sonuc = m.sepet_karsilastir(df, sektor, adet=2, deneme=50, tohum=0)
    assert sonuc["ayni_sektor"] < sonuc["farkli_sektor"]


def test_risk_js_modulu():
    m = betik("risk_olcumu")
    js = m.js_modulu({"ozet": {"a": 1}, "hisseler": {"Ş": {"sektor": "Finans"}}})
    assert js.splitlines()[-1] == 'export const RISK_OLCUMU = {"ozet":{"a":1},"hisseler":{"Ş":{"sektor":"Finans"}}};'
