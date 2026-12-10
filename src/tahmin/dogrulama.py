"""Uygulamada gösterilen aralık ve görünümlerin geçmişte gerçekten tutup tutmadığı.

Kural: ekranda gösterilen her sayı ya burada (ya da backtest/yon modüllerinde)
geçmiş veriyle doğrulanır ya da "doğrulanmadı / güvenilmez" diye işaretlenir.

- `kapsama_hukmu`: "%80 aralık" gerçekten ~%80 tutuyor mu? İki yönlü binom testi
  (Kupiec'in kapsama testiyle aynı soru). Çok dar da çok geniş de güvenilmez.
- `bant_isabeti`: h gün sonrası bandının geçmiş isabeti. Ardışık h günlük
  pencereler örtüşmesin diye başlangıçlar h gün arayla seçilir (bağımsız örnek).
- `gorunum_dogrula`: "Olumlu görünüm" dendiği günlerde fiyat `ufuk` gün sonra
  gerçekten daha sık yükseldi mi? Taban: tüm başlangıç günlerindeki yükseliş oranı.
  Her grup (Nötr dahil) için `yukselis`: o gruptaki günlerde fiyatın yükselme oranı
  (Analiz özetindeki 10 üzerinden puanın dayanağı).
"""
from collections.abc import Callable

import numpy as np
import pandas as pd
from scipy.stats import binomtest

from src.tahmin.backtest import GUVEN

MIN_KAPSAMA_ORNEGI = 30
MIN_GORUNUM_ORNEGI = 10
_PAY = 1e-12  # kayan nokta payı


def kapsama_hukmu(isabetli: int, ornek: int, hedef: float = GUVEN, esik: float = 0.05,
                  min_ornek: int = MIN_KAPSAMA_ORNEGI) -> dict:
    isabet = isabetli / ornek if ornek else float("nan")
    p = float(binomtest(isabetli, ornek, hedef).pvalue) if ornek else float("nan")
    if ornek < min_ornek:
        guvenilir, neden = False, f"yetersiz örnek ({ornek} < {min_ornek})"
    elif p < esik:
        guvenilir = False
        neden = ("aralık olması gerekenden dar: hedeften anlamlı derecede az tuttu"
                 if isabet < hedef else
                 "aralık olması gerekenden geniş: hedeften anlamlı derecede çok tuttu")
    else:
        guvenilir, neden = True, ""
    return {"isabetli": int(isabetli), "ornek": int(ornek), "isabet": isabet * 100,
            "hedef": hedef * 100, "p_degeri": p, "guvenilir": guvenilir, "neden": neden}


def bant_isabeti(df: pd.DataFrame, ufuklar, pencere: int = 250, guven: float = GUVEN,
                 esik: float = 0.05) -> list[dict]:
    """Her h için: geçmişteki örtüşmeyen başlangıç günlerinde, o güne kadarki son
    `pencere` h günlük değişimin %10–%90 dilimleriyle kurulan bant, h gün sonraki
    gerçek kapanışı içine aldı mı?"""
    k = df["kapanis"].astype(float).to_numpy()
    n = len(k)
    kuyruk = (1 - guven) / 2
    sonuc = []
    for h in ufuklar:
        degisim = np.full(n, np.nan)
        degisim[h:] = k[h:] / k[:-h] - 1
        en_erken = pencere + h - 1
        isabetli = ornek = 0
        for i in range(n - 1 - h, en_erken - 1, -h):
            gecmis = degisim[i - pencere + 1:i + 1]
            alt, ust = np.quantile(gecmis, [kuyruk, 1 - kuyruk])
            gercek = k[i + h] / k[i] - 1
            ornek += 1
            isabetli += int(alt - _PAY <= gercek <= ust + _PAY)
        sonuc.append({"gun": h, **kapsama_hukmu(isabetli, ornek, guven, esik)})
    return sonuc


def gorunum_dogrula(df: pd.DataFrame, puanla: Callable[[pd.DataFrame], str], ufuk: int = 10,
                    baslangic: int = 60, esik: float = 0.05,
                    min_ornek: int = MIN_GORUNUM_ORNEGI) -> dict:
    """`puanla(df.iloc[:i+1])` → "Olumlu görünüm" | "Olumsuz görünüm" | "Nötr".

    Başlangıç günleri `ufuk` arayla seçilir (örtüşmeyen ileri getiriler). Olumlu için
    isabet = `ufuk` gün sonra yükselmiş olma oranı; Olumsuz için düşmüş olma oranı.
    Taban: aynı başlangıç günlerinin tümündeki yükseliş (ya da düşüş) oranı.
    Güvenilir = en az `min_ornek` örnek, isabet > taban ve tek yönlü binom p < esik.
    """
    k = df["kapanis"].astype(float).to_numpy()
    kayit = []
    for i in range(baslangic, len(k) - ufuk, ufuk):
        kayit.append((puanla(df.iloc[:i + 1]), k[i + ufuk] / k[i] - 1))
    getiri = np.array([r for _, r in kayit])
    tabanlar = {"Olumlu görünüm": float(np.mean(getiri > 0)) if len(getiri) else float("nan"),
                "Olumsuz görünüm": float(np.mean(getiri < 0)) if len(getiri) else float("nan")}
    sonuc = {"ufuk": ufuk, "toplam_ornek": len(kayit)}
    for gorunum, taban in tabanlar.items():
        secili = np.array([r for g, r in kayit if g == gorunum])
        ornek = len(secili)
        dogru = int(np.sum(secili > 0) if gorunum == "Olumlu görünüm" else np.sum(secili < 0))
        if ornek and 0 < taban < 1:
            p = float(binomtest(dogru, ornek, taban, alternative="greater").pvalue)
        else:
            p = float("nan")
        isabet = dogru / ornek if ornek else float("nan")
        guvenilir = bool(ornek >= min_ornek and isabet > taban and p < esik)
        sonuc[gorunum] = {"ornek": ornek, "isabet": isabet * 100, "taban": taban * 100,
                          "yukselis": float(np.mean(secili > 0) * 100) if ornek else None,
                          "ortalama_getiri": float(secili.mean() * 100) if ornek else float("nan"),
                          "p_degeri": p, "esik": esik, "guvenilir": guvenilir}
    notr = np.array([r for g, r in kayit if g == "Nötr"])
    sonuc["Nötr"] = {"ornek": len(notr),
                     "yukselis": float(np.mean(notr > 0) * 100) if len(notr) else None}
    return sonuc
