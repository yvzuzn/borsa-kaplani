"""Toplayıcı (src/toplayici.py): adımları sırayla çalıştırır, birinin hatası diğerlerini durdurmaz."""
import json

import pytest

from src import toplayici


def sahte_adimlar(kayit, hatalar=(), okuyucu=None):
    """okuyucu verilirse argv yerine okuyucu(argv) kaydedilir (geçici dosya silinmeden okunur)."""
    def yap(ad):
        def adim(argv):
            kayit.append((ad, okuyucu(argv) if okuyucu else argv))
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
        assert argv[:3] == ["--klasor", str(tmp_path / "v"), "--dosya"]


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
    assert adlar == ["piyasa", "fiyat", "tahmin"]


def test_haber_adimi_yeni_model_dogrulanana_kadar_kapali():
    # 2026-12-09 Yavuz: duygu modeli (yalnız TensorFlow dosyası) açılamıyor; yeni model
    # backtest ile doğrulanınca HABER_ACIK=True yapılır.
    assert toplayici.HABER_ACIK is False
    assert "haber" not in [a for a, _ in toplayici.varsayilan_adimlar()]


# --- BIST 100 evreni (Yavuz, 2026-12-09: tüm BIST yerine BIST 100, günde 4 kez) ---

@pytest.fixture
def evren(tmp_path):
    d = tmp_path / "bist100.txt"
    d.write_text("# BIST 100\nASELS\nAKBNK\nGARAN\n", encoding="utf-8")
    return d


def _okunan(argv):
    from src.disa_aktar import sembol_dosyasi_oku
    return sembol_dosyasi_oku(argv[argv.index("--dosya") + 1])


def test_fiyat_ve_tahmin_izlenenler_arti_bist100_ile_haber_yalniz_izlenenlerle(tmp_path, dosya, evren):
    # KAP 5 hissede bile 429 döndü: haber yalnız izlenen hisselerde kalır.
    kayit = []
    toplayici.main(["--tur", "kapanis", "--klasor", str(tmp_path / "v"), "--dosya", str(dosya),
                    "--evren", str(evren)], adimlar=sahte_adimlar(kayit, okuyucu=_okunan))
    okunan = dict(kayit)
    assert okunan["fiyat"] == ["THYAO", "ASELS", "AKBNK", "GARAN"]  # önce izlenenler, tekrar yok
    assert okunan["tahmin"] == okunan["fiyat"]
    assert okunan["haber"] == ["THYAO", "ASELS"]


def test_gun_icinde_de_fiyat_bist100_ile_calisir(tmp_path, dosya, evren):
    kayit = []
    toplayici.main(["--tur", "ogle", "--klasor", str(tmp_path), "--dosya", str(dosya),
                    "--evren", str(evren)], adimlar=sahte_adimlar(kayit, okuyucu=_okunan))
    assert kayit == [("fiyat", ["THYAO", "ASELS", "AKBNK", "GARAN"])]


def test_evren_dosyasi_yoksa_yalniz_izlenenler_ve_uyari(tmp_path, dosya, capsys):
    kayit = []
    kod = toplayici.main(["--tur", "ogle", "--klasor", str(tmp_path), "--dosya", str(dosya),
                          "--evren", str(tmp_path / "yok.txt")], adimlar=sahte_adimlar(kayit, okuyucu=_okunan))
    assert kod == 0
    assert kayit == [("fiyat", ["THYAO", "ASELS"])]
    assert "yok.txt" in capsys.readouterr().err


def test_birlesik_liste_gecici_dosyasi_calisma_sonunda_silinir(tmp_path, dosya, evren):
    kayit = []
    toplayici.main(["--tur", "ogle", "--klasor", str(tmp_path / "v"), "--dosya", str(dosya),
                    "--evren", str(evren)], adimlar=sahte_adimlar(kayit))
    from pathlib import Path
    gecici = Path(kayit[0][1][kayit[0][1].index("--dosya") + 1])
    assert not gecici.exists()


def test_depodaki_bist100_listesi_100_gecerli_benzersiz_sembol():
    from pathlib import Path
    from src.disa_aktar import sembol_dosyasi_oku
    yol = Path(__file__).resolve().parent.parent / "bist100.txt"
    semboller = sembol_dosyasi_oku(yol)
    assert len(semboller) == 100
    assert {"THYAO", "ASELS", "GARAN", "BIMAS", "EREGL"} <= set(semboller)


def test_varsayilan_evren_bist100():
    assert str(toplayici.EVREN_DOSYASI) == "bist100.txt"


def test_piyasa_adimi_her_calismada_yalniz_bist100_ile(tmp_path, dosya, evren):
    kayit = []
    adimlar = [("piyasa", lambda argv: kayit.append(_okunan(argv)) or 0)]
    for tur in ("acilis", "kapanis"):
        toplayici.main(["--tur", tur, "--klasor", str(tmp_path), "--dosya", str(dosya),
                        "--evren", str(evren)], adimlar=adimlar)
    assert kayit == [["ASELS", "AKBNK", "GARAN"]] * 2
