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


def test_gun_icinde_fiyat_tahmin_ve_kap_adimi_calismaz(tmp_path, dosya):
    # KAP: Yavuz'un kararı günde 1 kez (denetim 2 #10) → yalnız kapanışta.
    # Fiyat: gün içinde yarım mum kaydedilmediği için yeni gün verisi yalnız kapanışta gelir;
    # gün içi fiyatlar piyasa adımından (BIST 500 için kota böyle sığar).
    kayit = []
    toplayici.main(["--tur", "ogle", "--klasor", str(tmp_path), "--dosya", str(dosya)],
                   adimlar=sahte_adimlar(kayit))
    assert kayit == []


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
    assert adlar == ["piyasa", "kiyas", "kap", "fiyat", "gelisme", "radar", "tahmin", "ogrenme", "karne", "sanal"]


def test_kap_sirket_listesi_acilis_ve_kapanista():
    # KAP duyuru bildirimi için şirket kodları: günde iki kez tek istek.
    assert "kap" in toplayici.YALNIZ_ACILIS_VE_KAPANISTA


def test_karne_yalniz_kapanista_ve_tahminden_sonra():
    # Performans karnesi: o akşamki tahminler arşive girer, vadesi gelenler puanlanır.
    assert "karne" in toplayici.YALNIZ_KAPANISTA


def test_hatalardan_ogrenme_kapanista_tahminden_sonra_karneden_once():
    # Düzeltme modeli o akşamki tahminleri düzeltir; karne düzeltilmiş + ham ihtimali arşivler.
    assert "ogrenme" in toplayici.YALNIZ_KAPANISTA


def test_haber_adimi_yeni_model_dogrulanana_kadar_kapali():
    # 2026-12-09 Yavuz: duygu modeli (yalnız TensorFlow dosyası) açılamıyor; yeni model
    # backtest ile doğrulanınca HABER_ACIK=True yapılır.
    assert toplayici.HABER_ACIK is False
    assert "haber" not in [a for a, _ in toplayici.varsayilan_adimlar()]


# --- Evrenler: fiyat ve Piyasa BIST 500; tahmin evreni ayrı dosya (varsayılan da BIST 500, 2026-12-10) ---

@pytest.fixture
def evren(tmp_path):
    d = tmp_path / "bist500.txt"
    d.write_text("# BIST 500\nASELS\nAKBNK\nGARAN\nKUYAS\nIZFAS\n", encoding="utf-8")
    return d


@pytest.fixture
def tahmin_evreni(tmp_path):
    d = tmp_path / "bist100.txt"
    d.write_text("# BIST 100\nASELS\nAKBNK\n", encoding="utf-8")
    return d


def _okunan(argv):
    from src.disa_aktar import sembol_dosyasi_oku
    return sembol_dosyasi_oku(argv[argv.index("--dosya") + 1])


def _calistir(tur, tmp_path, dosya, evren, tahmin_evreni, adimlar):
    return toplayici.main(["--tur", tur, "--klasor", str(tmp_path / "v"), "--dosya", str(dosya),
                           "--evren", str(evren), "--tahmin-evren", str(tahmin_evreni)], adimlar=adimlar)


def test_fiyat_bist500_tahmin_bist100_haber_yalniz_izlenenler(tmp_path, dosya, evren, tahmin_evreni):
    kayit = []
    _calistir("kapanis", tmp_path, dosya, evren, tahmin_evreni, sahte_adimlar(kayit, okuyucu=_okunan))
    okunan = dict(kayit)
    assert okunan["fiyat"] == ["THYAO", "ASELS", "AKBNK", "GARAN", "KUYAS", "IZFAS"]  # önce izlenenler
    assert okunan["tahmin"] == ["THYAO", "ASELS", "AKBNK"]
    assert okunan["haber"] == ["THYAO", "ASELS"]


def test_piyasa_adimi_her_calismada_bist500_ile(tmp_path, dosya, evren, tahmin_evreni):
    kayit = []
    adimlar = [("piyasa", lambda argv: kayit.append(_okunan(argv)) or 0)]
    for tur in ("acilis", "ogle", "kapanis"):
        _calistir(tur, tmp_path, dosya, evren, tahmin_evreni, adimlar)
    assert kayit == [["ASELS", "AKBNK", "GARAN", "KUYAS", "IZFAS"]] * 3


def test_evren_dosyalari_yoksa_yalniz_izlenenler_ve_uyari(tmp_path, dosya, capsys):
    kayit = []
    kod = toplayici.main(["--tur", "kapanis", "--klasor", str(tmp_path), "--dosya", str(dosya),
                          "--evren", str(tmp_path / "yok500.txt"), "--tahmin-evren", str(tmp_path / "yok100.txt")],
                         adimlar=sahte_adimlar(kayit, okuyucu=_okunan))
    assert kod == 0
    assert dict(kayit)["fiyat"] == ["THYAO", "ASELS"]
    assert dict(kayit)["tahmin"] == ["THYAO", "ASELS"]
    assert "yok500.txt" in capsys.readouterr().err


def test_gecici_liste_dosyalari_calisma_sonunda_silinir(tmp_path, dosya, evren, tahmin_evreni):
    kayit = []
    _calistir("kapanis", tmp_path, dosya, evren, tahmin_evreni, sahte_adimlar(kayit))
    from pathlib import Path
    for _, argv in kayit:
        yol = Path(argv[argv.index("--dosya") + 1])
        assert yol == dosya or not yol.exists()


def _depo_listesi(ad):
    from pathlib import Path
    from src.disa_aktar import sembol_dosyasi_oku
    return sembol_dosyasi_oku(Path(__file__).resolve().parent.parent / ad)


def test_depodaki_bist100_listesi_100_gecerli_benzersiz_sembol():
    semboller = _depo_listesi("bist100.txt")
    assert len(semboller) == 100
    assert {"THYAO", "ASELS", "GARAN", "BIMAS", "EREGL"} <= set(semboller)


def test_depodaki_bist500_listesi_bist100u_kapsar():
    b500 = _depo_listesi("bist500.txt")
    assert 450 <= len(b500) <= 510
    assert set(_depo_listesi("bist100.txt")) <= set(b500)


def test_varsayilan_evrenler():
    assert str(toplayici.EVREN_DOSYASI) == "bist500.txt"
    # Yavuz, 2026-12-10: tahminler de BIST 500 (önceden BIST 100)
    assert str(toplayici.TAHMIN_EVRENI) == "bist500.txt"


# --- Şirket gelişmeleri (Yavuz, 2026-12-09): bütün hisseler, açılış ve kapanışta ---

def test_gelisme_adimi_bist500_ve_izlenenlerle_acilis_ve_kapanista(tmp_path, dosya, evren, tahmin_evreni):
    kayit = []
    adimlar = [("gelisme", lambda argv: kayit.append(_okunan(argv)) or 0)]
    for tur in ("acilis", "ogle", "seans_ici", "kapanis"):
        _calistir(tur, tmp_path, dosya, evren, tahmin_evreni, adimlar)
    assert kayit == [["THYAO", "ASELS", "AKBNK", "GARAN", "KUYAS", "IZFAS"]] * 2


# --- Haberler ekranı (patlama / düşüş adayları): gelişmelerden sonra, açılış ve kapanışta ---

def test_radar_adimi_bist500_ve_izlenenlerle_acilis_ve_kapanista(tmp_path, dosya, evren, tahmin_evreni):
    kayit = []
    adimlar = [("radar", lambda argv: kayit.append(_okunan(argv)) or 0)]
    for tur in ("acilis", "ogle", "seans_ici", "kapanis"):
        _calistir(tur, tmp_path, dosya, evren, tahmin_evreni, adimlar)
    assert kayit == [["THYAO", "ASELS", "AKBNK", "GARAN", "KUYAS", "IZFAS"]] * 2


# --- Tahmin sırası (süre sınırı varken önce izlenenler + BIST 100, kalanlar en eski önce) ---

def test_tahmin_sirasi_izlenen_oncelik_sonra_en_eski_tahmin(tmp_path):
    import os
    izlenen = tmp_path / "iz.txt"
    izlenen.write_text("THYAO\n", encoding="utf-8")
    oncelik = tmp_path / "b100.txt"
    oncelik.write_text("ASELS\nTHYAO\n", encoding="utf-8")
    evren = tmp_path / "b500.txt"
    evren.write_text("ASELS\nAAA\nBBB\nCCC\nTHYAO\n", encoding="utf-8")
    t = tmp_path / "v" / "tahmin"
    t.mkdir(parents=True)
    for ad, zaman in (("AAA", 300), ("BBB", 100)):  # CCC hiç yok → en önce
        (t / f"{ad}.json").write_text("{}", encoding="utf-8")
        os.utime(t / f"{ad}.json", (zaman, zaman))
    assert toplayici.tahmin_sirasi(izlenen, oncelik, evren, tmp_path / "v") == [
        "THYAO", "ASELS", "CCC", "BBB", "AAA"]


def test_tahmin_adimi_oncelik_listesiyle_siralanir(tmp_path, dosya, evren, tahmin_evreni):
    kayit = []
    toplayici.main(["--tur", "kapanis", "--klasor", str(tmp_path / "v"), "--dosya", str(dosya),
                    "--evren", str(evren), "--tahmin-evren", str(evren),
                    "--tahmin-oncelik", str(tahmin_evreni)],
                   adimlar=sahte_adimlar(kayit, okuyucu=_okunan))
    assert dict(kayit)["tahmin"][:3] == ["THYAO", "ASELS", "AKBNK"]
    assert set(dict(kayit)["tahmin"]) == {"THYAO", "ASELS", "AKBNK", "GARAN", "KUYAS", "IZFAS"}


# --- Seans içi tahmin (Yavuz 2026-12-15): ertesi gün tahmini her iş günü 16.30'da hazır ---

def _tum_adimlar(kayit):
    adlar = [a for a, _ in toplayici.varsayilan_adimlar()]
    return [(ad, (lambda ad: lambda argv: kayit.append((ad, argv)) or 0)(ad)) for ad in adlar]


def test_seans_icinde_tahmin_ve_ogrenme_seans_ici_isaretiyle_calisir(tmp_path, dosya, evren, tahmin_evreni):
    from datetime import datetime
    from src.ayarlar import IST
    kayit = []
    toplayici.main(["--tur", "seans_ici", "--klasor", str(tmp_path / "v"), "--dosya", str(dosya),
                    "--evren", str(evren), "--tahmin-evren", str(tahmin_evreni)],
                   adimlar=_tum_adimlar(kayit), simdi=datetime(2026, 12, 15, 15, 31, tzinfo=IST))
    assert [a for a, _ in kayit] == ["piyasa", "kiyas", "tahmin", "ogrenme"]
    assert "--seans-ici" in dict(kayit)["tahmin"]
    assert "--seans-ici" not in dict(kayit)["piyasa"]


def test_seans_disinda_seans_ici_calismasi_tahmin_yapmaz(tmp_path, dosya, evren, tahmin_evreni, capsys):
    # GitHub'ın zamanlaması saatlerce gecikebiliyor: kapanıştan sonra gelen seans içi çalışma
    # akşamın kesin tahminlerini seans içi fiyatla ezmesin; hafta sonu / tatilde de yapılmaz.
    from datetime import datetime
    from src.ayarlar import IST
    for simdi in (datetime(2026, 12, 15, 18, 40, tzinfo=IST), datetime(2026, 12, 19, 15, 30, tzinfo=IST)):
        kayit = []
        toplayici.main(["--tur", "seans_ici", "--klasor", str(tmp_path / "v"), "--dosya", str(dosya),
                        "--evren", str(evren), "--tahmin-evren", str(tahmin_evreni)],
                       adimlar=_tum_adimlar(kayit), simdi=simdi)
        assert [a for a, _ in kayit] == ["piyasa", "kiyas"]
    assert "seans" in capsys.readouterr().out


def test_kapanista_tahmin_seans_ici_isareti_almaz(tmp_path, dosya, evren, tahmin_evreni):
    kayit = []
    _calistir("kapanis", tmp_path, dosya, evren, tahmin_evreni, _tum_adimlar(kayit))
    assert "--seans-ici" not in dict(kayit)["tahmin"]


def test_aksamda_seans_ici_tahminli_hisseler_eski_tahminlerden_once(tmp_path):
    # 15.30'da yenilenen hisse dosyası en yeni olduğu için akşam sona kalıyordu; süre sınırında
    # seans içi tahminiyle kalıp kesin sayılmasın diye önce yapılır.
    import json, os
    izlenen = tmp_path / "iz.txt"
    izlenen.write_text("", encoding="utf-8")
    evren = tmp_path / "b500.txt"
    evren.write_text("AAA\nBBB\nCCC\n", encoding="utf-8")
    v = tmp_path / "v"
    (v / "tahmin").mkdir(parents=True)
    for ad, zaman in (("AAA", 100), ("BBB", 200), ("CCC", 900)):
        (v / "tahmin" / f"{ad}.json").write_text("{}", encoding="utf-8")
        os.utime(v / "tahmin" / f"{ad}.json", (zaman, zaman))
    (v / "ozet.json").write_text(json.dumps({"CCC": {"beklenen": {"seans_ici": "2026-12-15T15:15:00+03:00"}},
                                             "AAA": {"beklenen": {}}}), encoding="utf-8")
    assert toplayici.tahmin_sirasi(izlenen, tmp_path / "yok.txt", evren, v) == ["CCC", "AAA", "BBB"]


def test_bugunun_seans_ici_tahmini_yapildiysa_ikinci_calisma_tahmin_yapmaz(tmp_path, dosya, evren, tahmin_evreni):
    # Yedek zamanlayıcı ve GitHub zamanlaması ikisi de başlatırsa ikinci çalışma tekrar hesaplamaz.
    import json
    from datetime import datetime
    from src.ayarlar import IST
    (tmp_path / "v").mkdir()
    (tmp_path / "v" / "meta.json").write_text(json.dumps(
        {"zaman": "2026-12-15T16:05:00+03:00", "tur": "seans_ici", "adimlar": {"tahmin": 0}}), encoding="utf-8")
    kayit = []
    toplayici.main(["--tur", "seans_ici", "--klasor", str(tmp_path / "v"), "--dosya", str(dosya),
                    "--evren", str(evren), "--tahmin-evren", str(tahmin_evreni)],
                   adimlar=_tum_adimlar(kayit), simdi=datetime(2026, 12, 15, 16, 6, tzinfo=IST))
    assert [a for a, _ in kayit] == ["piyasa", "kiyas"]
