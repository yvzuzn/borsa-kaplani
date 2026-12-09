"""Piyasa ekranı verisi: `<klasor>/piyasa.json`.

Her toplayıcı çalışmasında (günde 4 kez) Yahoo'dan TEK toplu istekle BIST 100 endeksi,
dolar/TL, euro/TL, ons altın ve BIST 100 hisselerinin son fiyatı alınır; değişim bir
önceki işlem gününün kapanışına göredir. Gün içinde son fiyat seansın o anki (Yahoo,
~15 dk gecikmeli) fiyatıdır; bu dosya veritabanına yazılmaz (yarım mum kuralı bozulmaz).

Gram altın Yahoo'da yok: ons altın (COMEX vadeli, USD) × dolar/TL ÷ 31,1035 ile
hesaplanır; kuyumcu fiyatından farklı olabilir, ekranda bu açıklama gösterilir.

    python -m src.piyasa_aktar --dosya bist100.txt
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import yfinance as yf

from src.ayarlar import CIKTI_KLASORU, IST
from src.disa_aktar import _json_yaz, _sayi, sembol_dosyasi_oku

ONS_GRAM = 31.1035
KAYNAK = "Yahoo Finance, ~15 dk gecikmeli"
GOSTERGELER = [  # (kod, ad, Yahoo sembolü)
    ("XU100", "BIST 100", "XU100.IS"),
    ("USDTRY", "Dolar/TL", "USDTRY=X"),
    ("EURTRY", "Euro/TL", "EURTRY=X"),
]
ONS_ALTIN = "GC=F"


def yahoo_kapanislari(semboller: list[str]) -> pd.DataFrame:
    """Son ~10 günün günlük kapanışları; kolonlar Yahoo sembolleri (tek toplu istek)."""
    ham = yf.download(semboller, period="10d", interval="1d", auto_adjust=True,
                      group_by="column", progress=False, threads=True)
    if ham is None or ham.empty:
        return pd.DataFrame()
    kapanis = ham["Close"]
    if isinstance(kapanis, pd.Series):  # tek sembol
        kapanis = kapanis.to_frame(semboller[0])
    return kapanis


def _son_iki(seri: pd.Series):
    """(son tarih, son değer, önceki değer) — veri yoksa None."""
    seri = seri.dropna() if seri is not None else pd.Series(dtype=float)
    if seri.empty:
        return None
    onceki = float(seri.iloc[-2]) if len(seri) > 1 else None
    return pd.Timestamp(seri.index[-1]).date().isoformat(), float(seri.iloc[-1]), onceki


def _degisim(son, onceki):
    return None if not onceki else (son / onceki - 1) * 100


def _kolon(tablo: pd.DataFrame, sembol: str):
    return tablo[sembol] if sembol in tablo.columns else None


def piyasa_verisi(tablo: pd.DataFrame, semboller: list[str], zaman: datetime) -> dict:
    gostergeler = []
    for kod, ad, yahoo in GOSTERGELER:
        s = _son_iki(_kolon(tablo, yahoo))
        if s:
            gostergeler.append({"kod": kod, "ad": ad, "deger": _sayi(s[1]),
                                "degisim_yuzde": _sayi(_degisim(s[1], s[2])), "tarih": s[0]})

    ons, dolar = _kolon(tablo, ONS_ALTIN), _kolon(tablo, "USDTRY=X")
    if ons is not None and dolar is not None:
        gram = (ons.ffill() * dolar.ffill() / ONS_GRAM).dropna()
        s = _son_iki(gram)
        if s:
            gostergeler.append({
                "kod": "GRAM_ALTIN", "ad": "Gram altın", "deger": _sayi(s[1]),
                "degisim_yuzde": _sayi(_degisim(s[1], s[2])), "tarih": s[0],
                "aciklama": "Ons altın (COMEX, USD) × dolar/TL ÷ 31,1035 ile hesaplandı; "
                            "kuyumcu fiyatından farklı olabilir.",
            })

    hisseler, eksik = [], []
    for sembol in semboller:
        s = _son_iki(_kolon(tablo, f"{sembol}.IS"))
        if not s:
            eksik.append(sembol)
            continue
        hisseler.append({"sembol": sembol, "fiyat": _sayi(s[1]),
                         "degisim_yuzde": _sayi(_degisim(s[1], s[2])), "tarih": s[0]})

    return {"zaman": zaman.astimezone(IST).isoformat(timespec="seconds"), "kaynak": KAYNAK,
            "gostergeler": gostergeler, "hisseler": hisseler, "eksik": eksik}


def main(argv=None, indirici=yahoo_kapanislari, simdi=None) -> int:
    ayrac = argparse.ArgumentParser(description="Piyasa ekranı için piyasa.json üretir.")
    ayrac.add_argument("--klasor", default=str(CIKTI_KLASORU))
    ayrac.add_argument("--dosya", default="bist100.txt", help="Hisse listesi (BIST 100)")
    args = ayrac.parse_args(argv)

    semboller = sembol_dosyasi_oku(args.dosya)
    yahoo = [y for _, _, y in GOSTERGELER] + [ONS_ALTIN] + [f"{s}.IS" for s in semboller]
    try:
        tablo = indirici(yahoo)
    except Exception as hata:  # noqa: BLE001 - toplayıcı diğer adımlara devam etsin
        print(f"✗ piyasa verisi alınamadı: {hata}", file=sys.stderr)
        return 1

    veri = piyasa_verisi(tablo, semboller, simdi or datetime.now(IST))
    if not veri["hisseler"]:
        print("✗ Hiçbir hissenin fiyatı alınamadı; piyasa.json değiştirilmedi.", file=sys.stderr)
        return 1
    _json_yaz(Path(args.klasor) / "piyasa.json", veri)
    print(f"✓ piyasa.json: {len(veri['hisseler'])} hisse, {len(veri['gostergeler'])} gösterge"
          + (f"; eksik: {', '.join(veri['eksik'])}" if veri["eksik"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
