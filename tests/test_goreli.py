"""Piyasadan iyi gidecekleri sıralayan model (src/goreli.py).

Hedef: hisse, ertesi açılışta alınıp ufuk sonunda kapanışta satılınca o günün bütün
hisselerinin medyanından iyi getiri verdi mi? Walk-forward, sızıntısız; yalnız geçmişte
"ilk 10" seçimi anlamlı ve tutarlı fazla getiri verdiyse devreye girer.
"""
import sqlite3

import numpy as np
import pandas as pd

from src import goreli as g


def fiyat_tablosu(n=300, tohum=0, baslangic="2024-01-01"):
    r = np.random.default_rng(tohum)
    k = 50 * np.cumprod(1 + r.normal(0, 0.015, n))
    a = k * (1 + r.normal(0, 0.003, n))
    return pd.DataFrame({"acilis": a, "en_yuksek": np.maximum(a, k) * 1.01, "en_dusuk": np.minimum(a, k) * 0.99,
                         "kapanis": k, "hacim": r.integers(10_000, 100_000, n).astype(float)},
                        index=[d.date() for d in pd.bdate_range(baslangic, periods=n)])


# --- Özellikler ve hedef ----------------------------------------------------------------------

def test_ozellikler_gelecegi_gormez_hedef_ertesi_acilistan():
    df = fiyat_tablosu()
    t = g.hisse_ozellikleri(df)
    degisik = df.copy()
    degisik.iloc[200:] *= 1.3
    t2 = g.hisse_ozellikleri(degisik)
    pd.testing.assert_frame_equal(t[g.FIYAT_OZELLIKLERI].iloc[:200], t2[g.FIYAT_OZELLIKLERI].iloc[:200])
    # hedef: ertesi günün açılışında al, u gün sonra kapanışta sat
    i = 100
    beklenen = df["kapanis"].iloc[i + 5] / df["acilis"].iloc[i + 1] - 1
    assert np.isclose(t["acik_5"].iloc[i], beklenen)
    assert np.isclose(t["acik_1"].iloc[i], df["kapanis"].iloc[i + 1] / df["acilis"].iloc[i + 1] - 1)
    assert t["acik_5"].iloc[-5:].isna().all() and t["acik_1"].iloc[-1:].isna().all()


def sahte_havuz(hisse=60, gun=330, ufuk=1, sinyal=True, tohum=0):
    """sinyal=True: dünkü getirisi (g1) düşük olan hisseler ertesi gün piyasadan iyi gider."""
    r = np.random.default_rng(tohum)
    gunler = [d.date().isoformat() for d in pd.bdate_range("2024-01-01", periods=gun)]
    satirlar = []
    for t in gunler:
        piyasa = r.normal(0, 0.01)
        for i in range(hisse):
            g1 = r.normal(0, 0.03)
            fazla = (-0.3 * g1 if sinyal else 0) + r.normal(0, 0.02)
            satirlar.append({"sembol": f"H{i}", "tarih": t, "ufuk": ufuk, "ihtimal": float(r.uniform(40, 60)),
                             "olasilik": 0.5, "gercek": 1.0, "rsi14": 50.0, "sma50_uzaklik": 0.0,
                             "oynaklik_20": 0.02, "getiri_5": 0.0, "getiri_20": 0.0, "sektor_kod": float(i % 3),
                             "g1": g1, **{k: 0.0 for k in g.FIYAT_OZELLIKLERI if k != "g1"},
                             f"acik_{ufuk}": piyasa + fazla})
    h = pd.DataFrame(satirlar)
    h.loc[h["tarih"] == gunler[-1], f"acik_{ufuk}"] = np.nan  # bugün: sonuç henüz yok
    return g.havuz_hazirla(h, ufuk)


def test_hedef_gunun_medyanina_gore():
    h = sahte_havuz(hisse=10, gun=5)
    for _, d in h.dropna(subset=["ustun"]).groupby("tarih"):
        assert d["ustun"].sum() == 5  # 10 hissenin yarısı medyanın üstünde
    assert "g1_sira" in h and h["g1_sira"].between(0, 1).all()


class Kaydedici(g.GoreliModel):
    egitimler = []

    def fit(self, X, y):
        Kaydedici.egitimler.append(X["tarih"].max())
        return super().fit(X, y)


def test_walk_forward_sonucu_belli_olmayanla_egitmez():
    h = sahte_havuz(hisse=20, gun=150, ufuk=5)
    Kaydedici.egitimler = []
    s = g.walk_forward(h, 5, model_kur=Kaydedici, min_egitim=500)
    assert not s.empty
    gunler = sorted(h["tarih"].unique())
    for ay, son in zip(sorted(s["tarih"].str[:7].unique()), Kaydedici.egitimler):
        ilk = next(x for x in gunler if x[:7] == ay)
        assert gunler.index(son) <= gunler.index(ilk) - 5
    # gösterilen ihtimal (kalibrasyon) yalnız önceki test aylarından: ilk test ayında yok
    ilk_ay = s["tarih"].min()[:7]
    assert s.loc[s["tarih"].str[:7] == ilk_ay, "ihtimal"].isna().all()
    assert s.loc[s["tarih"].str[:7] > ilk_ay, "ihtimal"].between(0, 100).all()


def test_gercek_sinyal_ogrenilir_ve_devreye_girer():
    h = sahte_havuz()
    s = g.ogren(h, 1, min_egitim=2000)
    assert s["devrede"], s["neden"]
    t = s["test"]
    assert t["fazla"] > 0 and t["p"] < 0.025 and min(t["yarilar"]) > 0
    assert t["isabet"] > 55
    bugun = s["bugun"]
    assert len(bugun) == 60
    sira = sorted(bugun.values(), key=lambda x: x["sira"])
    assert sira[0]["sira"] == 1 and sira[0]["ihtimal"] >= sira[-1]["ihtimal"]
    assert len(s["liste"]) == g.ILK_N


def test_sinyal_yoksa_devreye_girmez():
    s = g.ogren(sahte_havuz(sinyal=False), 1, min_egitim=2000)
    assert not s["devrede"]
    assert s["neden"]
    assert s["bugun"] == {}


def test_canlida_kotu_cikarsa_kapanir():
    s = g.ogren(sahte_havuz(), 1, canli={"gun": 25, "p_kotu": 0.01}, min_egitim=2000)
    assert s["test"]["gecti"] and not s["devrede"]
    assert "canlıda" in s["neden"]


def test_az_veriyle_durust():
    s = g.ogren(sahte_havuz(hisse=5, gun=40), 1)
    assert not s["devrede"] and s["neden"]


# --- Veritabanından havuz --------------------------------------------------------------------

def test_fiyat_havuzu_veritabanindan(tmp_path):
    db = tmp_path / "b.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE gunluk_fiyat (sembol TEXT, tarih TEXT, acilis REAL, en_yuksek REAL, "
                 "en_dusuk REAL, kapanis REAL, hacim INTEGER, PRIMARY KEY (sembol, tarih))")
    for i, s in enumerate(["THYAO.IS", "ASELS.IS"]):
        df = fiyat_tablosu(tohum=i)
        conn.executemany("INSERT INTO gunluk_fiyat VALUES (?,?,?,?,?,?,?)",
                         [(s, d.isoformat(), *map(float, r[:5])) for d, r in zip(df.index, df.to_numpy())])
    conn.commit()
    conn.close()
    f = g.fiyat_havuzu(["THYAO", "ASELS", "YOK"], db)
    assert set(f["sembol"]) == {"THYAO", "ASELS"}
    assert {"tarih", "acik_1", "acik_5", *g.FIYAT_OZELLIKLERI} <= set(f.columns)
    assert g.fiyat_havuzu(["THYAO"], tmp_path / "yok.db").empty
