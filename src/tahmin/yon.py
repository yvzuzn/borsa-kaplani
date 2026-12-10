"""Yön tahmini: "ufuk gün sonra fiyat bugünden yüksek mi?" olasılığı.

Walk-forward: her katta model son `egitim_gun` günün özellikleriyle eğitilir,
sonraki `adim` gün için olasılık verir, pencere kayar.

Hedef sızıntısı kuralı: t gününün etiketi t+ufuk günündeki kapanışa bakar.
Bu yüzden i gününden başlayan katta yalnızca etiketi i'den ÖNCE kesinleşmiş
satırlar (t + ufuk ≤ i − 1) eğitime girer; son `ufuk` satır atılır.
"""
import numpy as np
import pandas as pd
from scipy.stats import binomtest

from src.tahmin.ozellikler import hedef, ozellik_tablosu


class LightGBMYonModel:
    """Küçük, aşırı öğrenmeye karşı kısıtlı bir LightGBM sınıflandırıcı
    (scikit-learn gerektirmeyen yerel `lightgbm.train` arayüzü)."""

    def __init__(self, tur_sayisi: int = 200, **ayarlar):
        self.tur_sayisi = tur_sayisi
        self.ayarlar = dict(
            objective="binary", learning_rate=0.03, num_leaves=7, min_data_in_leaf=20,
            bagging_fraction=0.8, bagging_freq=1, feature_fraction=0.8,
            seed=0, deterministic=True, num_threads=1, verbose=-1,
        ) | ayarlar

    def fit(self, X: pd.DataFrame, y: pd.Series) -> None:
        import lightgbm as lgb

        veri = lgb.Dataset(X, label=y.astype(int).to_numpy())
        self.model = lgb.train(self.ayarlar, veri, num_boost_round=self.tur_sayisi)

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """Yükseliş (1) olasılıkları."""
        return self.model.predict(X)

    def ozellik_onemleri(self) -> pd.Series:
        """Bilgi kazancına (gain) göre özellik önemleri."""
        return pd.Series(
            self.model.feature_importance(importance_type="gain"),
            index=self.model.feature_name(),
        )


def walk_forward_yon(df: pd.DataFrame, model, egitim_gun: int = 250, adim: int = 20,
                     ufuk: int = 5, duygu: pd.DataFrame | None = None,
                     mum: bool = False) -> pd.DataFrame:
    """Dönen tablo: tahmin günü başına `olasilik` (yükseliş) ve `gercek` (0/1).
    Modelin özellik önemleri katlar boyunca ortalanıp yüzdeye çevrilerek
    `attrs["ozellik_onemleri"]` içine konur."""
    if len(df) < egitim_gun + ufuk + 1:
        raise ValueError(
            f"Yön backtest'i için en az {egitim_gun + ufuk + 1} günlük veri gerekir, "
            f"{len(df)} gün var."
        )
    X = ozellik_tablosu(df, duygu=duygu, mum=mum)
    y = hedef(df, ufuk)
    son_etiketli = len(df) - ufuk  # bu konumdan sonrası etiketsiz

    parcalar, onemler = [], []
    for i in range(egitim_gun, son_etiketli, adim):
        bit = min(i + adim, son_etiketli)
        egitim = slice(i - egitim_gun, i - ufuk)
        model.fit(X.iloc[egitim].copy(), y.iloc[egitim].copy())
        parcalar.append(pd.DataFrame({
            "olasilik": model.predict(X.iloc[i:bit].copy()),
            "gercek": y.iloc[i:bit].astype(int).to_numpy(),
        }, index=df.index[i:bit]))
        if hasattr(model, "ozellik_onemleri"):
            onemler.append(model.ozellik_onemleri())

    sonuc = pd.concat(parcalar)
    if onemler:
        ort = pd.concat(onemler, axis=1).fillna(0).mean(axis=1)
        sonuc.attrs["ozellik_onemleri"] = (ort / ort.sum() * 100).sort_values(ascending=False)
    return sonuc


def yon_degerlendir(sonuc: pd.DataFrame, ufuk: int = 5, esik: float = 0.05) -> dict:
    """Yön doğruluğu ve "hep çoğunluk yönünü söyle" tabanına karşı tek yönlü binom testi.

    Taban %50 değil, dönemdeki çoğunluk yönünün oranıdır: yükselen bir dönemde hep
    "yükselir" diyen bilgisiz bir model de %50'yi geçer. Taban aynı dönemden
    ölçüldüğü için test modelin aleyhine (temkinli) işler.

    Ardışık 5 günlük hedefler birbiriyle örtüştüğünden gün sayısı kadar bağımsız
    gözlem yoktur; aşırı iyimser p değeri vermemek için örnek sayısı `ufuk`'a
    bölünür (etkin örnek). Bu yaklaşık bir düzeltmedir.

    `esik`, çoklu test düzeltmesi yapılmış eşik olarak dışarıdan verilebilir.
    """
    tahmin = (sonuc["olasilik"] > 0.5).astype(int)
    dogru_orani = float((tahmin == sonuc["gercek"]).mean())
    yukselis = float(sonuc["gercek"].mean())
    taban = max(yukselis, 1 - yukselis)
    etkin = len(sonuc) // ufuk
    etkin_dogru = int(round(dogru_orani * etkin))
    p = float(binomtest(etkin_dogru, etkin, taban, alternative="greater").pvalue)
    return {
        "gun_sayisi": len(sonuc),
        "dogruluk": dogru_orani * 100,
        "yukselis_orani": yukselis * 100,
        "hep_cogunluk_dogrulugu": taban * 100,
        "taban": taban * 100,
        "etkin_ornek": etkin,
        "p_degeri": p,
        "esik": esik,
        "anlamli": bool(p < esik and dogru_orani > taban),
    }


KALIBRASYON_TOLERANSI = 5.0  # yüzde puan; gösterilen yüzde ile gerçekleşen oran en fazla bu kadar ayrışabilir
KALIBRASYON_KUTU = 10


def olasilik_kalibrasyonu(sonuc: pd.DataFrame, kutu: int = KALIBRASYON_KUTU,
                          tolerans: float = KALIBRASYON_TOLERANSI) -> dict:
    """Gösterilen yüzdenin kendisi doğru mu? (yön doğruluğundan ayrı bir soru)

    - Brier skoru: modelin olasılıkları, dönemin yükseliş oranını her gün sabit
      söylemekten (taban) daha isabetli mi? Taban aynı dönemden ölçülür → temkinli.
    - Kalibrasyon hatası: olasılıklar 10 kutuya ayrılır; her kutuda söylenen ortalama
      olasılık ile gerçekleşen yükseliş oranı farkının gün ağırlıklı ortalaması (yüzde puan).
      "%62 dediği günlerin gerçekten ~%62'si yükseldi mi?"
    Yüzde ancak ikisi de geçerse güvenilir sayılır; yoksa ekranda yalnız yön yazılır.
    """
    p = sonuc["olasilik"].to_numpy(dtype=float)
    y = sonuc["gercek"].to_numpy(dtype=float)
    brier = float(np.mean((p - y) ** 2))
    brier_taban = float(np.mean((y.mean() - y) ** 2))
    kutular = np.minimum((p * kutu).astype(int), kutu - 1)
    hata = 0.0
    for k in np.unique(kutular):
        m = kutular == k
        hata += m.sum() / len(p) * abs(p[m].mean() - y[m].mean())
    hata *= 100
    return {"brier": brier, "brier_taban": brier_taban, "kalibrasyon_hatasi": hata,
            "tolerans": tolerans,
            "guvenilir": bool(brier < brier_taban - 1e-12 and hata <= tolerans)}


BENZER_GUN_EN_AZ = 40


def benzer_gun_orani(sonuc: pd.DataFrame, olasilik: float, en_az: int = BENZER_GUN_EN_AZ) -> dict:
    """Ölçülmüş yükselme ihtimali: model geçmişte bugünkü olasılığa en yakın değeri
    verdiği `en_az` günde fiyat gerçekten yüzde kaç oranında yükseldi?
    Modelin ham olasılığı değil, gerçekleşen oran döner (yüzde)."""
    if olasilik is None or np.isnan(olasilik) or len(sonuc) == 0:
        return {"oran": None, "ornek": 0}
    fark = np.abs(sonuc["olasilik"].to_numpy(dtype=float) - olasilik)
    n = min(en_az, len(sonuc))
    sec = np.argsort(fark, kind="stable")[:n]
    return {"oran": float(sonuc["gercek"].to_numpy(dtype=float)[sec].mean() * 100), "ornek": int(n)}


def kalibrasyon_hukmu(k: dict) -> str:
    if k["guvenilir"]:
        return (f"Söylediği yüzdeler geçmişte gerçekleşenle uyuştu (ortalama sapma "
                f"{_v(k['kalibrasyon_hatasi'])} puan).")
    neden = (f"söylediği yüzdeler gerçekleşenden ortalama {_v(k['kalibrasyon_hatasi'])} puan saptı"
             if k["kalibrasyon_hatasi"] > k.get("tolerans", KALIBRASYON_TOLERANSI)
             else "yüzdeleri, her gün aynı ortalama oranı söylemekten daha isabetli değildi")
    return f"Yüzde gösterilmiyor: geçmişte {neden}."


def _v(x: float, basamak: int = 1) -> str:
    return f"{x:.{basamak}f}".replace(".", ",")


def yon_hukmu(d: dict) -> str:
    """Değerlendirmeyi süslemeden tek cümleyle söyler."""
    cogunluk = _v(d["hep_cogunluk_dogrulugu"])
    if d["anlamli"]:
        return (
            f"Hep aynı yönü söylemeyi anlamlı şekilde GEÇTİ (p = {_v(d['p_degeri'], 3)}). "
            f"Doğruluk %{_v(d['dogruluk'])}; hep aynı yönü söylemek %{cogunluk} verirdi."
        )
    if d["dogruluk"] <= d["hep_cogunluk_dogrulugu"]:
        return (
            f"İŞE YARAMIYOR: hep aynı yönü (çoğunluğu) söylemek %{cogunluk} doğruluk "
            f"verirdi, model %{_v(d['dogruluk'])}."
        )
    return (
        f"Hep aynı yönü söylemeyi anlamlı şekilde GEÇEMEDİ (p = {_v(d['p_degeri'], 2)}). "
        f"Doğruluk %{_v(d['dogruluk'])}, hep aynı yönü söylemek %{cogunluk}; fark şans olabilir."
    )


def guncel_olasilik(df: pd.DataFrame, model, egitim_gun: int = 250, ufuk: int = 5,
                    duygu: pd.DataFrame | None = None, mum: bool = False):
    """Son günün "ufuk gün sonra daha yüksek" olasılığı.

    Model, etiketi belli olan son `egitim_gun` günle eğitilir (son `ufuk` gün
    hariç). Dönen değer: (olasılık, son gün).
    """
    X = ozellik_tablosu(df, duygu=duygu, mum=mum)
    y = hedef(df, ufuk)
    son = len(df) - ufuk
    if son < egitim_gun:
        raise ValueError(
            f"Güncel yön olasılığı için veri yetersiz: {len(df)} gün var, "
            f"en az {egitim_gun + ufuk} gün gerekli."
        )
    model.fit(X.iloc[son - egitim_gun:son].copy(), y.iloc[son - egitim_gun:son].copy())
    return float(model.predict(X.iloc[[-1]].copy())[0]), df.index[-1]


def yon_karsilastir(a: pd.DataFrame, b: pd.DataFrame, ufuk: int = 5, esik: float = 0.05) -> dict:
    """Aynı günlerde iki yön modelini kıyaslar (a: eski, b: yeni).

    McNemar mantığı: yalnız ikisinin ayrıştığı günlere bakılır; b'nin doğru a'nın
    yanlış olduğu gün sayısı tek yönlü binom testine girer. Örtüşen pencereler
    yüzünden ayrışan gün sayıları `ufuk`'a bölünür. "İyileşti" yalnızca fark
    pozitif VE p < esik ise.
    """
    ortak = a.index.intersection(b.index)
    a, b = a.loc[ortak], b.loc[ortak]
    da = (a["olasilik"] > 0.5).astype(int) == a["gercek"]
    db = (b["olasilik"] > 0.5).astype(int) == b["gercek"]
    b_kazanir = int((db & ~da).sum()) // ufuk
    a_kazanir = int((da & ~db).sum()) // ufuk
    n = b_kazanir + a_kazanir
    p = float(binomtest(b_kazanir, n, 0.5, alternative="greater").pvalue) if n else 1.0
    fark = (float(db.mean()) - float(da.mean())) * 100
    return {
        "gun_sayisi": len(ortak),
        "eski_dogruluk": float(da.mean()) * 100,
        "yeni_dogruluk": float(db.mean()) * 100,
        "fark": fark,
        "p_degeri": p,
        "iyilesti": bool(fark > 0 and p < esik),
    }


def karsilastirma_hukmu(d: dict, eklenen: str = "Haber duygusu") -> str:
    if d["iyilesti"]:
        return (f"{eklenen} sonucu İYİLEŞTİRDİ: %{_v(d['eski_dogruluk'])} → "
                f"%{_v(d['yeni_dogruluk'])} (p = {_v(d['p_degeri'], 3)}).")
    return (f"{eklenen} sonucu İYİLEŞTİRMEDİ: %{_v(d['eski_dogruluk'])} → "
            f"%{_v(d['yeni_dogruluk'])}, fark anlamlı değil (p = {_v(d['p_degeri'], 2)}).")
