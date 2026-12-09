"""LightGBM ile "5 iş günü sonra fiyat bugünden yüksek mi?" yön tahmini.
Aynı walk-forward ayarları (250 gün eğitim, 20 günde bir yeniden eğitim),
son 2 yıl değerlendirilir. İnternet gerekir (yfinance).

Proje klasöründen çalıştır:  python betikler/yon_tahmini.py [SEMBOL]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from src.tahmin.yon import (
    LightGBMYonModel, guncel_olasilik, walk_forward_yon, yon_degerlendir, yon_hukmu,
)
from src.tahmin.backtest import son_yillar, tarih_indeksli  # noqa: E402

UFUK = 5


def yon_raporu(df: pd.DataFrame, yil: int = 2):
    df = tarih_indeksli(df)
    tum = walk_forward_yon(df, LightGBMYonModel(), egitim_gun=250, adim=20, ufuk=UFUK)
    sonuc = son_yillar(tum, yil)
    d = yon_degerlendir(sonuc, ufuk=UFUK)
    olasilik, gun = guncel_olasilik(df, LightGBMYonModel(), egitim_gun=250, ufuk=UFUK)
    return sonuc, d, tum.attrs["ozellik_onemleri"], olasilik, gun


def yazdir(sembol, sonuc, d, onemler, olasilik, gun):
    print(f"\n{sembol} · {sonuc.index[0].date()} – {sonuc.index[-1].date()} · "
          f"soru: {UFUK} iş günü sonra kapanış bugünden yüksek mi?\n")
    satirlar = [
        ("Tahmin edilen gün", f"{d['gun_sayisi']}"),
        ("Yön doğruluğu", f"%{d['dogruluk']:.1f}"),
        ("Fiyatın yükseldiği günler", f"%{d['yukselis_orani']:.1f}"),
        ("Hep aynı yönü söylemek", f"%{d['hep_cogunluk_dogrulugu']:.1f}"),
        ("Bağımsız örnek (gün / 5)", f"{d['etkin_ornek']}"),
        ("p değeri (çoğunluğa karşı)", f"{d['p_degeri']:.3f}"),
    ]
    for ad, deger in satirlar:
        print(f"  {ad:<28}{deger:>8}")
    print(f"\nSONUÇ: {yon_hukmu(d)}\n")
    print("Özellik önemleri (tüm eğitim katlarının ortalaması, bilgi kazancı %).")
    print("Not: önem, modelin neye baktığını gösterir; işe yaradığını göstermez.")
    for ad, pay in onemler.items():
        print(f"  {ad:<16}{pay:6.1f}  {'█' * int(round(pay / 2))}")
    print(f"\nSon gün ({gun.date()}) için {UFUK} gün sonra daha yüksek olma olasılığı: "
          f"%{olasilik * 100:.0f}")
    print("Bu sonuçlar bilgilendirme amaçlıdır, yatırım tavsiyesi değildir.")


if __name__ == "__main__":
    from src.veri import gunluk_veri_getir, sembol_normallestir

    sembol = sembol_normallestir(sys.argv[1] if len(sys.argv) > 1 else "THYAO")
    yazdir(sembol, *yon_raporu(gunluk_veri_getir(sembol)))
