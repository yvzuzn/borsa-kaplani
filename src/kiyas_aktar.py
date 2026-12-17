"""Portföy karnesi için kıyas verisi: `<klasor>/kiyas.json`.

Portföy ekranındaki karne, işlemlerdeki parayı aynı günlerde BIST 100'e, dolara, gram
altına koysaydın ya da paran enflasyon kadar artsaydı ne olurdu diye hesaplar. Bunun için:

- BIST 100 (XU100.IS), dolar/TL (USDTRY=X) ve ons altın (GC=F) son 10 yılın günlük
  kapanışları Yahoo'dan (ücretsiz, anahtarsız). Gram altın = ons × dolar/TL ÷ 31,1035.
- TÜFE: TCMB'nin "Tüketici Fiyatları" sayfasındaki aylık % değişimler (kaynak TÜİK,
  2005'ten beri; anahtarsız). Aylık değişimler zincirlenip ay sonlarına yazılan bir endeks
  olur; baz yılı değişse de aylık değişim kesintisizdir. Henüz açıklanmayan ay hesaba girmez.

Bir kaynak düşerse önceki dosyadaki o seri korunur; hiçbir seri yoksa dosyaya dokunulmaz.

    python -m src.kiyas_aktar
"""
import argparse
import calendar
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from src.ayarlar import CIKTI_KLASORU, IST
from src.disa_aktar import _json_yaz

ONS_GRAM = 31.1035
TCMB_TUFE_ADRESI = ("https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Main+Menu/"
                    "Istatistikler/Enflasyon+Verileri/Tuketici+Fiyatlari")
GECMIS = "10y"
YAHOO = {"XU100": "XU100.IS", "USDTRY": "USDTRY=X"}
ONS_ALTIN = "GC=F"
TANIMLAR = {
    "XU100": {"ad": "BIST 100", "kaynak": "Yahoo Finance (XU100.IS), günlük kapanış"},
    "USDTRY": {"ad": "Dolar", "kaynak": "Yahoo Finance (USDTRY=X), günlük kapanış"},
    "ALTIN": {"ad": "Gram altın",
              "kaynak": "Ons altın (COMEX, GC=F) × dolar/TL ÷ 31,1035; kuyumcu fiyatından farklı olabilir"},
    "TUFE": {"ad": "Enflasyon (TÜFE)", "kaynak": "TÜİK TÜFE aylık değişimleri, TCMB sitesinden"},
}
ONDALIK = 6


def _sayi_oku(metin: str) -> float:
    metin = metin.strip()
    if "," in metin:
        metin = metin.replace(".", "").replace(",", ".")
    return float(metin)


_SATIR = re.compile(r"\b(0[1-9]|1[0-2])-(\d{4})\s+(-?\d+(?:[.,]\d+)?)\s+(-?\d+(?:[.,]\d+)?)")


def tufe_ayliklari(html: str) -> list[tuple[str, float]]:
    """TCMB tablosundan [(\"YYYY-AA\", aylık % değişim), ...], eskiden yeniye.

    Tablo satırı: Ay-Yıl | yıllık % | aylık %. Etiketler boşluğa çevrilip satırlar okunur.
    """
    metin = re.sub(r"<[^>]+>", " ", html).replace("&nbsp;", " ")
    aylar = {}
    for ay, yil, _yillik, aylik in _SATIR.findall(metin):
        aylar[f"{yil}-{ay}"] = _sayi_oku(aylik)
    if not aylar:
        raise ValueError("TCMB sayfasında TÜFE tablosu bulunamadı.")
    return sorted(aylar.items())


def _ay_sonu(yil: int, ay: int) -> str:
    return date(yil, ay, calendar.monthrange(yil, ay)[1]).isoformat()


def tufe_endeksi(ayliklar: list[tuple[str, float]]) -> list[list]:
    """Aylık değişimleri zincirler: ilk aydan önceki ay sonu = 100, her ay sonu bir nokta."""
    yil, ay = map(int, ayliklar[0][0].split("-"))
    onceki_yil, onceki_ay = (yil - 1, 12) if ay == 1 else (yil, ay - 1)
    noktalar = [[_ay_sonu(onceki_yil, onceki_ay), 100.0]]
    beklenen = (yil, ay)
    endeks = 100.0
    for anahtar, degisim in ayliklar:
        y, a = map(int, anahtar.split("-"))
        if (y, a) != beklenen:
            raise ValueError(f"TÜFE serisinde boşluk: {beklenen[0]}-{beklenen[1]:02d} yok.")
        endeks *= 1 + degisim / 100
        noktalar.append([_ay_sonu(y, a), round(endeks, ONDALIK)])
        beklenen = (y + 1, 1) if a == 12 else (y, a + 1)
    return noktalar


def _noktalar(seri: pd.Series) -> list[list]:
    seri = seri.dropna()
    return [[pd.Timestamp(t).date().isoformat(), round(float(v), ONDALIK)] for t, v in seri.items()]


def piyasa_serileri(tablo: pd.DataFrame) -> dict:
    """Geniş kapanış tablosundan (kolonlar Yahoo sembolleri) {kod: [[tarih, değer], ...]}."""
    sonuc = {}
    for kod, sembol in YAHOO.items():
        if sembol in tablo.columns and tablo[sembol].notna().any():
            sonuc[kod] = _noktalar(tablo[sembol])
    if ONS_ALTIN in tablo.columns and YAHOO["USDTRY"] in tablo.columns:
        ons, dolar = tablo[ONS_ALTIN], tablo[YAHOO["USDTRY"]].ffill()
        gram = (ons * dolar / ONS_GRAM).dropna()
        if not gram.empty:
            sonuc["ALTIN"] = _noktalar(gram)
    return sonuc


def yahoo_gecmisi(semboller: list[str]) -> pd.DataFrame:
    """Son 10 yılın günlük kapanışları + güncel son fiyat; kolonlar Yahoo sembolleri."""
    import yfinance as yf

    from src.piyasa_aktar import son_fiyati_ekle

    seriler = {}
    for sembol in semboller:
        try:
            t = yf.Ticker(sembol)
            gecmis = t.history(period=GECMIS, interval="1d", auto_adjust=False)
            meta = t.history_metadata or {}
        except Exception as hata:  # noqa: BLE001 - biri düşerse diğerleri sürer
            print(f"! {sembol} alınamadı: {hata}", file=sys.stderr)
            continue
        if gecmis is None or gecmis.empty or "Close" not in gecmis:
            continue
        kapanis = gecmis["Close"]
        idx = pd.DatetimeIndex(kapanis.index)
        kapanis.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
        kapanis = kapanis[~kapanis.index.duplicated(keep="last")]
        # Yahoo günlük mumu geç verebiliyor (bkz. src.piyasa_aktar); son fiyat meta'dan tamamlanır.
        seriler[sembol] = son_fiyati_ekle(kapanis, meta)
    return pd.DataFrame(seriler).sort_index() if seriler else pd.DataFrame()


def tcmb_tufe_sayfasi() -> str:
    import requests

    cevap = requests.get(TCMB_TUFE_ADRESI, timeout=30,
                         headers={"User-Agent": "Mozilla/5.0 (borsa-kaplani)"})
    cevap.raise_for_status()
    return cevap.text


TUFE_EN_COK_GERI_AY = 2  # Kasım TÜFE'si Aralık'ın 3'ünde açıklanır; ayın başında son ay 2 ay geride olur.


def _tufe_guncel(seri: dict, zaman: datetime) -> bool:
    """Korunan TÜFE serisinin son ayı en fazla TUFE_EN_COK_GERI_AY geride mi?"""
    try:
        yil, ay = (int(p) for p in str(seri.get("son_ay", "")).split("-"))
    except ValueError:
        return False
    return (zaman.year * 12 + zaman.month) - (yil * 12 + ay) <= TUFE_EN_COK_GERI_AY


def main(argv=None, indirici=yahoo_gecmisi, tufe_getir=tcmb_tufe_sayfasi, simdi=None) -> int:
    ayrac = argparse.ArgumentParser(description="Portföy karnesi için kiyas.json üretir.")
    ayrac.add_argument("--klasor", default=str(CIKTI_KLASORU))
    ayrac.add_argument("--dosya", help="Kullanılmaz (toplayıcı her adıma verir)")
    args = ayrac.parse_args(argv)
    yol = Path(args.klasor) / "kiyas.json"

    seriler, hata_var = {}, False
    try:
        for kod, noktalar in piyasa_serileri(indirici(list(YAHOO.values()) + [ONS_ALTIN])).items():
            seriler[kod] = {**TANIMLAR[kod], "aylik": False, "noktalar": noktalar}
    except Exception as hata:  # noqa: BLE001
        print(f"✗ Yahoo kıyas verisi alınamadı: {hata}", file=sys.stderr)
    try:
        ayliklar = tufe_ayliklari(tufe_getir())
        seriler["TUFE"] = {**TANIMLAR["TUFE"], "aylik": True, "son_ay": ayliklar[-1][0],
                           "noktalar": tufe_endeksi(ayliklar)}
    except Exception as hata:  # noqa: BLE001
        print(f"✗ TÜFE alınamadı: {hata}", file=sys.stderr)

    zaman = (simdi or datetime.now(IST)).astimezone(IST)
    eksik = [k for k in TANIMLAR if k not in seriler]
    if eksik:
        try:
            eski = json.loads(yol.read_text(encoding="utf-8")).get("seriler", {})
        except (OSError, ValueError):
            eski = {}
        for kod in eksik:
            if kod in eski:
                seriler[kod] = eski[kod]
                print(f"! {kod}: önceki dosyadaki seri korundu.", file=sys.stderr)
            # TÜFE ayda bir açıklanır: TCMB anlık erişilemese de korunan seri güncelse hata sayılmaz.
            if not (kod == "TUFE" and kod in eski and _tufe_guncel(eski[kod], zaman)):
                hata_var = True
    if not seriler:
        print("✗ Hiç kıyas verisi yok; kiyas.json değiştirilmedi.", file=sys.stderr)
        return 1

    _json_yaz(yol, {"zaman": zaman.isoformat(timespec="seconds"),
                    "seriler": {k: seriler[k] for k in TANIMLAR if k in seriler}})
    print("✓ kiyas.json: " + ", ".join(f"{k} {len(v['noktalar'])} nokta" for k, v in seriler.items()))
    return 1 if hata_var else 0


if __name__ == "__main__":
    sys.exit(main())
