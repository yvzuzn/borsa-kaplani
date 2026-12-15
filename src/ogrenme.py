"""Hatalardan öğrenme: tahmin modelinin kendi yanlışlarından ders çıkaran ikinci model.

    python -m src.ogrenme          # kapanışta, tahminlerden sonra, karneden önce

Eski bilgi + yeni öğrenilen birlikte çalışır:
- Eski bilgi: her hissenin LightGBM yön modeli ve ondan ölçülen "yükselme ihtimali"
  (Tahmin ekranındaki %). Bu olduğu gibi kalır.
- Yeni öğrenilen: "düzeltme modeli" (küçük, kısıtlı bir LightGBM). Girdisi eski modelin
  söylediği ihtimal + o günün koşulları (sektör, piyasanın gidişi, RSI, trend, oynaklık);
  hedefi fiyatın gerçekten yükselip yükselmediği. Böylece eski modelin hangi koşulda
  yanıldığını öğrenir. Her akşam BÜTÜN geçmişle (atmadan, üstüne ekleyerek) yeniden eğitilir.
- Son ihtimal ikisinin karışımı: `ağırlık × yeni + (1 − ağırlık) × eski`. Ağırlık geçmişte
  hangi karışımın daha isabetli olduğuna göre seçilir (yalnız o güne kadar bilinen sonuçlarla).

Sızıntısız doğrulama (walk-forward): her ay için düzeltme modeli yalnız o ay başlamadan
SONUCU BELLİ OLMUŞ tahminlerle eğitilir, o ayı tahmin eder. Eski ihtimal de her gün yalnız
o güne kadar sonucu belli günlerden hesaplanır (src.tahmin.yon.benzer_gun_orani'nin geçmiş hali).
Devreye girme şartı (aşırı uyuma karşı):
1. İhtimal skoru (Brier) eski ihtimalden iyi ve fark anlamlı: günlük farkların ortalaması,
   örtüşen ufuk için Newey-West hatasıyla, tek yönlü p < %5 / 2 (iki ufuk, Bonferroni);
2. test döneminin iki yarısında da iyileştirmiş olmalı (tek bir şanslı dönem yetmez);
3. en az 60 test günü.
Canlıda (karne.json) düzeltilmiş ihtimal eski ihtimalden anlamlı kötü çıkarsa kendini kapatır.
Her karar ve nedeni `arsiv/ogrenme/gunluk.json`'a (repodaki karne dalı) yazılır.
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from src.ayarlar import CIKTI_KLASORU, IST, VERITABANI_YOLU

UFUKLAR = (1, 5)
GECMIS_KLASORU = Path("data/ogrenme")
ARSIV_KLASORU = Path("arsiv")
SEKTOR_DOSYASI = Path("web/src/risk_verisi.js")
BAGLAM = ["rsi14", "sma50_uzaklik", "oynaklik_20", "getiri_5", "getiri_20"]
PIYASA = ["piyasa_getiri20", "piyasa_genislik"]
OZELLIKLER = ["ihtimal", "olasilik", *BAGLAM, *PIYASA, "sektor_kod"]
OZELLIK_ADLARI = {
    "ihtimal": "Eski modelin söylediği ihtimal", "olasilik": "Eski modelin ham olasılığı",
    "rsi14": "RSI", "sma50_uzaklik": "50 günlük ortalamaya uzaklık", "oynaklik_20": "Oynaklık (20 gün)",
    "getiri_5": "Son 5 gün getirisi", "getiri_20": "Son 20 gün getirisi",
    "piyasa_getiri20": "Piyasanın son 20 günü", "piyasa_genislik": "Ortalamasının üstündeki hisse payı",
    "sektor_kod": "Sektör",
}
ALFA = 0.05
MIN_TEST_GUN = 60
MIN_EGITIM = 5000       # düzeltme modelinin ilk eğitimi için en az örnek
MIN_EGITIM_AY = 3
CANLI_MIN_GUN = 20
# Denenen iki yol (biri geçerse devreye girer; ikisi de geçerse geçmişte daha isabetli olan):
ADAYLAR = {"karma": "düzeltme modeli", "kalib": "kalibrasyon"}
YONTEMLER = {"karma": "duzeltme", "kalib": "kalibrasyon"}
AGIRLIKLAR = np.round(np.arange(0, 1.01, 0.1), 1)
KARARLI_UST, KARARLI_ALT = 55, 45
GUNLUK_SINIR = 400      # günlükte tutulan en çok kayıt
NOT = ("Düzeltme modeli, ana modelin geçmişte gerçekten yanıldığı koşulları öğrenir ve her akşam "
       "bütün geçmişle (atmadan) yeniden eğitilir. Ancak geçmişte, görmediği aylarda ana modelden "
       "anlamlı biçimde daha isabetli çıktıysa devreye girer; canlıda kötüleşirse kendini kapatır. "
       "Hata analizi aynı hisseler aynı gün birlikte hareket ettiği için günler üzerinden test "
       "edilir; 'anlamlı' yazmayan farklar şans olabilir.")


def gecmis_klasoru(klasor: Path) -> Path:
    """Hisse geçmişlerinin yeri: gerçek çıktı klasöründe data/ogrenme (Actions önbelleği;
    silinirse sonraki kapanışta yeniden oluşur), başka klasörde (test) onun altında."""
    return GECMIS_KLASORU if Path(klasor).resolve() == CIKTI_KLASORU.resolve() else Path(klasor) / "_ogrenme"


# --- Hisse başına geçmiş (tahmin adımında, işçi süreçte) ------------------------------------

def gecmis_ihtimaller(sonuc: pd.DataFrame, ufuk: int, en_az: int = 40) -> pd.Series:
    """Her gün için o gün GÖSTERİLECEK olan ölçülmüş ihtimal (%), yalnız o gün sonucu belli
    olan önceki tahminlerden: modelin o güne en yakın olasılığı verdiği `en_az` günde fiyatın
    yükseldiği oran. Yeterli geçmiş yoksa NaN."""
    p = sonuc["olasilik"].to_numpy(dtype=float)
    g = sonuc["gercek"].to_numpy(dtype=float)
    cikti = np.full(len(p), np.nan)
    for k in range(len(p)):
        bilinen = k - ufuk + 1  # j + ufuk <= k olan satırlar
        if bilinen < en_az:
            continue
        sec = np.argsort(np.abs(p[:bilinen] - p[k]), kind="stable")[:en_az]
        cikti[k] = g[:bilinen][sec].mean() * 100
    return pd.Series(cikti, index=sonuc.index, name="ihtimal")


def hisse_gecmisi(df: pd.DataFrame, sonuc: pd.DataFrame, ufuk: int,
                  olasilik: float | None, ihtimal: float | None) -> pd.DataFrame:
    """Düzeltme modelinin bir hisseden öğreneceği satırlar: geçmiş tahminler (sonucu belli)
    + bugünkü tahmin (gercek boş). Bağlam yalnız o günün ve öncesinin verisiyle."""
    from src.tahmin.ozellikler import ozellik_tablosu
    X = ozellik_tablosu(df)[BAGLAM]
    X.index = pd.to_datetime(X.index)
    gecmis = pd.DataFrame({"olasilik": sonuc["olasilik"].astype(float),
                           "ihtimal": gecmis_ihtimaller(sonuc, ufuk),
                           "gercek": sonuc["gercek"].astype(float)})
    gecmis.index = pd.to_datetime(gecmis.index)
    son = pd.to_datetime(df.index[-1])
    if son not in gecmis.index:
        gecmis.loc[son] = [olasilik, ihtimal, np.nan]
    t = gecmis.join(X, how="left")
    t.insert(0, "ufuk", ufuk)
    t.insert(0, "tarih", [d.date().isoformat() for d in t.index])
    return t.reset_index(drop=True)


# --- Havuz -----------------------------------------------------------------------------------

def sektorler_oku(yol: Path = SEKTOR_DOSYASI) -> dict[str, str]:
    """Hisse → sektör (betikler/risk_olcumu.py'nin ürettiği web/src/risk_verisi.js'ten)."""
    try:
        metin = Path(yol).read_text(encoding="utf-8")
        veri = json.loads(metin[metin.index("{"):metin.rindex("}") + 1])
        return {s: h["sektor"] for s, h in veri.get("hisseler", {}).items() if h.get("sektor")}
    except (OSError, ValueError):
        return {}


def havuz_oku(klasor: Path, sektorler: dict[str, str]) -> pd.DataFrame:
    parcalar = []
    for yol in sorted(Path(klasor).glob("*.csv")):
        t = pd.read_csv(yol)
        t.insert(0, "sembol", yol.stem)
        parcalar.append(t)
    if not parcalar:
        return pd.DataFrame(columns=["sembol", "tarih", "ufuk", "olasilik", "ihtimal", "gercek",
                                     *BAGLAM, *PIYASA, "sektor", "sektor_kod"])
    h = pd.concat(parcalar, ignore_index=True)
    h["sektor"] = h["sembol"].map(sektorler)
    adlar = sorted(set(sektorler.values()))
    h["sektor_kod"] = h["sektor"].map({a: i for i, a in enumerate(adlar)}).astype(float)
    # Piyasa koşulu: aynı gün tüm hisselerden (o günün verisi, geleceği görmez)
    tekil = h.drop_duplicates(["sembol", "tarih"])
    piyasa = tekil.groupby("tarih").agg(piyasa_getiri20=("getiri_20", "mean"),
                                        piyasa_genislik=("sma50_uzaklik", lambda s: (s > 0).mean()))
    return h.join(piyasa, on="tarih")


# --- Düzeltme modeli -------------------------------------------------------------------------

class DuzeltmeModeli:
    """Küçük, kısıtlı LightGBM: büyük yapraklar (en az 200 örnek) ve L2 cezası aşırı uyumu sınırlar."""

    def __init__(self, tur: int = 150):
        self.tur = tur
        self.ayarlar = dict(objective="binary", learning_rate=0.05, num_leaves=7,
                            min_data_in_leaf=200, feature_fraction=0.8, bagging_fraction=0.8,
                            bagging_freq=1, lambda_l2=10.0, seed=0, deterministic=True,
                            force_row_wise=True, verbose=-1)

    def fit(self, X: pd.DataFrame, y) -> "DuzeltmeModeli":
        import lightgbm as lgb
        veri = lgb.Dataset(X[OZELLIKLER], label=np.asarray(y, dtype=float),
                           categorical_feature=["sektor_kod"], free_raw_data=True)
        self.model = lgb.train(self.ayarlar, veri, num_boost_round=self.tur)
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return self.model.predict(X[OZELLIKLER])

    def onemler(self) -> list[dict]:
        g = pd.Series(self.model.feature_importance(importance_type="gain"), index=OZELLIKLER)
        g = g / g.sum() * 100 if g.sum() > 0 else g
        return [{"ad": OZELLIK_ADLARI[k], "pay": float(v)}
                for k, v in g.sort_values(ascending=False).items() if v > 0]


def _brier(p, y) -> float:
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def en_iyi_agirlik(ham, yeni, y) -> float:
    """Geçmişte en düşük Brier'i veren karışım ağırlığı (yeni modelin payı)."""
    if len(y) == 0:
        return 0.0
    ham, yeni, y = (np.asarray(a, dtype=float) for a in (ham, yeni, y))
    skor = [_brier(w * yeni + (1 - w) * ham, y) for w in AGIRLIKLAR]
    return float(AGIRLIKLAR[int(np.argmin(skor))])


def izotonik(x, y, kova: int = 200):
    """Tekdüze (artan) kalibrasyon: x büyüdükçe gerçekleşen oran azalmaz. Veri en çok `kova`
    eşit dilime toplanır, havuzlu bitişik ihlal algoritmasıyla (PAVA) düzeltilir; arası
    doğrusal. Dönen: x → oran (0–1). Veri yoksa her zaman 0,5."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    tamam = ~(np.isnan(x) | np.isnan(y))
    x, y = x[tamam], y[tamam]
    if len(x) == 0:
        return lambda z: np.full(np.shape(np.atleast_1d(z)), 0.5)
    sira = np.argsort(x, kind="stable")
    x, y = x[sira], y[sira]
    dilim = np.array_split(np.arange(len(x)), min(kova, len(x)))
    mx = [x[d].mean() for d in dilim]
    my = [y[d].mean() for d in dilim]
    w = [float(len(d)) for d in dilim]
    # bloklar: [x toplamı, y toplamı, ağırlık]
    bloklar: list[list[float]] = []
    for a, b, c in zip(mx, my, w):
        bloklar.append([a * c, b * c, c])
        while len(bloklar) > 1 and bloklar[-2][1] / bloklar[-2][2] > bloklar[-1][1] / bloklar[-1][2]:
            son = bloklar.pop()
            bloklar[-1] = [bloklar[-1][i] + son[i] for i in range(3)]
    xs = np.array([b[0] / b[2] for b in bloklar])
    ys = np.array([b[1] / b[2] for b in bloklar])
    return lambda z: np.clip(np.interp(np.asarray(z, dtype=float), xs, ys), 0.01, 0.99)


def walk_forward(h: pd.DataFrame, ufuk: int, model_kur=DuzeltmeModeli,
                 min_egitim: int = MIN_EGITIM) -> pd.DataFrame:
    """Aylık yeniden eğitim, genişleyen pencere (geçmiş atılmaz). Dönen: test satırları +
    `ham` (eski ihtimal, 0–1), `yeni` (düzeltme modeli), `agirlik`, `karma` ve `kalib`
    (ana modelin ihtimali, o ana kadar gerçekleşen orana çevrilmiş: kalibrasyon)."""
    h = h.dropna(subset=["ihtimal", "gercek"]).sort_values(["tarih", "sembol"])
    gunler = sorted(h["tarih"].unique())
    if not gunler:
        return pd.DataFrame()
    gun_sira = {g: i for i, g in enumerate(gunler)}
    aylar = sorted({g[:7] for g in gunler})
    parcalar = []
    for ay in aylar:
        ilk = next(g for g in gunler if g[:7] == ay)
        kesim = gun_sira[ilk] - ufuk  # sonucu ay başında belli olan son tahmin günü
        if kesim < 0:
            continue
        egitim = h[h["tarih"] <= gunler[kesim]]
        if len(egitim) < min_egitim or egitim["tarih"].str[:7].nunique() < MIN_EGITIM_AY:
            continue
        test = h[h["tarih"].str[:7] == ay].copy()
        model = model_kur().fit(egitim, egitim["gercek"])
        test["yeni"] = model.predict(test)
        test["kalib"] = izotonik(egitim["ihtimal"], egitim["gercek"])(test["ihtimal"])
        test["kesim"] = gunler[kesim]
        parcalar.append(test)
    if not parcalar:
        return pd.DataFrame()
    s = pd.concat(parcalar, ignore_index=True)
    s["ham"] = s["ihtimal"] / 100
    # Karışım ağırlığı: her ay, yalnız o ay başında sonucu belli olan önceki test satırlarından
    s["agirlik"] = 0.0
    for kesim in sorted(s["kesim"].unique()):
        ay = s["kesim"] == kesim
        once = s[(s["tarih"] <= kesim) & ~ay]
        s.loc[ay, "agirlik"] = en_iyi_agirlik(once["ham"], once["yeni"], once["gercek"])
    s["karma"] = s["agirlik"] * s["yeni"] + (1 - s["agirlik"]) * s["ham"]
    return s.drop(columns="kesim")


def _newey_west(d: np.ndarray, lag: int) -> float:
    """Ortalamanın standart hatası (örtüşen ufuk yüzünden ardışık günler bağımlı)."""
    n = len(d)
    e = d - d.mean()
    v = e @ e / n
    for k in range(1, min(lag, n - 1) + 1):
        v += 2 * (1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n
    return float(np.sqrt(max(v, 0) / n))


def gunluk_fark_testi(gunler, fark, ufuk: int) -> dict:
    """Günlük ortalama farkların ortalaması > 0 mı? (tek yönlü, Newey-West)."""
    d = pd.Series(np.asarray(fark, dtype=float)).groupby(np.asarray(gunler)).mean().sort_index()
    v = d.to_numpy()
    if len(v) < 2:
        return {"gun": len(v), "ort": float(v.mean()) if len(v) else None, "p": None, "yarilar": []}
    se = _newey_west(v, ufuk)
    t = v.mean() / se if se > 0 else 0.0
    yari = len(v) // 2
    return {"gun": len(v), "ort": float(v.mean()), "p": float(1 - norm.cdf(t)),
            "yarilar": [float(v[:yari].mean()), float(v[yari:].mean())]}


def _kararli_isabet(p_yuzde, gercek) -> tuple[float | None, int]:
    p = np.asarray(p_yuzde, dtype=float)
    y = np.asarray(gercek, dtype=float)
    k = (p >= KARARLI_UST) | (p <= KARARLI_ALT)
    if not k.any():
        return None, 0
    dogru = ((p >= KARARLI_UST) & (y == 1)) | ((p <= KARARLI_ALT) & (y == 0))
    return float(dogru[k].mean() * 100), int(k.sum())


def degerlendir(s: pd.DataFrame, ufuk: int, aday: str = "karma") -> dict:
    """Walk-forward test sonucu ve devreye girme kararı. `aday`: denenen ihtimal sütunu
    (karma = düzeltme modeli, kalib = kalibrasyon). Sonuçta adayın değerleri `_karma` adlıdır."""
    if s.empty:
        return {"gun": 0, "n": 0, "gecti": False,
                "neden": "Henüz test edilecek kadar geçmiş yok (ilk eğitim için en az birkaç ay gerekir)."}
    esik = ALFA / (len(UFUKLAR) * len(ADAYLAR))
    test = gunluk_fark_testi(s["tarih"], (s["ham"] - s["gercek"]) ** 2 - (s[aday] - s["gercek"]) ** 2, ufuk)
    bh, bk = _brier(s["ham"], s["gercek"]), _brier(s[aday], s["gercek"])
    ih, nh = _kararli_isabet(s["ham"] * 100, s["gercek"])
    ik, nk = _kararli_isabet(s[aday] * 100, s["gercek"])
    sonuc = {"bas": s["tarih"].min(), "son": s["tarih"].max(), "gun": test["gun"], "n": len(s),
             "brier_ham": bh, "brier_karma": bk, "iyilesme": (bh - bk) / bh * 100 if bh else None,
             "p": test["p"], "esik": esik, "yarilar": test["yarilar"],
             "isabet_ham": ih, "kararli_ham": nh, "isabet_karma": ik, "kararli_karma": nk,
             "brier_taban": _brier(np.full(len(s), s["gercek"].mean()), s["gercek"])}
    if test["gun"] < MIN_TEST_GUN:
        neden = f"Test için {test['gun']} gün var; en az {MIN_TEST_GUN} gün gerekir."
    elif bk >= bh:
        neden = f"{ADAYLAR[aday].capitalize()}, görmediği aylarda ana modelden isabetli çıkmadı."
    elif test["p"] is None or test["p"] >= esik:
        neden = f"Fark şans olabilir (p = {_v(test['p'], 3)}, gereken < {_v(esik, 3)})."
    elif min(test["yarilar"]) <= 0:
        neden = "Test döneminin iki yarısından birinde iyileştirmedi; tutarlı değil."
    else:
        sonuc["gecti"] = True
        sonuc["neden"] = (f"{ADAYLAR[aday].capitalize()} ile görmediği {test['gun']} günde ihtimal skoru %{_v(sonuc['iyilesme'])} iyileşti "
                          f"(p = {_v(test['p'], 4)}), iki yarıda da.")
        return sonuc
    sonuc["gecti"] = False
    sonuc["neden"] = neden
    return sonuc


def _v(x, b: int = 1) -> str:
    return "–" if x is None else f"{x:.{b}f}".replace(".", ",")


# --- Hata analizi ----------------------------------------------------------------------------

def _soylenen(p):
    if p >= 65:
        return "Yükselecek dediklerimiz"
    if p >= KARARLI_UST:
        return "Büyük ihtimalle yükselecek dediklerimiz"
    return "Düşecek dediklerimiz"


BOYUTLAR = {
    "Söylediğimiz": lambda r: _soylenen(r["ihtimal"]),
    "Piyasa": lambda r: None if pd.isna(r.get("piyasa_getiri20")) else (
        "Piyasa son 20 günde yükselişteyken" if r["piyasa_getiri20"] > 0 else "Piyasa son 20 günde düşüşteyken"),
    "RSI": lambda r: None if pd.isna(r.get("rsi14")) else (
        "Aşırı alımda (RSI > 70)" if r["rsi14"] > 70 else "Aşırı satımda (RSI < 30)" if r["rsi14"] < 30
        else "RSI 30–70 arasında"),
    "Trend": lambda r: None if pd.isna(r.get("sma50_uzaklik")) else (
        "Fiyat 50 günlük ortalamanın üstündeyken" if r["sma50_uzaklik"] > 0
        else "Fiyat 50 günlük ortalamanın altındayken"),
    "Sektör": lambda r: r.get("sektor") if isinstance(r.get("sektor"), str) else None,
}


def hata_analizi(t: pd.DataFrame, ufuk: int, duzeltilmis: str | None = None) -> dict:
    """Kararlı tahminlerin (ihtimal ≥55 ya da ≤45) isabeti koşula göre. `t`: ihtimal (%),
    gercek (0/1) ve bağlam sütunları. Bir grubun genelden farkı günler üzerinden test edilir
    (aynı gün hisseler birlikte hareket eder); eşik grup sayısına göre Bonferroni."""
    t = t.dropna(subset=["ihtimal", "gercek"])
    t = t[(t["ihtimal"] >= KARARLI_UST) | (t["ihtimal"] <= KARARLI_ALT)].copy()
    if t.empty:
        return {"n": 0, "isabet": None, "boyutlar": []}
    t["dogru"] = (((t["ihtimal"] >= KARARLI_UST) & (t["gercek"] == 1))
                  | ((t["ihtimal"] <= KARARLI_ALT) & (t["gercek"] == 0))).astype(float)
    if duzeltilmis:
        p = t[duzeltilmis] * 100
        t["dogru_d"] = np.where(p >= 50, t["gercek"] == 1, t["gercek"] == 0).astype(float)
    genel = float(t["dogru"].mean())
    kayitlar = t.to_dict("records")
    boyutlar, gruplar_say = [], 0
    for ad, f in BOYUTLAR.items():
        etiket = pd.Series([f(r) for r in kayitlar], index=t.index)
        gruplar = []
        for grup, g in t.groupby(etiket, sort=True):
            test = gunluk_fark_testi(g["tarih"], g["dogru"] - genel, ufuk)
            p2 = None if test["p"] is None else 2 * min(test["p"], 1 - test["p"])
            gruplar.append({"ad": grup, "n": len(g), "gun": test["gun"],
                            "isabet": float(g["dogru"].mean() * 100),
                            "fark": float((g["dogru"].mean() - genel) * 100), "p": p2,
                            **({"isabet_duzeltilmis": float(g["dogru_d"].mean() * 100)} if duzeltilmis else {})})
        gruplar_say += len(gruplar)
        if gruplar:
            boyutlar.append({"ad": ad, "gruplar": sorted(gruplar, key=lambda x: x["isabet"])})
    esik = ALFA / max(1, gruplar_say)
    for b in boyutlar:
        for g in b["gruplar"]:
            g["anlamli"] = bool(g["p"] is not None and g["gun"] >= 20 and g["p"] < esik)
    return {"n": len(t), "isabet": genel * 100, "esik": esik, "boyutlar": boyutlar}


# --- Karar, uygulama, günlük -----------------------------------------------------------------

def canli_durum(karne: dict | None, ufuk: int) -> dict | None:
    """Önceki karne.json'dan canlı kıyas (düzeltilmiş vs ham), varsa."""
    return ((karne or {}).get("ufuklar") or {}).get(str(ufuk), {}).get("ogrenme")


def ogren(h: pd.DataFrame, ufuk: int, canli: dict | None = None, model_kur=DuzeltmeModeli,
          min_egitim: int = MIN_EGITIM) -> dict:
    """Bir ufuk için: iki yol (düzeltme modeli, kalibrasyon) walk-forward test edilir; geçen
    varsa geçmişte daha isabetli olanı seçilir, nihai model bütün geçmişle kurulur ve bugünkü
    ihtimaller düzeltilir."""
    hu = h[h["ufuk"] == ufuk]
    etiketli = hu.dropna(subset=["ihtimal", "gercek"])
    s = walk_forward(hu, ufuk, model_kur, min_egitim)
    adaylar = {a: degerlendir(s, ufuk, a) for a in ADAYLAR}
    gecen = [a for a in ADAYLAR if adaylar[a]["gecti"]]
    if gecen:
        secilen = min(gecen, key=lambda a: adaylar[a]["brier_karma"])
    else:  # hiçbiri geçmediyse geçmişte daha isabetli olanın sonucu gösterilir
        secilen = min(ADAYLAR, key=lambda a: adaylar[a].get("brier_karma", np.inf))
    test = adaylar[secilen]
    devrede, neden = test["gecti"], test["neden"]
    if devrede and canli and (canli.get("gun") or 0) >= CANLI_MIN_GUN and (canli.get("p_kotu") or 1) < ALFA:
        devrede = False
        neden = (f"Geçmiş testi geçti ama canlıda {canli['gun']} günde ana modelden anlamlı kötü çıktı "
                 f"(p = {_v(canli['p_kotu'], 3)}); kapatıldı.")
    sonuc = {"devrede": devrede, "neden": neden, "test": test,
             "yontem": YONTEMLER[secilen] if devrede else None,
             "adaylar": {YONTEMLER[a]: t for a, t in adaylar.items()}, "agirlik": None, "onemler": [],
             "egitim": {"ornek": len(etiketli), "hisse": int(etiketli["sembol"].nunique()),
                        "bas": etiketli["tarih"].min() if len(etiketli) else None,
                        "son": etiketli["tarih"].max() if len(etiketli) else None},
             "duzeltmeler": {}, "hatalar": hata_analizi(s.assign(ihtimal=s["ham"] * 100), ufuk, secilen)
             if not s.empty else {"n": 0, "isabet": None, "boyutlar": []}}
    if s.empty or len(etiketli) < min_egitim:
        return sonuc
    # Nihai model: bütün geçmiş (eski + yeni sonuçlar); ağırlık bütün test geçmişinden
    model = model_kur().fit(etiketli, etiketli["gercek"])
    w = en_iyi_agirlik(s["ham"], s["yeni"], s["gercek"])
    sonuc["agirlik"] = w
    sonuc["onemler"] = model.onemler() if hasattr(model, "onemler") else []
    if not devrede:
        return sonuc
    bugun = hu[hu["gercek"].isna() & hu["ihtimal"].notna()]
    bugun = bugun[bugun["tarih"] == bugun.groupby("sembol")["tarih"].transform("max")]
    if len(bugun):
        ham = bugun["ihtimal"].to_numpy() / 100
        if secilen == "kalib":
            son = izotonik(etiketli["ihtimal"], etiketli["gercek"])(bugun["ihtimal"]) * 100
        else:
            son = (w * model.predict(bugun) + (1 - w) * ham) * 100
        sonuc["duzeltmeler"] = {r.sembol: {"tarih": r.tarih, "ham": float(r.ihtimal), "yeni": float(k)}
                                for r, k in zip(bugun.itertuples(), son)}
    return sonuc


def baglamlar(h: pd.DataFrame) -> dict[str, dict]:
    """Bugünkü tahminin koşulları (karne arşivine girer; canlı hata analizi için)."""
    b = h[h["gercek"].isna()].sort_values("tarih").drop_duplicates("sembol", keep="last")
    sonuc = {}
    for r in b.to_dict("records"):
        sonuc[r["sembol"]] = {"tarih": r["tarih"], "sektor": r.get("sektor") if isinstance(r.get("sektor"), str) else None,
                              **{k: (None if pd.isna(r.get(k)) else round(float(r[k]), 4))
                                 for k in ("rsi14", "sma50_uzaklik", "piyasa_getiri20")}}
    return sonuc


def _not(ham, yeni) -> str:
    return (f"Hatalardan öğrenen düzeltme: ana model %{round(ham)} dedi, geçmiş yanılgılarına göre "
            f"%{round(yeni)} olarak düzeltildi.")


def uygula(ozet: dict, tahmin_klasoru: Path, sonuclar: dict[int, dict], bag: dict[str, dict],
           goreli: dict[int, dict] | None = None) -> dict[int, int]:
    """ozet.json'daki ihtimalleri (liste, karne, model portföy hepsi buradan okur) ve hisse
    tahmin dosyalarını düzeltir. Ham değer `_ham` alanında kalır; devrede değilse ham geri
    gelir. Aynı gün iki kez çalışsa da sonuç aynıdır (her zaman ham değerden başlar).
    Dönen: ufuk başına düzeltilen hisse sayısı."""
    degisen = {u: 0 for u in UFUKLAR}
    for sembol, o in (ozet or {}).items():
        b = o.get("beklenen") if isinstance(o, dict) else None
        if not isinstance(b, dict):
            continue
        dosya_degisti, tahmin_yolu = False, Path(tahmin_klasoru) / f"{sembol}.json"
        t = json.loads(tahmin_yolu.read_text(encoding="utf-8")) if tahmin_yolu.exists() else None
        for u in UFUKLAR:
            a = f"ihtimal_{u}"
            ham = b.get(f"{a}_ham", b.get(a))
            d = (sonuclar.get(u) or {}).get("duzeltmeler", {}).get(sembol)
            if (sonuclar.get(u) or {}).get("devrede") and d and d["tarih"] == b.get("tarih") and ham is not None:
                b[a], b[f"{a}_ham"] = round(d["yeni"], 1), ham
                degisen[u] += 1
            elif f"{a}_ham" in b:
                b[a] = b.pop(f"{a}_ham")
            y = None if t is None else (t.get("yon") if u == 5 else (t.get("ertesi_gun") or {}).get("yon"))
            if isinstance(y, dict) and y.get("gerceklesen") is not None and t.get("tarih") == b.get("tarih"):
                eski = dict(y)
                y_ham = y.get("gerceklesen_ham", y["gerceklesen"])
                if b.get(f"{a}_ham") is not None:
                    y.update(gerceklesen=b[a], gerceklesen_ham=y_ham, ogrenme_notu=_not(y_ham, b[a]))
                else:
                    y["gerceklesen"] = y_ham
                    y.pop("gerceklesen_ham", None)
                    y.pop("ogrenme_notu", None)
                dosya_degisti |= eski != y
        for u in UFUKLAR:  # piyasadan iyi gidecekler (src/goreli.py): yalnız devredeyse
            gr = (goreli or {}).get(u) or {}
            d = (gr.get("bugun") or {}).get(sembol) if gr.get("devrede") else None
            if d and d["tarih"] == b.get("tarih"):
                b[f"goreli_{u}"], b[f"goreli_sira_{u}"] = round(d["ihtimal"], 1), int(d["sira"])
            else:
                b.pop(f"goreli_{u}", None)
                b.pop(f"goreli_sira_{u}", None)
        if sembol in bag and bag[sembol]["tarih"] == b.get("tarih"):
            b["baglam"] = {k: v for k, v in bag[sembol].items() if k != "tarih"}
        if dosya_degisti:
            from src.disa_aktar import _json_yaz
            _json_yaz(tahmin_yolu, t)
    return degisen


def goreli_calistir(h: pd.DataFrame, db_yolu: Path, karne: dict | None) -> dict[int, dict]:
    """Piyasadan iyi gidecekler modeli (src/goreli.py), iki ufuk. Fiyat veritabanı yoksa ya da
    bir hata olursa dürüst bir 'devrede değil' döner; düzeltme modelini etkilemez."""
    from src import goreli as gr
    bos = lambda neden: {"devrede": False, "neden": neden, "test": {"gun": 0}, "onemler": [],
                         "bugun": {}, "liste": [], "egitim": {"ornek": 0}}
    try:
        fiyat = gr.fiyat_havuzu(sorted(h["sembol"].unique()), db_yolu) if len(h) else pd.DataFrame()
        if fiyat.empty:
            return {u: bos("Fiyat verisi yok.") for u in UFUKLAR}
        tam = h.merge(fiyat, on=["sembol", "tarih"], how="inner")
        sonuc = {}
        for u in UFUKLAR:
            canli = (((karne or {}).get("ufuklar") or {}).get(str(u)) or {}).get("goreli")
            sonuc[u] = gr.ogren(gr.havuz_hazirla(tam, u), u, canli)
        return sonuc
    except Exception as hata:  # noqa: BLE001 - yan model ana işi durdurmasın
        print(f"✗ Piyasadan iyi gidecekler: {hata}", file=sys.stderr)
        return {u: bos(f"Çalışmadı: {hata}") for u in UFUKLAR}


def gunluge_ekle(gunluk: list, tarih: str, ufuk: int, s: dict, goreli: dict | None = None) -> dict:
    """Her çalışmada bir kayıt; olay bir önceki kayda göre: ilk / devreye girdi / kapandı /
    ağırlık değişti / aynı."""
    once = next((g for g in reversed(gunluk) if g["ufuk"] == ufuk and g["tarih"] != tarih), None)
    if once is None:
        olay = "ilk"
    elif once["devrede"] != s["devrede"]:
        olay = "devreye girdi" if s["devrede"] else "kapandı"
    elif s["devrede"] and once.get("yontem") != s.get("yontem"):
        olay = "yöntem değişti"
    elif s["devrede"] and s.get("yontem") != "kalibrasyon" and once.get("agirlik") != s["agirlik"]:
        olay = "ağırlık değişti"
    else:
        olay = "aynı"
    t = s["test"]
    kayit = {"tarih": tarih, "ufuk": ufuk, "olay": olay, "devrede": s["devrede"], "neden": s["neden"],
             "agirlik": s["agirlik"], "brier_ham": t.get("brier_ham"), "brier_karma": t.get("brier_karma"),
             "p": t.get("p"), "egitim_ornek": s["egitim"]["ornek"], "yontem": s.get("yontem")}
    if goreli is not None:
        kayit["goreli"] = bool(goreli.get("devrede"))
        kayit["goreli_fazla"] = (goreli.get("test") or {}).get("fazla")
        kayit["goreli_p"] = (goreli.get("test") or {}).get("p")
    gunluk[:] = [g for g in gunluk if not (g["tarih"] == tarih and g["ufuk"] == ufuk)] + [kayit]
    del gunluk[:-GUNLUK_SINIR]
    return kayit


def _yuvarla(x):
    if isinstance(x, dict):
        return {k: _yuvarla(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_yuvarla(v) for v in x]
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        return None if x != x else round(float(x), 4)
    return x


def main(argv=None, simdi: datetime | None = None, model_kur=DuzeltmeModeli,
         min_egitim: int = MIN_EGITIM) -> int:
    from src.disa_aktar import _json_yaz
    ayrac = argparse.ArgumentParser(description="Tahmin modelinin hatalarından öğrenen düzeltme.")
    ayrac.add_argument("--klasor", default=str(CIKTI_KLASORU))
    ayrac.add_argument("--dosya", default=None, help="Kullanılmaz (toplayıcı uyumu)")
    ayrac.add_argument("--gecmis", default=None, help="Hisse geçmişleri (varsayılan data/ogrenme)")
    ayrac.add_argument("--arsiv", default=str(ARSIV_KLASORU))
    ayrac.add_argument("--sektor", default=str(SEKTOR_DOSYASI))
    ayrac.add_argument("--db", default=None, help="Fiyat veritabanı (varsayılan data/borsa.db)")
    args = ayrac.parse_args(argv)
    klasor, arsiv = Path(args.klasor), Path(args.arsiv)
    simdi = (simdi or datetime.now(IST)).astimezone(IST)

    h = havuz_oku(Path(args.gecmis) if args.gecmis else gecmis_klasoru(klasor), sektorler_oku(Path(args.sektor)))
    karne_yolu = klasor / "karne.json"
    try:
        karne = json.loads(karne_yolu.read_text(encoding="utf-8")) if karne_yolu.exists() else None
    except ValueError:
        karne = None
    sonuclar = {u: ogren(h, u, canli_durum(karne, u), model_kur, min_egitim) for u in UFUKLAR}
    goreli = goreli_calistir(h, Path(args.db) if args.db else VERITABANI_YOLU, karne)

    ozet_yolu = klasor / "ozet.json"
    ozet = json.loads(ozet_yolu.read_text(encoding="utf-8")) if ozet_yolu.exists() else {}
    degisen = uygula(ozet, klasor / "tahmin", sonuclar, baglamlar(h) if len(h) else {}, goreli)
    if ozet:
        _json_yaz(ozet_yolu, ozet)

    gunluk_yolu = arsiv / "ogrenme" / "gunluk.json"
    gunluk = json.loads(gunluk_yolu.read_text(encoding="utf-8")) if gunluk_yolu.exists() else []
    bugun = simdi.date().isoformat()
    for u in UFUKLAR:
        gunluge_ekle(gunluk, bugun, u, sonuclar[u], goreli[u])
    gunluk_yolu.parent.mkdir(parents=True, exist_ok=True)
    gunluk_yolu.write_text(json.dumps(_yuvarla(gunluk), ensure_ascii=False, indent=0), encoding="utf-8")

    veri = {"zaman": simdi.isoformat(timespec="seconds"), "not": NOT,
            "ufuklar": {str(u): {k: v for k, v in s.items() if k != "duzeltmeler"}
                        | {"goreli": {k: v for k, v in goreli[u].items() if k != "bugun"}}
                        | {"duzeltilen": degisen[u],
                           "ort_degisim": (float(np.mean([abs(d["yeni"] - d["ham"]) for d in s["duzeltmeler"].values()]))
                                           if degisen[u] else None)}
                        for u, s in sonuclar.items()},
            "gunluk": gunluk[-60:]}
    _json_yaz(klasor / "ogrenme.json", _yuvarla(veri))
    for u, s in sonuclar.items():
        print(f"  {u} gün: {'DEVREDE' if s['devrede'] else 'devrede değil'} — {s['neden']} "
              f"(eğitim {s['egitim']['ornek']} örnek)", flush=True)
    print(f"  düzeltilen ihtimal: yarın {degisen[1]}, 5 gün {degisen[5]}", flush=True)
    for u, g in goreli.items():
        print(f"  piyasadan iyi gidecekler {u} gün: {'DEVREDE' if g['devrede'] else 'devrede değil'} — "
              f"{g['neden']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
