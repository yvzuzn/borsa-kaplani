"""Haberler ekranının patlama / sert düşüş adayları (src/radar.py).

Sinyaller yalnız o güne kadarki veriyle hesaplanır; isabet, sinyalden sonraki 20 iş
gününde kapanışın en az bir kez %10 yukarı (ya da aşağı) gitmesinin geçmişteki oranıdır
ve sıradan günlerin oranıyla karşılaştırılır.
"""
import json
import sqlite3
from datetime import date, datetime

import numpy as np
import pandas as pd
import pytest

from src import radar as r
from src.ayarlar import IST


def tablo(kapanis, hacim=None, bitis="2026-12-10"):
    kapanis = [float(x) for x in kapanis]
    n = len(kapanis)
    hacim = hacim if hacim is not None else [1000] * n
    tarihler = [t.date() for t in pd.bdate_range(end=bitis, periods=n)]
    return pd.DataFrame({"acilis": kapanis, "en_yuksek": kapanis, "en_dusuk": kapanis,
                         "kapanis": kapanis, "hacim": hacim}, index=pd.Index(tarihler, name="tarih"))


# --- Sinyaller -----------------------------------------------------------------

def test_hacim_kati_onceki_20_gunun_ortalamasina_gore():
    hacim = [1000] * 30 + [3000]
    s = r.sinyaller(tablo([100] * 30 + [101], hacim))
    assert s["hacim_kat"].iloc[-1] == pytest.approx(3.0)
    assert bool(s["hacimli_yukselis"].iloc[-1])
    assert not bool(s["hacimli_dusus"].iloc[-1])


def test_zirve_kirilimi_onceki_250_gunun_en_yuksek_kapanisini_gecmek():
    kapanis = [100] * 260 + [99, 101]
    s = r.sinyaller(tablo(kapanis))
    assert bool(s["zirve_kirilimi"].iloc[-1])
    assert not bool(s["zirve_kirilimi"].iloc[-2])
    # 250 günlük geçmiş yoksa sinyal yok (kısa geçmişte her gün "zirve" olurdu)
    kisa = r.sinyaller(tablo(list(range(100, 160))))
    assert not kisa["zirve_kirilimi"].any()


def test_dip_kirilimi_ve_hacimli_sert_dusus():
    kapanis = [100] * 260 + [94]
    hacim = [1000] * 260 + [2500]
    s = r.sinyaller(tablo(kapanis, hacim))
    assert bool(s["dip_kirilimi"].iloc[-1])
    assert bool(s["sert_dusus"].iloc[-1])      # -%6, hacim 2,5 kat
    assert bool(s["hacimli_dusus"].iloc[-1])
    assert not bool(s["sert_yukselis"].iloc[-1])


def test_sinyal_gelecekteki_veriyi_kullanmaz():
    kapanis = [100] * 270
    hacim = [1000] * 270
    once = r.sinyaller(tablo(kapanis[:265], hacim[:265]))
    kapanis2 = kapanis[:265] + [150, 150, 150, 150, 150]
    hacim2 = hacim[:265] + [9000] * 5
    sonra = r.sinyaller(tablo(kapanis2, hacim2))
    pd.testing.assert_frame_equal(once, sonra.iloc[:265].set_axis(once.index))


# --- Sonuçlar (ileriye bakış) ----------------------------------------------------

def test_sonuc_sonraki_20_gunde_en_az_bir_kez_yuzde_10():
    kapanis = [100] * 5 + [111] + [100] * 30
    s = r.sonuclar(tablo(kapanis), ufuk=20, esik=0.10)
    assert bool(s["yukari"].iloc[0])           # 5 gün sonra %11 yukarıda
    assert s["yukari"].iloc[5] == 0            # 111'den sonra hiç %10 yukarı yok
    assert bool(s["asagi"].iloc[5]) is False   # 100/111 = -%9,9 → %10 değil
    assert np.isnan(s["yukari"].iloc[-1])      # 20 günlük pencere dolmadı → ölçülmez
    assert s["getiri"].iloc[0] == pytest.approx(0.0)


# --- Ölçüm ---------------------------------------------------------------------

def _patlayan_evren(seed=1):
    """Hacim patlaması olan günlerden sonra %15 yükselen yapay hisseler; geri kalan günler
    düz. Böylece 'hacimli_yukselis' sıradan günden açıkça iyi çıkmalı."""
    rng = np.random.default_rng(seed)
    tablolar = {}
    for i in range(12):
        kapanis, hacim = [], []
        fiyat = 100.0
        g = 0
        while g < 600:
            if rng.random() < 0.03 and g > 30:
                fiyat *= 1.02
                kapanis.append(fiyat); hacim.append(5000)
                for _ in range(10):
                    fiyat *= 1.015
                    kapanis.append(fiyat); hacim.append(1000)
                g += 11
            else:
                fiyat *= 1 + rng.normal(0, 0.003)
                kapanis.append(fiyat); hacim.append(1000)
                g += 1
        tablolar[f"H{i:02d}"] = tablo(kapanis, hacim)
    return tablolar


def test_olcum_sinyalden_sonraki_orani_sıradan_gunle_karsilastirir():
    o = r.olcum(_patlayan_evren())
    taban = o["taban"]
    hy = o["sinyaller"]["hacimli_yukselis"]
    assert hy["n"] >= 30
    assert hy["yukari_oran"] > taban["yukari_oran"]
    assert hy["gecerli"] is True
    assert hy["yon"] == "yukari"
    # düşüş sinyali verisi olmayan evrende düşüş sinyalleri geçerli sayılmaz
    assert o["sinyaller"]["dip_kirilimi"]["gecerli"] is False
    assert o["hisse"] == 12


def _oynak_evren(seed=2):
    """Hacim patlamasından sonra yarı yarıya %15 yükselen ya da %15 düşen hisseler: iki yön de
    sık ama yön yok. 'hacimli_yukselis' geçerli SAYILMAMALI (oynaklık yön değildir)."""
    rng = np.random.default_rng(seed)
    tablolar = {}
    for i in range(12):
        kapanis, hacim = [], []
        fiyat = 100.0
        g = 0
        while g < 600:
            if rng.random() < 0.03 and g > 30:
                fiyat *= 1.02
                kapanis.append(fiyat); hacim.append(5000)
                adim = 1.015 if rng.random() < 0.5 else 0.985
                for _ in range(10):
                    fiyat *= adim
                    kapanis.append(fiyat); hacim.append(1000)
                g += 11
            else:
                fiyat *= 1 + rng.normal(0, 0.003)
                kapanis.append(fiyat); hacim.append(1000)
                g += 1
        tablolar[f"O{i:02d}"] = tablo(kapanis, hacim)
    return tablolar


def test_oynaklik_yon_sayilmaz():
    o = r.olcum(_oynak_evren())
    hy = o["sinyaller"]["hacimli_yukselis"]
    assert hy["yukari_oran"] > o["taban"]["yukari_oran"]   # %10+ yükselen oranı yüksek ...
    assert hy["asagi_oran"] > o["taban"]["asagi_oran"]     # ... ama düşen oranı da yüksek
    assert hy["gecerli"] is False


def test_az_olayli_sinyal_gecerli_sayilmaz():
    o = r.olcum({"A": tablo([100] * 300)})
    for kod, s in o["sinyaller"].items():
        assert s["gecerli"] is False, kod


# --- Bugünkü adaylar -------------------------------------------------------------

def test_adaylar_yalniz_gecerli_sinyalle_ve_orana_gore_sirali():
    olc = {"taban": {"yukari_oran": 0.1, "asagi_oran": 0.1},
           "sinyaller": {k: {"yon": v["yon"], "gecerli": False, "yukari_oran": 0.1,
                             "asagi_oran": 0.1, "n": 100} for k, v in r.SINYALLER.items()}}
    olc["sinyaller"]["hacimli_yukselis"].update(gecerli=True, yukari_oran=0.3)
    olc["sinyaller"]["zirve_kirilimi"].update(gecerli=True, yukari_oran=0.4)
    olc["sinyaller"]["dip_kirilimi"].update(gecerli=True, asagi_oran=0.35)
    tablolar = {
        "AAA": tablo([100] * 30 + [102], [1000] * 30 + [3000]),           # hacimli yükseliş
        "BBB": tablo([100] * 260 + [105], [1000] * 261),                   # zirve kırılımı
        "CCC": tablo([100] * 260 + [95], [1000] * 261),                    # dip kırılımı
        "DDD": tablo([100] * 40),                                          # sinyal yok
        "EEE": tablo([100] * 30 + [102], [1000] * 30 + [3000], bitis="2026-12-01"),  # eski veri
    }
    yukari, asagi = r.adaylar(tablolar, olc)
    assert [a["sembol"] for a in yukari] == ["BBB", "AAA"]
    assert yukari[0]["oran"] == pytest.approx(40.0)
    assert yukari[0]["olcum_sinyali"] == "zirve_kirilimi"
    assert yukari[1]["hacim_kat"] == pytest.approx(3.0)
    assert yukari[1]["degisim_yuzde"] == pytest.approx(2.0)
    assert [a["sembol"] for a in asagi] == ["CCC"]
    assert asagi[0]["oran"] == pytest.approx(35.0)


# --- Haberler ------------------------------------------------------------------

def _gelisme_yaz(klasor, sembol, haberler):
    (klasor / "gelisme").mkdir(parents=True, exist_ok=True)
    (klasor / "gelisme" / f"{sembol}.json").write_text(
        json.dumps({"sembol": sembol, "onemli": haberler, "diger": []}), encoding="utf-8")


def _haber(baslik, zaman, ton="olumlu"):
    return {"baslik": baslik, "zaman": zaman, "kaynak": "AA", "baglanti": "https://x/1",
            "ton": ton, "neden": ["k"]}


def test_gunun_haberleri_son_iki_gun_yeniden_eskiye(tmp_path):
    _gelisme_yaz(tmp_path, "AAA", [_haber("A yeni", "2026-12-10T09:00+03:00"),
                                   _haber("A eski", "2026-12-01T09:00+03:00")])
    _gelisme_yaz(tmp_path, "BBB", [_haber("B dün", "2026-12-09T18:00+03:00", "olumsuz")])
    simdi = datetime(2026, 12, 10, 19, 0, tzinfo=IST)
    hepsi = r.haberleri_oku(tmp_path)
    h = r.gunun_haberleri(hepsi, simdi, saat=48)
    assert [x["baslik"] for x in h] == ["A yeni", "B dün"]
    assert h[0]["sembol"] == "AAA" and h[1]["ton"] == "olumsuz"


# --- Komut ---------------------------------------------------------------------

def _db_yaz(yol, tablolar):
    conn = sqlite3.connect(yol)
    conn.execute("CREATE TABLE gunluk_fiyat (sembol TEXT, tarih TEXT, acilis REAL, en_yuksek REAL,"
                 " en_dusuk REAL, kapanis REAL, hacim INTEGER, PRIMARY KEY (sembol, tarih))")
    for s, df in tablolar.items():
        conn.executemany("INSERT INTO gunluk_fiyat VALUES (?,?,?,?,?,?,?)",
                         [(f"{s}.IS", t.isoformat(), *map(float, row[:4]), int(row[4]))
                          for t, row in zip(df.index, df.itertuples(index=False))])
    conn.commit()
    conn.close()


def test_main_radar_json_yazar(tmp_path):
    tablolar = _patlayan_evren()
    db = tmp_path / "borsa.db"
    _db_yaz(db, tablolar)
    liste = tmp_path / "s.txt"
    liste.write_text("\n".join(tablolar) + "\n", encoding="utf-8")
    klasor = tmp_path / "veri"
    _gelisme_yaz(klasor, "H00", [_haber("H00 yeni ihale", "2026-12-10T09:00+03:00")])
    kod = r.main(["--klasor", str(klasor), "--dosya", str(liste)], db_yolu=db,
                 simdi=datetime(2026, 12, 10, 19, 0, tzinfo=IST))
    assert kod == 0
    v = json.loads((klasor / "radar.json").read_text(encoding="utf-8"))
    assert v["tarih"] == "2026-12-10"
    assert set(v) >= {"yukari", "asagi", "haberler", "olcum", "not", "uyari"}
    assert v["olcum"]["sinyaller"]["hacimli_yukselis"]["gecerli"] is True
    assert v["haberler"][0]["sembol"] == "H00"
    for a in v["yukari"] + v["asagi"]:
        assert v["olcum"]["sinyaller"][a["olcum_sinyali"]]["gecerli"] is True


def test_main_veri_yoksa_hata(tmp_path):
    liste = tmp_path / "s.txt"
    liste.write_text("AAA\n", encoding="utf-8")
    kod = r.main(["--klasor", str(tmp_path / "v"), "--dosya", str(liste)], db_yolu=tmp_path / "yok.db")
    assert kod == 1
