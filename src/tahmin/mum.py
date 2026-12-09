"""Mum (candlestick) formasyonlarını tanıma ve geçmiş başarılarını ölçme.

Tanıma yalnızca o güne kadarki mumlara bakar. Trend bağlamı: bir önceki
kapanış 5 gün öncesinin altındaysa "düşüş", üstündeyse "yükseliş" sayılır.
"""
import numpy as np
import pandas as pd
from scipy.stats import binomtest

# formasyon → beklenen yön (+1 yükseliş, −1 düşüş, 0 kararsızlık)
BEKLENEN_YON = {
    "doji": 0,
    "cekic": 1,
    "ters_cekic": 1,
    "yutan_boga": 1,
    "asili_adam": -1,
    "kayan_yildiz": -1,
    "yutan_ayi": -1,
}
FORMASYONLAR = list(BEKLENEN_YON)
ADLAR = {
    "doji": "Doji", "cekic": "Çekiç", "ters_cekic": "Ters çekiç", "yutan_boga": "Yutan boğa",
    "asili_adam": "Asılı adam", "kayan_yildiz": "Kayan yıldız", "yutan_ayi": "Yutan ayı",
}
MIN_OLAY = 5
TREND_GUN = 5


def formasyonlar(df: pd.DataFrame) -> pd.DataFrame:
    """Her gün için formasyon var/yok (bool) tablosu; kolonlar FORMASYONLAR."""
    o, h, l, c = (df[k] for k in ("acilis", "en_yuksek", "en_dusuk", "kapanis"))
    govde = (c - o).abs()
    aralik = h - l
    ust = h - np.maximum(o, c)
    alt = np.minimum(o, c) - l
    dusus = c.shift(1) < c.shift(1 + TREND_GUN)
    yukselis = c.shift(1) > c.shift(1 + TREND_GUN)

    doji = (aralik > 0) & (govde <= 0.1 * aralik)
    alt_golgeli = ~doji & (alt >= 2 * govde) & (ust <= 0.1 * aralik)
    ust_golgeli = ~doji & (ust >= 2 * govde) & (alt <= 0.1 * aralik)

    po, pc = o.shift(1), c.shift(1)
    onceki_govde = (pc - po).abs()
    boga_yutan = (pc < po) & (c > o) & (o <= pc) & (c >= po) & (govde > onceki_govde)
    ayi_yutan = (pc > po) & (c < o) & (o >= pc) & (c <= po) & (govde > onceki_govde)

    return pd.DataFrame({
        "doji": doji,
        "cekic": alt_golgeli & dusus,
        "ters_cekic": ust_golgeli & dusus,
        "yutan_boga": boga_yutan & dusus,
        "asili_adam": alt_golgeli & yukselis,
        "kayan_yildiz": ust_golgeli & yukselis,
        "yutan_ayi": ayi_yutan & yukselis,
    }, index=df.index)[FORMASYONLAR]


def ileri_getiriler(df: pd.DataFrame, ufuk: int = 5) -> pd.Series:
    """t gününden t+ufuk gününe kapanış getirisi (son `ufuk` gün NaN)."""
    return df["kapanis"].shift(-ufuk) / df["kapanis"] - 1


def formasyon_olaylari(df: pd.DataFrame, ufuk: int = 5) -> pd.DataFrame:
    """Görülen her formasyon için bir satır: formasyon, beklenen_yon, ileri_getiri.
    Ufku henüz dolmamış günler alınmaz. Aynı formasyon bir önceki tutulan olaydan
    `ufuk` gün geçmeden tekrar görülürse atılır: ileri getirileri örtüşür, bağımsız
    deneme sayılamaz."""
    f = formasyonlar(df)
    getiri = ileri_getiriler(df, ufuk)
    parcalar = []
    for ad in FORMASYONLAR:
        konumlar, son = [], None
        for k in np.flatnonzero((f[ad] & getiri.notna()).to_numpy()):
            if son is None or k - son >= ufuk:
                konumlar.append(k)
                son = k
        gunler = f.index[konumlar]
        parcalar.append(pd.DataFrame({
            "formasyon": ad, "beklenen_yon": BEKLENEN_YON[ad],
            "ileri_getiri": getiri.loc[gunler],
        }, index=gunler))
    return pd.concat(parcalar).sort_index()


def gune_indir(olaylar: pd.DataFrame, anahtar: str) -> pd.DataFrame:
    """Aynı gün farklı hisselerde görülen aynı formasyon tek gözlem sayılır (ileri
    getirilerin ortalaması): o günkü piyasa hareketi hepsinde ortaktır, ayrı ayrı
    saymak p değerini olduğundan küçük gösterir."""
    if "sembol" not in olaylar.columns or olaylar.empty:
        return olaylar
    o = olaylar.rename_axis("_gun").reset_index()
    o = (o.groupby([anahtar, "_gun"], sort=False)
          .agg(beklenen_yon=("beklenen_yon", "first"), ileri_getiri=("ileri_getiri", "mean"))
          .reset_index().set_index("_gun"))
    o.index.name = None
    return o.sort_index()


def formasyon_ozeti(olaylar: pd.DataFrame, tum_getiriler: pd.Series,
                    esik: float = 0.05) -> pd.DataFrame:
    """Formasyon başına: olay sayısı, isabet (%), baz oran (%), yön yönünde ortalama
    getiri (%), p değeri ve sonuç.

    İsabet: beklenen yönde hareket eden olayların oranı. Baz oran: aynı veride
    HERHANGİ bir günün o yönde hareket etme oranı; formasyon ancak bunu anlamlı
    biçimde aşarsa işe yarıyor sayılır. Birden çok formasyon aynı anda test
    edildiği için anlamlılık eşiği formasyon sayısına bölünür (Bonferroni).
    `sembol` kolonu varsa aynı gün farklı hisselerdeki olaylar tek gözlem sayılır.
    """
    tum = tum_getiriler.dropna()
    if olaylar.empty:
        return pd.DataFrame(columns=["olay", "isabet", "baz_oran", "ort_getiri", "p_degeri", "sonuc"])
    olaylar = gune_indir(olaylar, "formasyon")
    satirlar = {}
    for ad, grup in olaylar.groupby("formasyon", sort=False):
        yon = int(grup["beklenen_yon"].iloc[0])
        n = len(grup)
        if yon == 0:
            satirlar[ad] = dict(olay=n, isabet=np.nan, baz_oran=np.nan,
                                ort_getiri=grup["ileri_getiri"].mean() * 100,
                                p_degeri=np.nan, yon=0)
            continue
        k = int((np.sign(grup["ileri_getiri"]) == yon).sum())
        baz = float((np.sign(tum) == yon).mean())
        satirlar[ad] = dict(
            olay=n, isabet=k / n * 100, baz_oran=baz * 100,
            ort_getiri=(grup["ileri_getiri"] * yon).mean() * 100,
            p_degeri=float(binomtest(k, n, baz, alternative="greater").pvalue), yon=yon,
        )
    oz = pd.DataFrame(satirlar).T
    test_edilen = [(r["yon"] != 0) and (r["olay"] >= MIN_OLAY) for _, r in oz.iterrows()]
    duzeltilmis = esik / max(sum(test_edilen), 1)

    def sonuc(r):
        if r["olay"] < MIN_OLAY:
            return "Yetersiz örnek"
        if r["yon"] == 0:
            return "Yön beklentisi yok"
        if r["isabet"] <= r["baz_oran"]:
            return "İşe yaramıyor"
        if r["p_degeri"] < duzeltilmis:
            return "İşe yarıyor"
        return "İşe yaramıyor (fark rastlantı sınırında)"

    oz["sonuc"] = oz.apply(sonuc, axis=1)
    oz = oz.drop(columns="yon").astype({"olay": int, "isabet": float, "baz_oran": float,
                                        "ort_getiri": float, "p_degeri": float})
    return oz
