"""Veri katmanı: yfinance'tan günlük OHLCV çekme ve SQLite önbelleği."""
import re
import socket
import sqlite3
import warnings
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pandas as pd
import yfinance as yf
from yfinance.exceptions import YFPricesMissingError, YFTzMissingError

from src.ayarlar import GECMIS_YIL, IST, VERITABANI_YOLU
from src.takvim import onceki_is_gunu
from src.yahoo_ozet import fiyat_ozetleri


class VeriHatasi(Exception):
    """Veri katmanındaki tüm hataların ortak atası."""


class GecersizSembolHatasi(VeriHatasi):
    """Sembol biçimi bozuk ya da Yahoo'da böyle bir hisse yok."""


class BaglantiHatasi(VeriHatasi):
    """İnternet bağlantısı yok ya da Yahoo'ya ulaşılamadı."""


class BosVeriHatasi(VeriHatasi):
    """Kaynak cevap verdi ama hiç fiyat verisi yok."""


# BIST kapanış seansı 18:00–18:10; Yahoo'nun günü kesinleştirmesi için pay bırakılır.
KESIN_KAPANIS_SAATI = time(18, 30)
# Her indirmede son bu kadar takvim günü tekrar indirilir (yarım kalmış ya da
# Yahoo'nun sonradan düzelttiği mumlar kalıcı olmasın).
TEKRAR_INDIRME_GUN = 7
# Tekrar indirilen eski günlerde kapanış bu orandan fazla değiştiyse Yahoo geçmişi
# yeniden düzeltmiştir (bölünme, bedelsiz, temettü): tüm geçmiş baştan indirilir.
DUZELTME_TOLERANSI = 0.001

_SEMBOL_DESENI = re.compile(r"^[A-Z0-9]{1,10}$")


def sembol_normallestir(girdi) -> str:
    """'thyao', ' THYAO ', 'thyao.is' → 'THYAO.IS'."""
    metin = girdi.strip().upper() if isinstance(girdi, str) else ""
    if metin.endswith(".IS"):
        metin = metin[:-3]
    if not _SEMBOL_DESENI.match(metin):
        raise GecersizSembolHatasi(
            f"Geçersiz hisse sembolü: {girdi!r}. Örnek doğru yazım: THYAO veya THYAO.IS"
        )
    return f"{metin}.IS"


KOLONLAR = ["acilis", "en_yuksek", "en_dusuk", "kapanis", "hacim"]
_YAHOO_KOLONLARI = {
    "Open": "acilis",
    "High": "en_yuksek",
    "Low": "en_dusuk",
    "Close": "kapanis",
    "Volume": "hacim",
}
_BAGLANTI_MESAJI = (
    "İnternet bağlantısı kurulamadı, {sembol} verisi alınamadı. "
    "Bağlantınızı kontrol edip tekrar deneyin."
)


def _bos_tablo() -> pd.DataFrame:
    return pd.DataFrame(columns=KOLONLAR, index=pd.Index([], name="tarih"))


def _internet_var_mi() -> bool:
    """Yahoo sunucusuna kısa bir bağlantı dener."""
    try:
        socket.create_connection(("query1.finance.yahoo.com", 443), timeout=5).close()
        return True
    except OSError:
        return False


def yfinance_indir(sembol: str, baslangic: date) -> pd.DataFrame:
    """Bir hissenin `baslangic` tarihinden bugüne günlük OHLCV verisini indirir.

    Dönen tablo: index `tarih` (datetime.date), kolonlar KOLONLAR.
    Yahoo "bu aralıkta veri yok" derse boş tablo döner.
    """
    try:
        with warnings.catch_warnings():
            # raise_errors yfinance'ta "deprecated" uyarısı veriyor; hataları görmek için gerekli.
            warnings.simplefilter("ignore", DeprecationWarning)
            ticker = yf.Ticker(sembol)
            ham = ticker.history(
                start=baslangic.isoformat(),
                interval="1d",
                auto_adjust=True,
                raise_errors=True,
            )
    except YFTzMissingError as hata:
        # yfinance internet yokken de "saat dilimi bulunamadı" diyebilir.
        if not _internet_var_mi():
            raise BaglantiHatasi(_BAGLANTI_MESAJI.format(sembol=sembol)) from hata
        raise GecersizSembolHatasi(
            f"{sembol} borsada bulunamadı. Sembolü kontrol edin (ör. THYAO)."
        ) from hata
    except YFPricesMissingError:
        return _bos_tablo()
    except OSError as hata:  # requests/curl_cffi bağlantı ve zaman aşımı hataları
        raise BaglantiHatasi(_BAGLANTI_MESAJI.format(sembol=sembol)) from hata

    # Kapanışı boş gün (Yahoo gece yarısından sonra bazen yarım satır verir) kaydedilmez;
    # yoksa eski iyi kaydın üstüne yazılır ve tüm tahminler düşer (2026-12-10).
    df = ham.rename(columns=_YAHOO_KOLONLARI)[KOLONLAR].dropna(subset=["kapanis"])
    df.index = pd.Index([ts.date() for ts in df.index], name="tarih")
    return _son_gunu_tamamla(ticker, df, sembol)


_META_ALANLARI = {"en_yuksek": "regularMarketDayHigh", "en_dusuk": "regularMarketDayLow",
                  "kapanis": "regularMarketPrice", "hacim": "regularMarketVolume"}


def _ist_gunu(zaman) -> date:
    if isinstance(zaman, (int, float)):
        zaman = pd.Timestamp(zaman, unit="s", tz="UTC")
    zaman = pd.Timestamp(zaman)
    return (zaman.tz_convert(IST) if zaman.tzinfo else zaman).date()


def _gun_ici_mumlari(ticker, gun: date) -> pd.DataFrame:
    """O günün 5 dakikalık mumları (alınamazsa boş)."""
    try:
        gun_ici = ticker.history(period="5d", interval="5m", auto_adjust=True)
    except Exception:  # noqa: BLE001
        return pd.DataFrame()
    if gun_ici is None or gun_ici.empty or "Open" not in gun_ici:
        return pd.DataFrame()
    return gun_ici[[_ist_gunu(t) == gun for t in gun_ici.index]].dropna(subset=["Open"])


def _son_gunu_tamamla(ticker, df: pd.DataFrame, sembol: str = "") -> pd.DataFrame:
    """Yahoo günlük mumları geciktirirse son günleri tamamlar; değer uydurmaz.

    2026-12-10'da Yahoo hisselerin 9 Aralık mumunu hiç vermedi (sonra 10 Aralık'ınkini
    verdi). İki durum:
    - Meta'daki son işlem günü mum yoksa: son fiyat, en yüksek/düşük ve hacim meta'dan,
      açılış o günün ilk 5 dakikalık mumundan.
    - Ondan bir önceki işlem günü de yoksa: kapanış Yahoo fiyat özetindeki resmi önceki
      kapanıştan; açılış, en yüksek/düşük ve hacim o günün 5 dakikalık mumlarından
      (yüksek/düşük kapanışı da kapsar; hacim kapanış seansını içermeyebilir).
    Gereken değerlerden biri yoksa o gün eklenmez. Bugünün seans içi (yarım) mumu
    gunluk_veri_getir'de zaten kaydedilmez; Yahoo mumu sonradan verince üstüne yazılır.
    """
    try:
        meta = ticker.history_metadata or {}
    except Exception:  # noqa: BLE001 - meta yoksa günlük mumlar yeter
        return df
    zaman = meta.get("regularMarketTime")
    if df.empty or zaman is None:
        return df
    gun = _ist_gunu(zaman)
    if gun < df.index[-1]:
        return df
    satirlar = []
    onceki_gun = (pd.Timestamp(gun) - pd.offsets.BDay(1)).date()
    oncekiler = [t for t in df.index if t < gun]
    if oncekiler and onceki_gun > oncekiler[-1]:
        onceki = (fiyat_ozetleri([sembol]).get(sembol) or {}).get("regularMarketPreviousClose") \
            if sembol else None
        mumlar = _gun_ici_mumlari(ticker, onceki_gun)
        if onceki is not None and not mumlar.empty:
            satirlar.append((onceki_gun, {
                "acilis": float(mumlar["Open"].iloc[0]),
                "en_yuksek": max(float(mumlar["High"].max()), float(onceki)),
                "en_dusuk": min(float(mumlar["Low"].min()), float(onceki)),
                "kapanis": float(onceki),
                "hacim": int(mumlar["Volume"].sum()),
            }))
    degerler = {k: meta.get(v) for k, v in _META_ALANLARI.items()}
    if gun > df.index[-1] and all(v is not None for v in degerler.values()):
        mumlar = _gun_ici_mumlari(ticker, gun)
        if not mumlar.empty:
            satirlar.append((gun, {"acilis": float(mumlar["Open"].iloc[0]), **degerler}))
    if not satirlar:
        return df
    ek = pd.DataFrame([d for _, d in satirlar], index=pd.Index([g for g, _ in satirlar], name="tarih"))
    return pd.concat([df, ek[KOLONLAR]]).sort_index()


# --- SQLite önbelleği ------------------------------------------------------

_SEMA = """
CREATE TABLE IF NOT EXISTS gunluk_fiyat (
    sembol    TEXT NOT NULL,
    tarih     TEXT NOT NULL,
    acilis    REAL,
    en_yuksek REAL,
    en_dusuk  REAL,
    kapanis   REAL,
    hacim     INTEGER,
    PRIMARY KEY (sembol, tarih)
);
CREATE TABLE IF NOT EXISTS veri_cekimi (
    sembol       TEXT PRIMARY KEY,
    cekim_tarihi TEXT NOT NULL
);
"""


def _baglan(db_yolu: Path) -> sqlite3.Connection:
    db_yolu = Path(db_yolu)
    db_yolu.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_yolu)
    conn.executescript(_SEMA)
    return conn


def _son_cekim(conn, sembol) -> datetime | None:
    """Son indirmenin zamanı. Eski kayıtlarda yalnız tarih vardır (gece yarısı sayılır)."""
    satir = conn.execute(
        "SELECT cekim_tarihi FROM veri_cekimi WHERE sembol = ?", (sembol,)
    ).fetchone()
    if not satir:
        return None
    zaman = datetime.fromisoformat(satir[0])
    return zaman if zaman.tzinfo else zaman.replace(tzinfo=IST)


def _kesin_mi(zaman: datetime) -> bool:
    """Bu anda o günün mumu kesinleşmiş mi (kapanıştan sonra mı)?"""
    return zaman.astimezone(IST).time() >= KESIN_KAPANIS_SAATI


def _son_tarih(conn, sembol) -> date | None:
    satir = conn.execute(
        "SELECT MAX(tarih) FROM gunluk_fiyat WHERE sembol = ? AND kapanis IS NOT NULL", (sembol,)
    ).fetchone()
    return date.fromisoformat(satir[0]) if satir[0] else None


def _yaz(conn, sembol, df: pd.DataFrame) -> None:
    satirlar = [
        (sembol, tarih.isoformat(), float(r.acilis), float(r.en_yuksek),
         float(r.en_dusuk), float(r.kapanis), None if pd.isna(r.hacim) else int(r.hacim))
        for tarih, r in zip(df.index, df.itertuples(index=False))
    ]
    conn.executemany(
        "INSERT OR REPLACE INTO gunluk_fiyat VALUES (?, ?, ?, ?, ?, ?, ?)", satirlar
    )


def _oku(conn, sembol) -> pd.DataFrame:
    df = pd.read_sql_query(
        "SELECT tarih, acilis, en_yuksek, en_dusuk, kapanis, hacim "
        "FROM gunluk_fiyat WHERE sembol = ? AND kapanis IS NOT NULL ORDER BY tarih",
        conn,
        params=(sembol,),
    )
    df.index = pd.Index([date.fromisoformat(t) for t in df.pop("tarih")], name="tarih")
    return df


def _gecmis_baslangici(gun: date) -> date:
    try:
        return gun.replace(year=gun.year - GECMIS_YIL)
    except ValueError:  # 29 Şubat
        return gun.replace(year=gun.year - GECMIS_YIL, day=28)


def _gecmis_duzeltilmis_mi(eski: pd.DataFrame, yeni: pd.DataFrame, son: date) -> bool:
    """Tekrar indirilen eski günlerin kapanışı kayıttakinden belirgin farklı mı?

    Kayıttaki son gün karşılaştırılmaz: eski sürümler orada yarım mum tutmuş olabilir.
    """
    ortak = [t for t in yeni.index if t in eski.index and t < son]
    if not ortak:
        return False
    a = eski.loc[ortak, "kapanis"].astype(float)
    b = yeni.loc[ortak, "kapanis"].astype(float)
    return bool(((b - a).abs() / a.abs()).max() > DUZELTME_TOLERANSI)


def gunluk_veri_getir(
    sembol, db_yolu=VERITABANI_YOLU, bugun=None, indirici=None, simdi=None
) -> pd.DataFrame:
    """Hissenin günlük OHLCV verisini döndürür.

    - Seans bitmeden (18:30 öncesi) bugünün yarım mumu kaydedilmez; kapanıştan
      sonraki ilk istekte gün tekrar indirilir.
    - Her indirmede son TEKRAR_INDIRME_GUN gün yeniden indirilir ve üzerine yazılır.
    - Yeniden indirilen eski günler değişmişse (bölünme, bedelsiz, temettü düzeltmesi)
      karışık seri oluşmasın diye tüm geçmiş baştan indirilir.
    - Aynı "dönemde" (seans içi ya da kapanış sonrası) ikinci istek internete gitmez.

    `bugun` verilip `simdi` verilmezse o günün kapanışından sonrası varsayılır.
    """
    sembol = sembol_normallestir(sembol)
    if simdi is None:
        simdi = (datetime.combine(bugun, time(23, 59), IST) if bugun
                 else datetime.now(IST))
    simdi = simdi.astimezone(IST)
    bugun = simdi.date()
    indirici = indirici or yfinance_indir

    conn = _baglan(db_yolu)
    try:
        onceki = _son_cekim(conn, sembol)
        son_kayit = _son_tarih(conn, sembol)
        guncel = (
            onceki is not None
            and onceki.astimezone(IST).date() == bugun
            and (_kesin_mi(onceki) or not _kesin_mi(simdi))
            # Dünkü işlem günü eksikse (Yahoo geciktirdiyse) aynı dönemde de tekrar dene.
            and son_kayit is not None and son_kayit >= onceki_is_gunu(bugun)
        )
        if not guncel:
            son = _son_tarih(conn, sembol)
            baslangic = (son - timedelta(days=TEKRAR_INDIRME_GUN) if son
                         else _gecmis_baslangici(bugun))
            yeni = indirici(sembol, baslangic)
            if yeni.empty and son is None:
                raise BosVeriHatasi(
                    f"{sembol} için fiyat verisi bulunamadı. Hisse işlem görmüyor "
                    "olabilir ya da kaynak şu an veri vermiyor; daha sonra tekrar deneyin."
                )
            tum_gecmis = False
            if son is not None and _gecmis_duzeltilmis_mi(_oku(conn, sembol), yeni, son):
                yeni = indirici(sembol, _gecmis_baslangici(bugun))
                tum_gecmis = True
            if not _kesin_mi(simdi):
                yeni = yeni[[t < bugun for t in yeni.index]]
            with conn:
                if tum_gecmis and not yeni.empty:
                    conn.execute("DELETE FROM gunluk_fiyat WHERE sembol = ?", (sembol,))
                _yaz(conn, sembol, yeni)
                conn.execute(
                    "INSERT OR REPLACE INTO veri_cekimi VALUES (?, ?)",
                    (sembol, simdi.isoformat()),
                )
        return _oku(conn, sembol)
    finally:
        conn.close()


def kayitli_veri(sembol, db_yolu=VERITABANI_YOLU, indirici=None, bugun=None) -> pd.DataFrame:
    """Veritabanındaki kesin kapanışlar, internete çıkmadan (seans içi tahmin, src/seans_ici.py).
    Hisse veritabanında hiç yoksa (önbellek silinmiş, yeni hisse) gunluk_veri_getir ile indirilir."""
    sembol = sembol_normallestir(sembol)
    conn = _baglan(db_yolu)
    try:
        df = _oku(conn, sembol)
    finally:
        conn.close()
    if not df.empty:
        return df
    return gunluk_veri_getir(sembol, db_yolu=db_yolu, bugun=bugun, indirici=indirici)
