"""KAP bildirimi veritabanı testleri."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

from src.haberler import (
    Bildirim, bildirimleri_oku, bildirimleri_yaz, gunluk_duygu_oku, gunluk_duygu_yaz,
)

IST = ZoneInfo("Europe/Istanbul")


def _b(no, saat=10, skor=None, gun=9):
    return Bildirim(
        bildirim_no=no, sembol="THYAO", zaman=datetime(2026, 12, gun, saat, 0, tzinfo=IST),
        baslik="Özel Durum Açıklaması (Genel)", konu="Yeni İş İlişkisi",
        ozet="Uçak kiralama sözleşmesi imzalandı.", baglanti=f"https://www.kap.org.tr/tr/Bildirim/{no}",
        skor=skor,
    )


def test_bildirim_yazilip_okunur(tmp_path):
    db = tmp_path / "t.db"
    bildirimleri_yaz(db, [_b(1, skor=0.4)])
    oku = bildirimleri_oku(db, "THYAO")
    assert len(oku) == 1
    assert oku[0] == _b(1, skor=0.4)


def test_ayni_bildirim_iki_kez_yazilinca_tek_satir_kalir(tmp_path):
    db = tmp_path / "t.db"
    bildirimleri_yaz(db, [_b(1)])
    bildirimleri_yaz(db, [_b(1, skor=0.3)])
    oku = bildirimleri_oku(db, "THYAO")
    assert len(oku) == 1
    assert oku[0].skor == pytest.approx(0.3)


def test_bildirimler_zamana_gore_sirali(tmp_path):
    db = tmp_path / "t.db"
    bildirimleri_yaz(db, [_b(2, saat=15), _b(1, saat=9)])
    assert [b.bildirim_no for b in bildirimleri_oku(db, "THYAO")] == [1, 2]


def test_gunluk_duygu_yazilip_okunur_ve_ustune_yazilir(tmp_path):
    db = tmp_path / "t.db"
    g = pd.DataFrame({"ortalama": [0.2, -0.1], "adet": [2, 1]},
                     index=pd.Index([date(2026, 12, 9), date(2026, 12, 10)], name="tarih"))
    gunluk_duygu_yaz(db, "THYAO", g)
    g2 = pd.DataFrame({"ortalama": [0.5], "adet": [3]},
                      index=pd.Index([date(2026, 12, 10)], name="tarih"))
    gunluk_duygu_yaz(db, "THYAO", g2)
    oku = gunluk_duygu_oku(db, "THYAO")
    assert list(oku.index) == [date(2026, 12, 9), date(2026, 12, 10)]
    assert oku.loc[date(2026, 12, 10), "ortalama"] == pytest.approx(0.5)
    assert oku.loc[date(2026, 12, 10), "adet"] == 3
    assert gunluk_duygu_oku(db, "ASELS").empty


# --- Denetim #25: KAP isteğinin hata yolları (ağ yok, sahte oturum) ---------------------

class _Cevap:
    def __init__(self, kod=200, govde=None, json_hatasi=False):
        self.status_code, self._govde, self._hata = kod, govde, json_hatasi

    def json(self):
        if self._hata:
            raise ValueError("html")
        return self._govde


def _sahte_oturum(monkeypatch, cevap=None, hata=None):
    import requests

    class Oturum:
        def __init__(self):
            self.headers, self.cagrilar = {}, []

        def get(self, url, timeout):
            self.cagrilar.append(("GET-hazirlik", url))

        def request(self, yontem, url, json=None, timeout=None):
            self.cagrilar.append((yontem, url))
            if hata:
                raise hata
            return cevap

    monkeypatch.setattr(requests, "Session", Oturum)


def test_kap_istegi_basarili_json_doner(monkeypatch):
    from src.haberler import kap_istegi
    _sahte_oturum(monkeypatch, _Cevap(200, {"a": 1}))
    assert kap_istegi()("GET", "/x") == {"a": 1}


@pytest.mark.parametrize("cevap,hata,mesaj", [
    (_Cevap(503), None, "503"),
    (_Cevap(200, json_hatasi=True), None, "JSON yerine"),
])
def test_kap_istegi_hatalari_kap_hatasina_cevrilir(monkeypatch, cevap, hata, mesaj):
    from src.haberler import KapHatasi, kap_istegi
    _sahte_oturum(monkeypatch, cevap, hata)
    with pytest.raises(KapHatasi, match=mesaj):
        kap_istegi()("GET", "/x")


def test_kap_istegi_baglanti_hatasi(monkeypatch):
    import requests
    from src.haberler import KapHatasi, kap_istegi
    _sahte_oturum(monkeypatch, hata=requests.ConnectionError("yok"))
    with pytest.raises(KapHatasi, match="ulaşılamadı"):
        kap_istegi()("GET", "/x")


def test_veritabani_baglantilari_kapatilir(tmp_path, monkeypatch):
    """Denetim 27: `with sqlite3.connect()` bağlantıyı kapatmaz; her işlemden sonra kapanmalı."""
    import sqlite3

    import src.haberler as h

    acilanlar = []
    gercek = sqlite3.connect

    def izle(*a, **k):
        conn = gercek(*a, **k)
        acilanlar.append(conn)
        return conn

    monkeypatch.setattr(h.sqlite3, "connect", izle)
    db = tmp_path / "h.db"
    h.bildirimleri_yaz(db, [])
    h.bildirimleri_oku(db, "THYAO")
    h.gunluk_duygu_oku(db, "THYAO")
    assert len(acilanlar) == 3
    for conn in acilanlar:
        with pytest.raises(sqlite3.ProgrammingError):
            conn.execute("SELECT 1")
