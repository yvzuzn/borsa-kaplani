"""Yayın kontrolü (src/yayin_kontrol.py): çöken bir çalıştırma iyi siteyi boş siteyle değiştirmesin
(denetim 2 #2)."""
import json
from datetime import datetime, timedelta

from src import yayin_kontrol
from src.ayarlar import IST

SIMDI = datetime(2026, 12, 9, 18, 50, tzinfo=IST)


def hazirla(klasor, meta_zaman=SIMDI, ozet={"THYAO": {"tarih": "2026-12-09", "fiyat": 300}}):
    klasor.mkdir(parents=True, exist_ok=True)
    if meta_zaman is not None:
        (klasor / "meta.json").write_text(json.dumps(
            {"zaman": meta_zaman.isoformat(timespec="seconds"), "tur": "kapanis",
             "adimlar": {"fiyat": 0}}), encoding="utf-8")
    if ozet is not None:
        (klasor / "ozet.json").write_text(json.dumps(ozet), encoding="utf-8")
    return klasor


def test_taze_meta_ve_dolu_ozet_yayinlanabilir(tmp_path):
    ok, _ = yayin_kontrol.kontrol(hazirla(tmp_path / "v"), SIMDI + timedelta(minutes=20))
    assert ok


def test_meta_yoksa_toplayici_cokmus_demektir(tmp_path):
    ok, mesaj = yayin_kontrol.kontrol(hazirla(tmp_path / "v", meta_zaman=None), SIMDI)
    assert not ok and "meta.json" in mesaj


def test_meta_eskiyse_bu_calistirmada_yazilmamis_demektir(tmp_path):
    k = hazirla(tmp_path / "v", meta_zaman=SIMDI - timedelta(hours=5))
    ok, mesaj = yayin_kontrol.kontrol(k, SIMDI)
    assert not ok and "eski" in mesaj


def test_ozet_yoksa_ya_da_bossa_yayinlanmaz(tmp_path):
    assert not yayin_kontrol.kontrol(hazirla(tmp_path / "a", ozet=None), SIMDI)[0]
    assert not yayin_kontrol.kontrol(hazirla(tmp_path / "b", ozet={}), SIMDI)[0]


def test_bozuk_json_yayinlanmaz(tmp_path):
    k = hazirla(tmp_path / "v")
    (k / "ozet.json").write_text("{yarım", encoding="utf-8")
    assert not yayin_kontrol.kontrol(k, SIMDI)[0]


def test_main_cikis_kodu(tmp_path):
    iyi = hazirla(tmp_path / "iyi")
    assert yayin_kontrol.main(["--klasor", str(iyi)], simdi=SIMDI) == 0
    assert yayin_kontrol.main(["--klasor", str(tmp_path / "yok")], simdi=SIMDI) == 1
