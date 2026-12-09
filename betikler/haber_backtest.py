"""Haber duygusu LightGBM yön modelini iyileştiriyor mu? Aynı günlerde iki model.

Önce bildirimleri çek:  python -m src.haber_aktar THYAO --gun 1150
Sonra:                  python betikler/haber_backtest.py THYAO
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.ayarlar import VERITABANI_YOLU  # noqa: E402
from src.haberler import gunluk_duygu_oku  # noqa: E402
from src.tahmin.backtest import son_yillar, tarih_indeksli  # noqa: E402
from src.tahmin.yon import (  # noqa: E402
    LightGBMYonModel, karsilastirma_hukmu, walk_forward_yon, yon_degerlendir, yon_hukmu,
    yon_karsilastir,
)

UFUK = 5


def calistir(df, gunluk, yil=2):
    df = tarih_indeksli(df)
    sonuclar = {}
    for ad, duygu in (("Fiyat özellikleri", None), ("Fiyat + haber duygusu", gunluk)):
        tum = walk_forward_yon(df, LightGBMYonModel(), egitim_gun=250, adim=20, ufuk=UFUK, duygu=duygu)
        sonuclar[ad] = son_yillar(tum, yil), tum.attrs["ozellik_onemleri"]
    return sonuclar


if __name__ == "__main__":
    from src.veri import gunluk_veri_getir, sembol_normallestir

    sembol = sembol_normallestir(sys.argv[1] if len(sys.argv) > 1 else "THYAO")
    kisa = sembol.removesuffix(".IS")
    df = gunluk_veri_getir(sembol)
    gunluk = gunluk_duygu_oku(VERITABANI_YOLU, kisa)
    if gunluk.empty:
        sys.exit(f"{kisa} için duygu verisi yok; önce: python -m src.haber_aktar {kisa} --gun 1150")
    print(f"{kisa}: {len(gunluk)} günde {int(gunluk['adet'].sum())} bildirim, "
          f"{gunluk.index[0]} – {gunluk.index[-1]}")
    s = calistir(df, gunluk)
    (a, _), (b, onem) = s["Fiyat özellikleri"], s["Fiyat + haber duygusu"]
    print(f"Değerlendirilen dönem: {b.index[0].date()} – {b.index[-1].date()}, {len(b)} gün")
    for ad, (r, _) in s.items():
        d = yon_degerlendir(r, ufuk=UFUK)
        print(f"  {ad:<24} doğruluk %{d['dogruluk']:.1f}  p={d['p_degeri']:.3f}  → {yon_hukmu(d)}")
    k = yon_karsilastir(a, b, ufuk=UFUK)
    print(f"\nSONUÇ: {karsilastirma_hukmu(k)}")
    print("Duygu özelliklerinin modeldeki payı (bilgi kazancı %): "
          + ", ".join(f"{o} {onem.get(o, 0):.1f}" for o in ("duygu_1", "duygu_5", "bildirim_5")))
    print("Bu sonuçlar bilgilendirme amaçlıdır, yatırım tavsiyesi değildir.")
