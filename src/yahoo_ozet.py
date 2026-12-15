"""Yahoo'nun anlık fiyat özeti (v7/finance/quote): son fiyat, zamanı ve resmi önceki kapanış.

Yahoo bazen bir günün günlük mumunu hiç vermiyor (2026-12-10: hisselerin 9 Aralık mumu
yoktu, 10 Aralık mumu vardı). O zaman günlük seriden hesaplanan değişim iki gün öncesine
göre çıkar. Özet uç noktası ise borsanın resmi önceki kapanışını (regularMarketPreviousClose)
verir; değişim ve eksik günün kapanışı ondan alınır. Tek istekte en çok PARCA sembol.
"""
import sys

PARCA = 100
_ADRES = "https://query1.finance.yahoo.com/v7/finance/quote"
ALANLAR = ("regularMarketPrice", "regularMarketTime", "regularMarketPreviousClose",
           "regularMarketOpen", "regularMarketDayHigh", "regularMarketDayLow", "regularMarketVolume",
           "exchangeTimezoneName")


def _istek(semboller: list[str]) -> dict:
    from yfinance.data import YfData  # çerez/crumb işini yfinance yapar
    return YfData().get_raw_json(_ADRES, params={"symbols": ",".join(semboller),
                                                 "formatted": "false"})


def fiyat_ozetleri(semboller: list[str], istek=None) -> dict[str, dict]:
    """{Yahoo sembolü: {ALANLAR...}}. Alınamayan parça atlanır (hata yükseltmez)."""
    istek = istek or _istek
    sonuc = {}
    for i in range(0, len(semboller), PARCA):
        parca = semboller[i:i + PARCA]
        try:
            yanit = istek(parca) or {}
            satirlar = (yanit.get("quoteResponse") or {}).get("result") or []
        except Exception as hata:  # noqa: BLE001 - özet yoksa günlük seri yine kullanılır
            print(f"! Yahoo fiyat özeti alınamadı ({len(parca)} sembol): {hata}", file=sys.stderr)
            continue
        for s in satirlar:
            if s.get("symbol"):
                sonuc[s["symbol"]] = {k: s[k] for k in ALANLAR if s.get(k) is not None}
    return sonuc


TEMEL_ALANLARI = ("trailingPE", "priceToBook", "epsTrailingTwelveMonths", "bookValue")


def temel_ozetleri(semboller: list[str], istek=None) -> dict[str, dict]:
    """{Yahoo sembolü: {"fk", "pddd", "ozk"}}: Graham/Buffett bilgisi için bugünkü F/K, PD/DD ve
    özsermaye kârlılığı (son 12 ay hisse başı kâr / hisse başı defter değeri). Yahoo zararda F/K
    vermez; hisse başı kâr negatifse "zarar": True eklenir. Alınamayan hisse atlanır."""
    istek = istek or _istek
    sonuc = {}
    for i in range(0, len(semboller), PARCA):
        parca = semboller[i:i + PARCA]
        try:
            satirlar = ((istek(parca) or {}).get("quoteResponse") or {}).get("result") or []
        except Exception as hata:  # noqa: BLE001 - temel veri yalnız bilgi; yoksa "yok" yazılır
            print(f"! Yahoo temel verisi alınamadı ({len(parca)} sembol): {hata}", file=sys.stderr)
            continue
        for s in satirlar:
            if not s.get("symbol"):
                continue
            fp, bp = s.get("financialCurrency"), s.get("currency")
            if fp and bp and fp != bp:
                # Bilanço başka para biriminde (ör. THYAO USD): Yahoo oranları TL fiyatı USD kâr ve
                # defterle bölüyor, değerler yanlış (2026-12-10 THYAO PD/DD 18,6). Verilmez.
                sonuc[s["symbol"]] = {"fk": None, "pddd": None, "ozk": None, "para_birimi": fp}
                continue
            hbk, defter = s.get("epsTrailingTwelveMonths"), s.get("bookValue")
            t = {"fk": s.get("trailingPE"), "pddd": s.get("priceToBook"),
                 "ozk": hbk / defter if hbk is not None and defter else None}
            if hbk is not None and hbk < 0:
                t["zarar"] = True
            sonuc[s["symbol"]] = t
    return sonuc
