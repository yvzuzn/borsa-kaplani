"""Temel analiz kurallarının canlı karnesi (src/temel_karne.py), ağsız."""
import json
from datetime import date

import pandas as pd
import pytest

from src import temel_karne as tk


def tablo(kapanis, bas):
    tarihler = [t.date() for t in pd.bdate_range(start=bas, periods=len(kapanis))]
    return pd.DataFrame({"kapanis": [float(x) for x in kapanis]}, index=pd.Index(tarihler, name="tarih"))


TEMELLER = {"AAA": {"kurallar": {"graham": True, "buffett": False}},
            "BBB": {"kurallar": {"graham": False, "buffett": None}},
            "CCC": {"kurallar": {"graham": True, "buffett": True}}}


def test_arsiv_degismez_ve_okunur(tmp_path):
    assert tk.arsive_ekle(TEMELLER, tmp_path, date(2026, 12, 11)) is True
    yol = tmp_path / "temel" / "2026-12-11.json"
    k = json.loads(yol.read_text(encoding="utf-8"))
    assert k["hepsi"] == ["AAA", "BBB", "CCC"]
    assert k["kurallar"]["graham"] == ["AAA", "CCC"] and k["kurallar"]["buffett"] == ["CCC"]
    assert tk.arsive_ekle({"AAA": {"kurallar": {"graham": False}}}, tmp_path, date(2026, 12, 11)) is False
    assert tk.arsiv_oku(tmp_path)["2026-12-11"]["kurallar"]["graham"] == ["AAA", "CCC"]
    assert tk.arsive_ekle({}, tmp_path, date(2026, 12, 12)) is False


def test_karne_aylik_kohortlar_tum_hisselere_karsi():
    kayitlar = {
        "2026-12-01": {"hepsi": ["AAA", "BBB", "CCC"], "kurallar": {"graham": ["AAA", "CCC"], "buffett": ["CCC"]}},
        "2026-12-02": {"hepsi": ["AAA", "BBB", "CCC"], "kurallar": {"graham": ["AAA"], "buffett": []}},
        "2027-01-04": {"hepsi": ["AAA", "BBB", "CCC"], "kurallar": {"graham": ["BBB"], "buffett": []}},
    }
    bas = "2026-12-01"
    n = 40
    tablolar = {"AAA": tablo([100] * (n - 1) + [120], bas),     # +%20
                "BBB": tablo([100] * (n - 1) + [100], bas),     # %0
                "CCC": tablo([100] * (n - 1) + [90], bas)}      # −%10
    k = tk.karne(kayitlar, tablolar)
    g = next(r for r in k["kurallar"] if r["ad"] == "graham")
    assert [c["tarih"] for c in g["kohortlar"]] == ["2026-12-01", "2027-01-04"]   # her ayın ilk günü
    c = g["kohortlar"][0]
    assert c["hisse"] == 2
    assert c["getiri"] == pytest.approx(5.0)          # (20 − 10) / 2
    assert c["tum"] == pytest.approx(10 / 3)          # (20 + 0 − 10) / 3
    assert c["fark"] == pytest.approx(5.0 - 10 / 3)
    assert g["ort_fark"] == pytest.approx((c["fark"] + g["kohortlar"][1]["fark"]) / 2)
    b = next(r for r in k["kurallar"] if r["ad"] == "buffett")
    assert [c["hisse"] for c in b["kohortlar"]] == [1, 0]
    assert b["kohortlar"][1]["fark"] is None
    assert k["ilk_tarih"] == "2026-12-01" and k["son_fiyat"] == tablolar["AAA"].index[-1].isoformat()


def test_bos_arsiv():
    k = tk.karne({}, {})
    assert k["ilk_tarih"] is None and all(not r["kohortlar"] for r in k["kurallar"])
