"""Referans modelin ("yarınki kapanış = bugünkü kapanış") son 2 yıllık
walk-forward backtest sonuçlarını çeyrek bazında tablo olarak yazdırır.
İnternet gerekir (yfinance).

Proje klasöründen çalıştır:  python betikler/backtest_referans.py [SEMBOL]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from src.tahmin.backtest import ReferansModel, metrikler, walk_forward
from src.veri import gunluk_veri_getir, sembol_normallestir
from src.tahmin.backtest import son_yillar, tarih_indeksli  # noqa: E402


def sonuc_tablosu(df: pd.DataFrame, yil: int = 2) -> pd.DataFrame:
    df = tarih_indeksli(df)
    sonuc = walk_forward(df, ReferansModel(), egitim_gun=250, adim=20)
    sonuc = son_yillar(sonuc, yil)

    satirlar = {}
    for donem, parca in sonuc.groupby(sonuc.index.to_period("Q")):
        satirlar[f"{donem.year} Ç{donem.quarter}"] = metrikler(parca)
    satirlar["TOPLAM"] = metrikler(sonuc)
    tablo = pd.DataFrame(satirlar).T
    tablo.columns = ["Gün", "MAE (TL)", "MAPE (%)", "Yön doğruluğu (%)", "%80 aralık isabeti (%)"]
    tablo["Gün"] = tablo["Gün"].astype(int)
    tablo["Yükselen gün (%)"] = [
        *(((p["gercek"] > p["onceki_kapanis"]).mean() * 100)
          for _, p in sonuc.groupby(sonuc.index.to_period("Q"))),
        (sonuc["gercek"] > sonuc["onceki_kapanis"]).mean() * 100,
    ]
    tablo.attrs["aralik"] = (sonuc.index[0].date(), sonuc.index[-1].date())
    return tablo.round(2)


if __name__ == "__main__":
    sembol = sembol_normallestir(sys.argv[1] if len(sys.argv) > 1 else "THYAO")
    tablo = sonuc_tablosu(gunluk_veri_getir(sembol))
    bas, son = tablo.attrs["aralik"]
    print(f"{sembol} · referans model · {bas} – {son}\n")
    print(tablo.to_string())
