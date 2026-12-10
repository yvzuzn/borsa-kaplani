"""Büyük yatırımcıların kuralları gerçek BIST verisinde işe yarıyor mu? (dürüst backtest)

Soru (Yavuz, 2026-12-10): "En büyük borsacıların kitaplarını oku, taktiklerine bak, önerilerde
etkili olsun." Kurallar src/tahmin/ustalar.py'de; burada her biri BIST 500 hisselerinin geçmişinde
sınanır.

Yöntem
- Sinyal günü kapanışta alındığı varsayılır; h iş günü sonraki kapanışla kıyaslanır (h = 5, 20, 60).
- "Fazla getiri" = hissenin getirisi − aynı gün tüm hisselerin ortalama getirisi. Böylece TL
  enflasyonu ve genel piyasa yönü çıkar; kuralın hisse SEÇMEYE katkısı ölçülür.
- Her gün sinyal veren hisselerin ortalama fazla getirisi alınır; örtüşme olmasın diye yalnız her
  h. gün kullanılır (bağımsız örnekler) ve ortalamanın 0'dan büyük olduğu tek örneklem t testiyle
  sınanır. Kural × ufuk sayısı kadar Bonferroni düzeltmesi yapılır.
- "İşe yarıyor" için: p < Bonferroni eşiği VE ilk yarı ile ikinci yarı dönemde ortalama > 0.
- Günlük |getiri| > %25 olan pencereler (bölünme/veri hatası; BIST limiti ±%10) atlanır.
- Uyarı: yalnız bugün BIST 500'de olan hisseler var (batanlar yok, hayatta kalan yanlılığı).

Kullanım (internet gerekir; bulut ortamında Yahoo kapalı, GitHub Actions'ta çalıştırıldı):
    python betikler/ustalar_testi.py [--baslangic 2014-01-01]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import ttest_1samp

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.tahmin import ustalar as u  # noqa: E402

UFUKLAR = (5, 20, 60)
ALFA = 0.05
BOZUK = 0.25
EN_AZ_HISSE = 30      # bir gün kesit ortalaması için en az bu kadar geçerli hisse
GR_ESIK = 0.80        # O'Neil: RS puanı ≥ 80
MINERVINI_GR = 0.70   # Minervini: trend şablonunda RS ≥ 70
ZARAR_KES = 0.08
SEYREK = 20


# --- Veri -------------------------------------------------------------------------

def indir(semboller: list[str], baslangic: str) -> dict[str, pd.DataFrame]:
    import yfinance as yf
    ham = yf.download([s + ".IS" for s in semboller], start=baslangic, auto_adjust=True,
                      group_by="ticker", threads=True, progress=False)
    adlar = {"Open": "acilis", "High": "en_yuksek", "Low": "en_dusuk", "Close": "kapanis",
             "Volume": "hacim"}
    cikti = {}
    for s in semboller:
        try:
            df = ham[s + ".IS"].rename(columns=adlar)[list(adlar.values())].dropna(subset=["kapanis"])
        except KeyError:
            continue
        if len(df) > u.YIL + 60:
            df.index = pd.Index([t.date() for t in df.index], name="tarih")
            cikti[s] = df
    return cikti


def endeks_indir(baslangic: str) -> pd.Series:
    import yfinance as yf
    h = yf.Ticker("XU100.IS").history(start=baslangic, auto_adjust=True)["Close"]
    h.index = pd.Index([t.date() for t in h.index], name="tarih")
    return h


# --- Panel -----------------------------------------------------------------------

def panel_kur(veriler: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Tarih × hisse tabloları: her kural (bool), kapanış, gelecekteki ham ve fazla getiriler."""
    kapanis = pd.DataFrame({s: d["kapanis"] for s, d in veriler.items()}).sort_index()
    kural = {ad: {} for ad in u.KURAL_ADLARI}
    gg = {}
    for s, d in veriler.items():
        k = u.kurallar(d)
        for ad in u.KURAL_ADLARI:
            kural[ad][s] = k[ad]
        gg[s] = u.goreli_guc_puani(d)
    p = {ad: pd.DataFrame(v).reindex(kapanis.index).fillna(False).astype(bool)
         for ad, v in kural.items()}
    sira = u.yuzdelik_sira(pd.DataFrame(gg).reindex(kapanis.index))
    p["goreli_guc"] = sira >= GR_ESIK
    p["minervini_tam"] = p["trend_sablonu"] & (sira >= MINERVINI_GR)
    p["oneil_tam"] = p["zirve_kirilimi"] & (sira >= GR_ESIK)
    p["kapanis"] = kapanis
    gunluk = kapanis.pct_change(fill_method=None).abs()
    for h in UFUKLAR:
        ham = kapanis.shift(-h) / kapanis - 1
        bozuk = gunluk[::-1].rolling(h, min_periods=1).max()[::-1].shift(-1) > BOZUK
        ham = ham.mask(bozuk)
        gecerli = ham.notna().sum(axis=1)
        ort = ham.mean(axis=1).where(gecerli >= EN_AZ_HISSE)
        p[f"ham{h}"] = ham
        p[f"ort{h}"] = ort
        p[f"fazla{h}"] = ham.sub(ort, axis=0)
    return p


SINANAN = u.KURAL_ADLARI + ("goreli_guc", "minervini_tam", "oneil_tam")
BASLIKLAR = {**u.KURAL_BASLIKLARI,
             "minervini_tam": "Minervini tam (trend şablonu + RS ≥ 70)",
             "oneil_tam": "O'Neil tam (hacimli zirve kırılımı + RS ≥ 80)"}


def kural_olcumu(p: dict, ad: str, h: int) -> dict:
    s = p[ad]
    f = p[f"fazla{h}"]
    gun = f.where(s).mean(axis=1)                         # sinyal verenlerin günlük ortalaması
    olay = int((s & f.notna()).to_numpy().sum())
    isabet = float((f.where(s) > 0).to_numpy().sum() / olay) if olay else np.nan
    ornek = gun.iloc[::h].dropna()
    if len(ornek) < 10:
        return {"kural": ad, "ufuk": h, "olay": olay, "ornek": len(ornek), "fazla": np.nan,
                "isabet": isabet, "p": np.nan, "ilk": np.nan, "ikinci": np.nan}
    yari = len(ornek) // 2
    p_deger = ttest_1samp(ornek, 0, alternative="greater").pvalue
    return {"kural": ad, "ufuk": h, "olay": olay, "ornek": len(ornek),
            "fazla": float(ornek.mean()), "isabet": isabet, "p": float(p_deger),
            "ilk": float(ornek.iloc[:yari].mean()), "ikinci": float(ornek.iloc[yari:].mean()),
            "donem": (ornek.index[0], ornek.index[yari], ornek.index[-1])}


def tablo(p: dict) -> pd.DataFrame:
    t = pd.DataFrame([kural_olcumu(p, ad, h) for ad in SINANAN for h in UFUKLAR])
    esik = ALFA / len(t)
    t["sonuc"] = [
        "İşe yarıyor" if (r.p < esik and r.ilk > 0 and r.ikinci > 0)
        else ("Ters çalışıyor" if (r.fazla < 0 and (1 - r.p) < esik) else "İşe yaramıyor")
        for r in t.itertuples()]
    t.attrs["esik"] = esik
    return t


def piyasa_yonu(p: dict, endeks: pd.Series, h: int = 20) -> pd.DataFrame:
    """O'Neil 'M': BIST 100 200 günlük ortalamasının üstündeyken / altındayken sinyallerin
    ortalama HAM getirisi ve tüm hisselerin ortalama ham getirisi."""
    e = endeks.reindex(p["kapanis"].index).ffill()
    yukari = e > e.rolling(200, min_periods=200).mean()
    satir = []
    for ad in SINANAN:
        gun = p[f"ham{h}"].where(p[ad]).mean(axis=1)
        for durum, maske in (("yükselişte", yukari), ("düşüşte", ~yukari)):
            o = gun[maske].iloc[::h].dropna()
            hepsi = p[f"ort{h}"][maske].iloc[::h].dropna()
            satir.append({"kural": ad, "piyasa": durum, "sinyal": o.mean(), "tum": hepsi.mean(),
                          "ornek": len(o)})
    return pd.DataFrame(satir)


def zarar_kes_olcumu(p: dict, ad: str, ufuk: int = 60) -> dict:
    """Sinyal olaylarında (aynı hissede ≥ 20 gün arayla) %8 zarar kes kuralı ile ve onsuz getiri."""
    k = p["kapanis"]
    gecerli = p[f"ham{ufuk}"].notna()
    duz, kesli = [], []
    for s in k.columns:
        seri = k[s].to_numpy()
        son = -10**9
        for i in np.flatnonzero((p[ad][s] & gecerli[s]).to_numpy()):
            if i - son < SEYREK:
                continue
            son = i
            duz.append(seri[i + ufuk] / seri[i] - 1)
            kesli.append(u.zarar_kesli_getiri(seri, i, ufuk, ZARAR_KES))
    duz, kesli = np.array(duz), np.array(kesli)
    if not len(duz):
        return {"kural": ad, "olay": 0}
    return {"kural": ad, "olay": len(duz), "ort": duz.mean(), "ort_kesli": kesli.mean(),
            "medyan": np.median(duz), "medyan_kesli": np.median(kesli),
            "kotu5": np.percentile(duz, 5), "kotu5_kesli": np.percentile(kesli, 5),
            "kesilen": float((kesli != duz).mean())}


# --- Rapor -----------------------------------------------------------------------

def _y(x, isaret=True):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    return (f"{x * 100:+.2f}" if isaret else f"{x * 100:.1f}").replace(".", ",")


def rapor(t: pd.DataFrame, m: pd.DataFrame | None, z: list[dict], hisse: int) -> str:
    L = [f"Hisse sayısı: {hisse}. Bonferroni eşiği: {t.attrs['esik']:.4f}.".replace(".", ",", 1), "",
         "| Kural | Ufuk (gün) | Olay | Bağımsız örnek | Fazla getiri (%) | Fazla > 0 oranı (%) | p | İlk yarı (%) | İkinci yarı (%) | Sonuç |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for r in t.itertuples():
        L.append(f"| {BASLIKLAR[r.kural]} | {r.ufuk} | {r.olay} | {r.ornek} | {_y(r.fazla)} | "
                 f"{_y(r.isabet, False)} | {r.p:.4f} | {_y(r.ilk)} | {_y(r.ikinci)} | {r.sonuc} |")
    d = t.dropna(subset=["p"]).iloc[0].get("donem")
    if isinstance(d, tuple):
        L += ["", f"Dönem: {d[0]} – {d[2]}; ikinci yarı {d[1]} itibarıyla."]
    if m is not None:
        L += ["", "### Piyasa yönü (O'Neil 'M'), 20 günlük HAM getiri (%)", "",
              "| Kural | BIST 100 | Sinyal | Tüm hisseler | Örnek |", "|---|---|---|---|---|"]
        for r in m.itertuples():
            L.append(f"| {BASLIKLAR[r.kural]} | {r.piyasa} | {_y(r.sinyal)} | {_y(r.tum)} | {r.ornek} |")
    L += ["", f"### %{ZARAR_KES * 100:.0f} zarar kes (60 gün tutma, HAM getiri %)", "",
          "| Kural | Olay | Ort. | Ort. (zarar kesli) | Medyan | Medyan (kesli) | En kötü %5 | En kötü %5 (kesli) | Kesilen (%) |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in z:
        if r["olay"]:
            L.append(f"| {BASLIKLAR[r['kural']]} | {r['olay']} | {_y(r['ort'])} | {_y(r['ort_kesli'])} | "
                     f"{_y(r['medyan'])} | {_y(r['medyan_kesli'])} | {_y(r['kotu5'])} | "
                     f"{_y(r['kotu5_kesli'])} | {_y(r['kesilen'], False)} |")
    L += ["", "Bilgilendirme amaçlıdır, yatırım tavsiyesi değildir."]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--baslangic", default="2014-01-01")
    ap.add_argument("--evren", default="bist500.txt")
    a = ap.parse_args(argv)
    semboller = [x.strip().upper() for x in Path(a.evren).read_text(encoding="utf-8").splitlines()
                 if x.strip() and not x.startswith("#")]
    veriler = indir(semboller, a.baslangic)
    print(f"{len(veriler)} hisse indirildi.", file=sys.stderr)
    p = panel_kur(veriler)
    t = tablo(p)
    try:
        m = piyasa_yonu(p, endeks_indir(a.baslangic))
    except Exception as hata:  # endeks alınamazsa rapor yine çıkar
        print(f"Endeks alınamadı: {hata}", file=sys.stderr)
        m = None
    z = [zarar_kes_olcumu(p, ad) for ad in SINANAN]
    print("=====RAPOR=====")
    print(rapor(t, m, z, len(veriler)))
    print("=====SON=====")


if __name__ == "__main__":
    main()
