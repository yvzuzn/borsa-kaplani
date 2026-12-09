"""THYAO.IS için son 5 günün RSI ve MACD değerlerini yazdırır (internet gerekir).

Proje klasöründen çalıştır:  python betikler/son_rsi_macd.py [SEMBOL]
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from src.veri import gunluk_veri_getir
from src import gostergeler as g

df = gunluk_veri_getir(sys.argv[1] if len(sys.argv) > 1 else "thyao")
df = g.rsi_sinyali(g.macd(df))
son = df[["kapanis", "rsi14", "rsi_sinyal", "macd", "macd_sinyal", "macd_hist"]].tail(5)
pd.set_option("display.width", 200)
print(f"{len(df)} gün veri, son tarih {df.index[-1]}")
print(son.round(3).to_string())
