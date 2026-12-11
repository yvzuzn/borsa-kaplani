"""Temel analiz oranları ve kuralları (src/temel.py), ağsız."""
import math
from datetime import date

import pandas as pd
import pytest

from src import temel as t


def _ceyrek(yil, ay, carpan=1.0, **ek):
    """Basit sanayi şirketi: her çeyrek satış 100, net 10, faaliyet 15, amortisman 5 (birikimli)."""
    c = {3: 1, 6: 2, 9: 3, 12: 4}[ay]
    d = {"toplam_varlik": 1000 * carpan, "donen_varlik": 400 * carpan, "nakit": 100 * carpan,
         "kv_fin_yatirim": 0.0, "kv_yukumluluk": 200 * carpan, "kv_borc": 150 * carpan,
         "uv_borc": 250 * carpan, "ozkaynak": 500 * carpan, "sermaye": 100.0,
         "satis": 100 * c * carpan, "brut_kar": 30 * c * carpan, "faaliyet_kari": 15 * c * carpan,
         "net_kar": 10 * c * carpan, "amortisman": 5 * c * carpan, "isletme_nakit": 12 * c * carpan,
         "yatirim_harcamasi": -4 * c * carpan}
    d.update(ek)
    return d


def _kayit(yillar=(2022, 2023), grup="XI_29", **ek):
    donemler = {f"{y}/{a}": _ceyrek(y, a) for y in yillar for a in (3, 6, 9, 12)}
    return {"sembol": "DENE", "grup": grup, "donemler": donemler, "fiyat": [], **ek}


def test_yayin_tarihi_temkinli_gecikme():
    assert t.yayin_tarihi("2024/3") == date(2024, 5, 30)    # 60 gün
    assert t.yayin_tarihi("2024/6") == date(2024, 9, 13)    # 75 gün
    assert t.yayin_tarihi("2024/12") == date(2025, 4, 10)   # 100 gün (yıllık, denetimli)


def test_son12_birikimliden():
    df = t.tablo(_kayit())
    s = t.son12(df, "net_kar")
    assert s["2023/12"] == 40          # yıllık = son 12 ay
    assert s["2023/6"] == 40           # 20 + 40 − 20
    assert math.isnan(s["2022/6"])     # bir önceki yılın yıllığı yok


def test_temel_oranlar():
    o = t.oranlar(_kayit(), pd_=400.0)
    assert o["donem"] == "2023/12"
    assert o["fk"] == pytest.approx(10.0)              # 400 / 40
    assert o["pddd"] == pytest.approx(0.8)             # 400 / 500
    assert o["roe"] == pytest.approx(0.08)             # 40 / 500
    assert o["net_borc"] == pytest.approx(300.0)       # 150 + 250 − 100
    assert o["nb_favok"] == pytest.approx(300 / 80)    # FAVÖK = 60 + 20
    assert o["net_marj"] == pytest.approx(0.10) and o["brut_marj"] == pytest.approx(0.30)
    assert o["cari_oran"] == pytest.approx(2.0)


def test_kesin_modda_acıklanmamis_donem_kullanilmaz():
    """Backtest: 2023/12 bilançosu 2024-04-10'dan önce bilinmiyor sayılır (ileriye bakma yok)."""
    o = t.oranlar(_kayit(), pd_=400.0, tarih=date(2024, 3, 1))
    assert o["donem"] == "2023/9"
    o = t.oranlar(_kayit(), pd_=400.0, tarih=date(2024, 4, 15))
    assert o["donem"] == "2023/12"


def test_zarar_edende_fk_yok():
    k = _kayit()
    for d in k["donemler"].values():
        d["net_kar"] = -abs(d["net_kar"])
    o = t.oranlar(k, pd_=400.0)
    assert o["fk"] is None and o["zarar"] is True


def test_reel_buyume_enflasyondan_arindirilir():
    k = _kayit()
    for d, v in k["donemler"].items():
        if d.startswith("2023"):
            for kalem in ("satis", "net_kar"):
                v[kalem] *= 1.5                       # nominal %50 büyüme
    tufe = {"2022-12": 100.0, "2023-12": 125.0}       # %25 enflasyon
    o = t.oranlar(k, pd_=400.0, tufe=tufe)
    assert o["satis_buyume"] == pytest.approx(1.5 / 1.25 - 1)   # reel %20
    assert o["kar_buyume"] == pytest.approx(1.5 / 1.25 - 1)
    assert o["peg"] == pytest.approx(o["fk"] / 20.0)


def test_enflasyon_muhasebesi_oncesi_roe_reele_cevrilir():
    tufe = {"2021-12": 100.0, "2022-12": 150.0}
    k = _kayit(yillar=(2021, 2022))
    for d in k["donemler"].values():
        d["net_kar"] *= 10                    # ROE nominal %80
    o = t.oranlar(k, pd_=4000.0, tufe=tufe)
    assert o["roe"] == pytest.approx(0.80)
    assert o["roe_reel"] == pytest.approx(1.8 / 1.5 - 1)        # %20
    # TMS 29 (2023/12 ve sonrası, sanayi): kâr zaten enflasyona göre düzeltilmiş
    k = _kayit(yillar=(2023, 2024))
    o = t.oranlar(k, pd_=400.0, tufe={"2023-12": 100.0, "2024-12": 150.0})
    assert o["roe_reel"] == pytest.approx(o["roe"])


def test_piotroski_iyilesen_sirket_yuksek():
    k = _kayit()
    for d, v in k["donemler"].items():
        if d.startswith("2023"):
            v.update(net_kar=v["net_kar"] * 1.5, brut_kar=v["brut_kar"] * 1.2,
                     satis=v["satis"] * 1.1, uv_borc=200.0, donen_varlik=450.0,
                     isletme_nakit=v["isletme_nakit"] * 2)
    o = t.oranlar(k, pd_=400.0)
    assert o["piotroski"] == 8 and o["piotroski_olcut"] == 8


def test_kurallar():
    o = {"fk": 10.0, "pddd": 2.0, "cari_oran": 2.5, "roe_reel": 0.2, "roe_reel_once": 0.18,
         "nb_favok": 0.5, "peg": 0.6, "kar_buyume": 0.3, "piotroski": 7, "piotroski_olcut": 8,
         "zarar": False, "banka": False}
    k = t.kurallar(o)
    assert k["graham"] is True             # 10 × 2 = 20 ≤ 22,5
    assert k["graham_savunmaci"] is True
    assert k["buffett"] is True and k["lynch"] is True and k["piotroski"] is True
    assert k["dusuk_borc"] is True and k["zararda"] is False
    k = t.kurallar({**o, "pddd": 3.0, "peg": None, "piotroski": None})
    assert k["graham"] is False and k["lynch"] is None and k["piotroski"] is None


def test_banka_borc_kurallari_uygulanmaz():
    o = {"fk": 5.0, "pddd": 1.0, "cari_oran": None, "roe_reel": 0.2, "roe_reel_once": 0.2,
         "nb_favok": None, "peg": None, "kar_buyume": None, "piotroski": None,
         "piotroski_olcut": 0, "zarar": False, "banka": True}
    k = t.kurallar(o)
    assert k["graham"] is True and k["dusuk_borc"] is None and k["graham_savunmaci"] is None
    assert k["buffett"] is True


def test_sirali_kurallar_kesitte_en_ucuz_yuzde20():
    kesit = pd.DataFrame({
        "fk": [3, 5, 8, 12, 20, None, 30, 40, 50, 60],
        "pddd": [0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, -1],
        "kazanc_getirisi": [0.3, 0.2, 0.1, 0.05, 0.02, None, 0.01, 0.0, -0.1, 0.25],
        "sermaye_getirisi": [0.4, 0.3, 0.1, 0.1, 0.05, None, 0.02, 0.01, -0.2, 0.35],
    }, index=list("ABCDEFGHIJ"))
    s = t.sirali_kurallar(kesit)
    assert list(s.index[s["ucuz_fk"] == True]) == ["A", "B"]          # noqa: E712
    assert list(s.index[s["ucuz_pddd"] == True]) == ["A", "B"]        # noqa: E712 (negatif özkaynak dışarıda)
    assert s.loc["F", "ucuz_fk"] is None or pd.isna(s.loc["F", "ucuz_fk"])
    assert list(s.index[s["greenblatt"] == True]) == ["A", "J"]       # noqa: E712


def test_eksik_ceyrekte_gelir_tablosu_bir_onceki_donemden():
    k = _kayit(yillar=(2022, 2023, 2024))
    del k["donemler"]["2023/9"]                 # 2024/9'un son 12 ayı hesaplanamaz
    k["donemler"] = {d: v for d, v in k["donemler"].items() if d <= "2024/9" or d.startswith("2024/1")}
    k["donemler"].pop("2024/12")
    o = t.oranlar(k, pd_=400.0)
    assert o["donem"] == "2024/9" and o["akis_donem"] == "2024/6"
    assert o["fk"] == pytest.approx(10.0)
