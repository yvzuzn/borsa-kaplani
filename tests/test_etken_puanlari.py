"""Analiz özeti: her etkenin 10 üzerinden puanı ve ortalaması (src/tahmin/etken_puanlari.py)."""
import pytest

from src.tahmin import etken_puanlari as ep


def ornek_veri():
    return {
        "yon": {"ufuk": 5, "gerceklesen": 60.0, "gerceklesen_ornek": 40, "hukum": "Yön yazı turadan ayırt edilemiyor."},
        "ertesi_gun": {"yon": {"ufuk": 1, "gerceklesen": 45.0, "gerceklesen_ornek": 40, "hukum": "x"}},
        "beklenen": {"gunler": [
            {"ufuk": 1, "yuzde": 0.3, "ayni_yon_yukselis": 52.0, "ayni_yon_ornek": 250},
            {"ufuk": 5, "yuzde": -1.2, "ayni_yon_yukselis": 47.5, "ayni_yon_ornek": 200},
        ]},
        "sinyal": {"kisa_gorunum": "Nötr", "gerekceler": [
            {"vade": "kisa", "katki": 10, "metin": "RSI 28: aşırı satım"},
            {"vade": "kisa", "katki": -5, "metin": "MACD aşağı"},
            {"vade": "uzun", "katki": 20, "metin": "Fiyat 200 günlük ortalamanın üstünde"},
        ], "kisa_dogrulama": {"ufuk": 10, "Nötr": {"ornek": 30, "yukselis": 50.0}}},
        "mum": {"yorum": "Son mumda Çekiç oluştu.",
                "puan": {"puan": 5.3, "oran": 53.0, "ornek": 1200, "dayanak": "tüm günlerin %53'ü"}},
    }


def test_her_etken_yukselme_oraninin_onda_biri():
    a = ep.analiz_ozeti(ornek_veri())
    p = {e["ad"]: e for e in a["etkenler"]}
    assert p["Yön modeli (5 iş günü)"]["puan"] == pytest.approx(6.0)
    assert p["Yön modeli (ertesi gün)"]["puan"] == pytest.approx(4.5)
    assert p["Beklenen değişim modeli (5 iş günü)"]["puan"] == pytest.approx(4.75)
    assert p["Göstergeler (kısa vade, 10 iş günü)"]["puan"] == pytest.approx(5.0)
    assert p["Mum grafiği (5 iş günü)"]["puan"] == pytest.approx(5.3)
    for e in a["etkenler"]:
        assert e["dayanak"] and e["ornek"] > 0


def test_ortalama_ve_notu():
    a = ep.analiz_ozeti(ornek_veri())
    assert a["ortalama"] == pytest.approx((6.0 + 4.5 + 4.75 + 5.0 + 5.3) / 5)
    assert "10 ×" in a["ortalama_not"] and "Uzun vade" in a["ortalama_not"]


def test_dayanaklar_sayiyi_soyler():
    a = ep.analiz_ozeti(ornek_veri())
    yon = a["etkenler"][0]
    assert "40" in yon["dayanak"] and "%60" in yon["dayanak"]
    bek = next(e for e in a["etkenler"] if e["ad"].startswith("Beklenen"))
    assert "düşüş" in bek["dayanak"] and "200" in bek["dayanak"]


def test_nedenler_mum_grafigi_yorumu_ayri_baslik():
    a = ep.analiz_ozeti(ornek_veri())
    basliklar = [n["baslik"] for n in a["nedenler"]]
    assert "Mum grafiği yorumu" in basliklar
    mum = next(n for n in a["nedenler"] if n["baslik"] == "Mum grafiği yorumu")
    assert "Çekiç" in mum["metin"]
    gosterge = next(n for n in a["nedenler"] if n["baslik"] == "Göstergeler")
    assert "RSI 28" in gosterge["metin"]


def test_eksik_etken_atlanir_ortalama_kalanlardan():
    v = ornek_veri()
    v["ertesi_gun"] = None
    v["yon"]["gerceklesen"] = None
    v["mum"].pop("puan")
    a = ep.analiz_ozeti(v)
    assert len(a["etkenler"]) == 2
    assert a["ortalama"] == pytest.approx((4.75 + 5.0) / 2)


def test_hic_etken_yoksa_ortalama_yok():
    a = ep.analiz_ozeti({"yon": {}, "sinyal": {}, "mum": {}})
    assert a["etkenler"] == [] and a["ortalama"] is None
