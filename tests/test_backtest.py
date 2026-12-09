"""Walk-forward backtest testleri (src/tahmin/backtest.py).

Örnek seriler küçük; beklenen değerler elle hesaplanıp yoruma yazıldı.
"""
import pandas as pd
import pytest

from src.tahmin.backtest import ReferansModel, Tahmin, metrikler, walk_forward


def tablo(kapanislar, baslangic="2026-01-01"):
    gunler = pd.date_range(baslangic, periods=len(kapanislar), freq="D")
    return pd.DataFrame({"kapanis": [float(x) for x in kapanislar]}, index=gunler)


# --- Referans model ----------------------------------------------------------

def test_referans_model_yarini_bugunku_kapanis_sayar():
    model = ReferansModel()
    model.fit(tablo([10, 11, 12]))
    assert model.predict(tablo([10, 11, 12])).deger == 12.0


def test_referans_model_yuzde80_araligi_egitimdeki_gunluk_degisimlerden():
    # Eğitimdeki günlük değişimler: 1..11 (11 adet). %10 ve %90 dilimleri 2 ve 10.
    kapanislar = [100]
    for d in range(1, 12):
        kapanislar.append(kapanislar[-1] + d)
    model = ReferansModel()
    model.fit(tablo(kapanislar))
    t = model.predict(tablo([50, 60]))
    assert t == Tahmin(deger=60.0, alt=62.0, ust=70.0)


# --- Walk-forward akışı ------------------------------------------------------

def test_ilk_tahmin_egitim_penceresinden_sonraki_gun():
    df = tablo([10, 11, 12, 13, 14, 15])
    sonuc = walk_forward(df, ReferansModel(), egitim_gun=3, adim=2)
    # İlk 3 gün eğitim; 4., 5., 6. günler tahmin edilir.
    assert list(sonuc.index) == list(df.index[3:])
    assert list(sonuc.columns) == ["onceki_kapanis", "tahmin", "alt", "ust", "gercek"]


def test_referans_model_ile_tahminler_bir_onceki_kapanis():
    df = tablo([10, 11, 12, 13, 14, 15])
    sonuc = walk_forward(df, ReferansModel(), egitim_gun=3, adim=2)
    assert list(sonuc["tahmin"]) == [12.0, 13.0, 14.0]
    assert list(sonuc["gercek"]) == [13.0, 14.0, 15.0]
    assert list(sonuc["onceki_kapanis"]) == [12.0, 13.0, 14.0]


class KayitTutanModel:
    """Her çağrıda gördüğü verinin son tarihini kaydeden casus model."""

    def __init__(self):
        self.egitimler = []   # her eğitimde (ilk tarih, son tarih)
        self.tahminler = []   # her tahminde görülen son tarih

    def fit(self, egitim):
        self.egitimler.append((egitim.index[0], egitim.index[-1]))

    def predict(self, gecmis):
        self.tahminler.append(gecmis.index[-1])
        son = float(gecmis["kapanis"].iloc[-1])
        return Tahmin(son, son - 1, son + 1)


def test_pencere_adim_kadar_ileri_kayar_ve_boyu_sabit():
    df = tablo(range(10))
    model = KayitTutanModel()
    walk_forward(df, model, egitim_gun=4, adim=3)
    g = df.index
    # Tahmin edilecek günler 4..9 → eğitimler 4, 7. günlerden önce yapılır.
    assert model.egitimler == [(g[0], g[3]), (g[3], g[6])]


def test_cok_kisa_veride_aciklayici_hata():
    with pytest.raises(ValueError, match="en az"):
        walk_forward(tablo([1, 2, 3]), ReferansModel(), egitim_gun=3, adim=1)


# --- Veri sızıntısı yok ------------------------------------------------------

def test_model_tahmin_ettigi_gunu_ve_sonrasini_asla_gormez():
    df = tablo(range(1, 31))
    model = KayitTutanModel()
    sonuc = walk_forward(df, model, egitim_gun=10, adim=5)

    # Her tahminde model en fazla bir önceki günü görmüş olmalı.
    for gorulen_son, tahmin_gunu in zip(model.tahminler, sonuc.index):
        assert gorulen_son < tahmin_gunu
    # Her eğitimin son günü, o eğitimle yapılan ilk tahmin gününden önce.
    ilk_tahmin_gunleri = sonuc.index[::5]
    for (_, egitim_son), tahmin_gunu in zip(model.egitimler, ilk_tahmin_gunleri):
        assert egitim_son < tahmin_gunu


class GelecegiOkuyanModel:
    """Kendisine verilen tablonun tamamının ortalamasını tahmin eder.

    Gelecek veri sızarsa tahminleri değişir; sızıntıyı yakalamak için ideal.
    """

    def fit(self, egitim):
        self.egitim_ort = egitim["kapanis"].mean()

    def predict(self, gecmis):
        d = self.egitim_ort + gecmis["kapanis"].mean()
        return Tahmin(d, d - 1, d + 1)


def test_gelecekteki_veriyi_bozmak_gecmis_tahminleri_degistirmez():
    df = tablo(range(1, 41))
    bozuk = df.copy()
    kesim = 25
    bozuk.iloc[kesim:, 0] = 1_000_000.0  # 25. günden sonrası çılgın değerler

    asil = walk_forward(df, GelecegiOkuyanModel(), egitim_gun=10, adim=4)
    yeni = walk_forward(bozuk, GelecegiOkuyanModel(), egitim_gun=10, adim=4)

    # Tahmin günü ≤ kesim günü olan tüm tahminler birebir aynı kalmalı.
    sinir = df.index[kesim]
    pd.testing.assert_frame_equal(
        asil.loc[: sinir, ["tahmin", "alt", "ust"]],
        yeni.loc[: sinir, ["tahmin", "alt", "ust"]],
    )


def test_model_verilen_tabloyu_degistirse_bile_asil_veri_bozulmaz():
    class BozanModel:
        def fit(self, egitim):
            egitim["kapanis"] = 0.0

        def predict(self, gecmis):
            gecmis["kapanis"] = 0.0
            return Tahmin(1.0, 0.0, 2.0)

    df = tablo([10, 11, 12, 13, 14, 15])
    sonuc = walk_forward(df, BozanModel(), egitim_gun=3, adim=2)
    assert list(df["kapanis"]) == [10, 11, 12, 13, 14, 15]
    assert list(sonuc["gercek"]) == [13.0, 14.0, 15.0]


# --- Metrikler ---------------------------------------------------------------

def sonuc_tablosu(onceki, tahmin, gercek, alt=None, ust=None):
    return pd.DataFrame(
        {"onceki_kapanis": onceki, "tahmin": tahmin,
         "alt": alt if alt is not None else tahmin,
         "ust": ust if ust is not None else tahmin, "gercek": gercek},
        dtype=float,
    )


def test_mae_ve_mape_elle_hesaplanan():
    # hatalar: |100-110|=10, |200-190|=10 → MAE 10
    # yüzde: 10/110=9.0909, 10/190=5.2632 → ort. 7.1770
    s = sonuc_tablosu([100, 200], [100, 200], [110, 190])
    m = metrikler(s)
    assert m["mae"] == pytest.approx(10.0)
    assert m["mape"] == pytest.approx((10 / 110 + 10 / 190) / 2 * 100)
    assert m["gun_sayisi"] == 2


def test_yon_dogrulugu_yukselis_dusus_bilinen_gunlerin_yuzdesi():
    # Gün1: tahmin ↑, gerçek ↑ (doğru). Gün2: tahmin ↑, gerçek ↓ (yanlış).
    # Gün3: tahmin ↓, gerçek ↓ (doğru). Gün4: tahmin ↓, gerçek ↑ (yanlış).
    s = sonuc_tablosu(
        [10, 10, 10, 10],
        [11, 11, 9, 9],
        [12, 8, 8, 12],
    )
    assert metrikler(s)["yon_dogrulugu"] == pytest.approx(50.0)


def test_degisim_yok_tahmini_yon_bilmemis_sayilir():
    # Referans model hep "değişmez" der; fiyat oynadığı her gün yönü bilememiştir.
    # Gün3'te fiyat da değişmedi → orada doğru sayılır. 1/3 = %33.33
    s = sonuc_tablosu([10, 10, 10], [10, 10, 10], [11, 9, 10])
    assert metrikler(s)["yon_dogrulugu"] == pytest.approx(100 / 3)


def test_aralik_isabeti_gercegin_aralik_icinde_kaldigi_gunlerin_yuzdesi():
    # Gün1 içeride, Gün2 sınırda (içeride sayılır), Gün3 üstte, Gün4 altta → %50
    s = sonuc_tablosu(
        [10, 10, 10, 10], [10, 10, 10, 10], [11, 12, 15, 5],
        alt=[9, 9, 9, 9], ust=[12, 12, 12, 12],
    )
    assert metrikler(s)["aralik_isabeti"] == pytest.approx(50.0)
