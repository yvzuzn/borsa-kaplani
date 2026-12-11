"""Graham, Buffett, Lynch, Piotroski, Greenblatt ve değer kuralları BIST'te işe yarıyor mu?

Soru (Yavuz, 2026-12-11): bilanço ve temel analiz; geçmişten backtest, tutanlar uzun vade puanına.
Kurallar src/temel.py'de; veri src/bilanco.py'nin topladığı `bilanco/` klasörü (İş Yatırım).

Yöntem
- Her ay sonunda, her hisse için o gün BİLİNEN son bilanço kullanılır (yayın tarihi temkinli:
  dönem sonu + 60/75/100 gün; src/temel.py: yayin_tarihi) ve o günkü gerçek piyasa değeri.
- Kuralı sağlayan hisselerin sonraki 3, 6 ve 12 aylık getirisi, aynı ay bilançosu olan TÜM
  hisselerin eşit ağırlıklı ortalamasıyla kıyaslanır ("fazla getiri"): enflasyon ve piyasa yönü çıkar.
- Her ay bir ölçüm (kuralı sağlayan en az 5 hisse); aylar örtüştüğü için standart hata
  Newey-West (gecikme = ufuk − 1) ile, iki yönlü t testi. Kural × ufuk sayısı kadar Bonferroni.
- "İşe yarıyor": p < Bonferroni eşiği, aşırı uçlar kırpılınca da (%1–%99), ve ilk yarı ile ikinci
  yarı dönemde aynı yönde. Olumsuz yönde tutan kural (ör. zarar eden şirket) puandan düşer.
- Getiri, temettü ve bedelsize göre düzeltilmiş kapanıştan; oranı 0,05–20 dışındaki getiriler
  (veri hatası) atlanır.
- Uyarı: yalnız bugün BIST 500'de olan hisseler var (batanlar yok, hayatta kalan yanlılığı).

Kullanım (internet gerekir: TÜFE için TCMB; bilanço klasörü önceden toplanmış olmalı):
    python betikler/temel_testi.py --klasor bilanco [--json sonuc.json]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t as t_dagilimi

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import bilanco as b  # noqa: E402
from src import temel as t  # noqa: E402

UFUKLAR = (3, 6, 12)
ALFA = 0.05
EN_AZ = 5
KIRP = (0.01, 0.99)


def tufe_getir() -> dict:
    from src.kiyas_aktar import tcmb_tufe_sayfasi, tufe_ayliklari, tufe_endeksi
    noktalar = tufe_endeksi(tufe_ayliklari(tcmb_tufe_sayfasi()))
    return {n[0][:7]: n[1] for n in noktalar}


def panel(kayitlar: dict, tufe: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(oran paneli: satır = (ay, sembol)), (getiri tablosu: ay × sembol düzeltilmiş fiyat)."""
    fiyatlar, satirlar = {}, []
    for sembol, kayit in kayitlar.items():
        f = kayit.get("fiyat") or []
        if not f or not kayit.get("donemler"):
            continue
        fs = {r[0][:7]: (date.fromisoformat(r[0]), r[1], r[2]) for r in f}
        fiyatlar[sembol] = pd.Series({ay: v[1] for ay, v in fs.items()})
        onbellek = {}
        for ay, (gun, _, pd_) in fs.items():
            if pd_ is None or pd_ <= 0:
                continue
            bilinen = [d for d in kayit["donemler"] if t.yayin_tarihi(d) <= gun]
            if not bilinen:
                continue
            son = max(bilinen, key=t._ayir)
            if son not in onbellek:
                onbellek[son] = t.oranlar(kayit, None, tarih=gun, tufe=tufe)
            if onbellek[son] is None:
                continue
            o = t.fiyatla(onbellek[son], pd_)
            satirlar.append({"ay": ay, "sembol": sembol, **o})
    return pd.DataFrame(satirlar), pd.DataFrame(fiyatlar).sort_index()


def kurallari_isaretle(p: pd.DataFrame) -> pd.DataFrame:
    parcalar = []
    for ay, g in p.groupby("ay"):
        g = g.set_index("sembol")
        k = t.kesit_kurallari({s: r.dropna().to_dict() | {"banka": bool(r["banka"])}
                               for s, r in g.iterrows()})
        parcalar.append(pd.DataFrame.from_dict(k, orient="index").assign(ay=ay))
    return pd.concat(parcalar).rename_axis("sembol").reset_index()


def ileri_getiri(fiyat: pd.DataFrame, h: int) -> pd.DataFrame:
    oran = fiyat.shift(-h) / fiyat
    return (oran - 1).where((oran > 0.05) & (oran < 20))


def newey_west_t(x: np.ndarray, gecikme: int) -> tuple[float, float]:
    x = np.asarray(x, float)
    n = len(x)
    if n < 8:
        return math.nan, math.nan
    e = x - x.mean()
    var = e @ e / n
    for k in range(1, min(gecikme, n - 1) + 1):
        var += 2 * (1 - k / (gecikme + 1)) * (e[k:] @ e[:-k]) / n
    se = math.sqrt(max(var, 1e-18) / n)
    tt = x.mean() / se
    return tt, 2 * t_dagilimi.sf(abs(tt), n - 1)


def kural_olcumu(isaret: pd.DataFrame, getiri: pd.DataFrame, ad: str, h: int) -> dict:
    uzun = getiri.stack().rename("getiri").reset_index()
    uzun.columns = ["ay", "sembol", "getiri"]
    m = isaret[["ay", "sembol", ad]].merge(uzun, on=["ay", "sembol"])
    m = m.dropna(subset=["getiri"])
    m["fazla"] = m["getiri"] - m.groupby("ay")["getiri"].transform("mean")
    alt, ust = m["fazla"].quantile(KIRP[0]), m["fazla"].quantile(KIRP[1])
    m["kirpik"] = m["fazla"].clip(alt, ust)
    sec = m[m[ad] == True]  # noqa: E712
    aylik = sec.groupby("ay").agg(fazla=("fazla", "mean"), kirpik=("kirpik", "mean"),
                                  n=("fazla", "size"), isabet=("fazla", lambda s: (s > 0).mean()))
    aylik = aylik[aylik["n"] >= EN_AZ]
    if len(aylik) < 12:
        return {"kural": ad, "ufuk": h, "ay": len(aylik), "yetersiz": True}
    tt, p = newey_west_t(aylik["fazla"].values, h - 1)
    tk, pk = newey_west_t(aylik["kirpik"].values, h - 1)
    yari = len(aylik) // 2
    return {"kural": ad, "ufuk": h, "ay": len(aylik), "ort_hisse": float(aylik["n"].mean()),
            "fazla": float(aylik["fazla"].mean() * 100), "kirpik": float(aylik["kirpik"].mean() * 100),
            "isabet": float(aylik["isabet"].mean() * 100), "t": tt, "p": p, "p_kirpik": pk,
            "ilk_yari": float(aylik["fazla"].iloc[:yari].mean() * 100),
            "ikinci_yari": float(aylik["fazla"].iloc[yari:].mean() * 100),
            "ilk_ay": aylik.index[0], "son_ay": aylik.index[-1]}


def degerlendir(sonuclar: list[dict]) -> list[dict]:
    esik = ALFA / max(1, len(sonuclar))
    for r in sonuclar:
        if r.get("yetersiz"):
            r["sonuc"] = "yetersiz veri"
            continue
        ayni_yon = np.sign(r["ilk_yari"]) == np.sign(r["ikinci_yari"]) == np.sign(r["fazla"])
        tutar = r["p"] < esik and r["p_kirpik"] < esik and ayni_yon
        r["esik"] = esik
        r["sonuc"] = ("işe yarıyor" if r["fazla"] > 0 else "olumsuz işaret") if tutar else "anlamsız"
    return sonuclar


def rapor(sonuclar: list[dict], hisse: int) -> str:
    satir = ["| Kural | Ufuk (ay) | Ay | Ort. hisse | Fazla getiri % | Kırpık % | İsabet % | "
             "p | 1. yarı % | 2. yarı % | Sonuç |", "|" + "---|" * 11]
    for r in sonuclar:
        if r.get("yetersiz"):
            satir.append(f"| {t.KURAL_BASLIKLARI[r['kural']]} | {r['ufuk']} | {r['ay']} | | | | | | | | yetersiz veri |")
            continue
        satir.append(f"| {t.KURAL_BASLIKLARI[r['kural']]} | {r['ufuk']} | {r['ay']} | {r['ort_hisse']:.0f} | "
                     f"{r['fazla']:+.2f} | {r['kirpik']:+.2f} | {r['isabet']:.1f} | {r['p']:.2g} | "
                     f"{r['ilk_yari']:+.2f} | {r['ikinci_yari']:+.2f} | {r['sonuc']} |")
    return f"{hisse} hisse.\n\n" + "\n".join(satir)


def main(argv=None):
    ayrac = argparse.ArgumentParser()
    ayrac.add_argument("--klasor", default="bilanco")
    ayrac.add_argument("--json", default=None)
    args = ayrac.parse_args(argv)
    kayitlar = b.hepsini_oku(Path(args.klasor))
    tufe = tufe_getir()
    print(f"TÜFE {min(tufe)} – {max(tufe)}, {len(kayitlar)} hisse", flush=True)
    p, fiyat = panel(kayitlar, tufe)
    print(f"panel: {len(p)} satır, {p['ay'].nunique()} ay ({p['ay'].min()} – {p['ay'].max()})", flush=True)
    isaret = kurallari_isaretle(p)
    for ad in t.KURAL_ADLARI:
        print(f"  {ad}: ortalama {isaret.groupby('ay')[ad].apply(lambda s: (s == True).sum()).mean():.0f} "  # noqa: E712
              f"hisse/ay sağlıyor", flush=True)
    sonuclar = []
    for h in UFUKLAR:
        g = ileri_getiri(fiyat, h)
        for ad in t.KURAL_ADLARI:
            sonuclar.append(kural_olcumu(isaret, g, ad, h))
    sonuclar = degerlendir(sonuclar)
    print(rapor(sonuclar, p["sembol"].nunique()))
    if args.json:
        Path(args.json).write_text(json.dumps(sonuclar, ensure_ascii=False, indent=1, default=str))
    print("JSON " + json.dumps(sonuclar, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
