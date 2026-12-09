"""Birleşik mum analizi: formasyon + bağlam (hacim teyidi, destek/direnç, trend,
RSI, MACD) kombinasyonlarının geçmiş başarısı.

Dürüstlük kuralları:
- Bağlamlar yalnızca o günün kapanışına kadarki veriyle hesaplanır.
- Aynı hissede `ufuk` gün içinde tekrar eden olaylar tek sayılır (seyreltme),
  yoksa örtüşen getiriler örnek sayısını şişirir.
- Çok sayıda kombinasyon denendiği için iki aşama: önce KEŞİF döneminde
  Bonferroni düzeltmeli test, geçenler sonra hiç bakılmamış DOĞRULAMA
  döneminde tekrar test edilir. İkisini de geçmeyen "işe yarıyor" sayılmaz.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import binomtest

from src import gostergeler as g
from src.ayarlar import HACIM_KAT, RSI_ASIRI_ALIM, RSI_ASIRI_SATIM
from src.tahmin.mum import gune_indir, ADLAR, BEKLENEN_YON, formasyonlar, ileri_getiriler

DESTEK_GUN = 20
DESTEK_PAY = 0.02
MIN_OLAY = 20

BAGLAM_ADLARI = {
    "hacim": f"ortalamanın {HACIM_KAT:g} katı hacimle".replace(".", ","),
    "destek": "20 günlük dibe yakın (destek)",
    "direnc": "20 günlük zirveye yakın (direnç)",
    "trend_yukari": "fiyat 200 günlük ortalamanın üstünde",
    "trend_asagi": "fiyat 200 günlük ortalamanın altında",
    "rsi_dusuk": f"RSI {RSI_ASIRI_SATIM}'un altında",
    "rsi_yuksek": f"RSI {RSI_ASIRI_ALIM}'in üstünde",
    "macd_yukari": "MACD histogramı yükseliyor",
    "macd_asagi": "MACD histogramı düşüyor",
}


def baglamlar(df: pd.DataFrame) -> pd.DataFrame:
    k, h = df["kapanis"], df["hacim"].astype(float)
    ort_hacim = h.shift(1).rolling(20, min_periods=20).mean()
    onceki_dip = df["en_dusuk"].shift(1).rolling(DESTEK_GUN, min_periods=DESTEK_GUN).min()
    onceki_zirve = df["en_yuksek"].shift(1).rolling(DESTEK_GUN, min_periods=DESTEK_GUN).max()
    sma200 = g.sma(df, 200)["sma200"]
    rsi = g.rsi(df)["rsi14"]
    hist = g.macd(df)["macd_hist"]
    return pd.DataFrame({
        "hacim": h >= HACIM_KAT * ort_hacim,
        "destek": df["en_dusuk"] <= onceki_dip * (1 + DESTEK_PAY),
        "direnc": df["en_yuksek"] >= onceki_zirve * (1 - DESTEK_PAY),
        "trend_yukari": k > sma200,
        "trend_asagi": k < sma200,
        "rsi_dusuk": rsi < RSI_ASIRI_SATIM,
        "rsi_yuksek": rsi > RSI_ASIRI_ALIM,
        "macd_yukari": hist > hist.shift(1),
        "macd_asagi": hist < hist.shift(1),
    }, index=df.index).fillna(False).astype(bool)


@dataclass(frozen=True)
class Kombinasyon:
    ad: str
    formasyon: str
    baglamlar: tuple
    yon: int

    @property
    def aciklama(self) -> str:
        parca = [ADLAR[self.formasyon]] + [BAGLAM_ADLARI[b] for b in self.baglamlar]
        return ", ".join(parca)


def _kombinasyonlar() -> list[Kombinasyon]:
    sonuc = []
    for f, yon in BEKLENEN_YON.items():
        if yon == 0:
            continue
        seviye = "destek" if yon > 0 else "direnc"
        ekler = ["hacim", seviye, "trend_yukari", "trend_asagi",
                 "rsi_dusuk" if yon > 0 else "rsi_yuksek",
                 "macd_yukari" if yon > 0 else "macd_asagi"]
        gruplar = [()] + [(e,) for e in ekler] + [("hacim", seviye)]
        for b in gruplar:
            sonuc.append(Kombinasyon("+".join((f,) + b), f, b, yon))
    return sonuc


KOMBINASYONLAR = _kombinasyonlar()


def seyrelt(olaylar: pd.DataFrame, ufuk: int) -> pd.DataFrame:
    """Aynı sembol+kombinasyonda bir önceki tutulan olaydan `ufuk` iş günü
    geçmeden gelen olayları atar."""
    tut = []
    for _, grup in olaylar.groupby(["sembol", "kombinasyon"], sort=False):
        son = None
        for t in grup.index.sort_values():
            if son is None or len(pd.bdate_range(son, t)) - 1 >= ufuk:
                tut.append((grup.loc[[t]].iloc[0].name, grup["kombinasyon"].iloc[0], grup["sembol"].iloc[0]))
                son = t
    if not tut:
        return olaylar.iloc[0:0]
    anahtar = set(tut)
    maske = [(t, k, s) in anahtar for t, k, s in
             zip(olaylar.index, olaylar["kombinasyon"], olaylar["sembol"])]
    return olaylar[maske].sort_index()


def birlesik_olaylar(df: pd.DataFrame, sembol: str, ufuk: int = 5) -> pd.DataFrame:
    f = formasyonlar(df)
    b = baglamlar(df)
    getiri = ileri_getiriler(df, ufuk)
    parcalar = []
    for k in KOMBINASYONLAR:
        maske = f[k.formasyon].copy()
        for ad in k.baglamlar:
            maske &= b[ad]
        gunler = df.index[maske & getiri.notna()]
        if len(gunler):
            parcalar.append(pd.DataFrame({"kombinasyon": k.ad, "beklenen_yon": k.yon,
                                          "ileri_getiri": getiri.loc[gunler].values,
                                          "sembol": sembol}, index=gunler))
    if not parcalar:
        return pd.DataFrame(columns=["kombinasyon", "beklenen_yon", "ileri_getiri", "sembol"])
    return seyrelt(pd.concat(parcalar), ufuk)


def _test(grup: pd.DataFrame, tum: pd.Series) -> dict:
    yon = int(grup["beklenen_yon"].iloc[0])
    n = len(grup)
    k = int((np.sign(grup["ileri_getiri"]) == yon).sum())
    baz = float((np.sign(tum.dropna()) == yon).mean())
    return {"olay": n, "isabet": k / n * 100 if n else np.nan, "baz": baz * 100,
            "ort_getiri": float((grup["ileri_getiri"] * yon).mean() * 100) if n else np.nan,
            "p": float(binomtest(k, n, baz, alternative="greater").pvalue) if n else 1.0}


def iki_asamali_ozet(olaylar: pd.DataFrame, tum_getiriler: pd.Series, bolme,
                     esik: float = 0.05) -> pd.DataFrame:
    """`bolme` tarihinden önce keşif, sonrası doğrulama.

    Aynı gün farklı hisselerdeki olaylar tek gözlem sayılır. Doğrulama eşiği de
    keşfi geçen kombinasyon sayısına bölünür (Bonferroni)."""
    olaylar = gune_indir(olaylar, "kombinasyon")
    bolme = pd.Timestamp(bolme)
    kesif_tum = tum_getiriler[tum_getiriler.index < bolme]
    dog_tum = tum_getiriler[tum_getiriler.index >= bolme]
    satirlar = {}
    for ad, grup in olaylar.groupby("kombinasyon", sort=False):
        a = _test(grup[grup.index < bolme], kesif_tum) if (grup.index < bolme).any() else \
            {"olay": 0, "isabet": np.nan, "baz": np.nan, "ort_getiri": np.nan, "p": 1.0}
        d_grup = grup[grup.index >= bolme]
        d = _test(d_grup, dog_tum) if len(d_grup) else \
            {"olay": 0, "isabet": np.nan, "baz": np.nan, "ort_getiri": np.nan, "p": 1.0}
        satirlar[ad] = {**{f"{k}_kesif": v for k, v in a.items()},
                        **{f"{k}_dogrulama": v for k, v in d.items()}}
    oz = pd.DataFrame(satirlar).T
    test_edilen = int((oz["olay_kesif"] >= MIN_OLAY).sum())
    duz = esik / max(test_edilen, 1)
    gecen = int(sum((r["olay_kesif"] >= MIN_OLAY) and r["isabet_kesif"] > r["baz_kesif"]
                    and r["p_kesif"] < duz for _, r in oz.iterrows()))
    dog_esik = esik / max(gecen, 1)

    def sonuc(r):
        if r["olay_kesif"] < MIN_OLAY:
            return "Yetersiz örnek"
        if not (r["isabet_kesif"] > r["baz_kesif"] and r["p_kesif"] < duz):
            return "İşe yaramıyor"
        if r["olay_dogrulama"] < MIN_OLAY:
            return "Doğrulama için yetersiz örnek"
        if r["isabet_dogrulama"] > r["baz_dogrulama"] and r["p_dogrulama"] < dog_esik:
            return "İşe yarıyor"
        return "Doğrulamada tutmadı"

    oz["sonuc"] = oz.apply(sonuc, axis=1)
    oz.attrs["bonferroni_esigi"] = duz
    oz.attrs["test_edilen"] = test_edilen
    oz.attrs["dogrulama_esigi"] = dog_esik
    return oz
