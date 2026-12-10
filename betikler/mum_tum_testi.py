"""Tüm mum formasyonlarının (src/tahmin/mum_katalog.py) BIST geçmişindeki başarısı.

İzlenen hisseler + BIST 500, son 5 yıl. Sonuç `src/tahmin/mum_istatistik.json`
dosyasına yazılır: tahmin ekranındaki mum puanı ve "Tüm mum formasyonları" listesi
bu dosyadan okunur. Yöntem: src/tahmin/mum_istatistik.py başındaki açıklama.
İnternet gerekir (yfinance); veri önbellekte varsa oradan okunur.

Proje klasöründen:  python betikler/mum_tum_testi.py [SEMBOL ...]
"""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd  # noqa: E402

from src.tahmin.mum_istatistik import ileri_getiri, istatistik, olaylar  # noqa: E402
from src.tahmin.mum_katalog import GRUPLAR, KATALOG  # noqa: E402

CIKTI = Path(__file__).resolve().parents[1] / "src" / "tahmin" / "mum_istatistik.json"


def rapor(veriler: dict[str, pd.DataFrame]) -> dict:
    o, g = [], []
    for sembol, df in veriler.items():
        df = df.copy()
        df.index = pd.to_datetime(df.index)
        o.append(olaylar(df, sembol))
        g.append(ileri_getiri(df))
    ist = istatistik(pd.concat(o), pd.concat(g))
    ist["hisse_sayisi"] = len(veriler)
    ist["olusturma"] = date.today().isoformat()
    return ist


def _s(x, b=1):
    return "–" if x is None or pd.isna(x) else f"{x:.{b}f}".replace(".", ",")


def markdown_tablo(ist: dict) -> str:
    f = ist["formasyonlar"]
    satir = ["| Formasyon | Yön | Olay | 5 gün sonra yükselen (%) | İsabet / baz (%) | "
             "Doğrulama olay | Doğrulama isabet / baz (%) | p (doğrulama) | Sonuç |",
             "|---|---|---|---|---|---|---|---|---|"]
    for grup, baslik in GRUPLAR.items():
        satir.append(f"| **{baslik}** | | | | | | | | |")
        for m in KATALOG:
            if m["grup"] != grup:
                continue
            r = f[m["kod"]]
            yon = {1: "↑", -1: "↓", 0: "–"}[m["yon"]]
            isabet = (f"{_s(r.get('isabet'))} / {_s(r.get('baz_isabet'))}" if m["yon"] else "–")
            dog = (f"{_s(r.get('dogrulama_isabet'))} / {_s(r.get('dogrulama_baz'))}"
                   if m["yon"] else "–")
            satir.append(f"| {m['ad']} | {yon} | {r['olay']} | {_s(r['yukselis'])} | {isabet} | "
                         f"{r['dogrulama_olay']} | {dog} | {_s(r.get('dogrulama_p'), 4)} | "
                         f"{r['sonuc']} |")
    return "\n".join(satir)


def _jsonlu(x):
    if isinstance(x, dict):
        return {k: _jsonlu(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_jsonlu(v) for v in x]
    if isinstance(x, float) and pd.isna(x):
        return None
    if hasattr(x, "item"):
        return _jsonlu(x.item())
    return x


if __name__ == "__main__":
    from src.disa_aktar import IZLENECEKLER_DOSYASI, sicrama_sonrasi
    from src.toplayici import EVREN_DOSYASI, birlesik_semboller
    from src.veri import gunluk_veri_getir, sembol_normallestir

    semboller = sys.argv[1:] or birlesik_semboller(IZLENECEKLER_DOSYASI, EVREN_DOSYASI)
    veriler = {}
    for i, s in enumerate(semboller, 1):
        try:
            df, _ = sicrama_sonrasi(gunluk_veri_getir(sembol_normallestir(s)))
            if len(df) >= 60:
                veriler[s] = df
            print(f"  {i}/{len(semboller)} {s}: {len(df)} gün", file=sys.stderr, flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"  ✗ {s}: {e}", file=sys.stderr, flush=True)
    ist = rapor(veriler)
    CIKTI.write_text(json.dumps(_jsonlu(ist), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"\n{ist['hisse_sayisi']} hisse, {ist['donem'][0]} – {ist['donem'][1]}, "
          f"doğrulama {ist['bolme']} sonrası. Tüm günlerin %{_s(ist['baz_yukselis'])}'i "
          f"5 gün sonra yükseldi. Keşif eşiği p < {ist['kesif_esigi']:.5f} "
          f"({ist['test_edilen']} formasyon), keşfi geçen {ist['kesifte_gecen']}, "
          f"doğrulama eşiği p < {ist['dogrulama_esigi']:.5f}.\n")
    print(markdown_tablo(ist))
    print(f"\n→ {CIKTI}")
