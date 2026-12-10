"""Büyük yatırımcıların kitaplarında yayımladığı, yalnız fiyat ve hacimle hesaplanabilen kurallar.

Her fonksiyon günlük OHLCV tablosu alır (kolonlar: kapanis, en_yuksek, en_dusuk, hacim) ve
her gün için kuralın sağlanıp sağlanmadığını (bool seri) döndürür. Bir gün yalnız o güne kadarki
veriyle değerlendirilir (geleceğe bakma yok). Gerçek BIST verisindeki başarıları:
betikler/ustalar_testi.py ve docs/sonuclar/ altındaki rapor.

Kaynaklar:
- Mark Minervini, "Trade Like a Stock Market Wizard" (2013): trend şablonu.
- William O'Neil, "How to Make Money in Stocks" (CANSLIM): 52 haftalık zirveyi hacimle kırma
  ("N" ve "S"), göreli güç ("L", IBD RS puanı), %7–8 zarar kes, piyasa yönü ("M").
- Nicolas Darvas, "How I Made $2,000,000 in the Stock Market" (1960): kutu kırılımı.
- Turtle kuralları (Richard Dennis / Curtis Faith, "Way of the Turtle"): 20 ve 55 günlük kanal.
- Stan Weinstein, "Secrets for Profiting in Bull and Bear Markets" (1988): 2. evre (fiyat
  yükselen 30 haftalık ortalamanın üstünde).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

YIL = 252

KURAL_ADLARI = (
    "trend_sablonu", "zirve_kirilimi", "darvas", "kanal_20", "kanal_55", "weinstein",
)
KURAL_BASLIKLARI = {
    "trend_sablonu": "Minervini trend şablonu",
    "zirve_kirilimi": "O'Neil: 52 haftalık zirveyi hacimle kırma",
    "darvas": "Darvas kutusu kırılımı",
    "kanal_20": "Turtle: 20 günlük zirve kırılımı",
    "kanal_55": "Turtle: 55 günlük zirve kırılımı",
    "weinstein": "Weinstein 2. evre",
    "goreli_guc": "O'Neil/Minervini göreli güç (BIST'in en iyi %20'si)",
}


def _sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n, min_periods=n).mean()


def trend_sablonu(df: pd.DataFrame) -> pd.Series:
    """Minervini: fiyat > SMA150 ve SMA200; SMA150 > SMA200; SMA200 1 aydır yükseliyor;
    SMA50 > SMA150 ve SMA200; fiyat > SMA50; 52 hafta dibinin ≥ %30 üstünde; zirveye ≤ %25."""
    k = df["kapanis"]
    s50, s150, s200 = _sma(k, 50), _sma(k, 150), _sma(k, 200)
    dip = df["en_dusuk"].rolling(YIL, min_periods=YIL // 2).min()
    zirve = df["en_yuksek"].rolling(YIL, min_periods=YIL // 2).max()
    kosul = (
        (k > s150) & (k > s200) & (s150 > s200) & (s200 > s200.shift(21))
        & (s50 > s150) & (k > s50) & (k >= 1.30 * dip) & (k >= 0.75 * zirve)
    )
    return kosul.fillna(False).astype(bool)


def zirve_kirilimi(df: pd.DataFrame, hacim_kat: float = 1.4) -> pd.Series:
    """O'Neil: kapanış önceki 52 haftanın en yükseğinin üstünde, hacim 50 gün ortalamasının ≥ 1,4 katı."""
    onceki_zirve = df["en_yuksek"].shift(1).rolling(YIL - 1, min_periods=YIL - 1).max()
    ort_hacim = df["hacim"].shift(1).rolling(50, min_periods=50).mean()
    kosul = (df["kapanis"] > onceki_zirve) & (df["hacim"] >= hacim_kat * ort_hacim)
    return kosul.fillna(False).astype(bool)


def kanal_kirilimi(df: pd.DataFrame, gun: int) -> pd.Series:
    """Turtle: kapanış önceki `gun` günün en yükseğinin üstünde."""
    onceki = df["en_yuksek"].shift(1).rolling(gun, min_periods=gun).max()
    return (df["kapanis"] > onceki).fillna(False).astype(bool)


def darvas_kirilimi(df: pd.DataFrame, gun: int = 20, genislik: float = 0.12,
                    hacim_kat: float = 1.5) -> pd.Series:
    """Darvas: önceki `gun` gün dar bir kutuda (en yüksek/en düşük − 1 ≤ %12), bugün kapanış
    kutunun üstünde ve hacim 20 gün ortalamasının ≥ 1,5 katı."""
    ust = df["en_yuksek"].shift(1).rolling(gun, min_periods=gun).max()
    alt = df["en_dusuk"].shift(1).rolling(gun, min_periods=gun).min()
    ort_hacim = df["hacim"].shift(1).rolling(gun, min_periods=gun).mean()
    kosul = ((ust / alt - 1) <= genislik) & (df["kapanis"] > ust) & (df["hacim"] >= hacim_kat * ort_hacim)
    return kosul.fillna(False).astype(bool)


def weinstein_2_evre(df: pd.DataFrame) -> pd.Series:
    """Weinstein: fiyat 30 haftalık (150 gün) ortalamanın üstünde ve ortalama 1 aydır yükseliyor."""
    k = df["kapanis"]
    s = _sma(k, 150)
    return ((k > s) & (s > s.shift(21))).fillna(False).astype(bool)


def goreli_guc_puani(df: pd.DataFrame) -> pd.Series:
    """IBD göreli güç formülü: son çeyrek getirisi iki kat ağırlıklı 12 aylık getiri.
    Hisseler arası sıralama için `yuzdelik_sira` ile kullanılır."""
    k = df["kapanis"]
    r = {g: k / k.shift(g) - 1 for g in (63, 126, 189, 252)}
    return 0.4 * r[63] + 0.2 * r[126] + 0.2 * r[189] + 0.2 * r[252]


def yuzdelik_sira(puanlar: pd.DataFrame) -> pd.DataFrame:
    """Her gün (satır) hisselerin (kolon) yüzdelik sırası: 1 = en iyi. Boş değer sıralanmaz."""
    return puanlar.rank(axis=1, pct=True)


def kurallar(df: pd.DataFrame) -> pd.DataFrame:
    """Tek hissenin tüm (hisse içi) kuralları; göreli güç evren gerektirdiği için ayrı."""
    return pd.DataFrame({
        "trend_sablonu": trend_sablonu(df),
        "zirve_kirilimi": zirve_kirilimi(df),
        "darvas": darvas_kirilimi(df),
        "kanal_20": kanal_kirilimi(df, 20),
        "kanal_55": kanal_kirilimi(df, 55),
        "weinstein": weinstein_2_evre(df),
    }, index=df.index)


def zarar_kesli_getiri(kapanis: pd.Series, giris: int, ufuk: int, zarar_kes: float) -> float:
    """`giris` günü kapanışta alınıp en çok `ufuk` gün tutulursa getiri; kapanış giriş fiyatının
    (1 − zarar_kes) altına inerse o günün kapanışında satılır (O'Neil'in %7–8 kuralı)."""
    k = np.asarray(kapanis, dtype=float)
    g = k[giris]
    for i in range(giris + 1, min(giris + ufuk, len(k) - 1) + 1):
        if k[i] <= g * (1 - zarar_kes):
            return k[i] / g - 1
    return k[min(giris + ufuk, len(k) - 1)] / g - 1


# --- BIST 500 backtest sonuçları (betikler/ustalar_testi.py, GitHub Actions, 2026-12-10) ---------
# 462 hisse, 2014-11 – 2026-12; sinyal akşam görülür, ertesi gün açılışta alınır; getiri aynı gün
# tüm hisselerin ortalamasıyla kıyaslanır. Ayrıntı: docs/sonuclar/2026-12-10-buyuk-yatirimcilar.md.
# Yalnız Bonferroni eşiğini (uçlar kırpılınca da) geçen ve iki dönemde de tutan kurallar puana girer.
OLCULEN = {
    "zirve_kirilimi": {"ufuk": 20, "fazla": 5.86, "kirpik": 3.71, "isabet": 42.9, "taban": 40.6},
    "trend_sablonu": {"ufuk": 5, "fazla": 0.22, "kirpik": 0.20, "isabet": 44.9, "taban": 42.8},
}
DONEM = "2014–2026"
# Zarar kes: O'Neil'in %8'i BIST oynaklığında çok dar (sinyallerin %56'sında tetiklendi, ortalamayı
# 3,4 puan düşürdü). %15, 60 günde en kötü %5'lik kaybı −%34'ten −%20'ye indirip ortalamayı 1,1 puan düşürdü.
ZARAR_KES = 0.15
ZARAR_KES_OLCUM = {"kotu5_yok": -34.4, "kotu5": -19.8, "ort_kayip": 1.1}

# BIST 500 backtest'inde işe YARAMAYAN kurallar: hisse detayında bilgi olarak gösterilir, puana
# katılmaz (Yavuz, 2026-12-10: "diğerlerini de es geçme"). 20 iş günü sonraki fazla getiri (%).
OLCULEN_BILGI = {
    "darvas": {"ad": "Darvas kutusu kırılımı", "fazla": 0.26, "kirpik": 0.13,
               "neden": "şans eseri çıkabilecek düzeyde"},
    "kanal_20": {"ad": "Turtle 20 günlük zirve kırılımı", "fazla": 1.91, "kirpik": 0.74,
                 "neden": "aşırı uçlar kırpılınca anlamlılığı kayboluyor"},
    "kanal_55": {"ad": "Turtle 55 günlük zirve kırılımı", "fazla": 3.09, "kirpik": 1.53,
                 "neden": "ertesi gün açılışta alınınca anlamlılık eşiğini geçemedi"},
    "weinstein": {"ad": "Weinstein 2. evre", "fazla": 0.34, "kirpik": 0.06,
                  "neden": "aşırı uçlar kırpılınca etkisi kalmıyor"},
    "goreli_guc": {"ad": "Göreli güç (O'Neil/Minervini, BIST'in en iyi %20'si)", "fazla": 0.55,
                   "kirpik": 0.18, "neden": "tek başına anlamlı değil"},
}
