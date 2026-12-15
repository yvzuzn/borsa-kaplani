"""src/veri.py testleri. Ağ yok: yfinance her zaman sahte nesneyle değiştirilir."""
import sqlite3
from datetime import date, datetime, time, timedelta

import pandas as pd
import pytest
from yfinance.exceptions import YFPricesMissingError, YFTzMissingError

from src import veri


# --- Sembol düzeltme -------------------------------------------------------

@pytest.mark.parametrize("girdi", ["thyao", " THYAO ", "THYAO.IS", "thyao.is"])
def test_sembol_normallestir_is_sonekini_ekler(girdi):
    assert veri.sembol_normallestir(girdi) == "THYAO.IS"


@pytest.mark.parametrize("girdi", ["", "   ", "THY AO", "THYAO$", "TH-YAO.IS", None])
def test_gecersiz_sembol_anlasilir_hata_verir(girdi):
    with pytest.raises(veri.GecersizSembolHatasi, match="Geçersiz hisse sembolü"):
        veri.sembol_normallestir(girdi)


def test_hata_siniflari_ortak_atadan_turer():
    for sinif in (veri.GecersizSembolHatasi, veri.BaglantiHatasi, veri.BosVeriHatasi):
        assert issubclass(sinif, veri.VeriHatasi)


# --- yfinance sarmalayıcı (yfinance_indir) ---------------------------------



def yahoo_tablosu(gunler, baslangic_fiyat=280.0):
    """yfinance Ticker.history çıktısına benzeyen sahte tablo."""
    tarihler = pd.date_range("2026-12-01", periods=gunler, freq="B", tz="Europe/Istanbul")
    fiyat = [baslangic_fiyat + i for i in range(gunler)]
    return pd.DataFrame(
        {
            "Open": fiyat,
            "High": [f + 2 for f in fiyat],
            "Low": [f - 2 for f in fiyat],
            "Close": [f + 1 for f in fiyat],
            "Volume": [1_000_000 + i for i in range(gunler)],
            "Dividends": 0.0,
            "Stock Splits": 0.0,
        },
        index=pd.Index(tarihler, name="Date"),
    )


class SahteTicker:
    """yf.Ticker yerine geçer; çağrıları kaydeder, istenen sonucu döndürür."""

    cagrilar = []
    sonuc = None  # DataFrame ya da fırlatılacak istisna
    meta = {}  # history_metadata
    gun_ici = None  # 5 dakikalık mumlar (DataFrame ya da istisna)

    def __init__(self, sembol):
        self.sembol = sembol

    @property
    def history_metadata(self):
        return SahteTicker.meta

    def history(self, **kwargs):
        SahteTicker.cagrilar.append((self.sembol, kwargs))
        if kwargs.get("interval") == "5m":
            if isinstance(SahteTicker.gun_ici, BaseException):
                raise SahteTicker.gun_ici
            return SahteTicker.gun_ici if SahteTicker.gun_ici is not None else pd.DataFrame()
        if isinstance(SahteTicker.sonuc, BaseException):
            raise SahteTicker.sonuc
        return SahteTicker.sonuc.copy()


@pytest.fixture
def sahte_yahoo(monkeypatch):
    SahteTicker.cagrilar = []
    SahteTicker.sonuc = yahoo_tablosu(3)
    SahteTicker.meta = {}
    SahteTicker.gun_ici = None
    monkeypatch.setattr(veri.yf, "Ticker", SahteTicker)
    monkeypatch.setattr(veri, "_internet_var_mi", lambda: True)
    return SahteTicker


def test_indir_turkce_ohlcv_kolonlari_dondurur(sahte_yahoo):
    df = veri.yfinance_indir("THYAO.IS", date(2026, 12, 1))
    assert list(df.columns) == ["acilis", "en_yuksek", "en_dusuk", "kapanis", "hacim"]
    assert df.index.name == "tarih"
    assert df.index[0] == date(2026, 12, 1)
    assert df.iloc[0].to_dict() == {
        "acilis": 280.0, "en_yuksek": 282.0, "en_dusuk": 278.0, "kapanis": 281.0, "hacim": 1_000_000,
    }


def test_indir_baslangic_ve_duzeltilmis_fiyat_ister(sahte_yahoo):
    veri.yfinance_indir("THYAO.IS", date(2026, 12, 1))
    sembol, kwargs = sahte_yahoo.cagrilar[0]
    assert sembol == "THYAO.IS"
    assert kwargs["start"] == "2026-12-01"
    assert kwargs["interval"] == "1d"
    assert kwargs["auto_adjust"] is True


def test_indir_tamamen_bos_satirlari_atar(sahte_yahoo):
    tablo = yahoo_tablosu(3)
    tablo.iloc[1, :5] = float("nan")
    sahte_yahoo.sonuc = tablo
    df = veri.yfinance_indir("THYAO.IS", date(2026, 12, 1))
    assert len(df) == 2


def test_indir_yahoo_veri_yok_derse_bos_tablo_doner(sahte_yahoo):
    sahte_yahoo.sonuc = YFPricesMissingError("THYAO.IS", "")
    df = veri.yfinance_indir("THYAO.IS", date(2026, 12, 1))
    assert df.empty
    assert list(df.columns) == ["acilis", "en_yuksek", "en_dusuk", "kapanis", "hacim"]


def test_indir_olmayan_hissede_gecersiz_sembol_hatasi(sahte_yahoo):
    sahte_yahoo.sonuc = YFTzMissingError("XXXXX.IS")
    with pytest.raises(veri.GecersizSembolHatasi, match="XXXXX.IS.*bulunamadı"):
        veri.yfinance_indir("XXXXX.IS", date(2026, 12, 1))


def test_indir_internet_yokken_saat_dilimi_hatasi_baglanti_hatasi_olur(sahte_yahoo, monkeypatch):
    # yfinance internet yokken de "no timezone found" diyebilir; sembolü suçlamamalıyız.
    sahte_yahoo.sonuc = YFTzMissingError("THYAO.IS")
    monkeypatch.setattr(veri, "_internet_var_mi", lambda: False)
    with pytest.raises(veri.BaglantiHatasi, match="İnternet"):
        veri.yfinance_indir("THYAO.IS", date(2026, 12, 1))


@pytest.mark.parametrize("istisna", [ConnectionError("ağ yok"), TimeoutError("zaman aşımı"), OSError("DNS")])
def test_indir_ag_kesintisinde_baglanti_hatasi(sahte_yahoo, istisna):
    sahte_yahoo.sonuc = istisna
    with pytest.raises(veri.BaglantiHatasi, match="İnternet bağlantısı"):
        veri.yfinance_indir("THYAO.IS", date(2026, 12, 1))


# Yahoo 10 Aralık sabahı hisselerin 9 Aralık günlük mumunu vermedi; tahminler 8 Aralık
# kapanışıyla üretildi. Grafik meta'sında o günün son fiyatı, en yüksek/düşük ve hacmi,
# 5 dakikalık mumlarda da açılışı vardı.
KAPANIS_META = {
    "regularMarketTime": pd.Timestamp("2026-12-04 18:09:58", tz="Europe/Istanbul"),
    "regularMarketPrice": 300.0, "regularMarketDayHigh": 305.0,
    "regularMarketDayLow": 295.0, "regularMarketVolume": 123_456,
}


def gun_ici_mumlar(gun="2026-12-04", acilis=290.0):
    zaman = pd.date_range(f"{gun} 09:55", periods=3, freq="5min", tz="Europe/Istanbul")
    return pd.DataFrame({"Open": [acilis, 299.0, 298.0], "Close": [291.0, 298.0, 300.0]},
                        index=zaman)


def test_gunluk_mum_gecikirse_son_gun_meta_ve_gun_ici_acilistan_tamamlanir(sahte_yahoo):
    sahte_yahoo.meta = KAPANIS_META
    sahte_yahoo.gun_ici = gun_ici_mumlar()
    df = veri.yfinance_indir("THYAO.IS", date(2026, 12, 1))
    assert list(df.index) == [date(2026, 12, d) for d in (1, 2, 3, 4)]
    assert df.loc[date(2026, 12, 4)].to_dict() == {
        "acilis": 290.0, "en_yuksek": 305.0, "en_dusuk": 295.0, "kapanis": 300.0, "hacim": 123_456,
    }


def test_son_gun_mumu_varsa_meta_eklenmez_ve_gun_ici_istenmez(sahte_yahoo):
    sahte_yahoo.meta = {**KAPANIS_META,
                        "regularMarketTime": pd.Timestamp("2026-12-03 18:09", tz="Europe/Istanbul")}
    df = veri.yfinance_indir("THYAO.IS", date(2026, 12, 1))
    assert df.index[-1] == date(2026, 12, 3)
    assert df.loc[date(2026, 12, 3), "kapanis"] == 283.0
    assert all(k.get("interval") == "1d" for _, k in sahte_yahoo.cagrilar)


@pytest.mark.parametrize("gun_ici", [None, OSError("ağ"), "baska_gun"])
def test_acilis_bulunamazsa_uydurulmaz_gun_eklenmez(sahte_yahoo, gun_ici):
    sahte_yahoo.meta = KAPANIS_META
    sahte_yahoo.gun_ici = gun_ici_mumlar("2026-12-03") if gun_ici == "baska_gun" else gun_ici
    df = veri.yfinance_indir("THYAO.IS", date(2026, 12, 1))
    assert df.index[-1] == date(2026, 12, 3)


def test_meta_eksikse_gun_eklenmez(sahte_yahoo):
    sahte_yahoo.meta = {k: v for k, v in KAPANIS_META.items() if k != "regularMarketDayLow"}
    sahte_yahoo.gun_ici = gun_ici_mumlar()
    assert veri.yfinance_indir("THYAO.IS", date(2026, 12, 1)).index[-1] == date(2026, 12, 3)


def test_meta_ile_tamamlanan_bugun_seans_icinde_kaydedilmez(db, sahte_yahoo):
    # Yarım mum kuralı: 4 Aralık 12:00'de meta fiyatı canlıdır, kaydedilmez.
    sahte_yahoo.meta = {**KAPANIS_META,
                        "regularMarketTime": pd.Timestamp("2026-12-04 12:00", tz="Europe/Istanbul")}
    sahte_yahoo.gun_ici = gun_ici_mumlar()
    df = veri.gunluk_veri_getir("THYAO", db_yolu=db,
                                simdi=datetime(2026, 12, 4, 12, 0, tzinfo=veri.IST))
    assert df.index[-1] == date(2026, 12, 3)
    df = veri.gunluk_veri_getir("THYAO", db_yolu=db,
                                simdi=datetime(2026, 12, 4, 18, 45, tzinfo=veri.IST))
    assert df.index[-1] == date(2026, 12, 4)


def iki_gun_mumlari():
    zaman = list(pd.date_range("2026-12-04 09:55", periods=3, freq="5min", tz="Europe/Istanbul")) + \
        list(pd.date_range("2026-12-07 09:55", periods=2, freq="5min", tz="Europe/Istanbul"))
    return pd.DataFrame({"Open": [290.0, 292.0, 296.0, 301.0, 302.0],
                         "High": [293.0, 297.0, 298.0, 303.0, 304.0],
                         "Low": [289.0, 291.0, 295.0, 300.0, 301.0],
                         "Close": [292.0, 296.0, 297.5, 302.0, 303.0],
                         "Volume": [10, 20, 30, 5, 6]}, index=pd.DatetimeIndex(zaman))


def test_iki_gun_eksikse_onceki_gun_resmi_kapanis_ve_gun_ici_mumlardan_eklenir(sahte_yahoo, monkeypatch):
    # 10 Aralık: Yahoo günlük seride 9 Aralık yoktu. Resmi önceki kapanış fiyat özetinde.
    sahte_yahoo.meta = {"regularMarketTime": pd.Timestamp("2026-12-07 18:09", tz="Europe/Istanbul"),
                        "regularMarketPrice": 303.5, "regularMarketDayHigh": 305.0,
                        "regularMarketDayLow": 299.0, "regularMarketVolume": 77}
    sahte_yahoo.gun_ici = iki_gun_mumlari()
    istenen = []

    def ozet(semboller):
        istenen.append(semboller)
        return {"THYAO.IS": {"regularMarketPreviousClose": 299.0}}
    monkeypatch.setattr(veri, "fiyat_ozetleri", ozet)
    df = veri.yfinance_indir("THYAO.IS", date(2026, 12, 1))
    assert istenen == [["THYAO.IS"]]
    assert list(df.index[-2:]) == [date(2026, 12, 4), date(2026, 12, 7)]
    assert df.loc[date(2026, 12, 4)].to_dict() == {
        "acilis": 290.0, "en_yuksek": 299.0, "en_dusuk": 289.0, "kapanis": 299.0, "hacim": 60}
    assert df.loc[date(2026, 12, 7), "kapanis"] == 303.5


def test_bugunun_mumu_gelip_dunku_eksikse_aradaki_gun_tamamlanir(sahte_yahoo, monkeypatch):
    # 10 Aralık 10:40: günlük seride 8 ve 10 Aralık var, 9 Aralık yok.
    tablo = yahoo_tablosu(5)  # 1-7 Aralık iş günleri
    sahte_yahoo.sonuc = tablo.drop(tablo.index[3])  # 4 Aralık yok, 7 Aralık var
    sahte_yahoo.meta = {"regularMarketTime": pd.Timestamp("2026-12-07 10:40", tz="Europe/Istanbul"),
                        "regularMarketPrice": 303.5, "regularMarketDayHigh": 305.0,
                        "regularMarketDayLow": 299.0, "regularMarketVolume": 77}
    sahte_yahoo.gun_ici = iki_gun_mumlari()
    monkeypatch.setattr(veri, "fiyat_ozetleri",
                        lambda s: {"THYAO.IS": {"regularMarketPreviousClose": 299.0}})
    df = veri.yfinance_indir("THYAO.IS", date(2026, 12, 1))
    assert list(df.index) == [date(2026, 12, d) for d in (1, 2, 3, 4, 7)]
    assert df.loc[date(2026, 12, 4), "kapanis"] == 299.0
    assert df.loc[date(2026, 12, 7), "kapanis"] == 285.0  # günlük mum korunur


def test_resmi_onceki_kapanis_yoksa_onceki_gun_uydurulmaz(sahte_yahoo, monkeypatch):
    sahte_yahoo.meta = {"regularMarketTime": pd.Timestamp("2026-12-07 18:09", tz="Europe/Istanbul"),
                        "regularMarketPrice": 303.5, "regularMarketDayHigh": 305.0,
                        "regularMarketDayLow": 299.0, "regularMarketVolume": 77}
    sahte_yahoo.gun_ici = iki_gun_mumlari()
    monkeypatch.setattr(veri, "fiyat_ozetleri", lambda s: {})
    df = veri.yfinance_indir("THYAO.IS", date(2026, 12, 1))
    assert date(2026, 12, 4) not in df.index
    assert df.index[-1] == date(2026, 12, 7)


# --- SQLite önbelleği (gunluk_veri_getir) ----------------------------------

BUGUN = date(2026, 12, 9)


def tablo(*gunler, fiyat=100.0):
    """yfinance_indir çıktısı biçiminde sahte veri."""
    return pd.DataFrame(
        {
            "acilis": [fiyat + i for i in range(len(gunler))],
            "en_yuksek": [fiyat + i + 2 for i in range(len(gunler))],
            "en_dusuk": [fiyat + i - 2 for i in range(len(gunler))],
            "kapanis": [fiyat + i + 1 for i in range(len(gunler))],
            "hacim": [5_000 + i for i in range(len(gunler))],
        },
        index=pd.Index(list(gunler), name="tarih"),
    )


class SahteIndirici:
    """yfinance_indir yerine geçer; her çağrıyı kaydeder."""

    def __init__(self, *sonuclar):
        self.sonuclar = list(sonuclar)
        self.cagrilar = []

    def __call__(self, sembol, baslangic):
        self.cagrilar.append((sembol, baslangic))
        sonuc = self.sonuclar.pop(0)
        if isinstance(sonuc, BaseException):
            raise sonuc
        return sonuc


@pytest.fixture
def db(tmp_path):
    return tmp_path / "data" / "borsa.db"


def satir_sayisi(db_yolu, sembol):
    with sqlite3.connect(db_yolu) as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM gunluk_fiyat WHERE sembol = ?", (sembol,)
        ).fetchone()[0]


def test_ilk_istekte_bes_yillik_veri_indirip_kaydeder(db):
    indirici = SahteIndirici(tablo(date(2026, 12, 7), date(2026, 12, 8)))
    df = veri.gunluk_veri_getir("THYAO.IS", db_yolu=db, bugun=BUGUN, indirici=indirici)

    assert indirici.cagrilar == [("THYAO.IS", date(2021, 12, 9))]
    assert db.exists()
    assert satir_sayisi(db, "THYAO.IS") == 2
    assert list(df.columns) == veri.KOLONLAR
    assert df.loc[date(2026, 12, 8), "kapanis"] == 102.0


def test_ayni_gun_ikinci_istek_internete_gitmez(db):
    indirici = SahteIndirici(tablo(date(2026, 12, 8)))
    ilk = veri.gunluk_veri_getir("THYAO.IS", db_yolu=db, bugun=BUGUN, indirici=indirici)
    ikinci = veri.gunluk_veri_getir("THYAO.IS", db_yolu=db, bugun=BUGUN, indirici=indirici)

    assert len(indirici.cagrilar) == 1
    pd.testing.assert_frame_equal(ilk, ikinci)


def test_veritabanindan_okunan_veri_indirilenle_ayni(db):
    indirilen = tablo(date(2026, 12, 7), date(2026, 12, 8))
    veri.gunluk_veri_getir("THYAO.IS", db_yolu=db, bugun=BUGUN, indirici=SahteIndirici(indirilen))
    okunan = veri.gunluk_veri_getir("THYAO.IS", db_yolu=db, bugun=BUGUN, indirici=SahteIndirici())
    pd.testing.assert_frame_equal(okunan, indirilen, check_dtype=False)


def test_ertesi_gun_son_birkac_gunu_tekrar_indirir(db):
    # Son günler her seferinde tekrar indirilir: yarım kalmış ya da sonradan
    # düzeltilmiş bir mum kalıcı olmasın.
    indirici = SahteIndirici(
        tablo(date(2026, 12, 8)), tablo(date(2026, 12, 8), date(2026, 12, 9))
    )
    veri.gunluk_veri_getir("THYAO.IS", db_yolu=db, bugun=BUGUN, indirici=indirici)
    df = veri.gunluk_veri_getir(
        "THYAO.IS", db_yolu=db, bugun=BUGUN + timedelta(days=1), indirici=indirici
    )

    assert indirici.cagrilar[1] == (
        "THYAO.IS", date(2026, 12, 8) - timedelta(days=veri.TEKRAR_INDIRME_GUN)
    )
    assert list(df.index) == [date(2026, 12, 8), date(2026, 12, 9)]
    assert satir_sayisi(db, "THYAO.IS") == 2


def test_ayni_tarih_tekrar_gelirse_satir_cogalmaz(db):
    indirici = SahteIndirici(tablo(date(2026, 12, 8)), tablo(date(2026, 12, 8)))
    veri.gunluk_veri_getir("THYAO.IS", db_yolu=db, bugun=BUGUN, indirici=indirici)
    veri.gunluk_veri_getir(
        "THYAO.IS", db_yolu=db, bugun=BUGUN + timedelta(days=1), indirici=indirici
    )
    assert satir_sayisi(db, "THYAO.IS") == 1


# --- Gün içi yarım mum (denetim #1) -----------------------------------------

IST = veri.IST


def an(saat, dakika=0, gun=BUGUN):
    return datetime.combine(gun, time(saat, dakika), IST)


def test_seans_icinde_bugunun_yarim_mumu_kaydedilmez(db):
    indirici = SahteIndirici(tablo(date(2026, 12, 8), date(2026, 12, 9)))
    df = veri.gunluk_veri_getir("THYAO", db_yolu=db, simdi=an(10, 15), indirici=indirici)

    assert list(df.index) == [date(2026, 12, 8)]
    assert satir_sayisi(db, "THYAO.IS") == 1


def test_seans_icinde_indirilen_gun_kapanistan_sonra_tekrar_indirilir(db):
    indirici = SahteIndirici(
        tablo(date(2026, 12, 8), date(2026, 12, 9)),
        tablo(date(2026, 12, 8), date(2026, 12, 9)),
    )
    veri.gunluk_veri_getir("THYAO", db_yolu=db, simdi=an(10, 15), indirici=indirici)
    df = veri.gunluk_veri_getir("THYAO", db_yolu=db, simdi=an(18, 45), indirici=indirici)

    assert len(indirici.cagrilar) == 2
    assert list(df.index) == [date(2026, 12, 8), date(2026, 12, 9)]


def test_seans_icinde_ikinci_istek_internete_gitmez(db):
    indirici = SahteIndirici(tablo(date(2026, 12, 8), date(2026, 12, 9)))
    veri.gunluk_veri_getir("THYAO", db_yolu=db, simdi=an(10, 15), indirici=indirici)
    veri.gunluk_veri_getir("THYAO", db_yolu=db, simdi=an(13, 0), indirici=indirici)
    assert len(indirici.cagrilar) == 1


def test_dunku_gun_eksikse_ayni_donemde_de_tekrar_indirilir(db):
    # 10 Aralık 09:00 çalışması Yahoo 9 Aralık'ı vermediği için 8 Aralık'ta kaldı; 12:00
    # çalışması "bugün zaten indirildi" deyip internete gitmedi, tahminler 8 Aralık'la kaldı.
    gun = date(2026, 12, 10)
    indirici = SahteIndirici(tablo(date(2026, 12, 8)), tablo(date(2026, 12, 8), date(2026, 12, 9)))
    veri.gunluk_veri_getir("THYAO", db_yolu=db, simdi=an(9, 0, gun), indirici=indirici)
    df = veri.gunluk_veri_getir("THYAO", db_yolu=db, simdi=an(12, 0, gun), indirici=indirici)
    assert len(indirici.cagrilar) == 2
    assert df.index[-1] == date(2026, 12, 9)


def test_kapanisi_bos_eski_kayit_son_gun_sayilmaz(db):
    # PR 15 öncesi gece çalışması 9 Aralık'ı kapanışı boş yazmıştı; son gün 9 Aralık
    # sanıldı, gün boyu indirme yapılmadı ve tahminler 8 Aralık'ta kaldı (2026-12-10).
    gun = date(2026, 12, 10)
    indirici = SahteIndirici(tablo(date(2026, 12, 8)), tablo(date(2026, 12, 8), date(2026, 12, 9)))
    veri.gunluk_veri_getir("THYAO", db_yolu=db, simdi=an(1, 26, gun), indirici=indirici)
    with sqlite3.connect(db) as conn:
        conn.execute("INSERT INTO gunluk_fiyat VALUES ('THYAO.IS', '2026-12-09', 1, 1, 1, NULL, 1)")
    df = veri.gunluk_veri_getir("THYAO", db_yolu=db, simdi=an(14, 0, gun), indirici=indirici)
    assert len(indirici.cagrilar) == 2
    assert df.index[-1] == date(2026, 12, 9)
    assert df["kapanis"].notna().all()


def test_kapanistan_sonra_ikinci_istek_internete_gitmez(db):
    indirici = SahteIndirici(tablo(date(2026, 12, 8), date(2026, 12, 9)))
    veri.gunluk_veri_getir("THYAO", db_yolu=db, simdi=an(18, 45), indirici=indirici)
    veri.gunluk_veri_getir("THYAO", db_yolu=db, simdi=an(21, 0), indirici=indirici)
    assert len(indirici.cagrilar) == 1


def test_daha_once_kaydedilmis_yarim_mum_ertesi_gun_duzelir(db):
    # Eski sürüm sabah fiyatını kaydetmiş olabilir; tekrar indirme onu düzeltir.
    sabah = tablo(date(2026, 12, 8), date(2026, 12, 9), fiyat=100.0)
    sabah.loc[date(2026, 12, 9), "kapanis"] = 95.0
    db.parent.mkdir(parents=True)
    c = sqlite3.connect(db)
    c.executescript(veri._SEMA)
    with c:
        veri._yaz(c, "THYAO.IS", sabah)
    c.close()
    tam = tablo(date(2026, 12, 8), date(2026, 12, 9), fiyat=100.0)
    indirici = SahteIndirici(tam)
    df = veri.gunluk_veri_getir(
        "THYAO", db_yolu=db, simdi=an(10, 0, BUGUN + timedelta(days=1)), indirici=indirici
    )
    assert df.loc[date(2026, 12, 9), "kapanis"] == 102.0


# --- Bölünme / bedelsiz sonrası düzeltilmiş fiyat (denetim #2) ----------------

def test_gecmis_fiyatlar_degistiyse_tum_gecmis_yeniden_indirilir(db):
    gunler = [date(2026, 12, 1) + timedelta(days=i) for i in range(8)]
    eski = tablo(*gunler, fiyat=100.0)
    # %100 bedelsiz: Yahoo geçmişi yarıya indirir.
    yeni_tum = tablo(*gunler, date(2026, 12, 9), fiyat=50.0)
    yeni_son = yeni_tum.loc[gunler[1]:]
    indirici = SahteIndirici(eski, yeni_son, yeni_tum)

    veri.gunluk_veri_getir("THYAO", db_yolu=db, bugun=date(2026, 12, 8), indirici=indirici)
    df = veri.gunluk_veri_getir("THYAO", db_yolu=db, bugun=BUGUN, indirici=indirici)

    assert indirici.cagrilar[2] == ("THYAO.IS", date(2021, 12, 9))
    assert df.loc[gunler[0], "acilis"] == 50.0  # örtüşmeyen en eski gün de düzeltildi
    assert len(df) == 9


def test_kucuk_yuvarlama_farki_tum_gecmisi_indirtmez(db):
    eski = tablo(date(2026, 12, 7), date(2026, 12, 8))
    yeni = eski.copy()
    yeni["kapanis"] = yeni["kapanis"] * 1.00001
    indirici = SahteIndirici(eski, yeni)
    veri.gunluk_veri_getir("THYAO", db_yolu=db, bugun=date(2026, 12, 8), indirici=indirici)
    veri.gunluk_veri_getir("THYAO", db_yolu=db, bugun=BUGUN, indirici=indirici)
    assert len(indirici.cagrilar) == 2


def test_hacmi_bos_gelen_gun_cokmez(db):
    t = tablo(date(2026, 12, 8))
    t["hacim"] = float("nan")
    df = veri.gunluk_veri_getir("THYAO", db_yolu=db, bugun=BUGUN, indirici=SahteIndirici(t))
    assert len(df) == 1


def test_kucuk_harf_sembol_is_sonekiyle_saklanir(db):
    indirici = SahteIndirici(tablo(date(2026, 12, 8)))
    veri.gunluk_veri_getir("thyao", db_yolu=db, bugun=BUGUN, indirici=indirici)
    assert indirici.cagrilar[0][0] == "THYAO.IS"
    assert satir_sayisi(db, "THYAO.IS") == 1


def test_hisseler_birbirine_karismaz(db):
    indirici = SahteIndirici(tablo(date(2026, 12, 8), fiyat=100.0), tablo(date(2026, 12, 8), fiyat=50.0))
    veri.gunluk_veri_getir("THYAO", db_yolu=db, bugun=BUGUN, indirici=indirici)
    asels = veri.gunluk_veri_getir("ASELS", db_yolu=db, bugun=BUGUN, indirici=indirici)

    assert len(indirici.cagrilar) == 2
    assert asels.loc[date(2026, 12, 8), "acilis"] == 50.0


# --- Hata durumları (gunluk_veri_getir) ------------------------------------

def test_bozuk_sembolde_internete_gitmeden_hata(db):
    indirici = SahteIndirici()
    with pytest.raises(veri.GecersizSembolHatasi, match="Geçersiz hisse sembolü"):
        veri.gunluk_veri_getir("THY AO", db_yolu=db, bugun=BUGUN, indirici=indirici)
    assert indirici.cagrilar == []


def test_borsada_olmayan_hissede_hata_ve_kayit_yok(db):
    indirici = SahteIndirici(veri.GecersizSembolHatasi("XXXXX.IS borsada bulunamadı."))
    with pytest.raises(veri.GecersizSembolHatasi, match="bulunamadı"):
        veri.gunluk_veri_getir("XXXXX", db_yolu=db, bugun=BUGUN, indirici=indirici)
    assert satir_sayisi(db, "XXXXX.IS") == 0


def test_hic_veri_yoksa_bos_veri_hatasi(db):
    indirici = SahteIndirici(veri._bos_tablo())
    with pytest.raises(veri.BosVeriHatasi, match="THYAO.IS için fiyat verisi bulunamadı"):
        veri.gunluk_veri_getir("THYAO", db_yolu=db, bugun=BUGUN, indirici=indirici)


def test_bos_veri_sonrasi_ayni_gun_tekrar_denenir(db):
    indirici = SahteIndirici(veri._bos_tablo(), tablo(date(2026, 12, 8)))
    with pytest.raises(veri.BosVeriHatasi):
        veri.gunluk_veri_getir("THYAO", db_yolu=db, bugun=BUGUN, indirici=indirici)
    df = veri.gunluk_veri_getir("THYAO", db_yolu=db, bugun=BUGUN, indirici=indirici)
    assert len(indirici.cagrilar) == 2
    assert len(df) == 1


def test_tatil_gunu_yeni_veri_gelmezse_eski_veri_doner(db):
    indirici = SahteIndirici(tablo(date(2026, 12, 8)), veri._bos_tablo())
    veri.gunluk_veri_getir("THYAO", db_yolu=db, bugun=BUGUN, indirici=indirici)
    df = veri.gunluk_veri_getir(
        "THYAO", db_yolu=db, bugun=BUGUN + timedelta(days=1), indirici=indirici
    )
    assert list(df.index) == [date(2026, 12, 8)]


def test_internet_kesintisinde_baglanti_hatasi_ve_sonra_tekrar_denenir(db):
    indirici = SahteIndirici(
        veri.BaglantiHatasi("İnternet bağlantısı kurulamadı"), tablo(date(2026, 12, 8))
    )
    with pytest.raises(veri.BaglantiHatasi, match="İnternet bağlantısı"):
        veri.gunluk_veri_getir("THYAO", db_yolu=db, bugun=BUGUN, indirici=indirici)
    df = veri.gunluk_veri_getir("THYAO", db_yolu=db, bugun=BUGUN, indirici=indirici)
    assert len(indirici.cagrilar) == 2
    assert len(df) == 1


def test_varsayilan_indirici_yfinance_kullanir(db, sahte_yahoo):
    # Uçtan uca: gunluk_veri_getir → yfinance_indir → (sahte) yf.Ticker, ağ yok.
    df = veri.gunluk_veri_getir("THYAO", db_yolu=db, bugun=BUGUN)
    assert len(df) == 3
    assert sahte_yahoo.cagrilar[0][1]["start"] == "2021-12-09"


# --- Denetim #25 --------------------------------------------------------------------

def test_internet_var_mi_baglanti_denemesine_gore(monkeypatch):
    class Soket:
        def close(self):
            pass
    monkeypatch.setattr(veri.socket, "create_connection", lambda *a, **k: Soket())
    assert veri._internet_var_mi() is True

    def hata(*a, **k):
        raise OSError("yok")
    monkeypatch.setattr(veri.socket, "create_connection", hata)
    assert veri._internet_var_mi() is False


def test_29_subatta_gecmis_baslangici_28_subata_kayar():
    assert veri._gecmis_baslangici(date(2028, 2, 29)) == date(2023, 2, 28)


# --- Kapanışı boş satır (2026-12-10 gece çalıştırmasında tüm tahminleri düşürdü) -----

def test_indirmede_kapanisi_bos_gun_atilir(sahte_yahoo):
    t = yahoo_tablosu(3)
    t.iloc[2, t.columns.get_loc("Close")] = float("nan")
    sahte_yahoo.sonuc = t
    df = veri.yfinance_indir("THYAO.IS", date(2026, 12, 1))
    assert len(df) == 2
    assert df["kapanis"].notna().all()


def test_kapanisi_bos_gun_eski_iyi_kaydin_ustune_yazmaz_ve_okunmaz(db):
    iyi = tablo(date(2026, 12, 7), date(2026, 12, 8))
    veri.gunluk_veri_getir("THYAO.IS", db_yolu=db, bugun=date(2026, 12, 8),
                           indirici=SahteIndirici(iyi))
    # Eski sürümün yazmış olabileceği bozuk satır: kapanış boş
    with sqlite3.connect(db) as conn:
        conn.execute("INSERT OR REPLACE INTO gunluk_fiyat VALUES "
                     "('THYAO.IS', '2026-12-09', 1, 1, 1, NULL, NULL)")
    df = veri.gunluk_veri_getir("THYAO.IS", db_yolu=db, bugun=date(2026, 12, 8),
                                indirici=SahteIndirici())
    assert list(df.index) == [date(2026, 12, 7), date(2026, 12, 8)]
    assert df["kapanis"].notna().all()


# --- Seans içi tahmin: veritabanından, internete çıkmadan (2026-12-15) ---

def test_kayitli_veri_internete_cikmaz_yoksa_indirir(db):
    gunler = pd.bdate_range("2026-12-01", periods=5).date
    tablo = pd.DataFrame({"acilis": 1.0, "en_yuksek": 1.0, "en_dusuk": 1.0, "kapanis": 2.0, "hacim": 10},
                         index=pd.Index(gunler, name="tarih"))
    cagri = []

    def indirici(sembol, baslangic):
        cagri.append(sembol)
        return tablo
    ilk = veri.kayitli_veri("THYAO", db_yolu=db, indirici=indirici, bugun=date(2026, 12, 8))
    assert len(ilk) == 5 and cagri == ["THYAO.IS"]  # veritabanında yoktu: bir kez indirilir
    ikinci = veri.kayitli_veri("THYAO", db_yolu=db, indirici=indirici)
    assert len(ikinci) == 5 and cagri == ["THYAO.IS"]  # artık yalnız veritabanından
