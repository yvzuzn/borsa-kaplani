"""Seans içi tahmin: ertesi gün tahmini seans bitmeden, o günün seans içi son fiyatıyla.

Yavuz günlük al-sat yapıyor (2026-12-15): ertesi gün için alımı seans kapanmadan yapabilsin diye
tahminler her iş günü en geç 16.30'da hazır olmalı. Seans 18.00'de biter, kesin kapanışla yapılan
akşam tahmini ~19.20'de çıkar. Bu yüzden 15.30'daki çalışma (toplayıcı türü "seans_ici") o günün
şimdiye kadarki mumunu geçici olarak serinin sonuna ekler:
    açılış = regularMarketOpen, en yüksek/düşük = gün içi, kapanış = son fiyat,
    hacim = şimdiye kadarki hacim (gün bitmediği için tam günün hacminden az).
Geçici mum veritabanına YAZILMAZ (src.veri yarım mumu kaydetmez); akşam kapanış çalışması aynı
tahminleri kesin kapanışla yeniden üretir ve dosyaların üstüne yazar. Tahmin dosyasındaki
"seans_ici" alanı arayüzde "seans bitmeden alınan veriyle" notunu gösterir.
Fiyatlar Yahoo fiyat özetinden (src.yahoo_ozet, 100 sembol tek istek): BIST 500 ~5 istek.
"""
from datetime import date, datetime, time

import pandas as pd

from src.ayarlar import IST
from src.takvim import is_gunu_mu
from src.veri import KOLONLAR

SEANS_ACILIS = time(10, 0)
SEANS_KAPANIS = time(18, 0)
# 16.10'dan sonra yeni hisse başlatılmaz: kalan adımlar + yayın ~5–10 dk → 16.30'dan önce yayında.
TAHMIN_BITIS = time(16, 10)
GEC_BASLAYAN_SURE_DK = 30

_ALANLAR = {"acilis": "regularMarketOpen", "en_yuksek": "regularMarketDayHigh",
            "en_dusuk": "regularMarketDayLow", "kapanis": "regularMarketPrice",
            "hacim": "regularMarketVolume"}


def seans_acik_mi(simdi: datetime) -> bool:
    """İşlem günü ve sürekli işlem saatinde mi (10.00–18.00)?"""
    simdi = simdi.astimezone(IST)
    return is_gunu_mu(simdi.date()) and SEANS_ACILIS <= simdi.time() < SEANS_KAPANIS


def tahmin_suresi_dk(simdi: datetime) -> int:
    """Tahmin adımının süre sınırı: 16.10'a kalan dakika; 5 dk'dan azsa (geç başlayan çalışma)
    yarım saat, en azından öncelikli hisseler (izlenenler, BIST 100) seans bitmeden yenilensin."""
    simdi = simdi.astimezone(IST)
    kalan = (datetime.combine(simdi.date(), TAHMIN_BITIS, IST) - simdi).total_seconds() / 60
    return int(kalan) if kalan > 5 else GEC_BASLAYAN_SURE_DK


def _varsayilan_ozetci(semboller):
    from src.yahoo_ozet import fiyat_ozetleri
    return fiyat_ozetleri(semboller)


def seans_ici_mumlari(semboller: list[str], simdi: datetime, ozetci=None) -> dict[str, dict]:
    """{Yahoo sembolü: {"tarih", "satir", "zaman"}}: yalnız son fiyatı BUGÜNE ait ve bütün
    alanları olan hisseler. Fiyatı alınamayan hisse listede yok (kesin kapanışlarla tahmin edilir)."""
    bugun = simdi.astimezone(IST).date()
    sonuc = {}
    for sembol, o in ((ozetci or _varsayilan_ozetci)(semboller) or {}).items():
        zaman = o.get("regularMarketTime")
        if zaman is None:
            continue
        an = pd.Timestamp(zaman, unit="s", tz="UTC").tz_convert(IST).to_pydatetime()
        satir = {k: o.get(v) for k, v in _ALANLAR.items()}
        if an.date() != bugun or any(v is None for v in satir.values()):
            continue
        satir = {k: (int(v) if k == "hacim" else float(v)) for k, v in satir.items()}
        sonuc[sembol] = {"tarih": bugun, "satir": satir, "zaman": an.isoformat(timespec="seconds")}
    return sonuc


def seans_ici_getirici(mumlar: dict[str, dict], getirici):
    """`getirici`nin (veritabanı: kesin kapanışlar) döndürdüğü seriye bugünün geçici mumunu
    yalnız bellekte ekler. Seride bugün zaten varsa ya da fiyat yoksa seri olduğu gibi döner."""
    def getir(sembol):
        df = getirici(sembol)
        m = mumlar.get(sembol)
        if m is None or df is None or df.empty or _gun(df.index[-1]) >= m["tarih"]:
            return df
        ek = pd.DataFrame([m["satir"]], index=pd.Index([m["tarih"]], name=df.index.name))
        return pd.concat([df, ek[KOLONLAR]])
    return getir


def _gun(t) -> date:
    return t.date() if isinstance(t, datetime) else t
