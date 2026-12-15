"""Tahminlerin canlı karnesi (src/karne.py).

Her akşam yayınlanan tahminler (yarın + 5 iş günü: ölçülmüş yükselme ihtimali ve beklenen %)
değişmez biçimde arşivlenir; vadesi gelenler gerçek kapanışla puanlanır. Geçmiş uydurulmaz:
arşivde olmayan gün karneye girmez.
"""
import json
import sqlite3
from datetime import date, datetime

import pandas as pd
import pytest

from src import karne as k
from src.ayarlar import IST


def tablo(kapanis, bas="2026-12-01"):
    tarihler = [t.date() for t in pd.bdate_range(start=bas, periods=len(kapanis))]
    kapanis = [float(x) for x in kapanis]
    return pd.DataFrame({"acilis": kapanis, "en_yuksek": kapanis, "en_dusuk": kapanis,
                         "kapanis": kapanis, "hacim": [1000] * len(kapanis)},
                        index=pd.Index(tarihler, name="tarih"))


def ozet(**hisseler):
    return {s: {"fiyat": 10.0, "beklenen": b} for s, b in hisseler.items()}


def tahmin(tarih, i1=None, i5=None, b1=None, b5=None):
    return {"tarih": tarih, "ihtimal_1": i1, "ihtimal_5": i5, "yuzde": b1, "yuzde_5": b5}


# --- Arşiv ------------------------------------------------------------------------

def test_arsive_yalniz_guncel_tarihli_tahminler_yazilir(tmp_path):
    o = ozet(THYAO=tahmin("2026-12-10", 60, 70, 0.5, 1.2),
             ASELS=tahmin("2026-12-09", 40, 30, -0.2, -1.0),  # bugün yenilenmemiş: eski tahmin
             GARAN=None)
    eklenen = k.arsive_ekle(o, tmp_path)
    assert eklenen == 1
    dosya = json.loads((tmp_path / "tahminler" / "2026-12-10.json").read_text(encoding="utf-8"))
    assert dosya == {"THYAO": {"ihtimal_1": 60, "ihtimal_5": 70, "beklenen_1": 0.5, "beklenen_5": 1.2}}
    assert not (tmp_path / "tahminler" / "2026-12-09.json").exists()


def test_arsiv_degismez_ayni_gun_ikinci_calisma_eskiyi_ezmez(tmp_path):
    k.arsive_ekle(ozet(THYAO=tahmin("2026-12-10", 60, 70, 0.5, 1.2)), tmp_path)
    eklenen = k.arsive_ekle(ozet(THYAO=tahmin("2026-12-10", 99, 99, 9, 9),
                                 ASELS=tahmin("2026-12-10", 40, 30, -0.2, -1.0)), tmp_path)
    assert eklenen == 1
    kayit = k.arsiv_oku(tmp_path)["2026-12-10"]
    assert kayit["THYAO"]["ihtimal_1"] == 60   # ilk yazılan kalır
    assert kayit["ASELS"]["ihtimal_5"] == 30   # eksik olan eklenir


def test_bos_ozet_arsive_bir_sey_yazmaz(tmp_path):
    assert k.arsive_ekle({}, tmp_path) == 0
    assert k.arsiv_oku(tmp_path) == {}


# --- Puanlama ---------------------------------------------------------------------

def test_vadesi_gelen_gercek_kapanisla_puanlanir_gelmeyen_bekler():
    # 1 Ara (Pzt) 100 → 2 Ara 102 → ... ; tahmin 2026-12-01'de yapıldı
    df = tablo([100, 102, 101, 99, 103, 110])
    kayitlar = {"2026-12-01": {"THYAO": {"ihtimal_1": 60, "ihtimal_5": 40,
                                         "beklenen_1": 1.0, "beklenen_5": -1.0}},
                "2026-12-08": {"THYAO": {"ihtimal_1": 50, "ihtimal_5": 50,
                                         "beklenen_1": 0.0, "beklenen_5": 0.0}}}
    sonuc, bekleyen = k.puanla(kayitlar, {"THYAO": df})
    bir = sonuc[(sonuc.ufuk == 1)].iloc[0]
    assert bir.tarih == "2026-12-01" and bir.gercek == pytest.approx(2.0)
    bes = sonuc[(sonuc.ufuk == 5)].iloc[0]
    assert bes.gercek == pytest.approx(10.0)  # 5 işlem günü sonra 110
    assert len(sonuc) == 2  # 8 Ara tahmininin vadesi gelmedi
    assert bekleyen == {1: 1, 5: 1}


def test_fiyati_olmayan_hisse_ya_da_gun_puanlanmaz():
    kayitlar = {"2026-12-01": {"YOKK": {"ihtimal_1": 60, "ihtimal_5": 60,
                                        "beklenen_1": 1, "beklenen_5": 1}}}
    sonuc, bekleyen = k.puanla(kayitlar, {})
    assert sonuc.empty
    assert bekleyen == {1: 0, 5: 0}


# --- Özet ölçüler ------------------------------------------------------------------

def satirlar(liste):
    return pd.DataFrame([{"tarih": t, "sembol": s, "ufuk": 1, "ihtimal": i, "beklenen": b, "gercek": g}
                         for t, s, i, b, g in liste])


def test_yon_isabeti_yalniz_kararli_tahminlerde_ve_hep_yukari_referansi():
    s = satirlar([
        ("2026-12-01", "A", 70, 1.0, 2.0),    # yükselecek → yükseldi ✓
        ("2026-12-01", "B", 58, 0.5, -1.0),   # büyük ihtimalle yükselecek → düştü ✗
        ("2026-12-01", "C", 30, -1.0, -3.0),  # düşecek → düştü ✓
        ("2026-12-01", "D", 50, 0.0, 5.0),    # sabit kalacak → yön sayılmaz
    ])
    o = k.ozetle(s)
    assert o["n"] == 4
    assert o["yon_n"] == 3
    assert o["yon_isabet"] == pytest.approx(200 / 3)
    assert o["hep_yukari"] == pytest.approx(100 / 3)  # kararlı 3'ünden yalnız A yükseldi
    assert o["yukselen"] == pytest.approx(50.0)


def test_beklenen_hatasi_ve_yarin_bugun_referansi():
    s = satirlar([("2026-12-01", "A", 60, 1.0, 2.0), ("2026-12-01", "B", 40, -1.0, 1.0)])
    o = k.ozetle(s)
    assert o["mae"] == pytest.approx((1.0 + 2.0) / 2)
    assert o["mae_ref"] == pytest.approx((2.0 + 1.0) / 2)  # "değişmez" = %0 tahmini


def test_brier_skoru_ve_yazi_tura_referansi():
    s = satirlar([("2026-12-01", "A", 80, None, 1.0), ("2026-12-01", "B", 20, None, 1.0)])
    o = k.ozetle(s)
    assert o["brier"] == pytest.approx(((0.8 - 1) ** 2 + (0.2 - 1) ** 2) / 2)
    assert o["brier_ref"] == pytest.approx(0.25)
    assert o["mae"] is None  # beklenen yoksa hata uydurulmaz


def test_listenin_ilk_10_u_tum_hisselere_karsi_gun_gun():
    liste = [("2026-12-01", f"H{i}", 100 - i, None, float(20 - i)) for i in range(20)]
    o = k.ozetle(satirlar(liste))
    assert o["ilk10_getiri"] == pytest.approx(sum(range(11, 21)) / 10)
    assert o["son10_getiri"] == pytest.approx(sum(range(1, 11)) / 10)
    assert o["tum_getiri"] == pytest.approx(sum(range(1, 21)) / 20)


def test_etiketlere_gore_gerceklesen():
    s = satirlar([("2026-12-01", "A", 70, None, 1.0), ("2026-12-01", "B", 66, None, -1.0),
                  ("2026-12-01", "C", 40, None, -2.0)])
    e = {x["etiket"]: x for x in k.etiket_tablosu(s)}
    assert e["Yükselecek"]["n"] == 2 and e["Yükselecek"]["yukselen"] == pytest.approx(50.0)
    assert e["Düşecek"]["n"] == 1 and e["Düşecek"]["yukselen"] == 0
    assert e["Büyük ihtimalle yükselecek"]["n"] == 0


def test_donemler_gunluk_haftalik_aylik():
    s = satirlar([("2026-11-30", "A", 70, None, 1.0),    # Pzt, Kasım
                  ("2026-12-01", "A", 70, None, -1.0),   # Sal, aynı hafta, Aralık
                  ("2026-12-08", "A", 70, None, 1.0)])   # sonraki hafta
    assert [d["donem"] for d in k.donemler(s, "gun")] == ["2026-11-30", "2026-12-01", "2026-12-08"]
    hafta = k.donemler(s, "hafta")
    assert [(d["donem"], d["n"]) for d in hafta] == [("2026-11-30", 2), ("2026-12-07", 1)]
    assert [(d["donem"], d["n"]) for d in k.donemler(s, "ay")] == [("2026-11", 1), ("2026-12", 2)]


# --- Karne dosyası -----------------------------------------------------------------

def test_veri_birikmeden_durust_bos_karne_ve_ilk_sonuc_tarihi():
    kayitlar = {"2026-12-10": {"THYAO": {"ihtimal_1": 60, "ihtimal_5": 60, "beklenen_1": 1, "beklenen_5": 1}}}
    v = k.karne_verisi(kayitlar, {"THYAO": tablo([100] * 8)}, datetime(2026, 12, 10, 19, tzinfo=IST))
    assert v["arsiv"] == {"ilk_tarih": "2026-12-10", "son_tarih": "2026-12-10", "gun": 1, "tahmin": 1}
    assert v["ufuklar"]["1"]["toplam"]["n"] == 0
    assert v["ufuklar"]["1"]["gunluk"] == []
    assert v["ufuklar"]["1"]["ilk_sonuc"] == "2026-12-11"
    assert v["ufuklar"]["5"]["ilk_sonuc"] == "2026-12-17"


def test_karne_dosyasi_veritabanindaki_kapanislarla_yazilir(tmp_path):
    db = tmp_path / "borsa.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE gunluk_fiyat (sembol TEXT, tarih TEXT, acilis REAL, en_yuksek REAL, "
                 "en_dusuk REAL, kapanis REAL, hacim INTEGER)")
    for t, c in zip(pd.bdate_range(start="2026-12-01", periods=3), [100, 101, 102]):
        conn.execute("INSERT INTO gunluk_fiyat VALUES ('THYAO.IS', ?, ?, ?, ?, ?, 1)",
                     (t.date().isoformat(), c, c, c, c))
    conn.commit()
    conn.close()
    arsiv = tmp_path / "arsiv"
    k.arsive_ekle(ozet(THYAO=tahmin("2026-12-01", 60, 60, 0.5, 1.0)), arsiv)
    klasor = tmp_path / "veri"
    (klasor).mkdir()
    (klasor / "ozet.json").write_text(json.dumps(ozet(THYAO=tahmin("2026-12-03", 55, 55, 0.1, 0.2))),
                                      encoding="utf-8")
    kod = k.main(["--klasor", str(klasor), "--arsiv", str(arsiv)], db_yolu=db,
                 simdi=datetime(2026, 12, 3, 19, tzinfo=IST))
    assert kod == 0
    v = json.loads((klasor / "karne.json").read_text(encoding="utf-8"))
    assert v["ufuklar"]["1"]["toplam"]["n"] == 1
    assert v["ufuklar"]["1"]["gunluk"][0]["yon_isabet"] == 100
    assert v["arsiv"]["gun"] == 2  # bugünkü tahminler de arşive girdi
    assert (arsiv / "tahminler" / "2026-12-03.json").exists()


def test_karne_temel_analiz_kurallarini_arsivler_ve_puanlar(tmp_path):
    from src import bilanco as b
    from tests.test_temel_aktar import _kayit
    db = tmp_path / "borsa.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE gunluk_fiyat (sembol TEXT, tarih TEXT, acilis REAL, en_yuksek REAL, "
                 "en_dusuk REAL, kapanis REAL, hacim INTEGER)")
    for s, fiyatlar in (("AAA.IS", [100, 110]), ("BBB.IS", [100, 100])):
        for t, c in zip(pd.bdate_range(start="2026-12-03", periods=2), fiyatlar):
            conn.execute("INSERT INTO gunluk_fiyat VALUES (?, ?, ?, ?, ?, ?, 1)",
                         (s, t.date().isoformat(), c, c, c, c))
    conn.commit()
    conn.close()
    b.kaydet(tmp_path / "bil", _kayit("AAA"))
    b.kaydet(tmp_path / "bil", _kayit("BBB", carpan=0.1))
    klasor, arsiv = tmp_path / "veri", tmp_path / "arsiv"
    klasor.mkdir()
    kod = k.main(["--klasor", str(klasor), "--arsiv", str(arsiv), "--bilanco", str(tmp_path / "bil")],
                 db_yolu=db, simdi=datetime(2026, 12, 3, 19, tzinfo=IST))
    assert kod == 0
    assert (arsiv / "temel" / "2026-12-03.json").exists()
    v = json.loads((klasor / "karne.json").read_text(encoding="utf-8"))
    g = next(r for r in v["temel"]["kurallar"] if r["ad"] == "graham")
    assert g["kohortlar"][0]["tarih"] == "2026-12-03"
    assert g["kohortlar"][0]["hisse"] == 1            # yalnız AAA (F/K 10) Graham'ı sağlıyor
    assert g["kohortlar"][0]["fark"] == pytest.approx(10 - 5)


# --- Hatalardan öğrenme: ham ihtimal ve koşullar arşivlenir, canlıda kıyaslanır ------------------

def test_arsive_duzeltilmis_ve_ham_ihtimal_ile_kosullar_girer(tmp_path):
    b = {**tahmin("2026-12-10", 52, 48.3, 0.1, 0.4), "ihtimal_5_ham": 60.0,
         "baglam": {"sektor": "Sanayi", "rsi14": 55.0, "sma50_uzaklik": 0.02, "piyasa_getiri20": -0.01}}
    k.arsive_ekle(ozet(THYAO=b), tmp_path)
    kayit = k.arsiv_oku(tmp_path)["2026-12-10"]["THYAO"]
    assert kayit["ihtimal_5"] == 48.3 and kayit["ihtimal_5_ham"] == 60.0
    assert "ihtimal_1_ham" not in kayit
    assert kayit["baglam"]["sektor"] == "Sanayi"


def _gunler(n, bas="2026-11-02"):
    return [d.date().isoformat() for d in pd.bdate_range(bas, periods=n)]


def test_canli_kiyas_duzeltilmis_ham_tahminden_iyi_mi():
    # Her gün iki hisse: A yükselir, B düşer. Ham hep 60 der; düzeltilmiş B'yi 40'a çeker.
    gunler = _gunler(30)
    kayitlar = {g: {"A": {"ihtimal_1": 60, "ihtimal_1_ham": 60},
                    "B": {"ihtimal_1": 40, "ihtimal_1_ham": 60,
                          "baglam": {"sektor": "Finans", "rsi14": 75.0, "sma50_uzaklik": 0.1, "piyasa_getiri20": 0.02}}}
                for g in gunler[:-1]}
    a = tablo([100 + i for i in range(30)], bas=gunler[0])
    b = tablo([100 - i for i in range(30)], bas=gunler[0])
    v = k.karne_verisi(kayitlar, {"A": a, "B": b}, datetime(2026, 12, 11, 19, tzinfo=IST))
    og = v["ufuklar"]["1"]["ogrenme"]
    assert og["gun"] == 29 and og["n"] == 58
    assert og["brier_yeni"] < og["brier_ham"]
    assert og["isabet_yeni"] == 100 and og["isabet_ham"] == 50
    assert og["p_kotu"] > 0.5     # düzeltme kötü değil
    hat = v["ufuklar"]["1"]["hatalar"]
    assert hat["n"] == 58
    assert any(bd["ad"] == "Sektör" for bd in hat["boyutlar"])


def test_canli_kiyas_duzeltme_yokken_bos():
    kayitlar = {"2026-12-01": {"A": {"ihtimal_1": 60}}}
    v = k.karne_verisi(kayitlar, {"A": tablo([100, 101, 102])}, datetime(2026, 12, 11, 19, tzinfo=IST))
    assert v["ufuklar"]["1"]["ogrenme"]["gun"] == 0


# --- Güven eşiğine göre isabet ------------------------------------------------------

def _seri(kayitlar):
    """kayitlar: (tarih, ihtimal, yukseldi) → (ihtimal, yukseldi, tarih) serileri."""
    t, i, y = zip(*kayitlar)
    return pd.Series(i, dtype=float), pd.Series(y, dtype=bool), pd.Series(t)


def _esik(tablo, esik):
    return next(e for e in tablo["esikler"] if e["esik"] == esik)


def test_guven_tablosu_her_esikte_sayi_ve_isabet_ayri_yonlerde():
    kayit = [("2026-12-01", 72, True), ("2026-12-01", 66, False), ("2026-12-02", 61, True),
             ("2026-12-02", 56, False), ("2026-12-03", 50, True), ("2026-12-03", 44, False),
             ("2026-12-04", 38, False), ("2026-12-04", 28, True)]
    t = k.guven_tablosu(*_seri(kayit), min_n=1, min_gun=1)
    assert [e["esik"] for e in t["esikler"]] == list(k.GUVEN_ESIKLERI)
    e55 = _esik(t, 55)
    assert (e55["yukari"]["n"], e55["yukari"]["isabet"]) == (4, 50)      # 72✓ 66✗ 61✓ 56✗
    assert e55["alt_sinir"] == 45
    assert (e55["asagi"]["n"], e55["asagi"]["isabet"]) == (3, pytest.approx(200 / 3))  # 44✓ 38✓ 28✗
    assert (e55["ikisi"]["n"], e55["ikisi"]["isabet"]) == (7, pytest.approx(400 / 7))
    e70 = _esik(t, 70)
    assert (e70["yukari"]["n"], e70["yukari"]["isabet"]) == (1, 100)
    assert (e70["asagi"]["n"], e70["asagi"]["isabet"]) == (1, 0)          # 28 dedik ama yükseldi
    assert e70["yukari"]["gun"] == 1
    # referans: aynı dönemde tüm tahminlerin kaçta kaçı yükseldi (hep "yükselecek" deseydik)
    assert t["taban_yukari"] == 50 and t["n"] == 8 and t["gun"] == 4


def test_guven_tablosu_az_ornekte_isabet_gosterilmez_ama_sayi_gorunur():
    kayit = [("2026-12-01", 80, True), ("2026-12-02", 80, True)]
    t = k.guven_tablosu(*_seri(kayit), min_n=30, min_gun=10)
    e = _esik(t, 70)["yukari"]
    assert e["n"] == 2 and e["gun"] == 2
    assert e["yeterli"] is False and e["isabet"] is None
    assert t["min_n"] == 30 and t["min_gun"] == 10


def test_guven_araligi_gunler_birlikte_hareket_ettigi_icin_gun_bazinda_genisler():
    # 20 gün; her gün 10 hisse aynı yöne: gün gün kümelenince aralık bağımsız sayılmasından geniş
    kayit = [(f"2026-11-{g + 1:02d}", 70, g % 2 == 0) for g in range(20) for _ in range(10)]
    e = _esik(k.guven_tablosu(*_seri(kayit), min_n=1, min_gun=1), 70)["yukari"]
    assert e["isabet"] == 50
    assert e["alt"] < 30 and e["ust"] > 70       # bağımsız sayılsa ~%43–57 olurdu


def test_hedef_isabete_ulasilan_en_dusuk_esik():
    kayit = ([("2026-12-01", 57, g < 2) for g in range(10)]      # ≥55: 15/30 = %50
             + [("2026-12-02", 62, g < 4) for g in range(10)]    # ≥60: 13/20 = %65
             + [("2026-12-03", 67, g < 9) for g in range(10)]    # ≥65: %90
             + [("2026-12-04", 30, g < 5) for g in range(10)])
    t = k.guven_tablosu(*_seri(kayit), min_n=1, min_gun=1)
    assert t["hedefler"]["yukari"] == {"65": 60, "70": 65}
    # ≤40 tarafı %50'de kalır: hiçbir eşikte hedefe ulaşmaz
    assert t["hedefler"]["asagi"] == {"65": None, "70": None}


def test_karne_verisi_canli_guven_tablosu_icerir():
    kayitlar = {"2026-12-01": {"A": {"ihtimal_1": 70}, "B": {"ihtimal_1": 30}}}
    tablolar = {"A": tablo([100, 101]), "B": tablo([100, 99])}
    v = k.karne_verisi(kayitlar, tablolar, datetime(2026, 12, 3, 19, tzinfo=IST))
    g = v["ufuklar"]["1"]["guven"]
    assert _esik(g, 70)["ikisi"]["n"] == 2


def test_gecmis_test_guven_tablosu_ayri_yazilir(tmp_path):
    klasor = tmp_path / "veri"
    gecmis = tmp_path / "gecmis"
    gecmis.mkdir(parents=True)
    satir = []
    for g, t in enumerate(pd.bdate_range("2025-01-01", periods=40)):
        satir.append({"tarih": t.date().isoformat(), "ufuk": 1, "olasilik": 0.6,
                      "ihtimal": 72.0, "gercek": float(g % 4 != 0),
                      "getiri_20": 1.0, "sma50_uzaklik": 1.0})
    satir.append({"tarih": "2025-03-01", "ufuk": 1, "olasilik": 0.6, "ihtimal": 72.0, "gercek": None,
                  "getiri_20": 1.0, "sma50_uzaklik": 1.0})
    pd.DataFrame(satir).to_csv(gecmis / "THYAO.csv", index=False)
    klasor.mkdir()
    kod = k.main(["--klasor", str(klasor), "--arsiv", str(tmp_path / "arsiv"), "--gecmis", str(gecmis)],
                 db_yolu=tmp_path / "yok.db", simdi=datetime(2026, 12, 3, 19, tzinfo=IST))
    assert kod == 0
    v = json.loads((klasor / "karne.json").read_text(encoding="utf-8"))
    g = v["guven_gecmis"]
    assert g["hisse"] == 1 and g["bas"] == "2025-01-01"
    e = _esik(g["ufuklar"]["1"], 70)["yukari"]
    assert e["n"] == 40 and e["isabet"] == 75          # sonucu belli olmayan bugünkü satır sayılmaz
    assert "guven" in v["ufuklar"]["1"]                 # canlı tablo ayrı yerde
    assert g["ufuklar"]["5"]["n"] == 0


def test_aksam_yenilenemeyen_seans_ici_tahmin_arsive_girmez(tmp_path):
    # 15.30 tahmini seans içi fiyatla; akşam süre sınırında yenilenemezse kesin tahmin sayılmaz.
    o = ozet(THYAO=tahmin("2026-12-15", 60, 70, 0.5, 1.2),
             KUYAS={**tahmin("2026-12-15", 60, 70, 0.5, 1.2), "seans_ici": "2026-12-15T15:15:00+03:00"})
    assert k.arsive_ekle(o, tmp_path) == 1
    dosya = json.loads((tmp_path / "tahminler" / "2026-12-15.json").read_text(encoding="utf-8"))
    assert list(dosya) == ["THYAO"]


# --- Piyasadan iyi gidecekler (src/goreli.py) canlı karnesi ---------------------------------

def test_arsive_goreli_ihtimal_ve_sira_girer(tmp_path):
    b = {**tahmin("2026-12-10", 52, 48), "goreli_1": 61.2, "goreli_sira_1": 3}
    k.arsive_ekle(ozet(THYAO=b), tmp_path)
    kayit = k.arsiv_oku(tmp_path)["2026-12-10"]["THYAO"]
    assert kayit["goreli_1"] == 61.2 and kayit["goreli_sira_1"] == 3
    assert "goreli_5" not in kayit


def test_canli_goreli_ilk_10_acilistan_alinca_piyasaya_karsi():
    # 40 hisse; göreli ihtimali yüksek olan 10 hisse ertesi gün açılıştan kapanışa %2, kalanlar %0.
    gunler = _gunler(25)
    tablolar, kayitlar = {}, {g: {} for g in gunler[:-1]}
    for i in range(40):
        iyi = i < 10
        kap = [100.0] * 25
        df = tablo(kap, bas=gunler[0])
        df["acilis"] = [100.0 / 1.02 if iyi else 100.0] * 25   # açılış düşük, kapanış 100 → %2
        tablolar[f"H{i}"] = df
        for g in gunler[:-1]:
            kayitlar[g][f"H{i}"] = {"ihtimal_1": 50, "goreli_1": 70 - i * 0.5}
    v = k.karne_verisi(kayitlar, tablolar, datetime(2026, 12, 11, 19, tzinfo=IST))
    gr = v["ufuklar"]["1"]["goreli"]
    assert gr["gun"] == 24
    assert gr["ilk"] == pytest.approx(2.0, abs=0.01) and gr["hepsi"] == pytest.approx(0.5, abs=0.01)
    assert gr["fazla"] == pytest.approx(1.5, abs=0.01)
    assert gr["p_kotu"] >= 0.5   # kötü değil


def test_canli_goreli_yokken_bos():
    v = k.karne_verisi({"2026-12-01": {"A": {"ihtimal_1": 60}}}, {"A": tablo([100, 101, 102])},
                       datetime(2026, 12, 11, 19, tzinfo=IST))
    assert v["ufuklar"]["1"]["goreli"]["gun"] == 0
