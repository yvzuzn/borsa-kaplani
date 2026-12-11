"""Bilanço klasöründen (src/bilanco.py) her hisse için güncel temel analiz verisi.

Kapanış toplayıcısı `bilanco` dalını okur; `src/tahmin_aktar.py` bu veriyi uzun vade
gerekçelerine ve hisse detayındaki "Bilanço ve temel analiz" bölümüne koyar.
Piyasa değeri, bilanço toplayıcısının son çalıştığı günün kapanışıdır (`pd_tarih`).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from src import bilanco as b
from src import temel as t

CEYREK_SAYISI = 8


def tufe_oku(klasor: Path) -> dict | None:
    """Portföy karnesinin kiyas.json'ındaki TÜFE endeksi → {"YYYY-AA": endeks}."""
    try:
        veri = json.loads((Path(klasor) / "kiyas.json").read_text(encoding="utf-8"))
        return {n[0][:7]: float(n[1]) for n in veri["seriler"]["TUFE"]["noktalar"]}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _sayi(x):
    if x is None:
        return None
    x = float(x)
    return None if math.isnan(x) else x


def ceyrekler(kayit: dict, n: int = CEYREK_SAYISI) -> list[dict]:
    """Son n çeyreğin çeyreklik satış ve net kârı (birikimliden) + dönem sonu özkaynak."""
    df = t.tablo(kayit)
    cikti = []
    for d in df.index[-n:]:
        y, a = t._ayir(d)
        onceki = None if a == 3 else f"{y}/{a - 3}"

        def ceyreklik(kalem):
            if kalem not in df:
                return None
            simdi = _sayi(df.at[d, kalem])
            if onceki is None:
                return simdi
            if onceki not in df.index:
                return None
            eski = _sayi(df.at[onceki, kalem])
            return None if simdi is None or eski is None else simdi - eski

        cikti.append({"donem": d, "satis": ceyreklik("satis"), "net_kar": ceyreklik("net_kar"),
                      "ozkaynak": _sayi(df.at[d, "ozkaynak"]) if "ozkaynak" in df else None})
    return cikti


def temel_verisi(klasor: Path, tufe: dict | None = None) -> dict[str, dict]:
    kayitlar = b.hepsini_oku(Path(klasor))
    oranlar, ek = {}, {}
    for sembol, kayit in kayitlar.items():
        son = (kayit.get("fiyat") or [None])[-1]
        o = t.oranlar(kayit, son[2] if son else None, tufe=tufe)
        if o is None:
            continue
        oranlar[sembol] = o
        ek[sembol] = {"grup": kayit.get("grup"), "pd_tarih": son[0] if son else None,
                      "ceyrekler": ceyrekler(kayit)}
    kurallar = t.kesit_kurallari(oranlar)
    return {s: {"donem": o["donem"], **ek[s],
                "oranlar": {k: v for k, v in o.items() if k != "donem"},
                "kurallar": kurallar[s]}
            for s, o in oranlar.items()}
