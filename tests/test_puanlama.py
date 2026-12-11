"""Kural tabanlı kısa/uzun vade puanlaması (src/puanlama.py)."""
import re

import numpy as np
import pandas as pd
import pytest

from src.puanlama import (
    Gerekce, Sinyal, beklenen_aralik, gorunum, hisse_sinyali, kirp, kisa_vade_puanla,
    uzun_vade_puanla,
)


def tablo(kapanislar, hacimler=None):
    k = np.asarray(kapanislar, dtype=float)
    h = np.asarray(hacimler if hacimler is not None else [1e6] * len(k), dtype=float)
    return pd.DataFrame(
        {"acilis": k, "en_yuksek": k + 1, "en_dusuk": k - 1, "kapanis": k, "hacim": h},
        index=pd.bdate_range("2024-01-01", periods=len(k)),
    )


def _donus(yon):
    # 60 gün bir yöne, ardından 6 gün ters yöne yumuşak dönüş; son gün hacim 2 kat.
    # Yükselişte: MACD sinyalin üstüne geçer, fiyat SMA20'nin üstüne çıkar, hacim destekler.
    k = list(np.linspace(130, 100, 60)) + list(np.linspace(100.5, 103, 6))
    if yon < 0:
        k = [230 - x for x in k]
    return tablo(k, [1e6] * 65 + [2e6])


def yukselis():
    return _donus(+1)


def dusus():
    return _donus(-1)


def altin_kesisim():
    # 250 gün: önce düşüş sonra güçlü yükseliş → SMA50 > SMA200
    return tablo(list(np.linspace(150, 100, 150)) + list(np.linspace(100, 200, 150)))


AL_SAT = re.compile(r"\b(AL|SAT)\b")


# --- 5.1 Veri yapıları ve görünüm ----------------------------------------------

def test_gorunum_esikleri():
    assert gorunum(30) == "Olumlu görünüm"
    assert gorunum(29) == "Nötr"
    assert gorunum(-29) == "Nötr"
    assert gorunum(-30) == "Olumsuz görünüm"


def test_puan_kirpilir():
    assert kirp(150) == 100
    assert kirp(-150) == -100
    assert kirp(42) == 42


# --- 5.2 Kısa vade --------------------------------------------------------------

def test_kisa_vade_yukseliste_olumlu_ve_macd_gerekcesi():
    puan, gerekceler = kisa_vade_puanla(yukselis())
    assert puan >= 30
    assert any("MACD" in g.metin for g in gerekceler)
    assert all(g.vade == "kisa" for g in gerekceler)


def test_kisa_vade_duseste_olumsuz():
    puan, _ = kisa_vade_puanla(dusus())
    assert puan <= -30


def test_kisa_vade_30_gunluk_veride_hata_vermez_ve_yetersiz_veri_der():
    puan, gerekceler = kisa_vade_puanla(tablo(np.linspace(100, 110, 30)))
    assert -100 <= puan <= 100
    assert any("yetersiz veri" in g.metin for g in gerekceler)
    assert all(g.katki == 0 for g in gerekceler if "yetersiz veri" in g.metin)


def test_puan_gerekce_katkilarinin_toplami():
    puan, gerekceler = kisa_vade_puanla(yukselis())
    assert puan == kirp(sum(g.katki for g in gerekceler))


# --- 5.3 Uzun vade --------------------------------------------------------------

def test_uzun_vade_altin_kesisimde_olumlu():
    puan, gerekceler = uzun_vade_puanla(altin_kesisim(), temel=None)
    assert puan > 0
    assert any("50 günlük ortalama 200 günlüğün üstünde" in g.metin for g in gerekceler)


def test_uzun_vade_150_gunde_sma200_kurallari_yetersiz_veri():
    _, gerekceler = uzun_vade_puanla(tablo(np.linspace(100, 130, 150)), temel=None)
    sma200 = [g for g in gerekceler if "200" in g.metin]
    assert sma200 and all("yetersiz veri" in g.metin and g.katki == 0 for g in sma200)


def test_uzun_vade_temel_veri_yoksa_soyler():
    _, gerekceler = uzun_vade_puanla(altin_kesisim(), temel=None)
    assert any("Bilanço verisi yok" in g.metin for g in gerekceler)


TEMEL = {"donem": "2026/9", "oranlar": {"fk": 6.0, "pddd": 0.9, "roe_reel": 0.25, "nb_favok": 0.5,
                                        "banka": False},
         "kurallar": {"graham": True, "graham_savunmaci": False, "buffett": None, "lynch": True,
                      "piotroski": False, "greenblatt": True, "ucuz_fk": True, "ucuz_pddd": False,
                      "dusuk_borc": True, "kar_buyume": False, "zararda": False}}


def test_temel_kurallar_backtestte_tutmadigi_icin_puana_katilmaz():
    p0, _ = uzun_vade_puanla(altin_kesisim(), temel=None)
    p1, G = uzun_vade_puanla(altin_kesisim(), temel=TEMEL)
    assert p0 == p1
    m = _metinler(G)
    for parca in ("Bilanço (2026/9)", "F/K 6,0", "PD/DD 0,90", "%25,0", "Graham", "Lynch",
                  "sağlıyor", "sağlamıyor", "puana katılmaz", "2010–2026"):
        assert parca in m, (parca, m)


def test_tutan_temel_kural_puana_girer(monkeypatch):
    from src import puanlama as pu
    from src import temel as t
    monkeypatch.setitem(t.OLCULEN_TEMEL, "graham", {**t.OLCULEN_TEMEL["graham"], "sonuc": "işe yarıyor"})
    monkeypatch.setitem(pu.AGIRLIKLAR["uzun"], "temel_graham", 10)
    p0, _ = uzun_vade_puanla(altin_kesisim(), temel=None)
    p1, G = uzun_vade_puanla(altin_kesisim(), temel=TEMEL)
    assert p1 == min(100, p0 + 10)
    assert any(g.katki == 10 and "Graham" in g.metin for g in G)


# --- 5.4 Beklenen aralık ve sinyal ----------------------------------------------

def test_beklenen_aralik_kapanis_arti_eksi_atr_kok_gun():
    # Kapanış 100, ATR 2 (aralık hep 2, boşluk yok) → 100 ± 2·√5
    alt, ust = beklenen_aralik(tablo([100] * 30), gun=5)
    assert alt == pytest.approx(100 - 2 * 5 ** 0.5, abs=0.01)
    assert ust == pytest.approx(100 + 2 * 5 ** 0.5, abs=0.01)


def test_hisse_sinyali_tum_alanlar_dolu():
    s = hisse_sinyali("THYAO.IS", altin_kesisim(), temel=None)
    assert isinstance(s, Sinyal)
    assert s.sembol == "THYAO.IS"
    assert s.kisa_gorunum in ("Olumlu görünüm", "Nötr", "Olumsuz görünüm")
    assert s.uzun_gorunum in ("Olumlu görünüm", "Nötr", "Olumsuz görünüm")
    assert s.aralik_alt < s.aralik_ust
    assert {g.vade for g in s.gerekceler} == {"kisa", "uzun"}


def test_hicbir_gerekcede_al_sat_gecmez():
    for df in (yukselis(), dusus(), altin_kesisim(), tablo(np.linspace(100, 110, 30))):
        s = hisse_sinyali("X.IS", df, temel=TEMEL)
        for g in s.gerekceler:
            assert isinstance(g, Gerekce)
            assert not AL_SAT.search(g.metin), g.metin


# --- Denetim #25: daha önce hiç çalışmamış dallar -------------------------------------

def _metinler(G):
    return " | ".join(g.metin for g in G)


def test_rsi_asiri_satim_ve_asiri_alim_dallari():
    _, G = kisa_vade_puanla(tablo(np.linspace(200, 100, 60)))
    assert "aşırı satım" in _metinler(G)
    _, G = kisa_vade_puanla(tablo(np.linspace(100, 200, 60)))
    assert "aşırı alım" in _metinler(G)


def test_macd_sinyalin_altinda_ve_bollinger_ust_bant():
    # Hızlanan düşüş: MACD sinyal altında (kesişim yok)
    _, G = kisa_vade_puanla(tablo([200 - 0.02 * i * i for i in range(80)]))
    assert "MACD sinyal çizgisinin altında" in _metinler(G)
    # Düz seyir sonrası sert son gün yükselişi: üst banda yakın
    _, G = kisa_vade_puanla(tablo([100.0] * 25 + [100.5, 101, 100.2, 99.8, 100.4, 110]))
    assert "üst bandına yakın" in _metinler(G)


def test_yetersiz_veri_ve_hareketsiz_fiyat_dallari():
    _, G = kisa_vade_puanla(tablo([100.0] * 10))
    m = _metinler(G)
    assert "20 günlük ortalama: yetersiz veri" in m
    assert "Bollinger bandı: yetersiz veri" in m
    assert "Hacim: yetersiz veri" in m
    _, G = kisa_vade_puanla(tablo([100.0] * 40))
    assert "fiyat hareketsiz" in _metinler(G)


def test_zirveden_cok_uzak_dali():
    _, G = uzun_vade_puanla(tablo(list(np.linspace(100, 300, 150)) + list(np.linspace(300, 150, 120))), None)
    assert "zirvenin çok altında" in _metinler(G)


def test_beklenen_aralik_yetersiz_veride_nan():
    alt, ust = beklenen_aralik(tablo([100.0] * 5))
    assert np.isnan(alt) and np.isnan(ust)


# --- Büyük yatırımcı kuralları (src/tahmin/ustalar.py, BIST 500 backtest'inde işe yarayanlar) ---

def _usta(G, anahtar):
    return [g for g in G if anahtar in g.metin]


def test_oneil_zirve_kirilimi_kisa_vadeye_katki_ve_olculmus_sonuc():
    k = list(np.full(300, 100.0)) + [110.0]
    _, G = kisa_vade_puanla(tablo(k, [1e6] * 300 + [2e6]))
    g = _usta(G, "52 haftalık zirve")
    assert len(g) == 1 and g[0].katki > 0
    assert "52 haftalık zirve" in g[0].metin and "20 iş günü" in g[0].metin
    assert "%15" in g[0].metin  # zarar kes önerisi ve fiyatı
    assert "93,50 TL" in g[0].metin


def test_oneil_hacimsiz_kirilim_katki_yok():
    k = list(np.full(300, 100.0)) + [110.0]
    _, G = kisa_vade_puanla(tablo(k))
    g = _usta(G, "52 haftalık zirve")
    assert len(g) == 1 and g[0].katki == 0


def test_minervini_trend_sablonu_katkisi():
    _, G = kisa_vade_puanla(tablo(100 * 1.003 ** np.arange(400)))
    g = _usta(G, "trend şablonu")
    assert len(g) == 1 and g[0].katki > 0 and "5 iş günü" in g[0].metin
    _, G = kisa_vade_puanla(tablo(100 * 0.997 ** np.arange(400)))
    g = _usta(G, "trend şablonu")
    assert len(g) == 1 and g[0].katki == 0


def test_usta_kurallari_kisa_veride_yetersiz_veri():
    _, G = kisa_vade_puanla(tablo(np.linspace(100, 110, 30)))
    assert all("yetersiz veri" in g.metin for g in _usta(G, "O'Neil") + _usta(G, "Minervini"))


@pytest.mark.parametrize("ad", ["Darvas", "Turtle 20", "Turtle 55", "Weinstein", "Göreli güç"])
def test_ise_yaramayan_kurallar_bilgi_olarak_gorunur(ad):
    _, G = kisa_vade_puanla(tablo(100 * 1.003 ** np.arange(400)))
    g = _usta(G, ad)
    assert len(g) == 1 and g[0].katki == 0
    assert "puana katılmaz" in g[0].metin and "BIST 500" in g[0].metin


def test_ise_yaramayan_kural_sinyal_var_yok_yazar():
    # 55 günlük düz seyirden sonra kırılım: Turtle 20 ve 55 "bugün var"
    k = list(np.full(300, 100.0)) + [110.0]
    _, G = kisa_vade_puanla(tablo(k))
    assert "bugün var" in _usta(G, "Turtle 55")[0].metin
    _, G = kisa_vade_puanla(tablo(list(np.full(300, 100.0))))
    assert "bugün yok" in _usta(G, "Turtle 55")[0].metin
