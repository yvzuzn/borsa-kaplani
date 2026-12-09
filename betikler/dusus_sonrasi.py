"""Sert düşüş + RSI<30 sonrası 1/5/20 günlük getiriler (dürüst backtest).

Soru (Yavuz, IZFAS): "Batma eşiğinden bir anda artışa geçmez mi?"
Olay günü kapanışında alındığı varsayılır, h gün sonraki kapanışla kıyaslanır.
Aynı hissede olaylar en az 20 iş günü arayla seyreltilir (örtüşme olmasın).
Günlük |getiri| > %25 olan pencereler (bölünme/veri hatası; BIST limiti ±%10) atlanır.
Uyarı: yalnız bugün işlem gören hisseler var (batıp kotasyondan çıkanlar yok) → sonuç iyimser taraflıdır.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.gostergeler import rsi  # noqa: E402
from src.veri import gunluk_veri_getir  # noqa: E402

BUYUK = ("THYAO ASELS GARAN BIMAS EREGL AKBNK YKBNK ISCTR KCHOL SAHOL "
         "TUPRS SISE FROTO TOASO PGSUS TCELL KRDMD PETKM ARCLK ENKAI").split()
KUCUK = ("IZFAS KONTR ODAS SASA HEKTS GESAN SMRTG EUPWR ASTOR ALFAS KAYSE YEOTK "
         "CWENE MIATK REEDR GWIND KOZAL KOZAA IPEKE OYAKC TUKAS VESTL ISMEN DOAS "
         "BRSAN EGEEN ALARK TAVHL MGROS AEFES ULKER SOKM ENJSA AKSEN ZOREN KARSN "
         "BERA ISGYO TSKB PRKME").split()
UFUKLAR = (1, 5, 20)
SEYREK = 20
KOSULLAR = {
    "RSI<30": lambda d: d["rsi14"] < 30,
    "RSI<30 ve 20 günde ≥%30 düşüş": lambda d: (d["rsi14"] < 30) & (d["d20"] <= -0.30),
    "RSI<30 ve 60 günde ≥%50 düşüş": lambda d: (d["rsi14"] < 30) & (d["d60"] <= -0.50),
}


def hazirla(df: pd.DataFrame) -> pd.DataFrame:
    d = rsi(df)
    k = d["kapanis"]
    d["d20"] = k / k.shift(20) - 1
    d["d60"] = k / k.shift(60) - 1
    gun = k.pct_change().abs()
    d["bozuk"] = gun.rolling(81, min_periods=1).max().shift(-20) > 0.25
    for h in UFUKLAR:
        d[f"g{h}"] = k.shift(-h) / k - 1
    return d


def olaylar(d: pd.DataFrame, maske: pd.Series) -> list:
    secilen, son = [], -10**9
    for i, (t, var) in enumerate(maske.fillna(False).items()):
        if var and i - son >= SEYREK and not d["bozuk"].iloc[i] and not np.isnan(d["g20"].iloc[i]):
            secilen.append(t)
            son = i
    return secilen


def ozet(ad, kayit, baz):
    print(f"\n=== {ad} === (olay sayısı {len(kayit)})")
    if len(kayit) < 10:
        print("  Yetersiz örnek.")
        return
    for h in UFUKLAR:
        g = kayit[f"g{h}"]
        pozitif = int((g > 0).sum())
        b = baz[h]
        p = binomtest(pozitif, len(g), b["oran"], alternative="greater").pvalue
        print(f"  {h:>2} gün: yükselme oranı %{100*pozitif/len(g):.1f} (her gün ortalaması %{100*b['oran']:.1f}), "
              f"medyan %{100*g.median():+.1f}, ortalama %{100*g.mean():+.1f}, "
              f"%10 dilim %{100*g.quantile(.1):+.1f}, %90 dilim %{100*g.quantile(.9):+.1f}, p={p:.3f}")


def main():
    tablolar, atlanan = {}, []
    for s in BUYUK + KUCUK:
        try:
            df = gunluk_veri_getir(s)
            if len(df) > 300:
                tablolar[s] = hazirla(df)
            else:
                atlanan.append(s)
        except Exception as e:  # noqa: BLE001
            atlanan.append(f"{s}({type(e).__name__})")
    print(f"Hisse: {len(tablolar)}, atlanan: {atlanan}")
    tum = pd.concat([d.assign(sembol=s) for s, d in tablolar.items()])
    temiz = tum[~tum["bozuk"]]
    baz = {h: {"oran": float((temiz[f"g{h}"].dropna() > 0).mean())} for h in UFUKLAR}
    for ad, kosul in KOSULLAR.items():
        satirlar = []
        for s, d in tablolar.items():
            for t in olaylar(d, kosul(d)):
                satirlar.append({"sembol": s, "tarih": t.date(), "rsi": d.at[t, "rsi14"],
                                 "d20": d.at[t, "d20"], **{f"g{h}": d.at[t, f"g{h}"] for h in UFUKLAR}})
        kayit = pd.DataFrame(satirlar)
        ozet(ad, kayit, baz)
        if ad.endswith("%50 düşüş") and len(kayit):
            print("  Olaylar:")
            print(kayit.sort_values("tarih").to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    if "IZFAS" in tablolar:
        d = tablolar["IZFAS"]
        ev = olaylar(d, d["rsi14"] < 30)
        print("\nIZFAS'ın kendi geçmişindeki RSI<30 olayları:")
        print(d.loc[ev, ["kapanis", "rsi14", "d20", "g1", "g5", "g20"]].to_string(float_format=lambda x: f"{x:.3f}"))


if __name__ == "__main__":
    main()
