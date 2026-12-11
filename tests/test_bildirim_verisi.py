"""Bildirim servisine yüklenen veri (src/bildirim_verisi.py): RSI alarmları için günlük RSI
ve kapanışta akşam özeti bildirimi (patlama / sert düşüş adayları, BIST 100)."""
import json

from src import bildirim_verisi as bv


def hazirla(klasor, radar=None, piyasa=None, ozet=None):
    klasor.mkdir(parents=True, exist_ok=True)
    ozet = ozet if ozet is not None else {
        "THYAO": {"tarih": "2026-12-10", "fiyat": 300.0, "rsi": 71.234},
        "ASELS": {"tarih": "2026-12-10", "fiyat": 90.0, "rsi": None},
    }
    (klasor / "ozet.json").write_text(json.dumps(ozet), encoding="utf-8")
    if radar is not None:
        (klasor / "radar.json").write_text(json.dumps(radar), encoding="utf-8")
    if piyasa is not None:
        (klasor / "piyasa.json").write_text(json.dumps(piyasa), encoding="utf-8")
    return klasor


RADAR = {
    "tarih": "2026-12-10",
    "yukari": [{"sembol": s} for s in ["THYAO", "ASELS", "GARAN", "SISE", "KCHOL"]],
    "asagi": [{"sembol": "PETKM"}],
}
PIYASA = {"gostergeler": [{"kod": "USDTRY", "degisim_yuzde": 0.1},
                          {"kod": "XU100", "deger": 10234.5, "degisim_yuzde": 1.234, "tarih": "2026-12-10"}]}


def test_rsi_haritasi_bos_rsi_atlanir(tmp_path):
    veri = bv.bildirim_verisi(hazirla(tmp_path / "v"), aksam=False)
    assert veri["rsi"] == {"THYAO": {"rsi": 71.23, "tarih": "2026-12-10"}}
    assert veri["aksam"] is None


def test_aksam_ozeti_metni(tmp_path):
    veri = bv.bildirim_verisi(hazirla(tmp_path / "v", RADAR, PIYASA), aksam=True)
    a = veri["aksam"]
    assert a["tarih"] == "2026-12-10"
    assert a["baslik"] == "Akşam özeti · 10 Ara"
    assert a["govde"] == ("BIST 100 +%1,2 (10.234,5). Patlama adayı 5: THYAO, ASELS, GARAN ve 2 hisse daha. "
                          "Sert düşüş riski 1: PETKM.")
    assert a["adres"] == "#/haberler"


def test_aday_yoksa_acikca_yazar_ve_piyasa_yoksa_atlar(tmp_path):
    radar = {"tarih": "2026-12-10", "yukari": [], "asagi": []}
    a = bv.bildirim_verisi(hazirla(tmp_path / "v", radar), aksam=True)["aksam"]
    assert a["govde"] == "Bugün ölçülmüş sinyali olan patlama ya da sert düşüş adayı yok."


def test_radar_yoksa_aksam_ozeti_yok(tmp_path):
    assert bv.bildirim_verisi(hazirla(tmp_path / "v"), aksam=True)["aksam"] is None


def test_main_dosyaya_yazar(tmp_path):
    klasor = hazirla(tmp_path / "v", RADAR, PIYASA)
    cikti = tmp_path / "bildirim.json"
    assert bv.main(["--klasor", str(klasor), "--cikti", str(cikti), "--tur", "kapanis"]) == 0
    veri = json.loads(cikti.read_text(encoding="utf-8"))
    assert veri["aksam"]["tarih"] == "2026-12-10"
    assert bv.main(["--klasor", str(klasor), "--cikti", str(cikti), "--tur", "ogle"]) == 0
    assert json.loads(cikti.read_text(encoding="utf-8"))["aksam"] is None


def test_ozet_yoksa_hata(tmp_path):
    (tmp_path / "bos").mkdir()
    assert bv.main(["--klasor", str(tmp_path / "bos"), "--cikti", str(tmp_path / "x.json")]) == 1


def test_kap_sirket_kodlari_servise_gider(tmp_path):
    klasor = hazirla(tmp_path / "v")
    (klasor / "kap_sirketler.json").write_text(
        json.dumps({"zaman": "x", "kodlar": {"THYAO": "oid-thy"}}), encoding="utf-8")
    assert bv.bildirim_verisi(klasor, aksam=False)["kap_oid"] == {"THYAO": "oid-thy"}


def test_kap_sirket_listesi_yoksa_bos(tmp_path):
    assert bv.bildirim_verisi(hazirla(tmp_path / "v"), aksam=False)["kap_oid"] == {}
