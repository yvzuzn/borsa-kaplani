"""Portföy risk araçlarının dayandığı ölçümler (gerçek BIST 500 verisi).

Soru (Yavuz, 2026-12-10): portföyde zarar-kes uyarısı, pozisyon büyüklüğü hesabı ve tek hisse /
sektöre fazla yüklenme uyarısı. Uygulamada gösterilen her sayı ölçülmüş olmalı; bu betik:

- Her hissenin sektörünü (Yahoo) Türkçe adla toplar,
- Her hisse için "kötü dönem" düşüşünü ölçer: 60 iş günlük getirilerin en kötü %5'lik dilimi
  (2014'ten bugüne). Günlük |getiri| > %25 içeren pencereler (bölünme/veri hatası) atlanır,
- Her sektörün eşit ağırlıklı sepeti için aynı ölçüyü verir,
- 5 hisselik sepetleri karşılaştırır: aynı sektörden 5 hisse ile 5 farklı sektörden 5 hisse.
  Fark, sektöre yüklenmenin gerçek bedelidir.

Kullanım (internet gerekir; bulut ortamında Yahoo kapalı, GitHub Actions'ta çalıştırılır):
    python betikler/risk_olcumu.py --cikti risk_olcum.json
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parents[1]
BOZUK = 0.25
GUN = 60
YUZDELIK = 0.05

SEKTORLER_TR = {
    "Financial Services": "Finans",
    "Industrials": "Sanayi",
    "Basic Materials": "Temel malzeme",
    "Consumer Cyclical": "Dayanıklı tüketim",
    "Consumer Defensive": "Temel tüketim",
    "Real Estate": "Gayrimenkul",
    "Utilities": "Enerji dağıtım ve üretim",
    "Energy": "Enerji (petrol, gaz)",
    "Technology": "Teknoloji",
    "Communication Services": "İletişim",
    "Healthcare": "Sağlık",
}


def sektor_tr(ad: str | None) -> str | None:
    if not ad:
        return None
    return SEKTORLER_TR.get(ad, ad)


def _gecerli_getiriler(kapanis: pd.Series, gun: int) -> pd.Series:
    k = kapanis.dropna().astype(float).reset_index(drop=True)
    gunluk = k.pct_change()
    bozuk = (gunluk.abs() > BOZUK).astype(int)
    # Pencerede (t-gun, t] aralığında bozuk gün varsa o pencere atlanır.
    bozuk_pencere = bozuk.rolling(gun, min_periods=1).sum() > 0
    getiri = k / k.shift(gun) - 1
    return getiri[~bozuk_pencere].dropna()


def kotu_donem_getirisi(kapanis: pd.Series, gun: int = GUN, yuzdelik: float = YUZDELIK) -> float:
    """gun iş günlük getirilerin en kötü yuzdelik dilimi (ör. -0.34 = %34 düşüş)."""
    g = _gecerli_getiriler(kapanis, gun)
    return float(g.quantile(yuzdelik)) if len(g) else float("nan")


def sepet_kapanisi(kapanislar: pd.DataFrame) -> pd.Series:
    """Her gün eşit ağırlığa dönen sepetin endeksi (1'den başlar). Bozuk günler 0 sayılır."""
    gunluk = kapanislar.astype(float).pct_change()
    gunluk = gunluk.where(gunluk.abs() <= BOZUK)
    ort = gunluk.mean(axis=1, skipna=True).fillna(0.0)
    return (1 + ort).cumprod()


def sepet_karsilastir(kapanislar: pd.DataFrame, sektorler: dict[str, str], adet: int = 5,
                      deneme: int = 300, tohum: int = 42) -> dict:
    """adet hisselik rastgele sepetlerin kötü dönem getirisi: aynı sektör / farklı sektörler."""
    rng = np.random.default_rng(tohum)
    gruplar: dict[str, list[str]] = {}
    for s in kapanislar.columns:
        if sektorler.get(s):
            gruplar.setdefault(sektorler[s], []).append(s)
    buyukler = [g for g, uyeler in gruplar.items() if len(uyeler) >= adet]
    if not buyukler or len(gruplar) < adet:
        return {"ayni_sektor": float("nan"), "farkli_sektor": float("nan"), "deneme": 0}
    ayni, farkli = [], []
    for _ in range(deneme):
        g = rng.choice(buyukler)
        secim = list(rng.choice(gruplar[g], adet, replace=False))
        ayni.append(kotu_donem_getirisi(sepet_kapanisi(kapanislar[secim])))
        sekler = rng.choice(list(gruplar), adet, replace=False)
        secim = [rng.choice(gruplar[x]) for x in sekler]
        farkli.append(kotu_donem_getirisi(sepet_kapanisi(kapanislar[secim])))
    return {"ayni_sektor": float(np.nanmean(ayni)), "farkli_sektor": float(np.nanmean(farkli)),
            "deneme": deneme}


def js_modulu(sonuc: dict) -> str:
    govde = json.dumps(sonuc, ensure_ascii=False, separators=(",", ":"))
    return ("// Otomatik üretildi: python betikler/risk_olcumu.py --js web/src/risk_verisi.js\n"
            "// Gerçek BIST 500 verisiyle ölçüm; elle değiştirme, betiği yeniden çalıştır.\n"
            f"export const RISK_OLCUMU = {govde};\n")


# --- Veri (internet) ----------------------------------------------------------------

def semboller() -> list[str]:
    hepsi = []
    for dosya in ("bist500.txt", "izlenecekler.txt"):
        for satir in (KOK / dosya).read_text(encoding="utf-8").splitlines():
            s = satir.split("#")[0].strip().upper()
            if s and s not in hepsi:
                hepsi.append(s)
    return hepsi


def kapanislari_indir(liste: list[str], baslangic: str) -> pd.DataFrame:
    import yfinance as yf
    ham = yf.download([s + ".IS" for s in liste], start=baslangic, auto_adjust=True,
                      group_by="ticker", threads=True, progress=False)
    kol = {}
    for s in liste:
        try:
            k = ham[s + ".IS"]["Close"].dropna()
        except KeyError:
            continue
        if len(k) > GUN * 3:
            kol[s] = k
    return pd.DataFrame(kol).sort_index()


def sektorleri_getir(liste: list[str]) -> dict[str, str | None]:
    import yfinance as yf

    def bir(s):
        try:
            return s, sektor_tr(yf.Ticker(s + ".IS").info.get("sector"))
        except Exception:  # noqa: BLE001 - tek hissenin hatası ölçümü durdurmaz
            return s, None

    with ThreadPoolExecutor(8) as havuz:
        return dict(havuz.map(bir, liste))


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--baslangic", default="2014-01-01")
    p.add_argument("--cikti", default="risk_olcum.json")
    p.add_argument("--js", help="web için ES modülü (ör. web/src/risk_verisi.js)")
    a = p.parse_args(argv)

    liste = semboller()
    kapanislar = kapanislari_indir(liste, a.baslangic)
    sektorler = sektorleri_getir(liste)
    print(f"{len(liste)} sembol, {kapanislar.shape[1]} hissede fiyat, "
          f"{sum(1 for v in sektorler.values() if v)} hissede sektör")

    hisseler = {}
    for s in liste:
        kotu = kotu_donem_getirisi(kapanislar[s]) if s in kapanislar else float("nan")
        hisseler[s] = {"sektor": sektorler.get(s),
                       "kotu60": None if np.isnan(kotu) else round(kotu * 100, 1)}

    sek_sonuc = {}
    for ad in sorted({v for v in sektorler.values() if v}):
        uyeler = [s for s in kapanislar.columns if sektorler.get(s) == ad]
        if len(uyeler) >= 3:
            sek_sonuc[ad] = {"adet": len(uyeler),
                             "kotu60": round(kotu_donem_getirisi(sepet_kapanisi(kapanislar[uyeler])) * 100, 1)}

    tekler = [v["kotu60"] for v in hisseler.values() if v["kotu60"] is not None]
    karsilastirma = sepet_karsilastir(kapanislar, {s: v["sektor"] for s, v in hisseler.items()}, adet=5)
    ozet = {
        "tek_hisse_medyan": round(float(np.median(tekler)), 1),
        "piyasa_sepeti": round(kotu_donem_getirisi(sepet_kapanisi(kapanislar)) * 100, 1),
        "bes_hisse_ayni_sektor": round(karsilastirma["ayni_sektor"] * 100, 1),
        "bes_hisse_farkli_sektor": round(karsilastirma["farkli_sektor"] * 100, 1),
        "deneme": karsilastirma["deneme"],
    }
    sonuc = {
        "olcum_tarihi": date.today().isoformat(),
        "donem": [str(kapanislar.index.min().date()), str(kapanislar.index.max().date())],
        "yontem": f"{GUN} iş günlük getirilerin en kötü %{int(YUZDELIK * 100)}'lik dilimi",
        "ozet": ozet, "sektorler": sek_sonuc, "hisseler": hisseler,
    }
    Path(a.cikti).write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.js:
        Path(a.js).write_text(js_modulu(sonuc), encoding="utf-8")
    print(json.dumps({k: sonuc[k] for k in ("donem", "ozet", "sektorler")}, ensure_ascii=False, indent=1))
    eksik = [s for s, v in hisseler.items() if not v["sektor"]]
    print(f"Sektörü bulunamayan {len(eksik)} hisse: {' '.join(eksik)}")


if __name__ == "__main__":
    sys.exit(main())
