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


def gunluk(degerler: dict) -> pd.Series:
    return pd.Series(list(degerler.values()), index=pd.to_datetime(list(degerler)), dtype=float)


IST_18_09 = pd.Timestamp("2026-12-09 18:09:58", tz="Europe/Istanbul")


def test_gunluk_mum_gelmediyse_son_fiyat_o_gunun_kapanisi_olarak_eklenir():
    # 2026-12-10 sabahı Yahoo 9 Aralık günlük mumunu vermedi; ekran 8 Aralık'ta kaldı.
    # Oysa grafik meta'sında 9 Aralık 18:09 son fiyatı (seans kapanışı) vardı.
    seri = gunluk({"2026-12-05": 317.25, "2026-12-08": 309.75})
    meta = {"regularMarketPrice": 309.5, "regularMarketTime": IST_18_09}
    sonuc = p.son_fiyati_ekle(seri, meta)
    assert sonuc.index[-1] == pd.Timestamp("2026-12-09")
    assert sonuc.tolist() == [317.25, 309.75, 309.5]


def test_son_fiyat_son_mumla_ayni_gunse_o_gunun_degeri_guncellenir():
    seri = gunluk({"2026-12-08": 309.75, "2026-12-09": 300.0})
    meta = {"regularMarketPrice": 309.5, "regularMarketTime": IST_18_09}
    assert p.son_fiyati_ekle(seri, meta).tolist() == [309.75, 309.5]


def test_son_fiyat_yoksa_ya_da_eskiyse_seri_degismez():
    seri = gunluk({"2026-12-09": 309.75, "2026-12-10": 311.0})
    assert p.son_fiyati_ekle(seri, {}).tolist() == [309.75, 311.0]
    eski = {"regularMarketPrice": 1.0, "regularMarketTime": IST_18_09}
    assert p.son_fiyati_ekle(seri, eski).tolist() == [309.75, 311.0]


def test_son_fiyat_zamani_saniye_olarak_gelirse_borsa_saatiyle_gun_bulunur():
    seri = gunluk({"2026-12-08": 309.75})
    meta = {"regularMarketPrice": 309.5, "regularMarketTime": int(IST_18_09.timestamp()),
            "exchangeTimezoneName": "Europe/Istanbul"}
    assert p.son_fiyati_ekle(seri, meta).index[-1] == pd.Timestamp("2026-12-09")


def test_hic_mum_yoksa_yalniz_son_fiyat_kullanilir():
    meta = {"regularMarketPrice": 309.5, "regularMarketTime": IST_18_09}
    sonuc = p.son_fiyati_ekle(pd.Series(dtype=float), meta)
    assert sonuc.tolist() == [309.5]


def test_resmi_onceki_kapanis_eksik_gunu_tamamlar_degisim_ona_gore():
    # 10 Aralık 10:32: Yahoo günlük seride 9 Aralık yok, 10 Aralık var; değişim 8 Aralık'a
    # göre %5,1 çıkıyordu. Resmi önceki kapanış (9 Aralık) 350,00.
    seri = gunluk({"2026-12-08": 331.75, "2026-12-10": 348.25})
    meta = {"regularMarketPrice": 348.75, "regularMarketPreviousClose": 350.0,
            "regularMarketTime": pd.Timestamp("2026-12-10 10:32", tz="Europe/Istanbul")}
    sonuc = p.son_fiyati_ekle(seri, meta)
    assert sonuc.index[-2:].tolist() == [pd.Timestamp("2026-12-09"), pd.Timestamp("2026-12-10")]
    assert sonuc.tolist()[-2:] == [350.0, 348.75]


def test_resmi_onceki_kapanis_onceki_gun_mumunun_ustune_yazar():
    seri = gunluk({"2026-12-09": 349.9, "2026-12-10": 348.25})
    meta = {"regularMarketPrice": 348.75, "regularMarketPreviousClose": 350.0,
            "regularMarketTime": pd.Timestamp("2026-12-10 10:32", tz="Europe/Istanbul")}
    assert p.son_fiyati_ekle(seri, meta).tolist() == [350.0, 348.75]


def test_pazartesi_onceki_kapanis_cuma_gunune_yazilir():
    seri = gunluk({"2026-12-03": 100.0})
    meta = {"regularMarketPrice": 103.0, "regularMarketPreviousClose": 102.0,
            "regularMarketTime": pd.Timestamp("2026-12-07 11:00", tz="Europe/Istanbul")}
    sonuc = p.son_fiyati_ekle(seri, meta)
    assert sonuc.index.tolist() == [pd.Timestamp(d) for d in ("2026-12-03", "2026-12-04", "2026-12-07")]


class SahteTicker:
    VERI = {
        "THYAO.IS": (gunluk({"2026-12-05": 317.25, "2026-12-08": 309.75}),
                     {"regularMarketPrice": 309.5, "regularMarketTime": IST_18_09}),
        "XU100.IS": (gunluk({"2026-12-08": 10665.3, "2026-12-09": 10812.2}), {}),
    }

    def __init__(self, sembol):
        if sembol == "BOZUK.IS":
            raise OSError("bağlantı koptu")
        self.sembol = sembol
        self.history_metadata = {}

    def history(self, **kw):
        seri, meta = self.VERI.get(self.sembol, (pd.Series(dtype=float), {}))
        self.history_metadata = meta
        idx = seri.index.tz_localize("Europe/Istanbul")
        return pd.DataFrame({"Close": seri.values}, index=idx)


def test_yahoo_kapanislari_sembol_basina_mum_ve_son_fiyati_birlestirir(monkeypatch):
    monkeypatch.setattr(p.yf, "Ticker", SahteTicker)
    monkeypatch.setattr(p, "fiyat_ozetleri", lambda semboller: {})
    tablo = p.yahoo_kapanislari(["THYAO.IS", "XU100.IS", "BOZUK.IS", "YOK.IS"])
    assert set(tablo.columns) == {"THYAO.IS", "XU100.IS"}
    assert tablo["THYAO.IS"].dropna().tolist() == [317.25, 309.75, 309.5]
    assert tablo["XU100.IS"].dropna().tolist() == [10665.3, 10812.2]
    v = p.piyasa_verisi(tablo, ["THYAO"], ZAMAN)
    assert v["hisseler"][0]["tarih"] == "2026-12-09"
    assert v["hisseler"][0]["degisim_yuzde"] == pytest.approx((309.5 / 309.75 - 1) * 100, abs=1e-3)


def test_yahoo_kapanislari_fiyat_ozetini_grafik_metasina_tercih_eder(monkeypatch):
    monkeypatch.setattr(p.yf, "Ticker", SahteTicker)
    ozet = {"THYAO.IS": {"regularMarketPrice": 313.0, "regularMarketPreviousClose": 309.5,
                         "regularMarketTime": int(pd.Timestamp("2026-12-10 10:32", tz="Europe/Istanbul").timestamp()),
                         "exchangeTimezoneName": "Europe/Istanbul"}}
    monkeypatch.setattr(p, "fiyat_ozetleri", lambda semboller: ozet)
    tablo = p.yahoo_kapanislari(["THYAO.IS"])
    v = p.piyasa_verisi(tablo, ["THYAO"], ZAMAN)
    h = v["hisseler"][0]
    assert (h["tarih"], h["fiyat"]) == ("2026-12-10", 313.0)
    assert h["degisim_yuzde"] == pytest.approx((313.0 / 309.5 - 1) * 100, abs=1e-3)
