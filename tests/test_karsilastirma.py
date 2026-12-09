"""Modelleri referans modelle karşılaştıran tablonun testleri."""
import numpy as np
import pandas as pd
import pytest

from src.tahmin.karsilastirma import karsilastir


def sonuc(hatalar, gercek=100.0):
    """Verilen tahmin hatalarıyla (gerçek − tahmin) bir backtest sonucu üretir."""
    hatalar = np.asarray(hatalar, dtype=float)
    tahmin = gercek - hatalar
    return pd.DataFrame({
        "onceki_kapanis": gercek, "tahmin": tahmin,
        "alt": tahmin - 1, "ust": tahmin + 1, "gercek": gercek,
    }, index=pd.bdate_range("2026-01-01", periods=len(hatalar)))


REF = sonuc([2.0, -2.0] * 50)  # MAE 2


def test_tablo_her_model_icin_bir_satir_ve_referans_ilk():
    t = karsilastir({"Referans": REF, "Model A": sonuc([1.0, -1.0] * 50)})
    assert list(t.index) == ["Referans", "Model A"]
    assert list(t.columns) == [
        "MAE (TL)", "MAPE (%)", "Yön doğruluğu (%)", "%80 aralık isabeti (%)",
        "MAE farkı (%)", "Sonuç",
    ]
    assert t.loc["Referans", "Sonuç"] == "Kıyas çizgisi"


def test_hatasi_tutarli_bicimde_dusuk_model_gecer():
    t = karsilastir({"Referans": REF, "İyi": sonuc([1.0, -1.0] * 50)})
    assert t.loc["İyi", "MAE farkı (%)"] == pytest.approx(-50.0)
    assert t.loc["İyi", "Sonuç"] == "Referansı geçti"


def test_hatasi_yuksek_model_gecemez():
    t = karsilastir({"Referans": REF, "Kötü": sonuc([3.0, -3.0] * 50)})
    assert t.loc["Kötü", "MAE farkı (%)"] == pytest.approx(50.0)
    assert t.loc["Kötü", "Sonuç"] == "Referansı geçemedi"


def test_ortalamada_azicik_iyi_ama_dalgali_model_gecmis_sayilmaz():
    # Günlerin yarısında 0, yarısında 3.9 hata → MAE 1.95 (referanstan %2.5 iyi)
    # ama gün gün fark çok oynak; istatistiksel olarak anlamlı değil.
    hatalar = [0.0, 3.9] * 50
    t = karsilastir({"Referans": REF, "Şanslı": sonuc(hatalar)})
    assert t.loc["Şanslı", "MAE farkı (%)"] < 0
    assert t.loc["Şanslı", "Sonuç"] == "Referansı geçemedi (fark rastlantı sınırında)"


def test_farkli_gunlerde_test_edilen_sonuclar_reddedilir():
    kayik = REF.copy()
    kayik.index = kayik.index + pd.offsets.BDay(1)
    with pytest.raises(ValueError, match="aynı günler"):
        karsilastir({"Referans": REF, "Kayık": kayik})


def test_esik_kucukse_kritik_deger_buyur():
    from src.tahmin.karsilastirma import kritik_deger
    assert kritik_deger(0.05) == pytest.approx(1.96, abs=0.01)
    assert kritik_deger(0.05 / 20) > 3.0


# --- Denetim #9: otokorelasyona dayanıklı (HAC / Newey–West) t istatistiği ------

def test_t_istatistigi_bagimsiz_seride_klasik_t_ye_yakin():
    from src.tahmin.karsilastirma import _t_istatistigi
    rng = np.random.default_rng(0)
    fark = pd.Series(rng.normal(-0.2, 1, 2000))
    klasik = fark.mean() / (fark.std(ddof=1) / np.sqrt(len(fark)))
    assert _t_istatistigi(fark) == pytest.approx(klasik, rel=0.15)


def test_t_istatistigi_otokorelasyonlu_seride_kucuk_kalir():
    # Hata farkı kümelenirse (oynaklık kümelenmesi) bağımsız sayan t abartılır.
    from src.tahmin.karsilastirma import _t_istatistigi
    rng = np.random.default_rng(1)
    e = rng.normal(0, 1, 3000)
    x = np.zeros(3000)
    for i in range(1, 3000):
        x[i] = 0.8 * x[i - 1] + e[i]
    fark = pd.Series(x - 0.3)
    klasik = fark.mean() / (fark.std(ddof=1) / np.sqrt(len(fark)))
    hac = _t_istatistigi(fark)
    assert abs(hac) < abs(klasik) * 0.6
