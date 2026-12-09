"""Referans, ARIMA ve Prophet modellerini aynı hisse ve dönemde (son 2 yıl,
walk-forward: 250 gün eğitim, 20 günde bir yeniden eğitim) karşılaştırır.
İnternet gerekir (yfinance). Birkaç dakika sürebilir.

Proje klasöründen çalıştır:  python betikler/model_karsilastir.py [SEMBOL]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from src.tahmin.backtest import ReferansModel, walk_forward
from src.tahmin.karsilastirma import karsilastir
from src.tahmin.modeller import ArimaModel, ProphetModel
from src.tahmin.backtest import son_yillar, tarih_indeksli  # noqa: E402

MODELLER = {
    "Referans": ReferansModel,
    "ARIMA(1,1,1)": ArimaModel,
    "Prophet": ProphetModel,
}


def karsilastirma_yap(df: pd.DataFrame, yil: int = 2) -> pd.DataFrame:
    df = tarih_indeksli(df)
    sonuclar = {}
    for ad, sinif in MODELLER.items():
        print(f"  {ad} çalışıyor...", file=sys.stderr)
        s = walk_forward(df, sinif(), egitim_gun=250, adim=20)
        sonuclar[ad] = son_yillar(s, yil)
    tablo = karsilastir(sonuclar)
    ilk = sonuclar["Referans"].index
    tablo.attrs["aralik"] = (ilk[0].date(), ilk[-1].date(), len(ilk))
    return tablo


def yazdir(sembol: str, tablo: pd.DataFrame) -> None:
    bas, son, gun = tablo.attrs["aralik"]
    print(f"\n{sembol} · {bas} – {son} · {gun} işlem günü · 1 gün sonrası tahmini\n")
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(tablo.round(2).to_string())
    print()
    gecen = [ad for ad, s in tablo["Sonuç"].items() if s == "Referansı geçti"]
    if gecen:
        print("Referansı geçen model(ler): " + ", ".join(gecen))
    else:
        print('SONUÇ: Hiçbir model "yarın = bugün" tahmininden daha iyi değil.')
    print("Bu sonuçlar bilgilendirme amaçlıdır, yatırım tavsiyesi değildir.")


if __name__ == "__main__":
    from src.veri import gunluk_veri_getir, sembol_normallestir

    sembol = sembol_normallestir(sys.argv[1] if len(sys.argv) > 1 else "THYAO")
    yazdir(sembol, karsilastirma_yap(gunluk_veri_getir(sembol)))
