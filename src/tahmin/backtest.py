"""Walk-forward (ileri yürüyen) backtest ve hata metrikleri.

Akış: model son `egitim_gun` günle eğitilir (`fit`), sonraki `adim` günün her biri için
bir gün sonrasının kapanışını tahmin eder, sonra pencere `adim` gün ileri kayar.

Sızıntı kuralı: t gününün tahmini yapılırken model yalnızca t'den ÖNCEKİ günleri
görür; hem eğitim hem tahmin için modele verilen tablolar kopyadır.
"""
from typing import NamedTuple, Protocol

import numpy as np
import pandas as pd


GUVEN = 0.80  # tahmin aralıklarının kapsaması


class Tahmin(NamedTuple):
    """Bir sonraki kapanış tahmini ve %80 güven aralığı."""
    deger: float
    alt: float
    ust: float


class Model(Protocol):
    def fit(self, egitim: pd.DataFrame) -> None: ...

    def predict(self, gecmis: pd.DataFrame) -> Tahmin:
        """`gecmis`in son gününden bir sonraki işlem gününün kapanış tahmini."""
        ...


class ReferansModel:
    """Kıyas çizgisi: yarınki kapanış = bugünkü kapanış.

    %80 aralık, eğitim penceresindeki günlük TL değişimlerinin %10 ve %90
    dilimlerinin son kapanışa eklenmesiyle bulunur.
    """

    def fit(self, egitim: pd.DataFrame) -> None:
        degisim = egitim["kapanis"].diff().dropna()
        kuyruk = (1 - GUVEN) / 2
        self.alt_fark, self.ust_fark = (float(q) for q in degisim.quantile([kuyruk, 1 - kuyruk]))

    def predict(self, gecmis: pd.DataFrame) -> Tahmin:
        son = float(gecmis["kapanis"].iloc[-1])
        return Tahmin(son, son + self.alt_fark, son + self.ust_fark)


def walk_forward(df: pd.DataFrame, model: Model, egitim_gun: int = 250, adim: int = 20) -> pd.DataFrame:
    """Tarih sıralı `df` üzerinde walk-forward backtest yapar.

    Dönen tablo, tahmin edilen her gün için `onceki_kapanis`, `tahmin`, `alt`, `ust`, `gercek`
    kolonlarını içerir (index: tahmin edilen gün).
    """
    if len(df) < egitim_gun + 1:
        raise ValueError(
            f"Backtest için en az {egitim_gun + 1} günlük veri gerekir, {len(df)} gün var."
        )
    kapanis = df["kapanis"]
    satirlar = []
    for i in range(egitim_gun, len(df)):
        if (i - egitim_gun) % adim == 0:
            model.fit(df.iloc[i - egitim_gun:i].copy())
        t = model.predict(df.iloc[:i].copy())
        satirlar.append((
            float(kapanis.iloc[i - 1]), float(t.deger), float(t.alt), float(t.ust),
            float(kapanis.iloc[i]),
        ))
    return pd.DataFrame(
        satirlar, index=df.index[egitim_gun:],
        columns=["onceki_kapanis", "tahmin", "alt", "ust", "gercek"],
    )


def metrikler(sonuc: pd.DataFrame) -> dict:
    """MAE (TL), MAPE (%), yön doğruluğu (%) ve aralık isabeti (%).

    Yön: tahmin edilen değişimin işareti (+ / − / 0) gerçekleşenle aynıysa doğru.
    "Değişmez" tahmini, fiyat oynadığında yönü bilememiş sayılır.
    Aralık isabeti: gerçek kapanışın [alt, ust] içinde kaldığı günlerin oranı;
    %80 aralık iyi ayarlıysa %80'e yakın çıkmalı.
    """
    hata = sonuc["gercek"] - sonuc["tahmin"]
    tahmin_yonu = np.sign(sonuc["tahmin"] - sonuc["onceki_kapanis"])
    gercek_yonu = np.sign(sonuc["gercek"] - sonuc["onceki_kapanis"])
    return {
        "gun_sayisi": len(sonuc),
        "mae": float(hata.abs().mean()),
        "mape": float((hata.abs() / sonuc["gercek"].abs()).mean() * 100),
        "yon_dogrulugu": float((tahmin_yonu == gercek_yonu).mean() * 100),
        "aralik_isabeti": float(
            sonuc["gercek"].between(sonuc["alt"], sonuc["ust"]).mean() * 100
        ),
    }


def tarih_indeksli(df: pd.DataFrame) -> pd.DataFrame:
    """Kopya döndürür; index'i Timestamp'e çevirir (veri katmanı `date` döndürür)."""
    df = df.copy()
    df.index = pd.to_datetime(df.index)
    return df


def son_yillar(s: pd.DataFrame, yil: int = 2) -> pd.DataFrame:
    """Sonucun son `yil` yılı (backtest raporları bu dönemi değerlendirir)."""
    return s[s.index > s.index[-1] - pd.DateOffset(years=yil)]

