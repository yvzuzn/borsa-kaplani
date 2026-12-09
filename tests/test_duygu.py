"""Duygu skoru ve günlük ortalama testleri (ağ ve model indirmeden)."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

from src.duygu import gunluk_ortalama, islem_gunu, olasiliktan_skor, skorla

IST = ZoneInfo("Europe/Istanbul")


def test_olasiliktan_skor_olumlu_eksi_olumsuz():
    assert olasiliktan_skor(0.9, 0.1) == pytest.approx(0.8)
    assert olasiliktan_skor(0.2, 0.8) == pytest.approx(-0.6)


def test_olasiliktan_skor_minus1_plus1_arasinda_kalir():
    assert olasiliktan_skor(1.2, 0.0) == 1.0
    assert olasiliktan_skor(0.0, 1.5) == -1.0


def test_skorla_bos_metne_0_verir_ve_modeli_cagirmaz():
    cagrilar = []

    def sahte(metinler):
        cagrilar.append(list(metinler))
        return [0.5 for _ in metinler]

    assert skorla(["", "  ", "Yeni iş ilişkisi"], sahte) == [0.0, 0.0, 0.5]
    assert cagrilar == [["Yeni iş ilişkisi"]]


def test_seans_icindeki_bildirim_ayni_gune_yazilir():
    assert islem_gunu(datetime(2026, 12, 9, 11, 30, tzinfo=IST)) == date(2026, 12, 9)


def test_kapanistan_sonraki_bildirim_ertesi_islem_gunune_yazilir():
    # Çarşamba 18:30 → Perşembe; geleceği görmemek için
    assert islem_gunu(datetime(2026, 12, 9, 18, 30, tzinfo=IST)) == date(2026, 12, 10)


def test_cuma_aksami_ve_hafta_sonu_pazartesiye_yazilir():
    assert islem_gunu(datetime(2026, 12, 11, 19, 0, tzinfo=IST)) == date(2026, 12, 14)
    assert islem_gunu(datetime(2026, 12, 12, 10, 0, tzinfo=IST)) == date(2026, 12, 14)
    assert islem_gunu(datetime(2026, 12, 13, 23, 0, tzinfo=IST)) == date(2026, 12, 14)


def test_saat_dilimi_istanbula_cevrilir():
    # 15:30 UTC = 18:30 İstanbul → ertesi gün
    utc = datetime(2026, 12, 9, 15, 30, tzinfo=ZoneInfo("UTC"))
    assert islem_gunu(utc) == date(2026, 12, 10)


def test_gunluk_ortalama_gune_gore_ortalama_ve_adet():
    df = pd.DataFrame({
        "zaman": [
            datetime(2026, 12, 9, 10, 0, tzinfo=IST),
            datetime(2026, 12, 9, 14, 0, tzinfo=IST),
            datetime(2026, 12, 9, 19, 0, tzinfo=IST),  # ertesi güne
        ],
        "skor": [0.6, -0.2, -0.5],
    })
    sonuc = gunluk_ortalama(df)
    assert list(sonuc.index) == [date(2026, 12, 9), date(2026, 12, 10)]
    assert sonuc.loc[date(2026, 12, 9), "ortalama"] == pytest.approx(0.2)
    assert sonuc.loc[date(2026, 12, 9), "adet"] == 2
    assert sonuc.loc[date(2026, 12, 10), "ortalama"] == pytest.approx(-0.5)


def test_gunluk_ortalama_bos_tablo():
    sonuc = gunluk_ortalama(pd.DataFrame({"zaman": [], "skor": []}))
    assert sonuc.empty
    assert list(sonuc.columns) == ["ortalama", "adet"]


# --- Denetim #17: model etiketleri tahminle değil, modelin kendi tanımından okunur ----

from src.duygu import EtiketHatasi, etiket_eslestir  # noqa: E402


@pytest.mark.parametrize("id2label,beklenen", [
    ({0: "negative", 1: "positive"}, ("positive", "negative")),
    ({0: "Negative", 1: "Neutral", 2: "Positive"}, ("positive", "negative")),
    ({0: "olumsuz", 1: "nötr", 2: "olumlu"}, ("olumlu", "olumsuz")),
])
def test_etiketler_adlarindan_eslesir(id2label, beklenen):
    assert etiket_eslestir(id2label) == beklenen


@pytest.mark.parametrize("id2label", [
    {0: "LABEL_0", 1: "LABEL_1"},                 # hangisi olumlu belli değil
    {0: "LABEL_0", 1: "LABEL_1", 2: "LABEL_2"},   # label_1 nötr olabilir
    {0: "positive", 1: "very positive", 2: "negative"},  # iki olumlu aday
])
def test_belirsiz_etiketlerde_tahmin_etmez_hata_verir(id2label):
    with pytest.raises(EtiketHatasi, match="DUYGU_ETIKETLERI"):
        etiket_eslestir(id2label)


def test_ayarla_verilen_eslesme_kullanilir():
    assert etiket_eslestir({0: "LABEL_0", 1: "LABEL_1"},
                           ayar={"olumlu": "LABEL_1", "olumsuz": "LABEL_0"}) == ("label_1", "label_0")


def test_ayardaki_etiket_modelde_yoksa_hata():
    with pytest.raises(EtiketHatasi):
        etiket_eslestir({0: "LABEL_0", 1: "LABEL_1"}, ayar={"olumlu": "LABEL_5", "olumsuz": "LABEL_0"})


def test_bert_skorlayici_modelin_etiketlerini_kullanir(monkeypatch):
    from src import duygu

    class SahteBoru:
        class model:
            class config:
                id2label = {0: "negative", 1: "neutral", 2: "positive"}

        def __call__(self, metinler, batch_size):
            return [[{"label": "negative", "score": 0.1}, {"label": "neutral", "score": 0.2},
                     {"label": "positive", "score": 0.7}] for _ in metinler]

    s = duygu.BertSkorlayici()
    monkeypatch.setattr(s, "_yukle", lambda: setattr(s, "_boru", SahteBoru()) or s._etiketleri_oku())
    assert s(["iyi haber"]) == [pytest.approx(0.6)]


def test_tatil_gunundeki_bildirim_sonraki_islem_gunune_yazilir():
    # 29 Ekim 2026 perşembe Cumhuriyet Bayramı → 30 Ekim cuma
    assert islem_gunu(datetime(2026, 10, 29, 10, 0, tzinfo=IST)) == date(2026, 10, 30)
