"""Gösterilen aralık ve puanların geçmiş doğrulaması (src/tahmin/dogrulama.py). Ağ yok."""
import numpy as np
import pandas as pd
import pytest
from scipy.stats import binomtest

from src.tahmin import dogrulama as dg


def seri(getiriler, bas=100.0):
    k = bas * np.cumprod(np.r_[1.0, 1 + np.asarray(getiriler, dtype=float)])
    return pd.DataFrame({"kapanis": k}, index=pd.bdate_range("2020-01-01", periods=len(k)))


# --- Kapsama testi (Kupiec benzeri, iki yönlü binom) ---------------------------------

def test_kapsama_hukmu_hedefe_yakinsa_guvenilir():
    h = dg.kapsama_hukmu(isabetli=160, ornek=200, hedef=0.80)
    assert h["isabet"] == pytest.approx(80.0)
    assert h["p_degeri"] == pytest.approx(binomtest(160, 200, 0.8).pvalue)
    assert h["guvenilir"] is True


def test_kapsama_hukmu_belirgin_darsa_guvenilmez():
    # ASELS örneği: 500 günde %75 → %80'den anlamlı derecede düşük.
    h = dg.kapsama_hukmu(isabetli=375, ornek=500, hedef=0.80)
    assert h["guvenilir"] is False
    assert "dar" in h["neden"]


def test_kapsama_hukmu_az_ornekte_guvenilmez():
    h = dg.kapsama_hukmu(isabetli=12, ornek=15, hedef=0.80)
    assert h["guvenilir"] is False
    assert "yetersiz" in h["neden"]


# --- Çok günlük bant isabeti ----------------------------------------------------------

def test_bant_isabeti_her_ufuk_icin_ortusmeyen_ornek_kullanir():
    rng = np.random.default_rng(3)
    df = seri(rng.normal(0, 0.02, 1300))
    sonuc = dg.bant_isabeti(df, ufuklar=[1, 5, 20], pencere=250)
    assert [s["gun"] for s in sonuc] == [1, 5, 20]
    # Örtüşmeyen başlangıçlar: ufuk büyüdükçe örnek sayısı ~1/ufuk küçülür.
    assert sonuc[0]["ornek"] > sonuc[1]["ornek"] * 4
    assert sonuc[1]["ornek"] > sonuc[2]["ornek"] * 3
    for s in sonuc:
        assert 60 <= s["isabet"] <= 95


def test_bant_isabeti_gelecegi_kullanmaz():
    rng = np.random.default_rng(4)
    g = list(rng.normal(0, 0.02, 800))
    a = dg.bant_isabeti(seri(g), ufuklar=[5], pencere=250)[0]
    g2 = g[:-1] + [0.5]  # son gün dev sıçrama
    b = dg.bant_isabeti(seri(g2), ufuklar=[5], pencere=250)[0]
    assert abs(a["isabetli"] - b["isabetli"]) <= 1
    assert a["ornek"] == b["ornek"]


def test_bant_isabeti_sabit_artista_tam_tutar():
    df = seri([0.01] * 600)
    s = dg.bant_isabeti(df, ufuklar=[3], pencere=250)[0]
    assert s["isabet"] == pytest.approx(100.0)


# --- Kısa vade görünümünün geçmiş başarısı --------------------------------------------

def puanlayici_sabit(gorunumler):
    """Her başlangıç gününe sırayla verilen görünümü döndürür."""
    it = iter(gorunumler)
    return lambda df: next(it)


def test_gorunum_dogrulama_olumlu_gunlerde_yukselis_oranini_tabanla_kiyaslar():
    # Fiyat sırayla 10 gün çıkar, 10 gün iner. Puanlayıcı yükselişten hemen önce
    # "Olumlu" der → mükemmel sinyal.
    g = ([0.01] * 10 + [-0.01] * 10) * 60
    df = seri(g)
    def puanla(d):
        # Bir sonraki 10 gün çıkacaksa (son gün iniş dizisinin sonu) Olumlu.
        n = len(d) - 1
        return "Olumlu görünüm" if n % 20 == 0 else "Olumsuz görünüm" if n % 20 == 10 else "Nötr"
    s = dg.gorunum_dogrula(df, puanla, ufuk=10, baslangic=40)
    o = s["Olumlu görünüm"]
    assert o["isabet"] == pytest.approx(100.0)
    assert o["guvenilir"] is True
    u = s["Olumsuz görünüm"]
    assert u["isabet"] == pytest.approx(100.0)  # olumsuzda isabet = düşüş oranı


def test_gorunum_dogrulama_rastgele_puanda_guvenilmez():
    rng = np.random.default_rng(5)
    df = seri(rng.normal(0.0005, 0.02, 1300))
    secim = rng.choice(["Olumlu görünüm", "Olumsuz görünüm", "Nötr"], size=2000)
    sayac = iter(secim)
    s = dg.gorunum_dogrula(df, lambda d: next(sayac), ufuk=10, baslangic=60)
    assert s["Olumlu görünüm"]["guvenilir"] is False
    assert s["Olumsuz görünüm"]["guvenilir"] is False


def test_gorunum_dogrulama_puanlayiciya_yalniz_gecmisi_verir():
    df = seri(np.random.default_rng(6).normal(0, 0.02, 400))
    gorulen = []
    def puanla(d):
        gorulen.append(d.index[-1])
        return "Nötr"
    dg.gorunum_dogrula(df, puanla, ufuk=10, baslangic=60)
    # Her başlangıçtan sonra en az ufuk gün olmalı, adımlar örtüşmemeli.
    konumlar = [df.index.get_loc(t) for t in gorulen]
    assert all(b - a == 10 for a, b in zip(konumlar, konumlar[1:]))
    assert konumlar[-1] + 10 <= len(df) - 1


def test_gorunum_dogrulama_esik_disaridan():
    g = ([0.01] * 10 + [-0.01] * 10) * 60
    df = seri(g)
    puanla = lambda d: "Olumlu görünüm" if (len(d) - 1) % 20 == 0 else "Nötr"
    s = dg.gorunum_dogrula(df, puanla, ufuk=10, baslangic=40, esik=1e-30)
    assert s["Olumlu görünüm"]["guvenilir"] is False
    assert s["Olumlu görünüm"]["esik"] == 1e-30


def test_gorunum_dogrulama_her_grup_icin_yukselis_orani_notr_dahil():
    g = ([0.01] * 10 + [-0.01] * 10) * 60
    df = seri(g)
    def puanla(d):
        n = len(d) - 1
        return "Olumlu görünüm" if n % 20 == 0 else "Olumsuz görünüm" if n % 20 == 10 else "Nötr"
    s = dg.gorunum_dogrula(df, puanla, ufuk=10, baslangic=40)
    assert s["Olumlu görünüm"]["yukselis"] == pytest.approx(100.0)
    assert s["Olumsuz görünüm"]["yukselis"] == pytest.approx(0.0)
    assert "Nötr" in s and s["Nötr"]["ornek"] == 0 and s["Nötr"]["yukselis"] is None
