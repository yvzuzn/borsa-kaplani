"""Yön modeli için özellikler ve hedef.

Her özellik t gününde yalnızca t ve öncesindeki verilerle hesaplanır (geriye
bakan hareketli pencereler, `shift` hep pozitif). Fiyat seviyesinden bağımsız
olsunlar diye oran/yüzde olarak tutulur.
"""
import numpy as np
import pandas as pd

from src import gostergeler as g

OZELLIKLER = [
    "rsi14",
    "macd_oran", "macd_hist_oran",
    "bb_konum",
    "sma20_uzaklik", "sma50_uzaklik", "sma200_uzaklik",
    "getiri_1", "getiri_5", "getiri_10", "getiri_20",
    "oynaklik_20",
    "hacim_degisim", "hacim_oran20",
]


DUYGU_OZELLIKLERI = ["duygu_1", "duygu_5", "bildirim_5"]


def duygu_ozelligi(gunler, gunluk: pd.DataFrame) -> pd.DataFrame:
    """KAP duygu özellikleri, fiyat tablosunun günlerine hizalı.

    `gunluk`: index işlem günü (date), kolonlar `ortalama`, `adet`
    (src.duygu.gunluk_ortalama çıktısı; seans sonrası bildirim zaten ertesi
    güne yazılmış olur). Fiyat tablosunda olmayan bir güne (tatil) düşen skor
    bir SONRAKİ fiyat gününe kayar, asla öncekine.
    duygu_1: o günün ortalaması, duygu_5: son 5 işlem günü adet ağırlıklı
    ortalama, bildirim_5: son 5 işlem günündeki bildirim sayısı. Bildirim yoksa 0.
    """
    hedef_gunler = pd.DatetimeIndex(pd.to_datetime(list(gunler))).normalize()
    toplam = pd.Series(0.0, index=hedef_gunler)
    adet = pd.Series(0.0, index=hedef_gunler)
    if gunluk is not None and not gunluk.empty:
        kaynak = pd.DatetimeIndex(pd.to_datetime(list(gunluk.index))).normalize()
        konum = hedef_gunler.searchsorted(kaynak, side="left")
        for k, ort, n in zip(konum, gunluk["ortalama"], gunluk["adet"]):
            if k < len(hedef_gunler):
                toplam.iloc[k] += float(ort) * int(n)
                adet.iloc[k] += int(n)
    t5 = toplam.rolling(5, min_periods=1).sum()
    a5 = adet.rolling(5, min_periods=1).sum()
    X = pd.DataFrame({
        "duygu_1": (toplam / adet).where(adet > 0, 0.0),
        "duygu_5": (t5 / a5).where(a5 > 0, 0.0),
        "bildirim_5": a5,
    })
    X.index = pd.Index(list(gunler), name=getattr(gunler, "name", None))
    return X[DUYGU_OZELLIKLERI]


MUM_OZELLIKLERI = ["mum_yonu", "hacim_teyit", "mum_x_hacim", "destek_uzaklik", "direnc_uzaklik"]


def mum_ozelligi(df: pd.DataFrame) -> pd.DataFrame:
    """Mum formasyonu ve bağlamı (yalnız o güne kadarki veriyle).
    mum_yonu: görülen formasyonların beklenen yön toplamı (+ yükseliş, − düşüş).
    hacim_teyit: hacim önceki 20 gün ortalamasının 1,5 katı mı (0/1).
    destek/direnc_uzaklik: günün dibinin önceki 20 gün dibine, zirvesinin
    önceki 20 gün zirvesine göre yüzde uzaklığı."""
    from src.tahmin.mum import BEKLENEN_YON, formasyonlar
    from src.tahmin.mum_birlesik import baglamlar

    f = formasyonlar(df)
    b = baglamlar(df)
    yon = sum(f[ad].astype(float) * y for ad, y in BEKLENEN_YON.items() if y)
    onceki_dip = df["en_dusuk"].shift(1).rolling(20, min_periods=20).min()
    onceki_zirve = df["en_yuksek"].shift(1).rolling(20, min_periods=20).max()
    X = pd.DataFrame({
        "mum_yonu": yon,
        "hacim_teyit": b["hacim"].astype(float),
        "destek_uzaklik": df["en_dusuk"] / onceki_dip - 1,
        "direnc_uzaklik": df["en_yuksek"] / onceki_zirve - 1,
    }, index=df.index)
    X["mum_x_hacim"] = X["mum_yonu"] * X["hacim_teyit"]
    return X[MUM_OZELLIKLERI]


def ozellik_tablosu(df: pd.DataFrame, duygu: pd.DataFrame | None = None,
                    mum: bool = False) -> pd.DataFrame:
    """OHLCV tablosundan özellik tablosu (index aynı, kolonlar OZELLIKLER).
    `mum` True ise MUM_OZELLIKLERI, `duygu` verilirse DUYGU_OZELLIKLERI eklenir."""
    k = df["kapanis"]
    h = df["hacim"].astype(float)
    gos = g.bollinger(g.macd(g.rsi(df)))
    bant = gos["bb_ust"] - gos["bb_alt"]

    X = pd.DataFrame(index=df.index)
    X["rsi14"] = gos["rsi14"]
    X["macd_oran"] = gos["macd"] / k
    X["macd_hist_oran"] = gos["macd_hist"] / k
    X["bb_konum"] = ((k - gos["bb_alt"]) / bant).where(bant > 0)
    for n in (20, 50, 200):
        X[f"sma{n}_uzaklik"] = k / k.rolling(n, min_periods=n).mean() - 1
    for n in (1, 5, 10, 20):
        X[f"getiri_{n}"] = k / k.shift(n) - 1
    X["oynaklik_20"] = k.pct_change().rolling(20, min_periods=20).std()
    X["hacim_degisim"] = (h / h.shift(1) - 1).replace([np.inf, -np.inf], np.nan)
    X["hacim_oran20"] = (h / h.rolling(20, min_periods=20).mean() - 1).replace(
        [np.inf, -np.inf], np.nan
    )
    parcalar = [X[OZELLIKLER]]
    if mum:
        parcalar.append(mum_ozelligi(df))
    if duygu is not None:
        parcalar.append(duygu_ozelligi(df.index, duygu))
    return pd.concat(parcalar, axis=1)


def hedef(df: pd.DataFrame, ufuk: int = 5) -> pd.Series:
    """1: `ufuk` iş günü sonraki kapanış bugünkünden yüksek, 0: değil.
    Sonucu henüz belli olmayan son `ufuk` gün NaN."""
    k = df["kapanis"]
    ileri = k.shift(-ufuk)
    return (ileri > k).astype(float).where(ileri.notna()).rename("hedef")
