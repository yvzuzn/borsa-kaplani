"""KAP bildirimlerini çeker, duygu skorlar, veritabanına ve haber/<SYM>.json'a yazar.

Kullanım (proje klasöründen):
    python -m src.haber_aktar THYAO ASELS --gun 730
İnternet (kap.org.tr) ve ilk çalışmada model indirmesi gerekir.
"""
import argparse
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

from src.ayarlar import CIKTI_KLASORU, IST, UYARI, VERITABANI_YOLU
from src.disa_aktar import IZLENECEKLER_DOSYASI, _json_yaz, _soneksiz
from src.komut import semboller_al, toplu_calistir
from src.veri import sembol_normallestir
from src.duygu import MODEL_ADI, gunluk_ortalama, skorla
from src.haberler import (
    bildirimleri_oku, bildirimleri_yaz, gunluk_duygu_oku, gunluk_duygu_yaz,
    kap_bildirimleri, kap_istegi, metin,
)

NOT = ("Skor −1 (olumsuz) ile +1 (olumlu) arasıdır ve bildirim özetinden bir dil "
       "modeliyle hesaplanır; model yanılabilir. Seans kapandıktan sonraki bildirim "
       "ertesi işlem gününe sayılır. Bildirim metni burada yayınlanmaz; okumak için "
       "KAP'ta aç.")
SON_BILDIRIM = 10


def haber_guncelle(sembol, db, bugun: date, getirici, skorlayici, gun: int = 730):
    """Yeni bildirimleri çeker, yalnız skorsuzları skorlar, günlük ortalamayı yeniden yazar."""
    eski = {b.bildirim_no: b for b in bildirimleri_oku(db, sembol)}
    if eski:
        bas = max(b.zaman.date() for b in eski.values()) - timedelta(days=1)
    else:
        bas = bugun - timedelta(days=gun)
    gelen = [eski.get(b.bildirim_no, b) for b in getirici(sembol, bas, bugun)]
    skorsuz = [b for b in gelen if b.skor is None]
    skorlar = skorla([metin(b) for b in skorsuz], skorlayici)
    yeni = {b.bildirim_no: b for b in gelen if b.skor is not None}
    for b, s in zip(skorsuz, skorlar):
        yeni[b.bildirim_no] = b.__class__(**{**b.__dict__, "skor": s})
    bildirimleri_yaz(db, yeni.values())

    tum = bildirimleri_oku(db, sembol)
    tablo = pd.DataFrame({"zaman": [b.zaman for b in tum],
                          "skor": [b.skor if b.skor is not None else 0.0 for b in tum]})
    gunluk_duygu_yaz(db, sembol, gunluk_ortalama(tablo))
    return tum


def _yuvarla(x):
    return None if x is None else round(float(x), 3)


def haber_verisi(sembol, db, bugun: date) -> dict:
    tum = [b for b in bildirimleri_oku(db, sembol) if b.zaman.date() <= bugun]
    son7 = [b.skor for b in tum
            if b.skor is not None and b.zaman.date() > bugun - timedelta(days=7)]
    gunluk = gunluk_duygu_oku(db, sembol)
    gunluk = gunluk[gunluk.index > bugun - timedelta(days=90)]
    return {
        "sembol": sembol,
        "tarih": bugun.isoformat(),
        "kaynak": "KAP (kap.org.tr) şirket bildirimleri",
        "model": MODEL_ADI,
        "son_7_gun": {"ortalama": _yuvarla(sum(son7) / len(son7)) if son7 else None,
                      "adet": len(son7)},
        "gunluk": [{"tarih": t.isoformat(), "ortalama": _yuvarla(r.ortalama), "adet": int(r.adet)}
                   for t, r in zip(gunluk.index, gunluk.itertuples(index=False))],
        "bildirimler": [
            {"no": b.bildirim_no, "zaman": b.zaman.isoformat(timespec="minutes"),
             "konu": b.konu, "skor": _yuvarla(b.skor), "baglanti": b.baglanti}
            for b in reversed(tum[-SON_BILDIRIM:])
        ],
        "not": NOT,
        "uyari": UYARI,
    }




def bugun_istanbul() -> date:
    """Komutun çalıştığı makine hangi saat diliminde olursa olsun İstanbul tarihi."""
    return datetime.now(IST).date()


def main(argv=None, getirici=None, skorlayici=None) -> int:
    ayrac = argparse.ArgumentParser(description="KAP bildirimlerinden haber duygusu üretir.")
    ayrac.add_argument("semboller", nargs="*")
    ayrac.add_argument("--klasor", default=str(CIKTI_KLASORU))
    ayrac.add_argument("--db", default=str(VERITABANI_YOLU))
    ayrac.add_argument("--dosya", default=str(IZLENECEKLER_DOSYASI))
    ayrac.add_argument("--gun", type=int, default=730, help="ilk çalışmada kaç gün geriye gidilsin")
    ayrac.add_argument("--bugun", type=date.fromisoformat, default=None,
                       help="YYYY-AA-GG; boşsa İstanbul'da bugün")
    args = ayrac.parse_args(argv)
    bugun = args.bugun or bugun_istanbul()
    semboller = semboller_al(args.semboller, args.dosya, "python -m src.haber_aktar THYAO")
    if semboller is None:
        return 2

    if getirici is None:
        istek = kap_istegi()
        getirici = lambda s, bas, bit: kap_bildirimleri(s, bas, bit, istek)  # noqa: E731
    if skorlayici is None:
        from src.duygu import BertSkorlayici
        skorlayici = BertSkorlayici()

    def isle(girdi):
        sembol = _soneksiz(sembol_normallestir(girdi))
        haber_guncelle(sembol, args.db, bugun, getirici, skorlayici, gun=args.gun)
        veri = haber_verisi(sembol, args.db, bugun)
        yol = Path(args.klasor) / "haber" / f"{sembol}.json"
        _json_yaz(yol, veri)
        return f"{sembol}: {len(veri['bildirimler'])} son bildirim → {yol}"

    return toplu_calistir(semboller, isle)


if __name__ == "__main__":
    sys.exit(main())
