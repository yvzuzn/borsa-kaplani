"""Model (sanal) portföy: uygulamanın önerileriyle, önceden yazılmış kurallarla kâğıt üstünde al-sat."""
import json
from datetime import date

import pandas as pd
import pytest

from src import sanal_portfoy as sp


def tablo(satirlar):
    """[(tarih, açılış, kapanış), ...] → veri tablosu."""
    df = pd.DataFrame(
        [{"acilis": a, "en_yuksek": max(a, k), "en_dusuk": min(a, k), "kapanis": k, "hacim": 1000}
         for _, a, k in satirlar],
        index=pd.Index([date.fromisoformat(t) for t, _, _ in satirlar], name="tarih"),
    )
    return df


def aday(ihtimal, tarih, yuzde_5=1.0):
    return {"beklenen": {"ihtimal_5": ihtimal, "ihtimal_5_ornek": 40, "yuzde_5": yuzde_5, "tarih": tarih}}


# --- Aday seçimi -------------------------------------------------------------------

def test_adaylar_esigi_gecen_guncel_hisseler_ihtimale_gore():
    ozet = {
        "AAA": aday(70, "2026-12-11"),
        "BBB": aday(60, "2026-12-11"),
        "CCC": aday(54.9, "2026-12-11"),           # eşik altı
        "DDD": aday(90, "2026-12-10"),             # tahmini eski: o gün yenilenmedi
        "EEE": aday(60, "2026-12-11", yuzde_5=3),  # eşitlikte beklenen % büyük önce
        "FFF": {"fiyat": 10},                      # tahmini yok
    }
    assert sp.adaylar(ozet, "2026-12-11") == ["AAA", "EEE", "BBB"]


def test_karar_gunu_en_yeni_tahmin_tarihi():
    ozet = {"AAA": aday(70, "2026-12-11"), "BBB": aday(60, "2026-12-10"), "C": {"fiyat": 1}}
    assert sp.karar_gunu(ozet) == "2026-12-11"
    assert sp.karar_gunu({}) is None


# --- Bir günün işlenmesi -----------------------------------------------------------

def test_ilk_gun_yalniz_emir_yazar_islem_yapmaz():
    durum = sp.yeni_durum()
    fiyat = {"AAA": tablo([("2026-12-11", 10, 10)])}
    d = sp.gun_isle(durum, "2026-12-11", fiyat, ["AAA"], endeks=10000)
    assert d["baslangic"] == "2026-12-11"
    assert d["nakit"] == sp.BASLANGIC_SERMAYESI
    assert d["pozisyonlar"] == []
    assert d["emirler"] == [{"tur": "alis", "sembol": "AAA", "karar": "2026-12-11", "neden": "Öneri listesinde"}]
    assert d["gunluk"] == [{"tarih": "2026-12-11", "deger": 100000.0, "endeks": 10000.0}]


def test_alis_ertesi_gun_acilisindan_esit_payla_komisyonlu():
    d = sp.gun_isle(sp.yeni_durum(), "2026-12-11",
                    {"AAA": tablo([("2026-12-11", 10, 10)]), "BBB": tablo([("2026-12-11", 20, 20)])},
                    ["AAA", "BBB"], endeks=10000)
    fiyat = {
        "AAA": tablo([("2026-12-11", 10, 10), ("2026-12-14", 11, 12)]),
        "BBB": tablo([("2026-12-11", 20, 20), ("2026-12-14", 25, 24)]),
    }
    d = sp.gun_isle(d, "2026-12-14", fiyat, ["AAA", "BBB"], endeks=10100)
    # Boş 5 yerden her biri nakit/5 = 20.000 TL; komisyonla tam adet
    adet_a = int(20000 // (11 * (1 + sp.KOMISYON)))
    adet_b = int(20000 // (25 * (1 + sp.KOMISYON)))
    poz = {p["sembol"]: p for p in d["pozisyonlar"]}
    assert poz["AAA"]["adet"] == adet_a and poz["AAA"]["alis_fiyati"] == 11
    assert poz["AAA"]["alis_tarihi"] == "2026-12-14"
    assert poz["BBB"]["adet"] == adet_b
    maliyet = adet_a * 11 * (1 + sp.KOMISYON) + adet_b * 25 * (1 + sp.KOMISYON)
    assert d["nakit"] == pytest.approx(100000 - maliyet, abs=0.01)
    assert [i["tur"] for i in d["islemler"]] == ["alis", "alis"]
    son = d["gunluk"][-1]
    assert son["tarih"] == "2026-12-14"
    assert son["deger"] == pytest.approx(d["nakit"] + adet_a * 12 + adet_b * 24, abs=0.01)
    # Hâlâ listede olanlar için yeni alış emri yazılmaz
    assert d["emirler"] == []


def test_ayni_gun_ikinci_kez_islenmez():
    fiyat = {"AAA": tablo([("2026-12-11", 10, 10)])}
    d = sp.gun_isle(sp.yeni_durum(), "2026-12-11", fiyat, ["AAA"], endeks=1)
    assert sp.gun_isle(d, "2026-12-11", fiyat, ["BBB"], endeks=1) == d
    assert sp.gun_isle(d, "2026-12-10", fiyat, ["BBB"], endeks=1) == d


def test_en_fazla_bes_hisse():
    semboller = [f"S{i}" for i in range(8)]
    fiyat = {s: tablo([("2026-12-11", 10, 10)]) for s in semboller}
    d = sp.gun_isle(sp.yeni_durum(), "2026-12-11", fiyat, semboller, endeks=1)
    assert [e["sembol"] for e in d["emirler"]] == semboller[:sp.EN_FAZLA_HISSE]


def _alinmis(gunler_kapanis, aday_listesi_son):
    """AAA 2026-12-11'de seçilir, 12-14 açılışta 10 TL'den alınır, sonra verilen kapanışlar."""
    tarihler = ["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21"]
    satirlar = [("2026-12-11", 10, 10)]
    d = sp.gun_isle(sp.yeni_durum(), "2026-12-11", {"AAA": tablo(satirlar)}, ["AAA"], endeks=1)
    for t, k in zip(tarihler, gunler_kapanis):
        satirlar.append((t, 10 if t == "2026-12-14" else k, k))
        liste = aday_listesi_son if t == tarihler[len(gunler_kapanis) - 1] else ["AAA"]
        d = sp.gun_isle(d, t, {"AAA": tablo(satirlar)}, liste, endeks=1)
    return d


def test_listeden_cikan_hisse_5_islem_gunu_dolmadan_satilmaz():
    d = _alinmis([10, 10, 10, 10], [])  # 4. işlem gününde listeden çıktı
    assert d["emirler"] == []
    assert len(d["pozisyonlar"]) == 1


def test_listeden_cikan_hisse_5_islem_gunu_dolunca_ertesi_acilista_satilir():
    d = _alinmis([10, 10, 10, 10, 10], [])
    assert d["emirler"] == [{"tur": "satis", "sembol": "AAA", "karar": "2026-12-18",
                             "neden": "5 işlem günü doldu, öneri listesinden çıktı"}]
    satirlar = [("2026-12-11", 10, 10), ("2026-12-14", 10, 10), ("2026-12-15", 10, 10),
                ("2026-12-16", 10, 10), ("2026-12-17", 10, 10), ("2026-12-18", 10, 10),
                ("2026-12-21", 12, 13)]
    adet = d["pozisyonlar"][0]["adet"]
    nakit = d["nakit"]
    d = sp.gun_isle(d, "2026-12-21", {"AAA": tablo(satirlar)}, [], endeks=1)
    assert d["pozisyonlar"] == []
    assert d["nakit"] == pytest.approx(nakit + adet * 12 * (1 - sp.KOMISYON), abs=0.01)
    satis = d["islemler"][-1]
    assert satis["tur"] == "satis" and satis["fiyat"] == 12 and satis["adet"] == adet
    assert satis["kz"] == pytest.approx(adet * 12 * (1 - sp.KOMISYON) - adet * 10 * (1 + sp.KOMISYON), abs=0.01)


def test_listede_kalan_hisse_tutulmaya_devam_eder():
    d = _alinmis([10, 10, 10, 10, 10, 10], ["AAA"])
    assert d["emirler"] == [] and len(d["pozisyonlar"]) == 1


def test_zarar_kes_yuzde_15():
    d = _alinmis([9], ["AAA"])           # %10 düşüş: tutulur
    assert d["emirler"] == []
    d = _alinmis([8.5], ["AAA"])         # %15 düşüş: listede olsa da satılır
    assert d["emirler"][0]["tur"] == "satis"
    assert d["emirler"][0]["neden"] == "Zarar kes: alış fiyatının %15 altına indi"


def test_bos_yer_listede_siradaki_hisseyle_dolar():
    d = _alinmis([10, 10, 10, 10, 10], ["BBB"])
    assert [(e["tur"], e["sembol"]) for e in d["emirler"]] == [("satis", "AAA"), ("alis", "BBB")]


def test_islem_gormeyen_hissenin_alis_emri_iptal_satisi_bekler():
    d = sp.gun_isle(sp.yeni_durum(), "2026-12-11", {"AAA": tablo([("2026-12-11", 10, 10)])},
                    ["AAA"], endeks=1)
    d = sp.gun_isle(d, "2026-12-14", {"AAA": tablo([("2026-12-11", 10, 10)])}, [], endeks=1)
    assert d["pozisyonlar"] == [] and d["emirler"] == []
    assert d["iptaller"][-1] == {"tarih": "2026-12-14", "sembol": "AAA",
                                 "neden": "Ertesi gün işlem görmedi, alış yapılmadı"}


def test_satis_emri_hisse_islem_gorene_kadar_bekler():
    d = _alinmis([8], ["AAA"])  # zarar kes emri
    satirlar = [("2026-12-11", 10, 10), ("2026-12-14", 10, 8)]
    d2 = sp.gun_isle(d, "2026-12-15", {"AAA": tablo(satirlar)}, [], endeks=1)
    assert len(d2["pozisyonlar"]) == 1 and d2["emirler"][0]["tur"] == "satis"


def test_ozet_bist100e_gore_getiri():
    d = sp.gun_isle(sp.yeni_durum(), "2026-12-11", {"AAA": tablo([("2026-12-11", 10, 10)])},
                    ["AAA"], endeks=10000)
    d["gunluk"].append({"tarih": "2026-12-14", "deger": 103000.0, "endeks": 10100.0})
    o = sp.ozet(d)
    assert o["getiri_yuzde"] == pytest.approx(3.0)
    assert o["endeks_yuzde"] == pytest.approx(1.0)
    assert o["fark_puan"] == pytest.approx(2.0)


def test_ozet_endeks_eksikse_none():
    d = sp.yeni_durum()
    d["gunluk"] = [{"tarih": "2026-12-11", "deger": 100000.0, "endeks": None}]
    assert sp.ozet(d)["endeks_yuzde"] is None


# --- Komut -------------------------------------------------------------------------

def test_main_arsivi_ve_web_dosyasini_yazar_ikinci_calismada_islemez(tmp_path):
    klasor = tmp_path / "veri"
    klasor.mkdir()
    (klasor / "ozet.json").write_text(json.dumps({"AAA": aday(70, "2026-12-11")}), encoding="utf-8")
    (klasor / "piyasa.json").write_text(json.dumps(
        {"gostergeler": [{"kod": "XU100", "deger": 10000, "tarih": "2026-12-11"}]}), encoding="utf-8")
    arsiv = tmp_path / "arsiv" / "sanal_portfoy.json"
    okuyucu = lambda semboller: {"AAA": tablo([("2026-12-11", 10, 10)])}
    assert sp.main(["--klasor", str(klasor), "--arsiv", str(arsiv)], fiyat_okuyucu=okuyucu) == 0
    kayit = json.loads(arsiv.read_text(encoding="utf-8"))
    web = json.loads((klasor / "sanal_portfoy.json").read_text(encoding="utf-8"))
    assert kayit["son_gun"] == "2026-12-11" and kayit["emirler"][0]["sembol"] == "AAA"
    assert web["durum"] == kayit and web["kurallar"] == sp.KURALLAR
    assert web["ozet"]["deger"] == 100000.0
    assert sp.main(["--klasor", str(klasor), "--arsiv", str(arsiv)], fiyat_okuyucu=okuyucu) == 0
    assert json.loads(arsiv.read_text(encoding="utf-8")) == kayit


def test_main_arsiv_yoksa_web_kopyasindan_devam_eder(tmp_path):
    klasor = tmp_path / "veri"
    klasor.mkdir()
    d = sp.gun_isle(sp.yeni_durum(), "2026-12-11", {"AAA": tablo([("2026-12-11", 10, 10)])},
                    ["AAA"], endeks=1)
    (klasor / "sanal_portfoy.json").write_text(json.dumps({"durum": d}), encoding="utf-8")
    (klasor / "ozet.json").write_text(json.dumps({"AAA": aday(70, "2026-12-11")}), encoding="utf-8")
    arsiv = tmp_path / "arsiv" / "sanal_portfoy.json"
    sp.main(["--klasor", str(klasor), "--arsiv", str(arsiv)], fiyat_okuyucu=lambda s: {})
    assert json.loads(arsiv.read_text(encoding="utf-8"))["baslangic"] == "2026-12-11"


def test_main_tahmin_yoksa_hata_vermeden_cikar(tmp_path):
    klasor = tmp_path / "veri"
    klasor.mkdir()
    arsiv = tmp_path / "arsiv.json"
    assert sp.main(["--klasor", str(klasor), "--arsiv", str(arsiv)], fiyat_okuyucu=lambda s: {}) == 0
    assert not arsiv.exists()


def test_toplayici_sanal_adimi_kapanista_tahminden_sonra():
    from src import toplayici
    adlar = [ad for ad, _ in toplayici.varsayilan_adimlar()]
    assert adlar.index("sanal") > adlar.index("tahmin")
    assert "sanal" in toplayici.YALNIZ_KAPANISTA


def test_aksam_yenilenemeyen_seans_ici_tahmin_aday_olmaz():
    ozet = {"AAA": aday(70, "2026-12-15"),
            "BBB": {**aday(80, "2026-12-15"), "beklenen": {**aday(80, "2026-12-15")["beklenen"],
                                                           "seans_ici": "2026-12-15T15:15:00+03:00"}}}
    assert sp.adaylar(ozet, "2026-12-15") == ["AAA"]
