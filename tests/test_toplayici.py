"""Toplayıcı (src/toplayici.py): adımları sırayla çalıştırır, birinin hatası diğerlerini durdurmaz."""
import json

import pytest

from src import toplayici


def sahte_adimlar(kayit, hatalar=()):
    def yap(ad):
        def adim(argv):
            kayit.append((ad, argv))
            if ad in hatalar:
                raise RuntimeError(f"{ad} patladı")
            return 0
        return adim
    return [(ad, yap(ad)) for ad in ("fiyat", "haber", "tahmin")]


@pytest.fixture
def dosya(tmp_path):
    d = tmp_path / "izlenecekler.txt"
    d.write_text("THYAO\nASELS\n", encoding="utf-8")
    return d


def test_kapanista_tum_adimlar_ayni_klasor_ve_dosyayla_calisir(tmp_path, dosya):
    kayit = []
    kod = toplayici.main(["--tur", "kapanis", "--klasor", str(tmp_path / "v"), "--dosya", str(dosya)],
                         adimlar=sahte_adimlar(kayit))
    assert kod == 0
    assert [a for a, _ in kayit] == ["fiyat", "haber", "tahmin"]
    for _, argv in kayit:
        assert argv == ["--klasor", str(tmp_path / "v"), "--dosya", str(dosya)]


def test_gun_icinde_tahmin_ve_kap_adimi_calismaz(tmp_path, dosya):
    # KAP: Yavuz'un kararı günde 1 kez (denetim 2 #10) → yalnız kapanışta.
    kayit = []
    toplayici.main(["--tur", "ogle", "--klasor", str(tmp_path), "--dosya", str(dosya)],
                   adimlar=sahte_adimlar(kayit))
    assert [a for a, _ in kayit] == ["fiyat"]


def test_bir_adimin_hatasi_digerlerini_durdurmaz_ve_kod_1(tmp_path, dosya):
    kayit = []
    kod = toplayici.main(["--tur", "kapanis", "--klasor", str(tmp_path), "--dosya", str(dosya)],
                         adimlar=sahte_adimlar(kayit, hatalar=("haber",)))
    assert kod == 1
    assert [a for a, _ in kayit] == ["fiyat", "haber", "tahmin"]


def test_meta_json_zaman_tur_ve_adim_sonuclarini_yazar(tmp_path, dosya):
    toplayici.main(["--tur", "kapanis", "--klasor", str(tmp_path), "--dosya", str(dosya)],
                   adimlar=sahte_adimlar([], hatalar=("haber",)))
    meta = json.loads((tmp_path / "meta.json").read_text(encoding="utf-8"))
    assert meta["tur"] == "kapanis"
    assert meta["zaman"].endswith("+03:00")
    assert meta["adimlar"] == {"fiyat": 0, "haber": 1, "tahmin": 0}


def test_sembol_dosyasi_yoksa_anlasilir_hata_ve_kod_2(tmp_path, capsys):
    kod = toplayici.main(["--tur", "kapanis", "--klasor", str(tmp_path), "--dosya", str(tmp_path / "yok.txt")],
                         adimlar=sahte_adimlar([]))
    assert kod == 2
    assert "bulunamadı" in capsys.readouterr().err


def test_gecersiz_tur_reddedilir(tmp_path, dosya):
    with pytest.raises(SystemExit) as e:
        toplayici.main(["--tur", "gece", "--dosya", str(dosya)], adimlar=sahte_adimlar([]))
    assert e.value.code != 0


def test_varsayilan_adimlar_gercek_modulleri_cagirir():
    adlar = [a for a, _ in toplayici.varsayilan_adimlar()]
    assert adlar == ["fiyat", "tahmin"]


def test_haber_adimi_yeni_model_dogrulanana_kadar_kapali():
    # 2026-12-09 Yavuz: duygu modeli (yalnız TensorFlow dosyası) açılamıyor; yeni model
    # backtest ile doğrulanınca HABER_ACIK=True yapılır.
    assert toplayici.HABER_ACIK is False
    assert "haber" not in [a for a, _ in toplayici.varsayilan_adimlar()]
