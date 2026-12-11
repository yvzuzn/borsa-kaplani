"""Hisse detayı ve puan için temel analiz verisi (src/temel_aktar.py), ağsız."""
import json

import pytest

from src import bilanco as b
from src import temel_aktar as ta
from tests.test_temel import _ceyrek


def _kayit(sembol, carpan=1.0, pd_=400.0, grup="XI_29"):
    donemler = {f"{y}/{a}": _ceyrek(y, a, carpan) for y in (2023, 2024) for a in (3, 6, 9, 12)}
    return {"sembol": sembol, "grup": grup, "donemler": donemler,
            "fiyat": [["2024-11-29", 9.0, pd_ * 0.9], ["2024-12-10", 10.0, pd_]]}


def test_tufe_kiyas_dosyasindan(tmp_path):
    (tmp_path / "kiyas.json").write_text(json.dumps({"seriler": {"TUFE": {"noktalar": [
        ["2024-11-30", 100.0], ["2024-12-31", 102.0]]}}}), encoding="utf-8")
    assert ta.tufe_oku(tmp_path) == {"2024-11": 100.0, "2024-12": 102.0}
    assert ta.tufe_oku(tmp_path / "yok") is None


def test_temel_verisi_oran_kural_ve_ceyrekler(tmp_path):
    for s, c in (("AAA", 1.0), ("BBB", 2.0), ("CCC", 0.5)):
        b.kaydet(tmp_path, _kayit(s, c))
    v = ta.temel_verisi(tmp_path)
    assert set(v) == {"AAA", "BBB", "CCC"}
    a = v["AAA"]
    assert a["donem"] == "2024/12" and a["pd_tarih"] == "2024-12-10"
    assert a["oranlar"]["fk"] == pytest.approx(10.0)
    assert a["kurallar"]["graham"] is True
    assert set(a["kurallar"]) >= {"graham", "buffett", "lynch", "piotroski", "greenblatt"}
    # son 8 çeyrek: çeyreklik satış ve net kâr (birikimliden), en yeni sonda
    assert [c["donem"] for c in a["ceyrekler"]][-2:] == ["2024/9", "2024/12"]
    assert a["ceyrekler"][-1]["satis"] == pytest.approx(100.0)
    assert a["ceyrekler"][-1]["net_kar"] == pytest.approx(10.0)
    assert len(a["ceyrekler"]) == 8


def test_fiyat_yoksa_piyasa_degerine_bagli_oran_yok(tmp_path):
    k = _kayit("AAA")
    k["fiyat"] = []
    b.kaydet(tmp_path, k)
    a = ta.temel_verisi(tmp_path)["AAA"]
    assert a["oranlar"]["fk"] is None and a["oranlar"]["roe"] == pytest.approx(0.08)


def test_bos_kayit_atlanir(tmp_path):
    b.kaydet(tmp_path, {"sembol": "BOS", "grup": None, "donemler": {}, "fiyat": []})
    assert ta.temel_verisi(tmp_path) == {}
    assert ta.temel_verisi(tmp_path / "yok") == {}
