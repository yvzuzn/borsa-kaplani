"""Teknik göstergeler.

Her fonksiyon 'kapanis' kolonu olan bir DataFrame alır ve göstergenin kolonları
eklenmiş YENİ bir DataFrame döndürür; girdi tablosu değiştirilmez. Hesap için
yeterli gün yoksa kolon eklenir ama değerleri NaN olur (hata verilmez).
Dış gösterge kütüphanesi kullanılmaz; hepsi pandas ile hesaplanır.
"""
import numpy as np
import pandas as pd

from src.ayarlar import RSI_ASIRI_ALIM, RSI_ASIRI_SATIM


def _sma_serisi(seri: pd.Series, n: int) -> pd.Series:
    return seri.rolling(window=n, min_periods=n).mean()


def _ema_serisi(seri: pd.Series, n: int) -> pd.Series:
    """Üstel ortalama, alfa = 2/(n+1). Başlangıç değeri ilk n geçerli günün SMA'sı
    (TradingView/TA-Lib ile aynı yöntem). Baştaki NaN'lar atlanır.

    Döngü numpy dizisinde döner (pandas'ta satır satır yazmak tahmin backtest'inde
    yüzlerce kez çağrıldığı için çok yavaştı); işlem sırası aynı, sonuç birebir aynı."""
    sonuc = np.full(len(seri), np.nan)
    gecerli_mi = seri.notna().to_numpy()
    gecerli = seri[gecerli_mi]
    if len(gecerli) < n:
        return pd.Series(sonuc, index=seri.index, dtype=float)
    alfa = 2 / (n + 1)
    degerler = gecerli.to_numpy(dtype=float)
    cikti = np.empty(len(degerler) - n + 1)
    onceki = gecerli.iloc[:n].mean()
    cikti[0] = onceki
    for j, deger in enumerate(degerler[n:].tolist(), start=1):
        onceki = alfa * deger + (1 - alfa) * onceki
        cikti[j] = onceki
    konumlar = np.flatnonzero(gecerli_mi)
    sonuc[konumlar[n - 1:]] = cikti
    return pd.Series(sonuc, index=seri.index, dtype=float)


def sma(df: pd.DataFrame, n: int) -> pd.DataFrame:
    """Basit hareketli ortalama → 'sma{n}' kolonu."""
    sonuc = df.copy()
    sonuc[f"sma{n}"] = _sma_serisi(df["kapanis"], n)
    return sonuc


def ema(df: pd.DataFrame, n: int) -> pd.DataFrame:
    """Üstel hareketli ortalama → 'ema{n}' kolonu."""
    sonuc = df.copy()
    sonuc[f"ema{n}"] = _ema_serisi(df["kapanis"], n)
    return sonuc


def _rsi_serisi(kapanis: pd.Series, periyot: int) -> pd.Series:
    """Wilder RSI. İlk ortalama ilk 'periyot' değişimin basit ortalaması,
    sonrası Wilder yumuşatması: (önceki*(periyot-1) + yeni) / periyot.
    Döngü numpy dizisinde döner (hız için); sonuç eski pandas döngüsüyle birebir aynı."""
    sonuc = np.full(len(kapanis), np.nan)
    degisim = kapanis.diff().iloc[1:]
    if len(degisim) < periyot:
        return pd.Series(sonuc, index=kapanis.index, dtype=float)
    kazanc = degisim.clip(lower=0)
    kayip = (-degisim).clip(lower=0)
    ort_kazanc = kazanc.iloc[:periyot].mean()
    ort_kayip = kayip.iloc[:periyot].mean()

    def hesapla(k, z):
        if z == 0:
            return 100.0 if k > 0 else 50.0
        return 100 - 100 / (1 + k / z)

    # degisim.index[j] == kapanis.index[j + 1]
    sonuc[periyot] = hesapla(ort_kazanc, ort_kayip)
    kz = kazanc.to_numpy(dtype=float)[periyot:].tolist()
    ky = kayip.to_numpy(dtype=float)[periyot:].tolist()
    for j, (yeni_kazanc, yeni_kayip) in enumerate(zip(kz, ky), start=periyot + 1):
        ort_kazanc = (ort_kazanc * (periyot - 1) + yeni_kazanc) / periyot
        ort_kayip = (ort_kayip * (periyot - 1) + yeni_kayip) / periyot
        sonuc[j] = hesapla(ort_kazanc, ort_kayip)
    return pd.Series(sonuc, index=kapanis.index, dtype=float)


def rsi(df: pd.DataFrame, periyot: int = 14) -> pd.DataFrame:
    """Göreceli güç endeksi (Wilder) → 'rsi{periyot}' kolonu, 0–100 arası."""
    sonuc = df.copy()
    sonuc[f"rsi{periyot}"] = _rsi_serisi(df["kapanis"], periyot)
    return sonuc


def rsi_sinyali(df: pd.DataFrame, periyot: int = 14) -> pd.DataFrame:
    """'rsi_sinyal' kolonu: RSI < 30 "aşırı satım", RSI > 70 "aşırı alım",
    arası "nötr", RSI yoksa "yetersiz veri". Eşikler src/ayarlar.py'de.
    'rsi{periyot}' kolonu yoksa önce RSI hesaplanır."""
    kolon = f"rsi{periyot}"
    sonuc = df.copy() if kolon in df.columns else rsi(df, periyot)

    def etiket(deger):
        if pd.isna(deger):
            return "yetersiz veri"
        if deger < RSI_ASIRI_SATIM:
            return "aşırı satım"
        if deger > RSI_ASIRI_ALIM:
            return "aşırı alım"
        return "nötr"

    sonuc["rsi_sinyal"] = sonuc[kolon].map(etiket)
    return sonuc


def macd(df: pd.DataFrame, hizli: int = 12, yavas: int = 26, sinyal: int = 9) -> pd.DataFrame:
    """MACD → 'macd' (EMA hızlı − EMA yavaş), 'macd_sinyal' (MACD'nin EMA'sı),
    'macd_hist' (macd − sinyal) kolonları."""
    sonuc = df.copy()
    kapanis = df["kapanis"]
    cizgi = _ema_serisi(kapanis, hizli) - _ema_serisi(kapanis, yavas)
    sinyal_cizgisi = _ema_serisi(cizgi, sinyal)
    sonuc["macd"] = cizgi
    sonuc["macd_sinyal"] = sinyal_cizgisi
    sonuc["macd_hist"] = cizgi - sinyal_cizgisi
    return sonuc


def bollinger(df: pd.DataFrame, n: int = 20, k: float = 2) -> pd.DataFrame:
    """Bollinger bantları → 'bb_orta' (SMA n), 'bb_ust' / 'bb_alt' (orta ± k·sapma).
    Sapma nüfus standart sapmasıdır (ddof=0)."""
    sonuc = df.copy()
    kapanis = df["kapanis"]
    orta = _sma_serisi(kapanis, n)
    sapma = kapanis.rolling(window=n, min_periods=n).std(ddof=0)
    sonuc["bb_orta"] = orta
    sonuc["bb_ust"] = orta + k * sapma
    sonuc["bb_alt"] = orta - k * sapma
    return sonuc


def atr(df: pd.DataFrame, n: int = 14) -> pd.DataFrame:
    """Ortalama gerçek aralık (Wilder) → 'atr{n}' kolonu.

    Gerçek aralık = max(yüksek − düşük, |yüksek − önceki kapanış|, |düşük − önceki kapanış|);
    ilk gün yalnızca yüksek − düşük. İlk ATR ilk n günün basit ortalaması,
    sonrası (önceki·(n−1) + yeni) / n.
    """
    sonuc = df.copy()
    onceki = df["kapanis"].shift(1)
    tr = pd.concat([
        df["en_yuksek"] - df["en_dusuk"],
        (df["en_yuksek"] - onceki).abs(),
        (df["en_dusuk"] - onceki).abs(),
    ], axis=1).max(axis=1)
    deger = pd.Series(np.nan, index=df.index, dtype=float)
    if len(tr) >= n:
        ort = tr.iloc[:n].mean()
        deger.iloc[n - 1] = ort
        for i in range(n, len(tr)):
            ort = (ort * (n - 1) + tr.iloc[i]) / n
            deger.iloc[i] = ort
    sonuc[f"atr{n}"] = deger
    return sonuc
