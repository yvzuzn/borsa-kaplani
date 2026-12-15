"""Hatalardan öğrenen düzeltme modeli (src/ogrenme.py).

Eski bilgi (ana modelin ihtimali) + yeni öğrenilen (düzeltme modeli) birlikte; walk-forward,
sızıntısız; yalnız geçmişte gerçekten iyileştirirse devreye girer.
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd
import pytest

from src import ogrenme as o
from src.ayarlar import IST


# --- Geçmiş ihtimal (sızıntısız) ---------------------------------------------------------

def sonuc_tablosu(n=120, tohum=0):
    r = np.random.default_rng(tohum)
    return pd.DataFrame({"olasilik": r.uniform(0.3, 0.7, n), "gercek": r.integers(0, 2, n)},
                        index=pd.bdate_range("2025-01-01", periods=n))


def test_gecmis_ihtimal_gelecegi_gormez():
    s = sonuc_tablosu()
    once = o.gecmis_ihtimaller(s, ufuk=5, en_az=40)
    degisik = s.copy()
    degisik.iloc[80:, degisik.columns.get_loc("gercek")] = 1 - degisik["gercek"].iloc[80:]
    sonra = o.gecmis_ihtimaller(degisik, ufuk=5, en_az=40)
    # 80. satırın sonucu en erken 85. günde bilinir: 84'e kadar hiçbir değer değişmemeli
    pd.testing.assert_series_equal(once.iloc[:85], sonra.iloc[:85])
    assert not once.iloc[85:].equals(sonra.iloc[85:])


def test_gecmis_ihtimal_yeterli_gecmis_yoksa_bos():
    s = sonuc_tablosu()
    g = o.gecmis_ihtimaller(s, ufuk=5, en_az=40)
    assert g.iloc[:44].isna().all()  # 0..43: bilinen satır < 40
    assert g.iloc[44:].notna().all()
    assert g.between(0, 100).iloc[44:].all()


def test_hisse_gecmisine_bugunun_tahmini_sonucsuz_eklenir():
    n = 320
    k = 100 * np.cumprod(1 + np.random.default_rng(1).normal(0, 0.01, n))
    df = pd.DataFrame({"acilis": k, "en_yuksek": k, "en_dusuk": k, "kapanis": k, "hacim": 1000.0},
                      index=pd.bdate_range("2025-01-01", periods=n))
    s = sonuc_tablosu(100).set_axis(df.index[-105:-5])
    t = o.hisse_gecmisi(df, s, 5, 0.6, 58.0)
    assert len(t) == 101
    son = t.iloc[-1]
    assert son["tarih"] == df.index[-1].date().isoformat()
    assert np.isnan(son["gercek"]) and son["ihtimal"] == 58.0
    assert set(o.BAGLAM) <= set(t.columns)
    assert t["rsi14"].notna().all()


# --- Havuz ve walk-forward ------------------------------------------------------------------

def sahte_havuz(hisse=40, gun=320, ufuk=5, yanlis_sektor=True, tohum=0, abartili=False):
    """Ana modelin ihtimali A sektöründe sistematik olarak yanlış (65 der, %30 yükselir);
    B sektöründe doğru. yanlis_sektor=False: her yerde iyi kalibre. abartili=True: her yerde
    aynı biçimde abartılı (%70 der, gerçekte %54; gerçek veride görülen durum)."""
    r = np.random.default_rng(tohum)
    gunler = [d.date().isoformat() for d in pd.bdate_range("2024-01-01", periods=gun)]
    satirlar = []
    for i in range(hisse):
        sektor = "A" if i % 2 == 0 else "B"
        for t in gunler:
            ih = float(r.uniform(35, 70))
            gercek_oran = (0.3 if ih >= 55 else 0.6) if (yanlis_sektor and sektor == "A") else ih / 100
            if abartili:
                gercek_oran = 0.5 + (ih - 50) / 500
            satirlar.append({"sembol": f"H{i}", "tarih": t, "ufuk": ufuk, "olasilik": ih / 100,
                             "ihtimal": ih, "gercek": float(r.random() < gercek_oran),
                             "rsi14": float(r.uniform(20, 80)), "sma50_uzaklik": float(r.normal(0, .05)),
                             "oynaklik_20": .02, "getiri_5": 0.0, "getiri_20": float(r.normal(0, .05)),
                             "sektor": sektor})
    h = pd.DataFrame(satirlar)
    h["sektor_kod"] = (h["sektor"] == "B").astype(float)
    h["piyasa_getiri20"] = h.groupby("tarih")["getiri_20"].transform("mean")
    h["piyasa_genislik"] = 0.5
    return h


class Kaydedici(o.DuzeltmeModeli):
    egitimler = []

    def fit(self, X, y):
        Kaydedici.egitimler.append(X["tarih"].max())
        return super().fit(X, y)


def test_walk_forward_egitimde_sonucu_belli_olmayani_kullanmaz():
    h = sahte_havuz(hisse=10, gun=150)
    Kaydedici.egitimler = []
    s = o.walk_forward(h, 5, model_kur=Kaydedici, min_egitim=500)
    assert not s.empty
    gunler = sorted(h["tarih"].unique())
    for ay, son in zip(sorted(s["tarih"].str[:7].unique()), Kaydedici.egitimler):
        ilk = next(g for g in gunler if g[:7] == ay)
        assert gunler.index(son) <= gunler.index(ilk) - 5


def test_karisim_agirligi_yalniz_gecmis_test_aylarindan():
    h = sahte_havuz(hisse=10, gun=150)
    s = o.walk_forward(h, 5, min_egitim=500)
    ilk_ay = s["tarih"].min()[:7]
    assert (s.loc[s["tarih"].str[:7] == ilk_ay, "agirlik"] == 0).all()  # önceki test ayı yok → yalnız eski
    assert np.allclose(s["karma"], s["agirlik"] * s["yeni"] + (1 - s["agirlik"]) * s["ham"])


def test_izotonik_tekduze_ve_gercek_orana_oturur():
    r = np.random.default_rng(0)
    x = r.uniform(0, 100, 20000)
    y = (r.random(20000) < 0.4 + x / 500).astype(float)   # gerçek oran %40..%60
    f = o.izotonik(x, y)
    p = f(np.array([0, 25, 50, 75, 100]))
    assert np.all(np.diff(p) >= 0)
    assert abs(p[2] - 0.5) < 0.03 and p[0] < 0.45 and p[-1] > 0.55
    assert o.izotonik([], [])(np.array([0.3])).tolist() == [0.5]


def test_walk_forward_kalibrasyon_yalniz_gecmisten():
    h = sahte_havuz(hisse=10, gun=150, abartili=True)
    s = o.walk_forward(h, 5, min_egitim=500)
    once = s.copy()
    h2 = h.copy()
    son_ay = s["tarih"].max()[:7]
    h2.loc[h2["tarih"].str[:7] == son_ay, "gercek"] = 1.0   # son ayın sonuçları değişse
    s2 = o.walk_forward(h2, 5, min_egitim=500)
    # son ayın kalibrasyonu son ayın sonuçlarını görmez
    a = once[once["tarih"].str[:7] == son_ay]["kalib"].to_numpy()
    b = s2[s2["tarih"].str[:7] == son_ay]["kalib"].to_numpy()
    assert np.allclose(a, b)


def test_abartili_ihtimal_kalibre_edilir_ve_devreye_girer():
    h = sahte_havuz(yanlis_sektor=False, abartili=True)
    h.loc[h["tarih"] == h["tarih"].max(), "gercek"] = np.nan   # bugünün tahmini
    s = o.ogren(h, 5, min_egitim=2000)
    assert s["devrede"], s["neden"]
    assert s["yontem"] == "kalibrasyon"
    assert s["adaylar"]["kalibrasyon"]["gecti"]
    assert s["test"]["brier_karma"] < s["test"]["brier_ham"]
    d = list(s["duzeltmeler"].values())
    assert d and all(abs(x["yeni"] - 50) < abs(x["ham"] - 50) + 1e-9 for x in d)   # %50'ye çekilir


def test_en_iyi_agirlik():
    y = np.array([1, 0, 1, 0])
    assert o.en_iyi_agirlik([.5] * 4, y, y) == 1.0       # yeni mükemmel
    assert o.en_iyi_agirlik(y, [.5] * 4, y) == 0.0       # eski mükemmel


def test_sistematik_hata_ogrenilir_ve_devreye_girer():
    h = sahte_havuz()
    s = o.ogren(h, 5, min_egitim=2000)
    assert s["test"]["gecti"] and s["devrede"]
    assert s["yontem"] == "duzeltme"   # koşula bağlı hatayı yalnız kalibrasyon düzeltemez
    assert s["test"]["brier_karma"] < s["test"]["brier_ham"]
    assert s["agirlik"] > 0
    sektor = next(b for b in s["hatalar"]["boyutlar"] if b["ad"] == "Sektör")
    a = next(g for g in sektor["gruplar"] if g["ad"] == "A")
    assert a["isabet"] < 45 and a["anlamli"]
    assert a["isabet_duzeltilmis"] > a["isabet"]   # düzeltme, yanıldığı yerde işe yaradı
    assert any(x["ad"] == "Sektör" for x in s["onemler"][:3])


def test_ana_model_zaten_dogruysa_devreye_girmez():
    h = sahte_havuz(yanlis_sektor=False)
    s = o.ogren(h, 5, min_egitim=2000)
    assert not s["devrede"]
    assert s["neden"]
    assert s["duzeltmeler"] == {}


def test_canlida_kotu_cikarsa_kapanir():
    h = sahte_havuz()
    s = o.ogren(h, 5, canli={"gun": 25, "p_kotu": 0.01}, min_egitim=2000)
    assert s["test"]["gecti"] and not s["devrede"]
    assert "canlıda" in s["neden"]


def test_az_veriyle_durust_sonuc():
    h = sahte_havuz(hisse=2, gun=60)
    s = o.ogren(h, 5)
    assert not s["devrede"]
    assert "geçmiş" in s["neden"] or "gün" in s["neden"]


# --- Uygulama: ozet.json ve tahmin dosyaları ------------------------------------------------

def test_uygula_ham_saklanir_ve_tekrar_calisinca_ayni(tmp_path):
    (tmp_path / "tahmin").mkdir()
    (tmp_path / "tahmin" / "THYAO.json").write_text(json.dumps(
        {"tarih": "2026-12-10", "yon": {"gerceklesen": 60.0}, "ertesi_gun": {"yon": {"gerceklesen": 52.0}}}))
    ozet = {"THYAO": {"beklenen": {"tarih": "2026-12-10", "ihtimal_1": 52.0, "ihtimal_5": 60.0}},
            "ASELS": {"beklenen": {"tarih": "2026-12-10", "ihtimal_5": 40.0}}}
    sonuc = {5: {"devrede": True, "duzeltmeler": {"THYAO": {"tarih": "2026-12-10", "ham": 60.0, "yeni": 48.3}}},
             1: {"devrede": False, "duzeltmeler": {}}}
    bag = {"THYAO": {"tarih": "2026-12-10", "sektor": "Sanayi", "rsi14": 55.0}}
    assert o.uygula(ozet, tmp_path / "tahmin", sonuc, bag) == {1: 0, 5: 1}
    b = ozet["THYAO"]["beklenen"]
    assert b["ihtimal_5"] == 48.3 and b["ihtimal_5_ham"] == 60.0
    assert b["ihtimal_1"] == 52.0 and "ihtimal_1_ham" not in b
    assert b["baglam"] == {"sektor": "Sanayi", "rsi14": 55.0}
    t = json.loads((tmp_path / "tahmin" / "THYAO.json").read_text())
    assert t["yon"]["gerceklesen"] == 48.3 and t["yon"]["gerceklesen_ham"] == 60.0
    assert "%60" in t["yon"]["ogrenme_notu"] and "%48" in t["yon"]["ogrenme_notu"]
    # ikinci çalıştırma: yine hamdan başlar
    o.uygula(ozet, tmp_path / "tahmin", sonuc, bag)
    assert ozet["THYAO"]["beklenen"]["ihtimal_5"] == 48.3
    assert ozet["THYAO"]["beklenen"]["ihtimal_5_ham"] == 60.0
    # devreden çıkınca ham geri gelir
    sonuc[5]["devrede"] = False
    o.uygula(ozet, tmp_path / "tahmin", sonuc, bag)
    assert ozet["THYAO"]["beklenen"]["ihtimal_5"] == 60.0 and "ihtimal_5_ham" not in ozet["THYAO"]["beklenen"]
    t = json.loads((tmp_path / "tahmin" / "THYAO.json").read_text())
    assert t["yon"]["gerceklesen"] == 60.0 and "ogrenme_notu" not in t["yon"]


def test_uygula_eski_tarihli_tahmini_duzeltmez(tmp_path):
    ozet = {"THYAO": {"beklenen": {"tarih": "2026-12-09", "ihtimal_5": 60.0}}}
    sonuc = {5: {"devrede": True, "duzeltmeler": {"THYAO": {"tarih": "2026-12-10", "ham": 60.0, "yeni": 40.0}}}}
    assert o.uygula(ozet, tmp_path, sonuc, {})[5] == 0
    assert ozet["THYAO"]["beklenen"]["ihtimal_5"] == 60.0


def test_uygula_goreli_ihtimal_ve_sira_yazar_kapaninca_siler(tmp_path):
    ozet = {"THYAO": {"beklenen": {"tarih": "2026-12-10", "ihtimal_1": 52.0}},
            "ASELS": {"beklenen": {"tarih": "2026-12-09", "ihtimal_1": 50.0}}}
    gor = {1: {"devrede": True, "bugun": {"THYAO": {"tarih": "2026-12-10", "ihtimal": 61.23, "sira": 2},
                                          "ASELS": {"tarih": "2026-12-10", "ihtimal": 58.0, "sira": 5}}},
           5: {"devrede": False, "bugun": {}}}
    o.uygula(ozet, tmp_path, {}, {}, gor)
    b = ozet["THYAO"]["beklenen"]
    assert b["goreli_1"] == 61.2 and b["goreli_sira_1"] == 2 and "goreli_5" not in b
    assert "goreli_1" not in ozet["ASELS"]["beklenen"]   # eski tarihli tahmine yazılmaz
    gor[1]["devrede"] = False
    o.uygula(ozet, tmp_path, {}, {}, gor)
    assert "goreli_1" not in ozet["THYAO"]["beklenen"] and "goreli_sira_1" not in ozet["THYAO"]["beklenen"]


def test_gunluk_olaylari():
    gunluk = []
    s = {"devrede": False, "neden": "x", "agirlik": None, "test": {}, "egitim": {"ornek": 10}}
    assert o.gunluge_ekle(gunluk, "2026-12-10", 5, s)["olay"] == "ilk"
    s2 = {**s, "devrede": True, "agirlik": 0.4}
    assert o.gunluge_ekle(gunluk, "2026-12-11", 5, s2)["olay"] == "devreye girdi"
    assert o.gunluge_ekle(gunluk, "2026-12-12", 5, {**s2, "agirlik": 0.6})["olay"] == "ağırlık değişti"
    assert o.gunluge_ekle(gunluk, "2026-12-12", 5, {**s2, "agirlik": 0.6})["olay"] == "ağırlık değişti"
    assert len(gunluk) == 3  # aynı gün ikinci çalışma kaydı yeniler
    assert o.gunluge_ekle(gunluk, "2026-12-13", 5, s)["olay"] == "kapandı"


def test_sektorler_risk_verisinden_okunur(tmp_path):
    yol = tmp_path / "r.js"
    yol.write_text('export const RISK_OLCUMU = {"hisseler":{"THYAO":{"sektor":"Sanayi"},"X":{"sektor":null}}};')
    assert o.sektorler_oku(yol) == {"THYAO": "Sanayi"}
    assert o.sektorler_oku(tmp_path / "yok.js") == {}


# --- Uçtan uca ---------------------------------------------------------------------------------

def test_main_ogrenme_json_gunluk_ve_ozet(tmp_path):
    h = sahte_havuz(hisse=20, gun=300)
    gecmis = tmp_path / "gecmis"
    gecmis.mkdir()
    son_gun = h["tarih"].max()
    for sembol, g in h.groupby("sembol"):
        g = g.drop(columns=["sembol", "sektor", "sektor_kod", "piyasa_getiri20", "piyasa_genislik"])
        g.loc[g["tarih"] == son_gun, "gercek"] = np.nan  # bugünün tahmini
        g.to_csv(gecmis / f"{sembol}.csv", index=False)
    sektor = tmp_path / "r.js"
    sektor.write_text("x = " + json.dumps({"hisseler": {f"H{i}": {"sektor": "A" if i % 2 == 0 else "B"}
                                                        for i in range(20)}}))
    klasor = tmp_path / "veri"
    klasor.mkdir()
    (klasor / "ozet.json").write_text(json.dumps(
        {"H0": {"beklenen": {"tarih": son_gun, "ihtimal_5": 66.0}}}))
    kod = o.main(["--klasor", str(klasor), "--gecmis", str(gecmis), "--arsiv", str(tmp_path / "arsiv"),
                  "--sektor", str(sektor)], simdi=datetime(2026, 12, 11, 19, 0, tzinfo=IST), min_egitim=2000)
    assert kod == 0
    v = json.loads((klasor / "ogrenme.json").read_text())
    u5 = v["ufuklar"]["5"]
    assert u5["devrede"] and u5["duzeltilen"] == 1
    assert v["ufuklar"]["1"]["devrede"] is False   # 1 günlük veri yok
    b = json.loads((klasor / "ozet.json").read_text())["H0"]["beklenen"]
    assert b["ihtimal_5_ham"] == 66.0 and b["ihtimal_5"] < 60   # A sektöründe "yükselir" yanıltıyordu
    assert b["baglam"]["sektor"] == "A"
    assert v["ufuklar"]["5"]["goreli"]["devrede"] is False   # fiyat veritabanı yok
    assert v["ufuklar"]["5"]["goreli"]["neden"]
    gunluk = json.loads((tmp_path / "arsiv" / "ogrenme" / "gunluk.json").read_text())
    assert {g["ufuk"] for g in gunluk} == {1, 5}
    assert v["gunluk"] == gunluk


def test_main_veri_yokken_cokmez(tmp_path):
    kod = o.main(["--klasor", str(tmp_path), "--gecmis", str(tmp_path / "yok"),
                  "--arsiv", str(tmp_path / "arsiv"), "--sektor", str(tmp_path / "yok.js")])
    assert kod == 0
    v = json.loads((tmp_path / "ogrenme.json").read_text())
    assert v["ufuklar"]["5"]["devrede"] is False
