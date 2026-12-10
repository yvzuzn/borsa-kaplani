"""Mum formasyonlarının geçmiş başarısı ve mum puanı (src/tahmin/mum_istatistik.py)."""
import numpy as np
import pandas as pd
import pytest

from src.tahmin import mum_istatistik as mi
from src.tahmin.mum_katalog import KODLAR


def _olay(kod, gunler, getiriler, sembol="AAA"):
    return pd.DataFrame({"kod": kod, "sembol": sembol, "ileri_getiri": getiriler},
                        index=pd.DatetimeIndex(gunler))


GUNLER = pd.bdate_range("2021-01-04", periods=1000)
# Tüm günler: yarısı yükseliş yarısı düşüş
TUM = pd.Series(np.where(np.arange(1000) % 2 == 0, 0.01, -0.01), index=GUNLER)
BOLME = GUNLER[600]


def test_hep_yukselen_formasyon_ise_yarar_ve_puani_yuksek():
    gun = GUNLER[::10]  # 100 olay, keşif ve doğrulamada
    olaylar = _olay("cekic", gun, 0.02)
    ist = mi.istatistik(olaylar, TUM, BOLME)
    c = ist["formasyonlar"]["cekic"]
    assert c["sonuc"] == "İşe yarıyor"
    assert c["olay"] == 100
    assert c["yukselis"] == pytest.approx(100)
    assert c["dogrulama_olay"] == 40 and c["dogrulama_yukselis"] == pytest.approx(100)
    p = mi.mum_puani(["cekic"], ist)
    assert p["puan"] == pytest.approx(10.0)
    assert p["kullanilan"] == ["cekic"]
    assert "Çekiç" in p["dayanak"]


def test_rastgele_formasyon_ise_yaramaz_ve_puan_tum_gunlerin_orani():
    gun = GUNLER[::10]
    olaylar = _olay("kayan_yildiz", gun, np.where(np.arange(100) % 2 == 0, 0.01, -0.01))
    ist = mi.istatistik(olaylar, TUM, BOLME)
    k = ist["formasyonlar"]["kayan_yildiz"]
    assert k["sonuc"] == "İşe yaramıyor"
    assert k["isabet"] == pytest.approx(50) and k["baz_isabet"] == pytest.approx(50)
    p = mi.mum_puani(["kayan_yildiz"], ist)
    assert p["puan"] == pytest.approx(5.0)  # tüm günlerin yükselme oranı %50
    assert p["kullanilan"] == []


def test_az_olay_yetersiz_ornek_yonsuz_formasyon_yon_iddiasi_yok():
    olaylar = pd.concat([_olay("cekic", GUNLER[:5], 0.02), _olay("doji", GUNLER[::10], 0.01)])
    ist = mi.istatistik(olaylar, TUM, BOLME)
    assert ist["formasyonlar"]["cekic"]["sonuc"] == "Yetersiz örnek"
    assert ist["formasyonlar"]["doji"]["sonuc"] == "Yön iddiası yok"
    assert ist["formasyonlar"]["tekme_boga"]["olay"] == 0  # hiç görülmeyen de listede
    assert set(ist["formasyonlar"]) == set(KODLAR)


def test_ayni_gun_farkli_hisselerdeki_olay_tek_gozlem():
    gun = GUNLER[::10]
    olaylar = pd.concat([_olay("cekic", gun, 0.02, "AAA"), _olay("cekic", gun, 0.04, "BBB")])
    c = mi.istatistik(olaylar, TUM, BOLME)["formasyonlar"]["cekic"]
    assert c["olay"] == 100
    assert c["ort_getiri"] == pytest.approx(3.0)


def test_kesifte_gecip_dogrulamada_tutmayan():
    kesif = _olay("cekic", GUNLER[:600:10], 0.02)
    dog = _olay("cekic", GUNLER[600::10], np.where(np.arange(40) % 2 == 0, 0.01, -0.01))
    c = mi.istatistik(pd.concat([kesif, dog]), TUM, BOLME)["formasyonlar"]["cekic"]
    assert c["sonuc"] == "Doğrulamada tutmadı"
    assert mi.mum_puani(["cekic"], mi.istatistik(pd.concat([kesif, dog]), TUM, BOLME))["kullanilan"] == []


def test_dusus_formasyonu_ise_yararsa_puani_dusuk():
    olaylar = _olay("kayan_yildiz", GUNLER[::10], -0.02)
    ist = mi.istatistik(olaylar, TUM, BOLME)
    assert ist["formasyonlar"]["kayan_yildiz"]["sonuc"] == "İşe yarıyor"
    assert mi.mum_puani(["kayan_yildiz"], ist)["puan"] == pytest.approx(0.0)


def test_formasyon_yoksa_puan_tum_gunlerden():
    ist = mi.istatistik(_olay("cekic", GUNLER[:1], 0.01), TUM, BOLME)
    p = mi.mum_puani([], ist)
    assert p["puan"] == pytest.approx(5.0)
    assert "formasyon yok" in p["dayanak"]


def test_olaylar_ayni_hissede_ufuk_icinde_tekrari_atar():
    n = 60
    k = 100 + np.arange(n) * 0.0
    df = pd.DataFrame({"acilis": k, "en_yuksek": k + 1, "en_dusuk": k - 1, "kapanis": k,
                       "hacim": 1000.0}, index=pd.bdate_range("2026-01-05", periods=n))
    o = mi.olaylar(df, "AAA", ufuk=5)
    dojiler = o[o["kod"] == "doji"]
    assert len(dojiler) > 0
    araliklar = np.diff([df.index.get_loc(t) for t in dojiler.index])
    assert (araliklar >= 5).all()
    assert dojiler.index.max() <= df.index[-6]  # ufku dolmamış gün alınmaz
    assert set(o.columns) >= {"kod", "sembol", "ileri_getiri"}


def test_json_icin_katalog_ve_istatistik_birlesir():
    ist = mi.istatistik(_olay("cekic", GUNLER[::10], 0.02), TUM, BOLME)
    j = mi.katalog_json(ist)
    assert len(j["formasyonlar"]) == len(KODLAR)
    cekic = next(f for f in j["formasyonlar"] if f["kod"] == "cekic")
    assert cekic["ad"] == "Çekiç (Hammer)" and cekic["sonuc"] == "İşe yarıyor"
    assert "gruplar" in j and "aciklama" in j


def test_mum_yorumu_formasyonu_aciklar_ve_gecmisini_soyler():
    ist = mi.istatistik(_olay("cekic", GUNLER[::10], 0.02), TUM, BOLME)
    ist["hisse_sayisi"] = 3
    y = mi.mum_yorumu(["cekic"], ist)
    assert "Çekiç (Hammer)" in y and "Yükseliş dönüşü" in y
    assert "100 kez" in y and "İşe yarıyor" in y
    assert "10 üzerinden 10,0" in y


def test_mum_yorumu_formasyon_yoksa_ve_istatistik_yoksa():
    ist = mi.istatistik(_olay("cekic", GUNLER[:1], 0.01), TUM, BOLME)
    assert "formasyonu oluşmadı" in mi.mum_yorumu([], ist)
    y = mi.mum_yorumu(["cekic"], None)
    assert "Çekiç" in y and "henüz test edilmedi" in y


def test_istatistik_oku_dosya_yoksa_none(tmp_path):
    assert mi.istatistik_oku(tmp_path / "yok.json") is None
    yol = tmp_path / "ist.json"
    yol.write_text('{"formasyonlar": {}}', encoding="utf-8")
    assert mi.istatistik_oku(yol) == {"formasyonlar": {}}


def test_formasyon_yoksa_puan_dogrulama_donemindeki_tum_gunlerden():
    tum = TUM.copy()
    tum[tum.index >= BOLME] = 0.01  # doğrulama döneminde her gün yükseliş
    ist = mi.istatistik(_olay("cekic", GUNLER[:1], 0.01), tum, BOLME)
    assert ist["dogrulama_baz_yukselis"] == pytest.approx(100)
    assert ist["dogrulama_gun"] == 400
    assert mi.mum_puani([], ist)["puan"] == pytest.approx(10.0)
