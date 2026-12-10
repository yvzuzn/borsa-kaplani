"""BIST işlem günü takvimi: hafta sonu ve Türkiye resmî tatilleri.

Tatiller `holidays` paketinden gelir (dinî bayramlar dahil). Arife yarım günleri
işlem günü sayılır; Borsa İstanbul'un ayrıca ilan ettiği köprü tatilleri
bilinmez, o günler için tahmin tarihi bir gün erken görünebilir.
"""
from datetime import date, datetime, timedelta
from functools import lru_cache

import pandas as pd


@lru_cache(maxsize=None)
def _tatiller(yil: int) -> frozenset:
    try:
        import holidays
    except ImportError:  # paket yoksa yalnız hafta sonu atlanır
        return frozenset()
    return frozenset(holidays.Turkey(years=yil).keys())


def _gun(g) -> date:
    if isinstance(g, datetime):  # pd.Timestamp da datetime'dır
        return g.date()
    return g if isinstance(g, date) else pd.Timestamp(g).date()


def is_gunu_mu(gun) -> bool:
    gun = _gun(gun)
    return gun.weekday() < 5 and gun not in _tatiller(gun.year)


def ilk_is_gunu(gun) -> date:
    """`gun` işlem günüyse kendisi, değilse sonraki ilk işlem günü."""
    gun = _gun(gun)
    while not is_gunu_mu(gun):
        gun += timedelta(days=1)
    return gun


def sonraki_is_gunu(gun) -> date:
    return ilk_is_gunu(_gun(gun) + timedelta(days=1))


def onceki_is_gunu(gun) -> date:
    g = _gun(gun) - timedelta(days=1)
    while not is_gunu_mu(g):
        g -= timedelta(days=1)
    return g


def sonraki_is_gunleri(gun, n: int) -> list[date]:
    sonuc, g = [], _gun(gun)
    for _ in range(n):
        g = sonraki_is_gunu(g)
        sonuc.append(g)
    return sonuc
