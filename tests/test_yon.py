"""LightGBM yön modeli, yön walk-forward'ı ve anlamlılık testi (src/tahmin/yon.py)."""
import numpy as np
import pandas as pd
import pytest
from scipy.stats import binomtest

from src.tahmin.yon import (
    LightGBMYonModel, benzer_gun_orani, guncel_olasilik, kalibrasyon_hukmu, olasilik_kalibrasyonu,
    walk_forward_yon, yon_degerlendir, yon_hukmu,
)


def ohlcv(n=400, tohum=5):
    rng = np.random.default_rng(tohum)
    k = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    return pd.DataFrame(
        {"acilis": k, "en_yuksek": k * 1.01, "en_dusuk": k * 0.99, "kapanis": k,
         "hacim": rng.integers(500, 5000, n).astype(float)},
        index=pd.bdate_range("2023-01-02", periods=n),
    )


class CasusModel:
    """Eğitimde gördüğü satırları kaydeden, hep 0.6 olasılık veren model."""

    def __init__(self):
        self.egitimler = []

    def fit(self, X, y):
        assert not y.isna().any()
        self.egitimler.append(X.index)

    def predict(self, X):
        return np.full(len(X), 0.6)

    def ozellik_onemleri(self):
        return pd.Series({"a": 3.0, "b": 1.0})


# --- Walk-forward (yön) --------------------------------------------------------

def test_sonuc_tablosu_olasilik_ve_gercek_yon():
    df = ohlcv(300)
    sonuc = walk_forward_yon(df, CasusModel(), egitim_gun=250, adim=20, ufuk=5)
    assert list(sonuc.columns) == ["olasilik", "gercek"]
    # 250. günden itibaren tahmin; son 5 günün sonucu belli olmadığından dışarıda.
    assert list(sonuc.index) == list(df.index[250:295])
    assert set(sonuc["gercek"].unique()) <= {0, 1}


def test_egitim_etiketleri_tahmin_gununden_once_kesinlesmis_olmali():
    # 5 gün sonrasına bakan etiket, eğitimin son satırında bile tahmin gününden
    # önce belli olmalı: son eğitim satırı + 5 iş günü < ilk tahmin günü.
    df = ohlcv(400)
    model = CasusModel()
    sonuc = walk_forward_yon(df, model, egitim_gun=250, adim=20, ufuk=5)
    konum = {gun: i for i, gun in enumerate(df.index)}
    ilk_tahminler = [sonuc.index[0]] + [
        g for g in sonuc.index if (konum[g] - 250) % 20 == 0
    ][1:]
    assert len(model.egitimler) == len(ilk_tahminler)
    for egitim, ilk in zip(model.egitimler, ilk_tahminler):
        assert konum[egitim[-1]] + 5 < konum[ilk]


def test_gelecegi_bozmak_gecmis_olasiliklari_degistirmez():
    df = ohlcv(400)
    bozuk = df.copy()
    kesim = 320
    bozuk.iloc[kesim:, bozuk.columns.get_loc("kapanis")] *= 5.0
    bozuk.iloc[kesim:, bozuk.columns.get_loc("hacim")] = 1.0

    asil = walk_forward_yon(df, LightGBMYonModel(), egitim_gun=250, adim=20, ufuk=5)
    yeni = walk_forward_yon(bozuk, LightGBMYonModel(), egitim_gun=250, adim=20, ufuk=5)
    gun = df.index[kesim - 1]
    pd.testing.assert_series_equal(asil.loc[:gun, "olasilik"], yeni.loc[:gun, "olasilik"])


def test_ozellik_onemleri_katlar_boyunca_ortalanir_ve_yuzdeye_cevrilir():
    sonuc = walk_forward_yon(ohlcv(300), CasusModel(), egitim_gun=250, adim=20, ufuk=5)
    onem = sonuc.attrs["ozellik_onemleri"]
    assert onem.to_dict() == {"a": pytest.approx(75.0), "b": pytest.approx(25.0)}


# --- LightGBM modeli -----------------------------------------------------------

def test_lightgbm_belirleyici_ozelligi_bulur():
    rng = np.random.default_rng(0)
    X = pd.DataFrame({"isaret": rng.normal(size=400), "gurultu": rng.normal(size=400)})
    y = pd.Series((X["isaret"] > 0).astype(int))
    model = LightGBMYonModel()
    model.fit(X, y)
    p = model.predict(pd.DataFrame({"isaret": [2.0, -2.0], "gurultu": [0.0, 0.0]}))
    assert p[0] > 0.8 and p[1] < 0.2
    onem = model.ozellik_onemleri()
    assert onem.idxmax() == "isaret"


def test_lightgbm_olasiligi_0_ile_1_arasinda():
    df = ohlcv(300)
    sonuc = walk_forward_yon(df, LightGBMYonModel(), egitim_gun=250, adim=20, ufuk=5)
    assert sonuc["olasilik"].between(0, 1).all()


# --- Değerlendirme ve anlamlılık -----------------------------------------------

def sonuc_tablosu(olasilik, gercek):
    return pd.DataFrame({"olasilik": olasilik, "gercek": gercek},
                        index=pd.bdate_range("2026-01-01", periods=len(gercek)))


def test_dogruluk_ve_hep_yukselis_kiyasi():
    # 10 günün 6'sında fiyat yükselmiş; model 7'sini bilmiş.
    gercek = [1, 1, 1, 1, 1, 1, 0, 0, 0, 0]
    olasilik = [0.7, 0.7, 0.7, 0.7, 0.7, 0.3, 0.3, 0.3, 0.7, 0.3]
    d = yon_degerlendir(sonuc_tablosu(olasilik, gercek), ufuk=1)
    assert d["dogruluk"] == pytest.approx(80.0)
    assert d["yukselis_orani"] == pytest.approx(60.0)
    assert d["hep_cogunluk_dogrulugu"] == pytest.approx(60.0)


def test_p_degeri_ortusen_pencereler_icin_etkin_ornekle():
    # 100 günün 50'si yükseliş (çoğunluk tabanı %50); model 60'ını bilmiş.
    gercek = [1, 0] * 50
    olasilik = [0.9, 0.1] * 30 + [0.1, 0.9] * 20
    s = sonuc_tablosu(olasilik, gercek)
    d1 = yon_degerlendir(s, ufuk=1)
    assert d1["p_degeri"] == pytest.approx(binomtest(60, 100, 0.5, alternative="greater").pvalue)
    assert d1["anlamli"] is True
    # 5 günlük örtüşen pencerelerde bağımsız gözlem sayısı ~100/5 = 20 → 12/20.
    d5 = yon_degerlendir(s, ufuk=5)
    assert d5["etkin_ornek"] == 20
    assert d5["p_degeri"] == pytest.approx(binomtest(12, 20, 0.5, alternative="greater").pvalue)
    assert d5["anlamli"] is False


def test_anlamlilik_hep_cogunluk_tabanina_gore_olculur():
    # Yükselen piyasa: günlerin %70'i yükseliş. Model hep "yükselir" der → %70 doğru.
    # %50'ye göre çok anlamlı görünür ama hiçbir bilgi taşımaz (denetim #3).
    gercek = [1] * 70 + [0] * 30
    olasilik = [0.9] * 100
    d = yon_degerlendir(sonuc_tablosu(olasilik, gercek), ufuk=1)
    assert d["taban"] == pytest.approx(70.0)
    assert d["p_degeri"] == pytest.approx(binomtest(70, 100, 0.7, alternative="greater").pvalue)
    assert d["anlamli"] is False


def test_esik_disaridan_verilebilir_ve_sonuca_yazilir():
    gercek = [1, 0] * 50
    olasilik = [0.9, 0.1] * 30 + [0.1, 0.9] * 20
    d = yon_degerlendir(sonuc_tablosu(olasilik, gercek), ufuk=1, esik=0.001)
    assert d["esik"] == 0.001
    assert d["anlamli"] is False


# --- Hüküm ve güncel olasılık --------------------------------------------------

def degerlendirme(dogruluk, cogunluk, anlamli):
    return {"dogruluk": dogruluk, "hep_cogunluk_dogrulugu": cogunluk, "anlamli": anlamli,
            "p_degeri": 0.01 if anlamli else 0.4}


def test_hukum_anlamsizsa_acikca_gecemedi_der():
    h = yon_hukmu(degerlendirme(53.0, 52.0, False))
    assert h.startswith("Hep aynı yönü söylemeyi anlamlı şekilde GEÇEMEDİ")
    assert "%52,0" in h


def test_hukum_cogunluktan_kotuyse_ise_yaramiyor_der():
    h = yon_hukmu(degerlendirme(58.0, 60.0, False))
    assert h.startswith("İŞE YARAMIYOR")
    assert "hep aynı yönü" in h


def test_hukum_anlamli_ise_gecti_der():
    h = yon_hukmu(degerlendirme(62.0, 55.0, True))
    assert h.startswith("Hep aynı yönü söylemeyi anlamlı şekilde GEÇTİ")


def test_guncel_olasilik_son_gunun_ozelliklerini_kullanir_etiketsizleri_egitmez():
    df = ohlcv(300)
    model = CasusModel()
    p, gun = guncel_olasilik(df, model, egitim_gun=250, ufuk=5)
    assert gun == df.index[-1]
    assert p == pytest.approx(0.6)
    egitim = model.egitimler[0]
    assert egitim[-1] == df.index[-6]  # etiketi belli olan son gün
    assert len(egitim) == 250


# --- Duygu özelliğiyle karşılaştırma ---------------------------------------
from src.tahmin.yon import yon_karsilastir


def _sonuc(olasiliklar, gercek):
    return pd.DataFrame({"olasilik": olasiliklar, "gercek": gercek},
                        index=pd.bdate_range("2025-01-01", periods=len(gercek)))


def test_yon_karsilastir_ayni_tahminde_iyilesme_yok():
    a = _sonuc([0.6] * 50, [1, 0] * 25)
    d = yon_karsilastir(a, a.copy(), ufuk=5)
    assert d["fark"] == 0
    assert d["iyilesti"] is False


def test_yon_karsilastir_kucuk_farki_anlamli_saymaz():
    gercek = [1, 0] * 50
    a = _sonuc([0.6 if g == 1 else 0.6 for g in gercek], gercek)    # %50
    b_ol = [0.6] * 100
    for i in range(1, 12, 2):  # 6 günde daha doğru
        b_ol[i] = 0.4
    d = yon_karsilastir(a, _sonuc(b_ol, gercek), ufuk=5)
    assert d["fark"] == pytest.approx(6.0)
    assert d["iyilesti"] is False
    assert d["p_degeri"] > 0.05


def test_yon_karsilastir_buyuk_tutarli_farki_anlamli_sayar():
    gercek = [1, 0] * 250
    a = _sonuc([0.6] * 500, gercek)                                # %50
    b = _sonuc([0.6 if g == 1 else 0.4 for g in gercek], gercek)   # %100
    d = yon_karsilastir(a, b, ufuk=5)
    assert d["iyilesti"] is True
    assert d["p_degeri"] < 0.05


def test_walk_forward_yon_duygu_ile_ozellik_onemlerinde_duygu_var():
    df = ohlcv(400)
    gunluk = pd.DataFrame({"ortalama": [0.5] * 10, "adet": [1] * 10},
                          index=pd.Index([t.date() for t in df.index[-200::20]], name="tarih"))
    s = walk_forward_yon(df, LightGBMYonModel(tur_sayisi=20), egitim_gun=250, adim=50,
                         ufuk=5, duygu=gunluk)
    assert "duygu_5" in s.attrs["ozellik_onemleri"].index


def test_karsilastirma_hukmu_iyilesmeyince_acikca_soyler():
    from src.tahmin.yon import karsilastirma_hukmu
    m = karsilastirma_hukmu({"iyilesti": False, "eski_dogruluk": 53.4,
                             "yeni_dogruluk": 54.1, "p_degeri": 0.41})
    assert "İYİLEŞTİRMEDİ" in m and "%53,4" in m and "%54,1" in m


def test_karsilastirma_hukmu_neyin_eklendigini_soyler():
    from src.tahmin.yon import karsilastirma_hukmu
    d = {"iyilesti": False, "eski_dogruluk": 50.0, "yeni_dogruluk": 51.0, "p_degeri": 0.5}
    m = karsilastirma_hukmu(d, eklenen="Mum özellikleri")
    assert m.startswith("Mum özellikleri") and "Haber" not in m


def test_guncel_olasilik_az_veride_anlasilir_hata_verir():
    """Denetim 28: veri egitim_gun+ufuk'tan kısaysa negatif dilim sessizce yanlış eğitiyordu."""
    with pytest.raises(ValueError, match="yetersiz"):
        guncel_olasilik(ohlcv(200), CasusModel(), egitim_gun=250, ufuk=5)


# --- Denetim 2 #3: gösterilen yüzde (ör. %62) gerçekten %62 mi? ------------------------

def test_kalibre_ve_bilgili_olasilik_guvenilir_sayilir():
    rng = np.random.default_rng(1)
    p = rng.uniform(0.05, 0.95, 4000)
    gercek = (rng.uniform(size=4000) < p).astype(int)
    k = olasilik_kalibrasyonu(sonuc_tablosu(p, gercek))
    assert k["brier"] < k["brier_taban"]
    assert k["kalibrasyon_hatasi"] < 3  # yüzde puan
    assert k["guvenilir"] is True


def test_asiri_emin_olasilik_guvenilmez():
    # Model hep %90 diyor ama günlerin %60'ında yükseliyor: yön çoğunlukla doğru,
    # yüzde ise yanlış. Yüzde gösterilmemeli.
    gercek = [1] * 60 + [0] * 40
    k = olasilik_kalibrasyonu(sonuc_tablosu([0.9] * 100, gercek))
    assert k["kalibrasyon_hatasi"] == pytest.approx(30.0)
    assert k["guvenilir"] is False


def test_bilgisiz_sabit_olasilik_tabani_gecemez():
    gercek = [1] * 55 + [0] * 45
    k = olasilik_kalibrasyonu(sonuc_tablosu([0.55] * 100, gercek))
    assert k["brier"] == pytest.approx(k["brier_taban"])
    assert k["guvenilir"] is False


def test_kalibrasyon_hukmu_yuzdeyi_neden_gostermedigini_soyler():
    kotu = {"guvenilir": False, "kalibrasyon_hatasi": 30.0, "brier": 0.33, "brier_taban": 0.24}
    assert "gösterilmiyor" in kalibrasyon_hukmu(kotu)
    assert "30" in kalibrasyon_hukmu(kotu)
    iyi = {"guvenilir": True, "kalibrasyon_hatasi": 2.0, "brier": 0.2, "brier_taban": 0.25}
    assert "uyuştu" in kalibrasyon_hukmu(iyi)


# --- Ölçülmüş yükselme ihtimali: benzer olasılık verilen günlerde gerçekten kaç kez yükseldi --

def test_benzer_gun_orani_en_yakin_gunlerin_gercek_yukselis_orani():
    # Model 0,8 dediği 50 günün 30'unda, 0,2 dediği 50 günün 10'unda yükselmiş.
    p = [0.8] * 50 + [0.2] * 50
    gercek = [1] * 30 + [0] * 20 + [1] * 10 + [0] * 40
    o = benzer_gun_orani(sonuc_tablosu(p, gercek), 0.78, en_az=50)
    assert o == {"oran": pytest.approx(60.0), "ornek": 50}
    o = benzer_gun_orani(sonuc_tablosu(p, gercek), 0.25, en_az=50)
    assert o["oran"] == pytest.approx(20.0)


def test_benzer_gun_orani_az_veride_hepsini_kullanir_bos_olasilikta_none():
    s = sonuc_tablosu([0.6, 0.4, 0.5], [1, 0, 1])
    assert benzer_gun_orani(s, 0.6, en_az=40)["ornek"] == 3
    assert benzer_gun_orani(s, float("nan")) == {"oran": None, "ornek": 0}
    assert benzer_gun_orani(s.iloc[:0], 0.6) == {"oran": None, "ornek": 0}
