"""Temel analiz kurallarının CANLI karnesi (Performans ekranı, karne.json → "temel").

Backtest geçmişe bakar; bu karne ileriye: her kapanışta o gün hangi hissenin hangi kuralı
(Graham, Buffett, Lynch, ...) sağladığı `arsiv/temel/<tarih>.json` dosyasına yazılır (değişmez,
repodaki `karne` dalında). Her ayın ilk kaydı bir "kohort"tur: kuralı sağlayan hisselerin o günden
bugüne getirisi, aynı gün kaydedilen tüm hisselerin ortalamasıyla kıyaslanır. Aylar geçtikçe
kurallar gerçek hayatta da tutuyor mu görülür. Geçmiş uydurulmaz: arşivden önceki gün yoktur.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pandas as pd

from src import temel as t

NOT = ("Kuralların canlı sonucu: her ayın ilk kapanışında kuralı sağlayan hisseler o günden bugüne "
       "aynı gün kaydedilen tüm hisselerin ortalamasıyla kıyaslanır. Temel analiz kuralları aylar ve "
       "yıllar içinde sonuç verir; ilk haftaların farkı çoğunlukla şanstır.")


def _klasor(arsiv: Path) -> Path:
    return Path(arsiv) / "temel"


def arsive_ekle(temeller: dict, arsiv: Path, tarih: date) -> bool:
    """Bugün kuralları sağlayan hisseleri arşive yazar; o günün kaydı varsa dokunmaz."""
    if not temeller:
        return False
    yol = _klasor(arsiv) / f"{tarih.isoformat()}.json"
    if yol.exists():
        return False
    kurallar = {ad: sorted(s for s, v in temeller.items() if (v.get("kurallar") or {}).get(ad) is True)
                for ad in t.KURAL_ADLARI}
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps({"hepsi": sorted(temeller), "kurallar": kurallar}, ensure_ascii=False),
                   encoding="utf-8")
    return True


def arsiv_oku(arsiv: Path) -> dict[str, dict]:
    k = _klasor(arsiv)
    if not k.exists():
        return {}
    return {y.stem: json.loads(y.read_text(encoding="utf-8")) for y in sorted(k.glob("*.json"))}


def _getiri(df: pd.DataFrame | None, gun: date) -> float | None:
    if df is None or not len(df) or gun not in df.index:
        return None
    bas, son = float(df.at[gun, "kapanis"]), float(df["kapanis"].iloc[-1])
    return (son / bas - 1) * 100 if bas > 0 else None


def _ort(x):
    x = [v for v in x if v is not None]
    return sum(x) / len(x) if x else None


def karne(kayitlar: dict, tablolar: dict[str, pd.DataFrame]) -> dict:
    tarihler = sorted(kayitlar)
    ilkler = {}
    for tr in tarihler:
        ilkler.setdefault(tr[:7], tr)                 # her ayın ilk kaydı
    son_fiyat = max((df.index[-1] for df in tablolar.values() if len(df)), default=None)
    kurallar = []
    for ad in t.KURAL_ADLARI:
        kohortlar = []
        for tr in ilkler.values():
            gun = date.fromisoformat(tr)
            k = kayitlar[tr]
            tum = _ort([_getiri(tablolar.get(s), gun) for s in k.get("hepsi", [])])
            secilen = [_getiri(tablolar.get(s), gun) for s in k.get("kurallar", {}).get(ad, [])]
            secilen = [g for g in secilen if g is not None]
            getiri = _ort(secilen)
            kohortlar.append({"tarih": tr, "hisse": len(secilen), "getiri": getiri, "tum": tum,
                              "fark": None if getiri is None or tum is None else getiri - tum})
        farklar = [c["fark"] for c in kohortlar if c["fark"] is not None]
        kurallar.append({"ad": ad, "baslik": t.KURAL_BASLIKLARI[ad], "kohortlar": kohortlar,
                         "ort_fark": _ort(farklar), "pozitif": sum(f > 0 for f in farklar),
                         "olcum": t.OLCULEN_TEMEL.get(ad)})
    return {"ilk_tarih": tarihler[0] if tarihler else None,
            "son_fiyat": son_fiyat.isoformat() if son_fiyat is not None else None,
            "kurallar": kurallar, "not": NOT}
