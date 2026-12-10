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
           "regularMarketDayHigh", "regularMarketDayLow", "regularMarketVolume",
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
