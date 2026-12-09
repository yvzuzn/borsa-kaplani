"""Beklenen % değişim modelinin (src/tahmin/beklenen.py) gerçek veride geçmiş isabeti.

Her hisse için 1 ve 5 iş günü sonrası: yön doğruluğu / hep çoğunluk yönü, ortalama
hata / "değişmez" (%0) hatası, %80 aralık isabeti ve hüküm. Bonferroni eşiği
uygulamadaki gibi: 0,05 / (hisse × 8). İnternet gerekir (yfinance).

Proje klasöründen çalıştır:  python betikler/beklenen_backtest.py [SEMBOL ...]
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd  # noqa: E402

from src.ayarlar import MUM_TEST_HISSELERI  # noqa: E402
from src.tahmin.beklenen import UFUKLAR, beklenen_degisim  # noqa: E402

HISSE_BASI_TEST = 8


def satirlar(df: pd.DataFrame, sembol: str, esik: float) -> list[dict]:
    sonuc = []
    for u in UFUKLAR:
        g = beklenen_degisim(df, u, esik)
        if g is None:
            continue
        sonuc.append({
            "Hisse": sembol, "Ufuk": u, "Beklenen (%)": round(g["yuzde"], 2),
            "%80 aralık": f"{g['alt_yuzde']:+.2f} / {g['ust_yuzde']:+.2f}",
            "Yön (%)": round(g["yon_dogrulugu"], 1), "Hep çoğunluk (%)": round(g["taban"], 1),
            "p yön": round(g["yon_p"], 4), "Ort. hata": round(g["mae"], 2),
            "Değişmez hata": round(g["mae_referans"], 2), "p hata": round(g["mae_p"], 4),
            "Aralık tuttu (%)": round(g["aralik_isabeti"], 1),
            "Aralık güvenilir": g["aralik_guvenilir"], "Gün": g["ornek"], "Hüküm": g["etiket"],
        })
    return sonuc


def main(argv=None):
    from src.veri import gunluk_veri_getir, sembol_normallestir

    semboller = (argv if argv else list(MUM_TEST_HISSELERI))
    esik = 0.05 / (len(semboller) * HISSE_BASI_TEST)
    tum, bas = [], time.time()
    for s in semboller:
        try:
            df = gunluk_veri_getir(sembol_normallestir(s))
            tum += satirlar(df, s, esik)
        except Exception as hata:  # tek hisse hatası diğerlerini durdurmasın
            print(f"✗ {s}: {hata}", file=sys.stderr)
    t = pd.DataFrame(tum)
    print(f"Bonferroni eşiği: {esik:.6f} · süre {time.time() - bas:.1f} sn\n")
    print(t.to_markdown(index=False) if hasattr(t, "to_markdown") else t.to_string(index=False))
    print("\nÖzet:", t.groupby("Ufuk")["Hüküm"].value_counts().to_dict())
    print("Ortalama yön doğruluğu:", t.groupby("Ufuk")["Yön (%)"].mean().round(1).to_dict(),
          "· hep çoğunluk:", t.groupby("Ufuk")["Hep çoğunluk (%)"].mean().round(1).to_dict())
    return t


if __name__ == "__main__":
    main(sys.argv[1:])
