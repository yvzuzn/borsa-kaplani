"""Beklenen yüzde değişim: "yarın (ve 5 gün sonra) şu kadar % değişmesi bekleniyor".

Model: 14 teknik göstergeden (src.tahmin.ozellikler) `ufuk` gün sonraki getiriyi
tahmin eden Ridge (cezalı doğrusal) regresyon. Hafif: 100 hissede saniyeler sürer.

Geçmiş isabeti (walk-forward, sızıntısız): her katta model yalnız sonucu o günden
ÖNCE belli olmuş satırlarla eğitilir, sonraki `adim` günü tahmin eder.
Son 2 yılda iki soru sorulur, ikisi de anlamlı çıkmazsa sayı "güvenilmez" yazılır:
1. Yön: tahminin işareti, "hep çoğunluk yönünü söyle"den anlamlı sık mı tuttu?
   (tek yönlü binom; örtüşen pencereler yüzünden etkin örnek = gün / ufuk)
2. Büyüklük: ortalama mutlak hata, "değişmez" (%0) demekten anlamlı küçük mü?
   (örtüşmeyen günlerde tek yönlü t testi)
%80 aralık: tahmin ± son 250 örneklem dışı hatanın %10–%90 dilimleri; bu aralığın
da geçmişte gerçekten ~%80 tutup tutmadığı ayrıca ölçülür (kapsama_hukmu).
"""
import numpy as np
import pandas as pd
from scipy.stats import binomtest, ttest_1samp

from src.tahmin.backtest import GUVEN, son_yillar
from src.tahmin.dogrulama import kapsama_hukmu
from src.tahmin.ozellikler import OZELLIKLER, ozellik_tablosu
from src.takvim import sonraki_is_gunleri

MODEL_ADI = "Ridge regresyon (14 teknik gösterge)"
UFUKLAR = (1, 5)
EGITIM_GUN = 250
ADIM = 20
CEZA = 25.0             # Ridge cezası (standartlaştırılmış özelliklerde)
HATA_PENCERE = 250      # aralık için kullanılan son örneklem dışı hata sayısı
MIN_HATA = 60
BACKTEST_YIL = 2
MIN_ORNEK = 100

GUVENILIR = "Geçmişte tuttu"
YAZI_TURA = "Güvenilmez — yazı-turadan iyi değil"
DEGISMEZ = "Güvenilmez — \"değişmez\" demekten isabetli değil"
YETERSIZ = "Güvenilmez — geçmiş veri yetersiz"


class RidgeGetiri:
    """Özellikleri eğitim ortalaması/sapmasıyla ölçekler; kesişim = eğitim ortalaması."""

    def __init__(self, ceza: float = CEZA):
        self.ceza = ceza

    def fit(self, X: np.ndarray, y: np.ndarray) -> None:
        self.ort = X.mean(axis=0)
        sapma = X.std(axis=0)
        self.sapma = np.where(sapma > 0, sapma, 1.0)
        Z = (X - self.ort) / self.sapma
        self.kesisim = float(y.mean())
        A = Z.T @ Z + self.ceza * np.eye(Z.shape[1])
        self.beta = np.linalg.solve(A, Z.T @ (y - self.kesisim))

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.kesisim + ((X - self.ort) / self.sapma) @ self.beta


def _hazirla(df: pd.DataFrame, ufuk: int):
    X = ozellik_tablosu(df)[OZELLIKLER].to_numpy(dtype=float)
    k = df["kapanis"].astype(float).to_numpy()
    y = np.full(len(k), np.nan)
    y[:-ufuk] = k[ufuk:] / k[:-ufuk] - 1
    gecerli = np.isfinite(X).all(axis=1)
    return X, y, gecerli


def _egit(X, y, gecerli, bas, bit, ceza=CEZA):
    m = gecerli[bas:bit] & np.isfinite(y[bas:bit])
    if m.sum() < 30:
        return None
    model = RidgeGetiri(ceza)
    model.fit(X[bas:bit][m], y[bas:bit][m])
    return model


def walk_forward_getiri(df: pd.DataFrame, ufuk: int = 1, egitim_gun: int = EGITIM_GUN,
                        adim: int = ADIM) -> pd.DataFrame:
    """Tahmin günü başına `tahmin` ve `gercek` (`ufuk` gün sonraki getiri, oran) ve
    `konum` (df içindeki sıra). i. günün tahmininde model yalnız t + ufuk ≤ i olan
    satırlarla eğitilir; sonucu henüz belli olmayan son `ufuk` gün tabloda yok."""
    X, y, gecerli = _hazirla(df, ufuk)
    son = len(df) - ufuk
    satirlar = []
    for i in range(egitim_gun, son, adim):
        model = _egit(X, y, gecerli, max(0, i - egitim_gun), i - ufuk + 1)
        if model is None:
            continue
        bit = min(i + adim, son)
        for j in range(i, bit):
            if gecerli[j]:
                satirlar.append((df.index[j], float(model.predict(X[[j]])[0]), float(y[j]), j))
    s = pd.DataFrame(satirlar, columns=["tarih", "tahmin", "gercek", "konum"])
    return s.set_index("tarih")


def _yon(s: pd.DataFrame, ufuk: int, esik: float) -> dict:
    dogru = np.sign(s["tahmin"]) == np.sign(s["gercek"])
    oran = float(dogru.mean())
    yuk = float((s["gercek"] > 0).mean())
    taban = max(yuk, 1 - yuk)
    etkin = len(s) // ufuk
    p = float(binomtest(int(round(oran * etkin)), etkin, taban, alternative="greater").pvalue)
    return {"yon_dogrulugu": oran * 100, "taban": taban * 100, "yon_p": p,
            "yon_anlamli": bool(oran > taban and p < esik)}


def _buyukluk(s: pd.DataFrame, ufuk: int, esik: float) -> dict:
    hata = (s["gercek"] - s["tahmin"]).abs()
    ref = s["gercek"].abs()
    fark = (ref - hata).iloc[::ufuk]  # örtüşmeyen günler
    p = float(ttest_1samp(fark, 0.0, alternative="greater").pvalue) if len(fark) > 2 else 1.0
    return {"mae": float(hata.mean() * 100), "mae_referans": float(ref.mean() * 100),
            "mae_p": p, "mae_anlamli": bool(fark.mean() > 0 and p < esik)}


def _aralik_isabeti(s: pd.DataFrame, degerlendirme: pd.Index, ufuk: int) -> dict:
    """Her değerlendirme gününde aralık, o gün sonucu belli olmuş son HATA_PENCERE
    hatayla kurulur. Örtüşmesin diye her `ufuk`. gün sayılır."""
    kuyruk = (1 - GUVEN) / 2
    hata = (s["gercek"] - s["tahmin"]).to_numpy()
    konum = s["konum"].to_numpy()
    icinde = []
    for t in degerlendirme[::ufuk]:
        j = s.index.get_loc(t)
        bilinen = hata[:j][konum[:j] + ufuk <= konum[j]][-HATA_PENCERE:]
        if len(bilinen) < MIN_HATA:
            continue
        q1, q2 = np.quantile(bilinen, [kuyruk, 1 - kuyruk])
        icinde.append(q1 - 1e-12 <= hata[j] <= q2 + 1e-12)
    return kapsama_hukmu(int(np.sum(icinde)), len(icinde))


def _v(x: float, b: int = 1) -> str:
    return f"{x:.{b}f}".replace(".", ",")


def _neden(d: dict) -> str:
    yon = (f"Son 2 yılda ({d['ornek']} gün) yönü %{_v(d['yon_dogrulugu'])} tuttu; hep aynı "
           f"yönü söylemek %{_v(d['taban'])} verirdi (p = {_v(d['yon_p'], 3)}).")
    hata = (f"Ortalama hata {_v(d['mae'], 2)} puan; \"değişmez\" (%0) demek "
            f"{_v(d['mae_referans'], 2)} puan hata verirdi (p = {_v(d['mae_p'], 3)}).")
    return f"{yon} {hata}"


def beklenen_degisim(df: pd.DataFrame, ufuk: int = 1, esik: float = 0.05,
                     egitim_gun: int = EGITIM_GUN, adim: int = ADIM) -> dict | None:
    """Son gün için `ufuk` gün sonraki beklenen % değişim, %80 aralığı ve geçmiş isabeti.
    `esik`: anlamlılık eşiği (çoklu test düzeltmesi dışarıda yapılır)."""
    df = df.copy()
    df.index = pd.to_datetime(df.index)
    if len(df) < egitim_gun + MIN_HATA + MIN_ORNEK:
        return None
    s = walk_forward_getiri(df, ufuk, egitim_gun, adim)
    if len(s) < MIN_HATA + MIN_ORNEK:
        return None
    degerlendirme = son_yillar(s, BACKTEST_YIL)
    # Aralık için yeterli eski hata kalsın diye değerlendirme en erken MIN_HATA. tahminden başlar
    degerlendirme = degerlendirme[degerlendirme.index >= s.index[MIN_HATA + ufuk]]

    X, y, gecerli = _hazirla(df, ufuk)
    son = len(df) - ufuk
    model = _egit(X, y, gecerli, son - egitim_gun, son)
    if model is None or not gecerli[-1]:
        return None
    merkez = float(model.predict(X[[-1]])[0])
    kuyruk = (1 - GUVEN) / 2
    hatalar = (s["gercek"] - s["tahmin"]).to_numpy()[-HATA_PENCERE:]
    q1, q2 = (float(q) for q in np.quantile(hatalar, [kuyruk, 1 - kuyruk]))

    d = {"ornek": len(degerlendirme),
         **_yon(degerlendirme, ufuk, esik), **_buyukluk(degerlendirme, ufuk, esik)}
    aralik = _aralik_isabeti(s, degerlendirme.index, ufuk)
    if len(degerlendirme) < MIN_ORNEK:
        guvenilir, etiket = False, YETERSIZ
    elif not d["yon_anlamli"]:
        guvenilir, etiket = False, YAZI_TURA
    elif not d["mae_anlamli"]:
        guvenilir, etiket = False, DEGISMEZ
    else:
        guvenilir, etiket = True, GUVENILIR

    # Model bugünkü gibi aynı yönü söylediği geçmiş günlerde fiyat gerçekten yükseldi mi?
    ayni = degerlendirme[np.sign(degerlendirme["tahmin"]) == np.sign(merkez)]
    d["ayni_yon_ornek"] = int(len(ayni))
    d["ayni_yon_yukselis"] = float((ayni["gercek"] > 0).mean() * 100) if len(ayni) else None

    son_k = float(df["kapanis"].iloc[-1])
    alt_o, ust_o = merkez + q1, merkez + q2
    return {
        "ufuk": ufuk,
        "tarih": sonraki_is_gunleri(df.index[-1].date(), ufuk)[-1].isoformat(),
        "son_kapanis": son_k,
        "yuzde": merkez * 100, "alt_yuzde": alt_o * 100, "ust_yuzde": ust_o * 100,
        "fiyat": son_k * (1 + merkez), "alt": son_k * (1 + alt_o), "ust": son_k * (1 + ust_o),
        **d,
        "donem": [degerlendirme.index[0].date().isoformat(),
                  degerlendirme.index[-1].date().isoformat()],
        "aralik_isabeti": aralik["isabet"], "aralik_ornek": aralik["ornek"],
        "aralik_guvenilir": aralik["guvenilir"], "aralik_neden": aralik["neden"],
        "esik": esik, "guvenilir": guvenilir, "etiket": etiket, "neden": _neden(d),
    }


ACIKLAMA = ("Beklenen değişim, 14 teknik göstergeden öğrenen bir regresyon modelinin merkez "
            "tahminidir. Her gün yalnız o güne kadarki veriyle geçmişte denendi; altındaki notta "
            "yönünün ne kadar tuttuğu yazı-tura ile, hatası \"değişmez\" (referans) demekle "
            "karşılaştırılır.")


def beklenen_ozeti(df: pd.DataFrame, esik: float = 0.05) -> dict:
    return {"model": MODEL_ADI, "aciklama": ACIKLAMA,
            "gunler": [g for u in UFUKLAR if (g := beklenen_degisim(df, u, esik)) is not None]}


def kisa_ozet(o: dict | None) -> dict | None:
    """İzleme/Piyasa listesi için: 1 ve 5 günlük beklenen % ve güvenilir bayrağı."""
    gunler = {g["ufuk"]: g for g in (o or {}).get("gunler", [])}
    if 1 not in gunler:
        return None
    g1, g5 = gunler[1], gunler.get(5)
    return {"tarih": g1["tarih"], "yuzde": g1["yuzde"], "guvenilir": g1["guvenilir"],
            "yon_dogrulugu": g1["yon_dogrulugu"],
            "yuzde_5": g5["yuzde"] if g5 else None,
            "guvenilir_5": g5["guvenilir"] if g5 else False}
