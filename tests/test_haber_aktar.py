"""KAP bildirimi → duygu → veritabanı → haber/<SYM>.json akışı (ağ ve model yok)."""
import json
from datetime import date, datetime
from zoneinfo import ZoneInfo


from src.haber_aktar import haber_guncelle, haber_verisi, main
from src.haberler import Bildirim, bildirimleri_oku, bildirimleri_yaz, gunluk_duygu_oku

IST = ZoneInfo("Europe/Istanbul")


def _b(no, gun, saat=10, ozet="Yeni sözleşme imzalandı.", skor=None):
    return Bildirim(no, "THYAO", datetime(2026, 12, gun, saat, 0, tzinfo=IST), "THY",
                    "Özel Durum Açıklaması (Genel)", ozet, f"https://www.kap.org.tr/tr/Bildirim/{no}", skor)


class SahteModel:
    def __init__(self, deger=0.5):
        self.deger = deger
        self.gorulen = []

    def __call__(self, metinler):
        self.gorulen.extend(metinler)
        return [self.deger] * len(metinler)


def test_guncelle_cekip_skorlar_ve_gunluk_ortalamayi_yazar(tmp_path):
    db = tmp_path / "t.db"
    cekilen = []

    def getir(sembol, bas, bit):
        cekilen.append((sembol, bas, bit))
        return [_b(1, 8), _b(2, 8, saat=19)]

    haber_guncelle("THYAO", db, date(2026, 12, 9), getir, SahteModel(0.5), gun=30)
    assert cekilen == [("THYAO", date(2026, 11, 9), date(2026, 12, 9))]
    assert [b.skor for b in bildirimleri_oku(db, "THYAO")] == [0.5, 0.5]
    g = gunluk_duygu_oku(db, "THYAO")
    assert list(g.index) == [date(2026, 12, 8), date(2026, 12, 9)]  # 19:00 → ertesi gün


def test_ikinci_calismada_sadece_son_gunlerden_ceker_ve_eskiyi_tekrar_skorlamaz(tmp_path):
    db = tmp_path / "t.db"
    bildirimleri_yaz(db, [_b(1, 5, skor=-0.3)])
    model = SahteModel(0.7)
    cekilen = []

    def getir(sembol, bas, bit):
        cekilen.append((bas, bit))
        return [_b(1, 5), _b(3, 9)]

    haber_guncelle("THYAO", db, date(2026, 12, 9), getir, model, gun=730)
    assert cekilen == [(date(2026, 12, 4), date(2026, 12, 9))]  # son kayıttan 1 gün önce
    skorlar = {b.bildirim_no: b.skor for b in bildirimleri_oku(db, "THYAO")}
    assert skorlar == {1: -0.3, 3: 0.7}
    assert len(model.gorulen) == 1


def test_haber_verisi_son_10_bildirim_ve_7_gun_ozeti(tmp_path):
    db = tmp_path / "t.db"
    bildirimleri_yaz(db, [_b(i, i, skor=0.1 * (i % 3)) for i in range(1, 13)])
    from src.duygu import gunluk_ortalama
    import pandas as pd
    from src.haberler import gunluk_duygu_yaz
    bl = bildirimleri_oku(db, "THYAO")
    gunluk_duygu_yaz(db, "THYAO", gunluk_ortalama(
        pd.DataFrame({"zaman": [b.zaman for b in bl], "skor": [b.skor for b in bl]})))

    v = haber_verisi("THYAO", db, bugun=date(2026, 12, 12))
    assert v["sembol"] == "THYAO"
    assert len(v["bildirimler"]) == 10
    assert v["bildirimler"][0]["no"] == 12  # en yeni üstte
    # Denetim 2 #10: KAP metni (özet) herkese açık sitede yeniden yayınlanmaz; yalnız
    # konu başlığı, skor ve KAP'taki asıl bildirime bağlantı.
    assert set(v["bildirimler"][0]) == {"no", "zaman", "konu", "skor", "baglanti"}
    assert "KAP'ta" in v["not"]
    assert v["son_7_gun"]["adet"] == 7  # 6–12 Aralık takvim günleri
    assert v["kaynak"].startswith("KAP")
    assert "yatırım tavsiyesi değildir" in v["uyari"]
    for k in ("AL", "SAT"):
        assert f" {k} " not in json.dumps(v, ensure_ascii=False)


def test_bildirim_yoksa_bos_ama_gecerli_veri(tmp_path):
    v = haber_verisi("THYAO", tmp_path / "t.db", bugun=date(2026, 12, 9))
    assert v["bildirimler"] == [] and v["son_7_gun"] == {"ortalama": None, "adet": 0}


def test_main_json_yazar_ve_hatali_hisse_digerlerini_durdurmaz(tmp_path, capsys):
    from src.haberler import KapHatasi

    def getir(sembol, bas, bit):
        if sembol == "ASELS":
            raise KapHatasi("KAP 503 döndü")
        return [_b(1, 8)]

    kod = main(["THYAO", "ASELS", "--klasor", str(tmp_path / "veri"), "--db", str(tmp_path / "t.db"),
                "--bugun", "2026-12-09"], getirici=getir, skorlayici=SahteModel())
    assert kod == 1
    assert json.loads((tmp_path / "veri" / "haber" / "THYAO.json").read_text("utf-8"))["sembol"] == "THYAO"
    assert not (tmp_path / "veri" / "haber" / "ASELS.json").exists()
    assert "ASELS" in capsys.readouterr().err


# --- Denetim #19: komut satırı hataları toplu işi durdurmaz ---------------------------

def test_main_gecersiz_sembol_ve_beklenmeyen_hata_digerlerini_durdurmaz(tmp_path, capsys):
    def getir(sembol, bas, bit):
        if sembol == "ASELS":
            raise RuntimeError("beklenmeyen")
        return [_b(1, 8)]

    kod = main(["THY AO", "ASELS", "THYAO", "--klasor", str(tmp_path / "veri"), "--db", str(tmp_path / "t.db"),
                "--bugun", "2026-12-09"], getirici=getir, skorlayici=SahteModel())
    assert kod == 1
    assert (tmp_path / "veri" / "haber" / "THYAO.json").exists()
    hata = capsys.readouterr().err
    assert "THY AO" in hata and "ASELS" in hata


def test_main_sembol_dosyasi_yoksa_kod_2(tmp_path, capsys):
    kod = main(["--dosya", str(tmp_path / "yok.txt"), "--db", str(tmp_path / "t.db")],
               getirici=lambda *a: [], skorlayici=SahteModel())
    assert kod == 2
    assert "bulunamadı" in capsys.readouterr().err


def test_bugun_varsayilani_istanbul_tarihi(monkeypatch):
    from src import haber_aktar
    assert haber_aktar.bugun_istanbul() == haber_aktar.datetime.now(haber_aktar.IST).date()
