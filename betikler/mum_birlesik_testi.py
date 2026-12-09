"""Birleşik mum analizi: formasyon + hacim + destek/direnç + trend + RSI/MACD.

1) 20 BIST hissesinin son 5 yılı: her kombinasyon, ilk %60'lık dönemde (keşif)
   Bonferroni düzeltmeli test edilir; geçenler son %40'ta (doğrulama) tekrar
   test edilir. İkisini de geçmeyen "işe yarıyor" sayılmaz.
2) LightGBM yön modeli: fiyat özellikleri ile fiyat + mum/bağlam özellikleri,
   aynı günlerde kıyaslanır (5 ve 1 günlük).

Proje klasöründen:  python betikler/mum_birlesik_testi.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd  # noqa: E402

from src.tahmin.mum import ileri_getiriler  # noqa: E402
from src.tahmin.mum_birlesik import KOMBINASYONLAR, birlesik_olaylar, iki_asamali_ozet  # noqa: E402
from src.ayarlar import HAYATTA_KALAN_UYARISI, MUM_TEST_HISSELERI  # noqa: E402
from src.tahmin.backtest import son_yillar, tarih_indeksli  # noqa: E402
from src.tahmin.yon import (  # noqa: E402
    LightGBMYonModel, karsilastirma_hukmu, walk_forward_yon, yon_karsilastir,
)

VARSAYILAN = list(MUM_TEST_HISSELERI)
UFUK = 5
ACIKLAMA = {k.ad: k.aciklama for k in KOMBINASYONLAR}


def kombinasyon_raporu(veriler):
    olaylar, getiriler = [], []
    for sembol, df in veriler.items():
        df = tarih_indeksli(df)
        olaylar.append(birlesik_olaylar(df, sembol, UFUK))
        getiriler.append(ileri_getiriler(df, UFUK))
    o = pd.concat(olaylar)
    tum = pd.concat(getiriler)
    tarihler = tum.dropna().index.sort_values()
    bolme = tarihler[int(len(tarihler) * 0.6)]
    return iki_asamali_ozet(o, tum, bolme), bolme, tarihler[0], tarihler[-1]


def lightgbm_kiyas(df, ufuk, yil=2):
    df = tarih_indeksli(df)
    a = walk_forward_yon(df, LightGBMYonModel(), 250, 20, ufuk)
    b = walk_forward_yon(df, LightGBMYonModel(), 250, 20, ufuk, mum=True)
    return yon_karsilastir(son_yillar(a, yil), son_yillar(b, yil), ufuk=ufuk), b.attrs["ozellik_onemleri"]


if __name__ == "__main__":
    from src.veri import gunluk_veri_getir, sembol_normallestir

    semboller = sys.argv[1:] or VARSAYILAN
    veriler = {}
    for s in semboller:
        try:
            veriler[s] = gunluk_veri_getir(sembol_normallestir(s))
        except Exception as e:  # noqa: BLE001
            print(f"✗ {s}: {e}")
    oz, bolme, bas, son = kombinasyon_raporu(veriler)
    print(f"\n{len(veriler)} hisse · {bas.date()} – {son.date()} · keşif < {bolme.date()} ≤ doğrulama"
          f" · {UFUK} iş günü sonrası")
    print(f"Keşifte test edilen kombinasyon: {oz.attrs['test_edilen']}, "
          f"Bonferroni eşiği p < {oz.attrs['bonferroni_esigi']:.5f}\n")
    tablo = oz.copy()
    tablo.insert(0, "açıklama", [ACIKLAMA[a] for a in tablo.index])
    kolonlar = ["açıklama", "olay_kesif", "isabet_kesif", "baz_kesif", "p_kesif",
                "olay_dogrulama", "isabet_dogrulama", "baz_dogrulama", "p_dogrulama",
                "ort_getiri_dogrulama", "sonuc"]
    with pd.option_context("display.width", 250, "display.max_columns", 20, "display.max_rows", 200):
        print(tablo[kolonlar].sort_values("p_kesif").round(4).to_string())
    print("\nSONUÇ (kombinasyonlar):", oz["sonuc"].value_counts().to_dict())
    print(HAYATTA_KALAN_UYARISI)
    print("İşe yarayanlar:", [ACIKLAMA[a] for a, s in oz["sonuc"].items() if s == "İşe yarıyor"] or "YOK")

    print("\nLightGBM: fiyat özellikleri vs fiyat + mum/hacim/destek-direnç (son 2 yıl)")
    for s in [x for x in ("THYAO", "ASELS", "GARAN", "BIMAS", "EREGL") if x in veriler]:
        for ufuk in (1, 5):
            k, onem = lightgbm_kiyas(veriler[s], ufuk)
            mum_payi = sum(onem.get(o, 0) for o in
                           ("mum_yonu", "hacim_teyit", "mum_x_hacim", "destek_uzaklik", "direnc_uzaklik"))
            print(f"  {s} {ufuk} gün: {karsilastirma_hukmu(k, eklenen='Mum özellikleri')}  (mum özelliklerinin payı %{mum_payi:.1f})")
    print("\nBu sonuçlar bilgilendirme amaçlıdır, yatırım tavsiyesi değildir.")
