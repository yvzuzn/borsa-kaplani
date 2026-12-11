"""Bilanço toplayıcı (src/bilanco.py): İş Yatırım mali tabloları ve piyasa değeri, ağsız."""
import json
from datetime import date

import pytest

from src import bilanco as b


def _satirlar(kodlar: dict[str, list]) -> list[dict]:
    """{kalem kodu: [value1..value4]} → İş Yatırım satırları."""
    return [{"itemCode": k, "itemDescTr": k, **{f"value{i + 1}": (None if v is None else str(v))
                                                for i, v in enumerate(d)}}
            for k, d in kodlar.items()]


SANAYI = {"1BL": [1000, 900, None, 800], "3C": [400, 300, None, 100], "3Z": [40, 30, None, 10],
          "2O": [500, 480, None, 450], "2OA": [10, 10, None, 10], "1AA": [50, 40, None, 30],
          "2AA": [100, 90, None, 80], "2BA": [200, 190, None, 180], "4B": [20, 15, None, 5],
          "3DF": [60, 45, None, 15], "3D": [120, 90, None, 30]}


class SahteOturum:
    """İstenen dönemleri kaydeder; financialGroup'a göre hazır yanıt döner."""

    def __init__(self, yanitlar: dict, fiyat: list | None = None):
        self.yanitlar, self.fiyat, self.istekler = yanitlar, fiyat or [], []

    def get(self, adres, params=None, headers=None, timeout=None):
        self.istekler.append(dict(params or {}))
        if adres.endswith("HisseTekil"):
            veri = self.fiyat
        else:
            veri = self.yanitlar.get(params["financialGroup"], [])
        return _Yanit({"ok": True, "value": veri})


class _Yanit:
    def __init__(self, veri):
        self._veri, self.status_code = veri, 200

    def raise_for_status(self):
        pass

    def json(self):
        return self._veri


def test_donemler_bugune_kadar_biten_ceyrekler_yeniden_eskiye():
    d = b.biten_donemler(date(2025, 5, 10), ilk_yil=2024)
    assert d == ["2025/3", "2024/12", "2024/9", "2024/6", "2024/3"]


def test_kalemler_ayiklanir_bos_donem_atlanir():
    sonuc = b.kalemleri_ayikla(_satirlar(SANAYI), ["2024/12", "2024/9", "2024/6", "2024/3"], "XI_29")
    assert set(sonuc) == {"2024/12", "2024/9", "2024/3"}  # 2024/6 boş: toplam varlık yok
    d = sonuc["2024/12"]
    assert d["toplam_varlik"] == 1000 and d["satis"] == 400 and d["net_kar"] == 40
    assert d["ozkaynak"] == 500 and d["nakit"] == 50 and d["amortisman"] == 20
    assert d["kv_borc"] == 100 and d["uv_borc"] == 200 and d["faaliyet_kari"] == 60


def test_banka_kalemleri_ayri_kodlardan():
    banka = {"1Z": [5000], "3CE": [300], "3ZA": [70], "3Z": [75], "2O": [600], "2OVA": [10],
             "2OA": [50]}
    d = b.kalemleri_ayikla(_satirlar(banka), ["2024/12"], "UFRS")["2024/12"]
    assert d["toplam_varlik"] == 5000 and d["satis"] == 300
    assert d["net_kar"] == 70           # grubun kârı (azınlık hariç)
    assert d["ozkaynak"] == 590         # azınlık payları çıkarılır
    assert "kv_borc" not in d           # banka için net borç anlamsız


def test_ilk_toplama_tum_gecmisi_dortlu_isteklerle_alir_grubu_bulur():
    oturum = SahteOturum({"XI_29": [], "UFRS": _satirlar({"1Z": [5, 5, 5, 5], "3ZA": [1, 1, 1, 1],
                                                           "2O": [2, 2, 2, 2]})})
    kayit = b.hisse_topla("GARAN", None, date(2024, 8, 1), oturum, ilk_yil=2023)
    assert kayit["grup"] == "UFRS"
    assert sorted(kayit["donemler"]) == ["2023/12", "2023/3", "2023/6", "2023/9", "2024/3", "2024/6"]
    mali = [i for i in oturum.istekler if "financialGroup" in i]
    assert all(i["financialGroup"] == "UFRS" for i in mali[1:])


def test_guncellemede_yalniz_yeni_donem_istenir():
    eski = {"sembol": "THYAO", "grup": "XI_29", "donemler": {"2024/6": {"toplam_varlik": 1}},
            "fiyat": []}
    oturum = SahteOturum({"XI_29": _satirlar({"1BL": [7, 6]})})
    kayit = b.hisse_topla("THYAO", eski, date(2024, 12, 15), oturum, ilk_yil=2023)
    mali = [i for i in oturum.istekler if "financialGroup" in i]
    assert len(mali) == 1
    assert (mali[0]["year1"], mali[0]["period1"], mali[0]["year2"], mali[0]["period2"]) == (2024, 9, 2024, 6)
    assert kayit["donemler"]["2024/9"]["toplam_varlik"] == 7
    assert kayit["donemler"]["2024/6"]["toplam_varlik"] == 6   # yeniden açıklananı tazeler


def test_fiyat_ay_sonlari_ve_son_gun_saklanir():
    fiyat = [{"HGDG_TARIH": "30-01-2024", "HGDG_KAPANIS": 9.0, "PD": 90.0},
             {"HGDG_TARIH": "31-01-2024", "HGDG_KAPANIS": 10.0, "PD": 100.0},
             {"HGDG_TARIH": "01-02-2024", "HGDG_KAPANIS": 11.0, "PD": 110.0},
             {"HGDG_TARIH": "02-02-2024", "HGDG_KAPANIS": 12.0, "PD": None}]
    assert b.fiyat_ozeti(fiyat) == [["2024-01-31", 10.0, 100.0], ["2024-02-02", 12.0, None]]


def test_kaydet_ve_oku(tmp_path):
    kayit = {"sembol": "THYAO", "grup": "XI_29", "donemler": {}, "fiyat": []}
    b.kaydet(tmp_path, kayit)
    assert b.oku(tmp_path, "THYAO") == kayit
    assert b.oku(tmp_path, "YOKK") is None
    assert json.loads((tmp_path / "THYAO.json").read_text())["sembol"] == "THYAO"


def test_main_sure_dolunca_durur_eksikleri_once_alir(tmp_path):
    b.kaydet(tmp_path, {"sembol": "ESKI", "grup": "XI_29", "donemler": {"2024/9": {}}, "fiyat": [],
                        "guncelleme": "2024-12-01"})
    sirasi = []

    def sahte_topla(sembol, eski, bugun, oturum, ilk_yil=None):
        sirasi.append(sembol)
        return {"sembol": sembol, "grup": "XI_29", "donemler": {}, "fiyat": []}

    kod = b.main(["ESKI", "YENI", "--klasor", str(tmp_path), "--isci", "1"],
                 toplayici=sahte_topla, bugun=date(2024, 12, 15))
    assert kod == 0
    assert sirasi == ["YENI", "ESKI"]
    assert (tmp_path / "YENI.json").exists()


def test_main_hisse_hatasi_digerlerini_durdurmaz(tmp_path):
    def sahte_topla(sembol, eski, bugun, oturum, ilk_yil=None):
        if sembol == "BOZUK":
            raise RuntimeError("ağ")
        return {"sembol": sembol, "grup": "XI_29", "donemler": {}, "fiyat": []}

    kod = b.main(["BOZUK", "IYI", "--klasor", str(tmp_path), "--isci", "1"],
                 toplayici=sahte_topla, bugun=date(2024, 12, 15))
    assert kod == 0  # tek tük hata normal (ör. işlem görmeyen hisse); iş kırmızı bitmez
    assert (tmp_path / "IYI.json").exists() and not (tmp_path / "BOZUK.json").exists()


def test_guncellemede_son_iki_yildaki_bosluk_yeniden_istenir():
    eski = {"sembol": "GARAN", "grup": "UFRS", "fiyat": [],
            "donemler": {"2024/9": {"toplam_varlik": 1}, "2024/3": {"toplam_varlik": 1},
                         "2024/12": {"toplam_varlik": 1}}}
    oturum = SahteOturum({"UFRS": _satirlar({"1Z": [5]})})
    kayit = b.hisse_topla("GARAN", eski, date(2025, 2, 1), oturum, ilk_yil=2023)
    mali = [i for i in oturum.istekler if "financialGroup" in i]
    assert len(mali) == 1 and (mali[0]["year1"], mali[0]["period1"]) == (2024, 6)
    assert "year2" not in mali[0]
    assert kayit["donemler"]["2024/6"]["toplam_varlik"] == 5
