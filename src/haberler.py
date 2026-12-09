"""KAP bildirimleri: veri yapısı ve SQLite tabloları."""
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

from src.ayarlar import IST


@dataclass(frozen=True)
class Bildirim:
    bildirim_no: int
    sembol: str
    zaman: datetime          # saat dilimli
    baslik: str
    konu: str
    ozet: str
    baglanti: str
    skor: float | None = None


_SEMA = """
CREATE TABLE IF NOT EXISTS kap_bildirim (
    bildirim_no INTEGER NOT NULL,
    sembol      TEXT NOT NULL,
    zaman       TEXT NOT NULL,
    baslik      TEXT,
    konu        TEXT,
    ozet        TEXT,
    baglanti    TEXT,
    skor        REAL,
    PRIMARY KEY (bildirim_no, sembol)
);
CREATE TABLE IF NOT EXISTS haber_duygu (
    sembol   TEXT NOT NULL,
    tarih    TEXT NOT NULL,
    ortalama REAL NOT NULL,
    adet     INTEGER NOT NULL,
    PRIMARY KEY (sembol, tarih)
);
"""


@contextmanager
def _baglan(db_yolu):
    """Bağlantıyı açar, işlem bitince commit eder (hatada geri alır) ve KAPATIR.

    Not: `with sqlite3.connect(...)` yalnız commit eder, bağlantıyı kapatmaz.
    """
    db_yolu = Path(db_yolu)
    db_yolu.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_yolu)
    try:
        conn.executescript(_SEMA)
        with conn:
            yield conn
    finally:
        conn.close()


def bildirimleri_yaz(db_yolu, bildirimler) -> None:
    with _baglan(db_yolu) as conn:
        conn.executemany(
            "INSERT OR REPLACE INTO kap_bildirim VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [(b.bildirim_no, b.sembol, b.zaman.isoformat(), b.baslik, b.konu, b.ozet,
              b.baglanti, b.skor) for b in bildirimler],
        )


def bildirimleri_oku(db_yolu, sembol: str) -> list[Bildirim]:
    with _baglan(db_yolu) as conn:
        satirlar = conn.execute(
            "SELECT bildirim_no, sembol, zaman, baslik, konu, ozet, baglanti, skor "
            "FROM kap_bildirim WHERE sembol = ? ORDER BY zaman, bildirim_no", (sembol,)
        ).fetchall()
    return [Bildirim(no, s, datetime.fromisoformat(z), bas, k, o, bag, sk)
            for no, s, z, bas, k, o, bag, sk in satirlar]


def gunluk_duygu_yaz(db_yolu, sembol: str, gunluk: pd.DataFrame) -> None:
    with _baglan(db_yolu) as conn:
        conn.executemany(
            "INSERT OR REPLACE INTO haber_duygu VALUES (?, ?, ?, ?)",
            [(sembol, t.isoformat(), float(r.ortalama), int(r.adet))
             for t, r in zip(gunluk.index, gunluk.itertuples(index=False))],
        )


def gunluk_duygu_oku(db_yolu, sembol: str) -> pd.DataFrame:
    with _baglan(db_yolu) as conn:
        df = pd.read_sql_query(
            "SELECT tarih, ortalama, adet FROM haber_duygu WHERE sembol = ? ORDER BY tarih",
            conn, params=(sembol,))
    df.index = pd.Index([date.fromisoformat(t) for t in df.pop("tarih")], name="tarih")
    return df


# --- KAP'tan çekme ---------------------------------------------------------
# Yavuz'un kararı (2026-12-09): kap.org.tr'nin herkese açık sayfaları; günde 1
# kez, en fazla 2 saniyede 1 istek, yalnız kişisel kullanım, dağıtım yok.
# Resmi "Veri Yayın Servisi" Borsa İstanbul sözleşmesi istediği için kullanılmıyor.

KAP_ADRES = "https://www.kap.org.tr"
ISTEK_ARASI_SN = 2.0
PARCA_GUN = 30


class KapHatasi(Exception):
    pass


def kap_istegi():
    """Gerçek istek fonksiyonu: (yöntem, yol, gövde) -> JSON."""
    import requests

    oturum = requests.Session()
    oturum.headers.update({
        "User-Agent": "BorsaKaplani/0.1 (kisisel kullanim)",
        "Referer": f"{KAP_ADRES}/tr/bildirim-sorgu",
        "Accept": "application/json",
    })
    hazir = False

    def iste(yontem, yol, govde=None):
        nonlocal hazir
        try:
            if not hazir:  # oturum çerezleri için sorgu sayfasını bir kez aç
                oturum.get(f"{KAP_ADRES}/tr/bildirim-sorgu", timeout=20)
                hazir = True
            r = oturum.request(yontem, KAP_ADRES + yol, json=govde, timeout=30)
        except requests.RequestException as e:
            raise KapHatasi(f"KAP'a ulaşılamadı: {e}") from e
        if r.status_code != 200:
            raise KapHatasi(f"KAP {r.status_code} döndü ({yol}).")
        try:
            return r.json()
        except ValueError as e:
            raise KapHatasi(f"KAP JSON yerine başka bir şey döndü ({yol}).") from e

    return iste


def kap_oid(sembol: str, istek) -> str:
    uye = istek("GET", f"/tr/api/member/filter/{sembol}", None)
    if isinstance(uye, list):
        uye = uye[0] if uye else {}
    oid = (uye or {}).get("mkkMemberOid")
    if not oid:
        raise KapHatasi(f"KAP'ta {sembol} şirketi bulunamadı.")
    return oid


def _zaman(metin_: str) -> datetime:
    return datetime.strptime(metin_, "%d.%m.%Y %H:%M:%S").replace(tzinfo=IST)


def kap_bildirimleri(sembol: str, baslangic: date, bitis: date, istek,
                     bekle=lambda: time.sleep(ISTEK_ARASI_SN)) -> list[Bildirim]:
    """[baslangic, bitis] arasındaki bildirimler, 30 günlük parçalarla, zamana göre sıralı."""
    bekle()
    oid = kap_oid(sembol, istek)
    gorulen: dict[int, Bildirim] = {}
    bas = baslangic
    while bas <= bitis:
        son = min(bas + timedelta(days=PARCA_GUN - 1), bitis)
        bekle()
        liste = istek("POST", "/tr/api/disclosure/members/byCriteria", {
            "fromDate": bas.isoformat(), "toDate": son.isoformat(),
            "mkkMemberOidList": [oid], "subjectList": [],
        }) or []
        for h in liste:
            no = int(h["disclosureIndex"])
            gorulen.setdefault(no, Bildirim(
                bildirim_no=no, sembol=sembol, zaman=_zaman(h["publishDate"]),
                baslik=h.get("kapTitle") or "", konu=h.get("subject") or "",
                ozet=(h.get("summary") or "").strip(),
                baglanti=f"{KAP_ADRES}/tr/Bildirim/{no}",
            ))
        bas = son + timedelta(days=1)
    return sorted(gorulen.values(), key=lambda b: (b.zaman, b.bildirim_no))


def metin(b: Bildirim) -> str:
    """Duygu modeline giden metin: konu + (varsa) özet."""
    return f"{b.konu}. {b.ozet}" if b.ozet else b.konu
