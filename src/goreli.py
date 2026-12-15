"""Piyasadan iyi gidecekler: hisseleri birbirine göre sıralayan, kendi hatalarından öğrenen model.

`src.ogrenme` içinden (kapanışta, tahminlerden sonra) çalışır; ayrı komutu yoktur.

Neden ayrı bir model? Gerçek veride (2026-12-15 ölçümü, 448 hisse, 462 gün) "yarın bu hisse
yükselir mi?" sorusunun cevabını çoğunlukla o günün piyasası belirliyor: aynı gün hisselerin
çoğu birlikte iner ya da çıkar. Tek tek hisselerin yönünü %50'nin anlamlı üstünde bilen bir
yol bulunamadı. Ama "hangi hisse bugün diğerlerinden İYİ gider?" sorusu ölçülebilir biçimde
öğrenilebiliyor. Bu model onu öğrenir.

Hedef (alınabilir getiri): tahminin ertesi günü AÇILIŞTA alınıp ufuk sonunda KAPANIŞTA
satılsa, getirisi o günün bütün hisselerinin medyanından yüksek mi? (Akşam görülen tahminle
ancak ertesi sabah alım yapılabildiği için kapanıştan kapanışa getiri kullanılmaz.)

Sızıntısız doğrulama (walk-forward): her ay için model yalnız o ay başlamadan SONUCU BELLİ
OLMUŞ günlerle eğitilir, o ayı tahmin eder. Gösterilen ihtimal de (ham skor değil) yalnız önceki
test aylarında gerçekleşen orandan hesaplanır (izotonik kalibrasyon).
Devreye girme şartı: her gün modelin ilk 10'u, o günün bütün hisselerinin ortalamasından fazla
getiri vermiş olmalı: günlük farkların ortalaması > 0, Newey-West tek yönlü p < %5 / 2 (iki ufuk),
test döneminin iki yarısında da > 0 ve en az 60 test günü. Canlıda (karne.json) ilk 10 piyasanın
anlamlı altında kalırsa kendini kapatır.
"""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

UFUKLAR = (1, 5)
ILK_N = 10
MIN_GUNLUK_HISSE = 3 * ILK_N
MIN_TEST_GUN = 60
MIN_EGITIM = 5000
MIN_EGITIM_AY = 3
ALFA = 0.05
CANLI_MIN_GUN = 20
FIYAT_OZELLIKLERI = ["g1", "g10", "g60", "g120", "zirve252", "dip252", "hacim_oran", "tl_hacim",
                     "kapanis_yeri", "bosluk", "fiyat_log", "tavan", "taban"]
SIRA_KAYNAKLARI = ["ihtimal", "olasilik", "getiri_5", "getiri_20", "g1", "g10", "g60", "g120", "rsi14",
                   "sma50_uzaklik", "oynaklik_20", "hacim_oran", "zirve252", "tl_hacim"]
BAGLAM = ["rsi14", "sma50_uzaklik", "oynaklik_20", "getiri_5", "getiri_20"]
OZELLIKLER = ["ihtimal", "olasilik", *BAGLAM, *FIYAT_OZELLIKLERI, "sektor_kod",
              *[k + "_sira" for k in SIRA_KAYNAKLARI]]
OZELLIK_ADLARI = {
    "ihtimal": "Ana modelin ihtimali", "olasilik": "Ana modelin ham olasılığı", "rsi14": "RSI",
    "sma50_uzaklik": "50 günlük ortalamaya uzaklık", "oynaklik_20": "Oynaklık (20 gün)",
    "getiri_5": "Son 5 gün getirisi", "getiri_20": "Son 20 gün getirisi", "g1": "Son günün getirisi",
    "g10": "Son 10 gün getirisi", "g60": "Son 3 ay getirisi", "g120": "Son 6 ay getirisi",
    "zirve252": "1 yıllık zirveye uzaklık", "dip252": "1 yıllık dibe uzaklık",
    "hacim_oran": "Hacim artışı (5 gün / 60 gün)", "tl_hacim": "İşlem hacmi (TL)",
    "kapanis_yeri": "Günün aralığında kapanış yeri", "bosluk": "Açılış boşluğu",
    "fiyat_log": "Fiyat düzeyi", "tavan": "Tavan oldu", "taban": "Taban oldu", "sektor_kod": "Sektör",
}
NOT = ("Piyasadan iyi gidecekler: model her akşam hisseleri birbirine göre sıralar. 'İhtimal', "
       "hissenin ertesi gün açılışta alınıp vade sonunda satılınca o günün hisselerinin yarısından "
       "iyi getiri vermesi ihtimalidir; yükseleceği anlamına gelmez (piyasa düşerse ilk 10 da "
       "düşebilir, ama genelde daha az). Yalnız geçmişte görmediği aylarda ilk 10'u piyasadan "
       "anlamlı iyi çıktıysa gösterilir; canlıda kötüleşirse kendini kapatır.")


# --- Özellikler ----------------------------------------------------------------------------------

def hisse_ozellikleri(df: pd.DataFrame) -> pd.DataFrame:
    """Bir hissenin günlük OHLCV tablosundan özellikler (yalnız o gün ve öncesi) ve hedefler
    acik_u = (u gün sonraki kapanış / ertesi günün açılışı) − 1."""
    c, a = df["kapanis"].astype(float), df["acilis"].astype(float)
    hacim = df["hacim"].astype(float).fillna(0)
    t = pd.DataFrame(index=df.index)
    t["g1"] = c.pct_change()
    t["g10"] = c.pct_change(10)
    t["g60"] = c.pct_change(60)
    t["g120"] = c.pct_change(120)
    t["zirve252"] = c / c.rolling(252, min_periods=60).max() - 1
    t["dip252"] = c / c.rolling(252, min_periods=60).min() - 1
    t["hacim_oran"] = np.log((hacim.rolling(5).mean() + 1) / (hacim.rolling(60).mean() + 1))
    t["tl_hacim"] = np.log1p(hacim.rolling(20).mean() * c)
    aralik = df["en_yuksek"].astype(float) - df["en_dusuk"].astype(float)
    t["kapanis_yeri"] = np.where(aralik > 0, (c - df["en_dusuk"].astype(float)) / aralik.where(aralik > 0), 0.5)
    t["bosluk"] = a / c.shift(1) - 1
    t["fiyat_log"] = np.log(c)
    t["tavan"] = (t["g1"] > 0.095).astype(float)
    t["taban"] = (t["g1"] < -0.095).astype(float)
    for u in UFUKLAR:
        t[f"acik_{u}"] = c.shift(-u) / a.shift(-1) - 1
    return t


def fiyat_havuzu(semboller, db_yolu) -> pd.DataFrame:
    """Veritabanındaki hisselerin özellikleri ve hedefleri (sembol soneksiz, tarih ISO)."""
    from src.radar import tablolari_oku
    if not Path(db_yolu).exists():
        return pd.DataFrame()
    parcalar = []
    for sembol, df in tablolari_oku(list(semboller), db_yolu).items():
        if len(df) < 2:
            continue
        t = hisse_ozellikleri(df)
        t.insert(0, "tarih", [pd.Timestamp(d).date().isoformat() for d in t.index])
        t.insert(0, "sembol", sembol)
        parcalar.append(t.reset_index(drop=True))
    return pd.concat(parcalar, ignore_index=True) if parcalar else pd.DataFrame()


def havuz_hazirla(h: pd.DataFrame, ufuk: int) -> pd.DataFrame:
    """Bir ufkun satırları: gün içi sıra özellikleri ve hedef (`ustun`: o günün medyanının üstü)."""
    h = h[h["ufuk"] == ufuk].copy() if "ufuk" in h else h.copy()
    gun = h.groupby("tarih")
    for k in SIRA_KAYNAKLARI:
        h[k + "_sira"] = gun[k].rank(pct=True) if k in h else np.nan
    h["acik"] = h[f"acik_{ufuk}"].clip(-0.5, 0.5)
    medyan = gun["acik"].transform("median")
    h["ustun"] = np.where(h["acik"].isna(), np.nan, (h["acik"] > medyan).astype(float))
    for k in OZELLIKLER:
        if k not in h:
            h[k] = np.nan
    return h.sort_values(["tarih", "sembol"]).reset_index(drop=True)


# --- Model -----------------------------------------------------------------------------------

class GoreliModel:
    """Küçük, kısıtlı LightGBM (büyük yapraklar + L2 cezası aşırı uyumu sınırlar)."""

    def __init__(self, tur: int = 150):
        self.tur = tur
        self.ayarlar = dict(objective="binary", learning_rate=0.05, num_leaves=7,
                            min_data_in_leaf=500, feature_fraction=0.8, bagging_fraction=0.8,
                            bagging_freq=1, lambda_l2=10.0, seed=0, deterministic=True,
                            force_row_wise=True, verbose=-1)

    def fit(self, X: pd.DataFrame, y) -> "GoreliModel":
        import lightgbm as lgb
        veri = lgb.Dataset(X[OZELLIKLER].astype(float), label=np.asarray(y, dtype=float),
                           categorical_feature=["sektor_kod"], free_raw_data=True)
        self.model = lgb.train(self.ayarlar, veri, num_boost_round=self.tur)
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return self.model.predict(X[OZELLIKLER].astype(float))

    def onemler(self) -> list[dict]:
        s = pd.Series(self.model.feature_importance(importance_type="gain"), index=OZELLIKLER)
        birlesik = {}
        for k, v in s.items():  # "_sira" özelliği kaynağıyla tek satırda
            ad = OZELLIK_ADLARI.get(k.removesuffix("_sira"), k)
            birlesik[ad] = birlesik.get(ad, 0.0) + float(v)
        top = sum(birlesik.values()) or 1.0
        return [{"ad": a, "pay": v / top * 100}
                for a, v in sorted(birlesik.items(), key=lambda x: -x[1]) if v > 0]


def walk_forward(h: pd.DataFrame, ufuk: int, model_kur=GoreliModel, min_egitim: int = MIN_EGITIM) -> pd.DataFrame:
    """Aylık, genişleyen pencere. Dönen: test satırları + `skor` (ham) + `ihtimal` (%; yalnız
    önceki test aylarının gerçekleşen oranıyla kalibre, ilk test ayında boş)."""
    from src.ogrenme import izotonik
    h = h.dropna(subset=["ustun"])
    gunler = sorted(h["tarih"].unique())
    if not gunler:
        return pd.DataFrame()
    gun_sira = {x: i for i, x in enumerate(gunler)}
    parcalar = []
    for ay in sorted({x[:7] for x in gunler}):
        ilk = next(x for x in gunler if x[:7] == ay)
        kesim = gun_sira[ilk] - ufuk  # ay başında sonucu belli olan son gün
        if kesim < 0:
            continue
        egitim = h[h["tarih"] <= gunler[kesim]]
        if len(egitim) < min_egitim or egitim["tarih"].str[:7].nunique() < MIN_EGITIM_AY:
            continue
        test = h[h["tarih"].str[:7] == ay].copy()
        test["skor"] = model_kur().fit(egitim, egitim["ustun"]).predict(test)
        test["kesim"] = gunler[kesim]
        parcalar.append(test)
    if not parcalar:
        return pd.DataFrame()
    s = pd.concat(parcalar, ignore_index=True)
    s["ihtimal"] = np.nan
    for kesim in sorted(s["kesim"].unique()):
        ay = s["kesim"] == kesim
        once = s[(s["tarih"] <= kesim) & ~ay]
        if len(once):
            s.loc[ay, "ihtimal"] = izotonik(once["skor"], once["ustun"])(s.loc[ay, "skor"]) * 100
    return s.drop(columns="kesim")


def gunluk_secim(s: pd.DataFrame, skor: str = "skor", n: int = ILK_N) -> pd.DataFrame:
    """Her gün skoru en yüksek n hisse: getirisi, günün ortalamasından farkı, medyanı geçme oranı."""
    satirlar = []
    for tarih, d in s.dropna(subset=["acik", skor]).groupby("tarih", sort=True):
        if len(d) < max(MIN_GUNLUK_HISSE, n):
            continue
        ust = d.sort_values([skor, "sembol"], ascending=[False, True]).head(n)
        satirlar.append({"tarih": tarih, "ilk": ust["acik"].mean(), "hepsi": d["acik"].mean(),
                         "fazla": ust["acik"].mean() - d["acik"].mean(), "isabet": ust["ustun"].mean(),
                         "artı": (ust["acik"] > 0).mean()})
    return pd.DataFrame(satirlar, columns=["tarih", "ilk", "hepsi", "fazla", "isabet", "artı"])


def degerlendir(s: pd.DataFrame, ufuk: int) -> dict:
    """Walk-forward sonucu: her gün ilk 10'un piyasaya göre fazla getirisi ve devreye girme kararı."""
    from src.ogrenme import _v, gunluk_fark_testi
    if s.empty:
        return {"gun": 0, "gecti": False,
                "neden": "Henüz test edilecek kadar geçmiş yok (ilk eğitim için en az birkaç ay gerekir)."}
    gs = gunluk_secim(s)
    esik = ALFA / len(UFUKLAR)
    test = gunluk_fark_testi(gs["tarih"], gs["fazla"], ufuk)
    sonuc = {"bas": gs["tarih"].min() if len(gs) else None, "son": gs["tarih"].max() if len(gs) else None,
             "gun": test["gun"], "n": int(len(s)), "esik": esik, "p": test["p"], "yarilar":
             [x * 100 for x in test["yarilar"]], "fazla": None if test["ort"] is None else test["ort"] * 100,
             "ilk": float(gs["ilk"].mean() * 100) if len(gs) else None,
             "hepsi": float(gs["hepsi"].mean() * 100) if len(gs) else None,
             "isabet": float(gs["isabet"].mean() * 100) if len(gs) else None,
             "arti": float(gs["artı"].mean() * 100) if len(gs) else None, "gecti": False}
    if test["gun"] < MIN_TEST_GUN:
        neden = f"Test için {test['gun']} gün var; en az {MIN_TEST_GUN} gün gerekir."
    elif test["ort"] <= 0:
        neden = "Görmediği aylarda ilk 10 seçimi piyasadan iyi gitmedi."
    elif test["p"] is None or test["p"] >= esik:
        neden = f"Fark şans olabilir (p = {_v(test['p'], 3)}, gereken < {_v(esik, 3)})."
    elif min(test["yarilar"]) <= 0:
        neden = "Test döneminin iki yarısından birinde piyasadan iyi gitmedi; tutarlı değil."
    else:
        sonuc["gecti"] = True
        sonuc["neden"] = (f"Görmediği {test['gun']} günde ilk {ILK_N}, açılıştan alınınca piyasadan "
                          f"ortalama %{_v(sonuc['fazla'], 2)} fazla getirdi (p = {_v(test['p'], 4)}), iki yarıda da.")
        return sonuc
    sonuc["neden"] = neden
    return sonuc


def ogren(h: pd.DataFrame, ufuk: int, canli: dict | None = None, model_kur=GoreliModel,
          min_egitim: int = MIN_EGITIM) -> dict:
    """Bir ufuk için: walk-forward test, karar, nihai model ve bugünkü sıralama.
    `h`: havuz_hazirla çıktısı (bugünün satırlarında `ustun` boş)."""
    from src.ogrenme import _v, izotonik
    etiketli = h.dropna(subset=["ustun"])
    s = walk_forward(h, ufuk, model_kur, min_egitim)
    test = degerlendir(s, ufuk)
    devrede, neden = test["gecti"], test["neden"]
    if devrede and canli and (canli.get("gun") or 0) >= CANLI_MIN_GUN and (canli.get("p_kotu") or 1) < ALFA:
        devrede = False
        neden = (f"Geçmiş testi geçti ama canlıda {canli['gun']} günde ilk {ILK_N} piyasanın anlamlı "
                 f"altında kaldı (p = {_v(canli['p_kotu'], 3)}); kapatıldı.")
    sonuc = {"devrede": devrede, "neden": neden, "test": test, "onemler": [], "bugun": {}, "liste": [],
             "egitim": {"ornek": int(len(etiketli)), "hisse": int(etiketli["sembol"].nunique()),
                        "bas": etiketli["tarih"].min() if len(etiketli) else None,
                        "son": etiketli["tarih"].max() if len(etiketli) else None}}
    if s.empty or len(etiketli) < min_egitim:
        return sonuc
    model = model_kur().fit(etiketli, etiketli["ustun"])
    sonuc["onemler"] = model.onemler() if hasattr(model, "onemler") else []
    if not devrede:
        return sonuc
    bugun = h[h["ustun"].isna()]
    bugun = bugun[bugun["tarih"] == bugun["tarih"].max()]
    if bugun.empty:
        return sonuc
    ihtimal = izotonik(s["skor"], s["ustun"])(model.predict(bugun)) * 100
    b = bugun.assign(gor_ih=ihtimal).sort_values(["gor_ih", "sembol"], ascending=[False, True])
    sonuc["bugun"] = {r.sembol: {"tarih": r.tarih, "ihtimal": float(r.gor_ih), "sira": i + 1}
                      for i, r in enumerate(b.itertuples())}
    sonuc["liste"] = [{"sembol": r.sembol, "ihtimal": float(r.gor_ih)} for r in b.head(ILK_N).itertuples()]
    return sonuc
