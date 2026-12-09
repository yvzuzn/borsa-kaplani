"""Piyasa ekranı verisi (src/piyasa_aktar.py): endeks, döviz, gram altın ve BIST 100
hisselerinin o anki (Yahoo ~15 dk gecikmeli) fiyatı ile önceki kapanışa göre değişimi."""
import json
from datetime import datetime

import pandas as pd
import pytest

from src import piyasa_aktar as p
from src.ayarlar import IST

ZAMAN = datetime(2026, 12, 9, 12, 15, tzinfo=IST)


def kapanislar(satirlar: dict) -> pd.DataFrame:
    """{sembol: [kapanış, ...]} → tarih index'li geniş tablo (yf.download 'Close' biçimi)."""
    uzunluk = max(len(v) for v in satirlar.values())
    tarihler = pd.date_range(end="2026-12-09", periods=uzunluk, freq="B")
    return pd.DataFrame({k: [None] * (uzunluk - len(v)) + v for k, v in satirlar.items()}, index=tarihler)


def tam_tablo(**ek):
    temel = {"XU100.IS": [10000.0, 10100.0], "USDTRY=X": [40.0, 40.4],
             "EURTRY=X": [45.0, 44.55], "GC=F": [3110.35, 3110.35],
             "THYAO.IS": [300.0, 330.0], "ASELS.IS": [100.0, 95.0]}
    temel.update(ek)
    return kapanislar(temel)


def test_gosterge_degerleri_ve_degisimleri_gercek_hesap():
    v = p.piyasa_verisi(tam_tablo(), ["THYAO", "ASELS"], ZAMAN)
    g = {x["kod"]: x for x in v["gostergeler"]}
    assert g["XU100"]["deger"] == 10100.0
    assert g["XU100"]["degisim_yuzde"] == pytest.approx(1.0)
    assert g["USDTRY"]["degisim_yuzde"] == pytest.approx(1.0)
    assert g["EURTRY"]["degisim_yuzde"] == pytest.approx(-1.0)
    # gram altın = ons (USD) × dolar ÷ 31,1035
    assert g["GRAM_ALTIN"]["deger"] == pytest.approx(3110.35 * 40.4 / 31.1035, rel=1e-6)
    assert g["GRAM_ALTIN"]["degisim_yuzde"] == pytest.approx(1.0, rel=1e-6)
    assert "31,1035" in g["GRAM_ALTIN"]["aciklama"]
    assert [x["kod"] for x in v["gostergeler"]] == ["XU100", "USDTRY", "EURTRY", "GRAM_ALTIN"]


def test_hisseler_fiyat_degisim_ve_tarih():
    v = p.piyasa_verisi(tam_tablo(), ["THYAO", "ASELS"], ZAMAN)
    h = {x["sembol"]: x for x in v["hisseler"]}
    assert h["THYAO"] == {"sembol": "THYAO", "fiyat": 330.0, "degisim_yuzde": pytest.approx(10.0),
                          "tarih": "2026-12-09"}
    assert h["ASELS"]["degisim_yuzde"] == pytest.approx(-5.0)
    assert v["zaman"] == "2026-12-09T12:15:00+03:00"
    assert "gecikmeli" in v["kaynak"]


def test_bugun_islem_yoksa_son_islem_gunu_ve_onceki_gunle_karsilastirilir():
    # Bugün veri gelmemiş hisse: son geçerli gün ile ondan önceki gün.
    tablo = tam_tablo(**{"THYAO.IS": [300.0, 330.0, None]})
    tablo = tablo.iloc[-3:]
    v = p.piyasa_verisi(tablo, ["THYAO"], ZAMAN)
    h = v["hisseler"][0]
    assert h["fiyat"] == 330.0
    assert h["degisim_yuzde"] == pytest.approx(10.0)
    assert h["tarih"] == "2026-12-08"


def test_verisi_hic_olmayan_hisse_listeye_girmez_ama_eksik_olarak_yazilir():
    v = p.piyasa_verisi(tam_tablo(), ["THYAO", "YOKSA"], ZAMAN)
    assert [x["sembol"] for x in v["hisseler"]] == ["THYAO"]
    assert v["eksik"] == ["YOKSA"]


def test_tek_gun_verisi_varsa_degisim_none_uydurulmaz():
    tablo = tam_tablo(**{"THYAO.IS": [None, 330.0]})
    v = p.piyasa_verisi(tablo, ["THYAO"], ZAMAN)
    assert v["hisseler"][0]["degisim_yuzde"] is None


def test_altin_ya_da_dolar_yoksa_gram_altin_hesaplanmaz():
    tablo = tam_tablo().drop(columns=["GC=F"])
    v = p.piyasa_verisi(tablo, [], ZAMAN)
    kodlar = [x["kod"] for x in v["gostergeler"]]
    assert "GRAM_ALTIN" not in kodlar and "XU100" in kodlar


def test_main_json_yazar_ve_indiriciye_tum_yahoo_sembollerini_verir(tmp_path):
    dosya = tmp_path / "bist100.txt"
    dosya.write_text("# yorum\nTHYAO\nASELS\n", encoding="utf-8")
    istenen = []

    def indirici(semboller):
        istenen.extend(semboller)
        return tam_tablo()

    kod = p.main(["--klasor", str(tmp_path / "v"), "--dosya", str(dosya)], indirici=indirici, simdi=ZAMAN)
    assert kod == 0
    assert set(istenen) == {"XU100.IS", "USDTRY=X", "EURTRY=X", "GC=F", "THYAO.IS", "ASELS.IS"}
    veri = json.loads((tmp_path / "v" / "piyasa.json").read_text(encoding="utf-8"))
    assert len(veri["hisseler"]) == 2


def test_main_hic_hisse_verisi_yoksa_eski_dosyayi_bozmaz_kod_1(tmp_path):
    dosya = tmp_path / "bist100.txt"
    dosya.write_text("THYAO\n", encoding="utf-8")
    eski = tmp_path / "v" / "piyasa.json"
    eski.parent.mkdir()
    eski.write_text('{"eski": true}', encoding="utf-8")
    kod = p.main(["--klasor", str(tmp_path / "v"), "--dosya", str(dosya)],
                 indirici=lambda s: pd.DataFrame(), simdi=ZAMAN)
    assert kod == 1
    assert json.loads(eski.read_text(encoding="utf-8")) == {"eski": True}


def test_main_indirme_hatasi_kod_1(tmp_path):
    dosya = tmp_path / "bist100.txt"
    dosya.write_text("THYAO\n", encoding="utf-8")

    def patla(_):
        raise OSError("bağlantı yok")
    assert p.main(["--klasor", str(tmp_path), "--dosya", str(dosya)], indirici=patla, simdi=ZAMAN) == 1


def test_yahoo_toplu_indirme_kapanis_tablosunu_dondurur(monkeypatch):
    # yf.download çok sembolde (alan, sembol) iki katlı kolon döndürür.
    tarihler = pd.date_range("2026-12-08", periods=2, freq="B")
    kolonlar = pd.MultiIndex.from_product([["Close", "Open"], ["THYAO.IS", "XU100.IS"]])
    ham = pd.DataFrame([[1, 2, 3, 4], [5, 6, 7, 8]], index=tarihler, columns=kolonlar, dtype=float)
    cagri = {}

    def sahte(semboller, **kw):
        cagri.update(kw, semboller=semboller)
        return ham
    monkeypatch.setattr(p.yf, "download", sahte)
    tablo = p.yahoo_kapanislari(["THYAO.IS", "XU100.IS"])
    assert list(tablo.columns) == ["THYAO.IS", "XU100.IS"]
    assert tablo["THYAO.IS"].tolist() == [1.0, 5.0]
    assert cagri["progress"] is False
