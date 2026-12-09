"""Mum formasyonlarının BIST'te geçmişte işe yarayıp yaramadığını ölçer.
Her hissenin son 5 yılında görülen formasyonlar toplanır; formasyondan 5 iş günü
sonra fiyat beklenen yöne gitmiş mi, buna bakılır. İnternet gerekir (yfinance).

Proje klasöründen çalıştır:  python betikler/mum_testi.py [SEMBOL ...]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from src.tahmin.mum import ADLAR, formasyon_olaylari, formasyon_ozeti, ileri_getiriler
from src.ayarlar import HAYATTA_KALAN_UYARISI, MUM_TEST_HISSELERI  # noqa: E402

VARSAYILAN = list(MUM_TEST_HISSELERI)
UFUK = 5


def mum_raporu(veriler: dict[str, pd.DataFrame]) -> pd.DataFrame:
    olaylar, getiriler = [], []
    for sembol, df in veriler.items():
        olaylar.append(formasyon_olaylari(df, UFUK).assign(sembol=sembol))
        getiriler.append(ileri_getiriler(df, UFUK))
    oz = formasyon_ozeti(pd.concat(olaylar), pd.concat(getiriler, ignore_index=True))
    oz.index = [ADLAR[a] for a in oz.index]
    oz.columns = ["Olay", "İsabet (%)", "Herhangi bir gün (%)", "Ort. getiri (%)",
                  "p değeri", "Sonuç"]
    return oz


def yazdir(oz: pd.DataFrame, semboller: list[str]) -> None:
    print(f"\n{len(semboller)} BIST hissesi · son 5 yıl · formasyondan {UFUK} iş günü sonrası")
    print("İsabet: beklenen yöne giden olayların oranı. 'Herhangi bir gün': aynı hisselerde")
    print("rastgele bir günün o yöne gitme oranı. Formasyon bunu anlamlı biçimde aşmalı.\n")
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(oz.round({"İsabet (%)": 1, "Herhangi bir gün (%)": 1, "Ort. getiri (%)": 2,
                        "p değeri": 4}).to_string())
    ise_yarar = [a for a, s in oz["Sonuç"].items() if s == "İşe yarıyor"]
    print()
    if ise_yarar:
        print("Geçmişte anlamlı biçimde işe yarayan: " + ", ".join(ise_yarar))
    else:
        print("SONUÇ: Hiçbir formasyon, rastgele bir günden anlamlı biçimde daha iyi değil.")
    print(HAYATTA_KALAN_UYARISI)
    print("Bu sonuçlar bilgilendirme amaçlıdır, yatırım tavsiyesi değildir.")


if __name__ == "__main__":
    from src.veri import VeriHatasi, gunluk_veri_getir, sembol_normallestir

    semboller = [sembol_normallestir(s) for s in (sys.argv[1:] or VARSAYILAN)]
    veriler = {}
    for s in semboller:
        try:
            veriler[s] = gunluk_veri_getir(s)
            print(f"  {s}: {len(veriler[s])} gün", file=sys.stderr)
        except VeriHatasi as hata:
            print(f"  {s} atlandı: {hata}", file=sys.stderr)
    yazdir(mum_raporu(veriler), list(veriler))
