"""Bildirim metinlerine −1 ile +1 arası duygu skoru ve günlük ortalama.

Skor = olumlu olasılığı − olumsuz olasılığı. Model, metin listesi alıp skor
listesi döndüren herhangi bir çağrılabilir olabilir (testlerde sahte model).
"""
from datetime import date, datetime, time, timedelta
from typing import Callable, Sequence

import pandas as pd

from src.ayarlar import IST
from src.takvim import ilk_is_gunu

SEANS_BITIS = time(18, 0)  # bu saatten sonraki bildirim o günün fiyatını etkileyemez
MODEL_ADI = "onerayhan/bert_finance_BIST100_turkish"

Skorlayici = Callable[[Sequence[str]], list[float]]


def olasiliktan_skor(p_olumlu: float, p_olumsuz: float) -> float:
    return max(-1.0, min(1.0, float(p_olumlu) - float(p_olumsuz)))


def skorla(metinler: Sequence[str], model: Skorlayici) -> list[float]:
    """Boş metinlere 0 verir; yalnız dolu metinleri modele gönderir."""
    doluluk = [bool(m and m.strip()) for m in metinler]
    dolu = [m for m, d in zip(metinler, doluluk) if d]
    skorlar = iter(model(dolu) if dolu else [])
    return [float(next(skorlar)) if d else 0.0 for d in doluluk]


def islem_gunu(zaman: datetime) -> date:
    """Bildirimin etkileyebileceği ilk işlem günü (hafta sonu → pazartesi).

    Seans bittikten sonra gelen bildirim ertesi işlem gününe yazılır; böylece
    model o günün kapanışını bildirimi bilerek "tahmin" etmiş olmaz.
    Hafta sonu ve resmî tatiller atlanır (src.takvim).
    """
    yerel = zaman.astimezone(IST) if zaman.tzinfo else zaman.replace(tzinfo=IST)
    gun = yerel.date()
    if yerel.time() >= SEANS_BITIS:
        gun += timedelta(days=1)
    return ilk_is_gunu(gun)


def gunluk_ortalama(df: pd.DataFrame) -> pd.DataFrame:
    """`zaman`, `skor` kolonlu tablodan işlem günü başına ortalama ve adet."""
    if df.empty:
        return pd.DataFrame(
            {"ortalama": pd.Series(dtype=float), "adet": pd.Series(dtype=int)},
            index=pd.Index([], name="tarih"),
        )
    gunler = [islem_gunu(z) for z in df["zaman"]]
    g = pd.DataFrame({"tarih": gunler, "skor": df["skor"].astype(float).values})
    sonuc = g.groupby("tarih")["skor"].agg(ortalama="mean", adet="count")
    sonuc["adet"] = sonuc["adet"].astype(int)
    return sonuc.sort_index()


class EtiketHatasi(ValueError):
    """Modelin hangi etiketinin olumlu/olumsuz olduğu güvenle anlaşılamadı."""


_OLUMLU = ("positive", "pos", "olumlu")
_OLUMSUZ = ("negative", "neg", "olumsuz")


def etiket_eslestir(id2label: dict, ayar: dict | None = None) -> tuple[str, str]:
    """Modelin kendi etiket tanımından (config.id2label) olumlu ve olumsuz etiketi bulur.

    "LABEL_0 / LABEL_1" gibi anlamsız adlarda TAHMİN ETMEZ: yanlış eşleşme skoru
    sessizce ters çevirir. O zaman modelin kartına bakıp `src/ayarlar.py` içindeki
    DUYGU_ETIKETLERI ayarlanmalıdır.
    """
    adlar = [str(a).lower() for a in id2label.values()]
    if ayar:
        olumlu, olumsuz = ayar["olumlu"].lower(), ayar["olumsuz"].lower()
        if olumlu not in adlar or olumsuz not in adlar:
            raise EtiketHatasi(f"DUYGU_ETIKETLERI modelde yok: {ayar}; modelin etiketleri: {adlar}")
        return olumlu, olumsuz

    def aday(kokler, karsit):
        return [a for a in adlar if any(k in a for k in kokler)
                and not any(k in a for k in karsit)]

    olumlular, olumsuzlar = aday(_OLUMLU, _OLUMSUZ), aday(_OLUMSUZ, _OLUMLU)
    if len(olumlular) != 1 or len(olumsuzlar) != 1:
        raise EtiketHatasi(
            f"Modelin etiketleri ({adlar}) olumlu/olumsuz diye güvenle eşleşmedi. Modelin "
            "kartına bakıp src/ayarlar.py içinde DUYGU_ETIKETLERI = "
            '{"olumlu": "...", "olumsuz": "..."} yaz.'
        )
    return olumlular[0], olumsuzlar[0]


class BertSkorlayici:
    """Hugging Face modeliyle skor; ilk çağrıda yüklenir (transformers + torch gerekir)."""

    def __init__(self, model_adi: str = MODEL_ADI, parti: int = 16):
        self.model_adi = model_adi
        self.parti = parti
        self._boru = None
        self._etiketler = None

    def _etiketleri_oku(self):
        from src.ayarlar import DUYGU_ETIKETLERI
        self._etiketler = etiket_eslestir(self._boru.model.config.id2label, DUYGU_ETIKETLERI)

    def _yukle(self):
        from transformers import pipeline  # ağır; yalnız gerçekten gerekince

        self._boru = pipeline("text-classification", model=self.model_adi, top_k=None,
                              truncation=True, max_length=256)
        self._etiketleri_oku()

    def __call__(self, metinler: Sequence[str]) -> list[float]:
        if self._boru is None:
            self._yukle()
        olumlu, olumsuz = self._etiketler
        sonuc = []
        for cikti in self._boru(list(metinler), batch_size=self.parti):
            p = {d["label"].lower(): d["score"] for d in cikti}
            sonuc.append(olasiliktan_skor(p[olumlu], p[olumsuz]))
        return sonuc
