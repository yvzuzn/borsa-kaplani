"""Teknik gösterge testleri.

Örnek veriler küçük tutuldu; beklenen değerler elle hesaplanıp yoruma yazıldı.
"""
import math

import pandas as pd
import pytest

from src import gostergeler as g


def tablo(kapanislar):
    """Sadece 'kapanis' kolonu olan, tarih indeksli küçük bir tablo."""
    gunler = pd.date_range("2026-01-01", periods=len(kapanislar), freq="D")
    return pd.DataFrame({"kapanis": [float(x) for x in kapanislar]}, index=gunler)


def degerler(seri):
    """NaN'ları None yaparak karşılaştırmayı kolaylaştırır."""
    return [None if pd.isna(x) else x for x in seri]


# --- SMA ---------------------------------------------------------------------

def test_sma_elle_hesaplanan_degerler():
    # [2, 4, 6, 8, 12], n=3 → (2+4+6)/3=4, (4+6+8)/3=6, (6+8+12)/3=8.667
    sonuc = g.sma(tablo([2, 4, 6, 8, 12]), 3)
    assert degerler(sonuc["sma3"]) == [None, None, 4.0, 6.0, pytest.approx(26 / 3)]


def test_sma_yeni_kolon_ekler_girdiyi_degistirmez():
    girdi = tablo([2, 4, 6, 8, 12])
    sonuc = g.sma(girdi, 3)
    assert list(girdi.columns) == ["kapanis"]
    assert list(sonuc.columns) == ["kapanis", "sma3"]
    assert sonuc.index.equals(girdi.index)


# --- EMA ---------------------------------------------------------------------

def test_ema_elle_hesaplanan_degerler():
    # n=3 → alfa = 2/(3+1) = 0.5. İlk değer ilk 3 günün SMA'sı: 4.
    # 4. gün: 0.5*8 + 0.5*4 = 6. 5. gün: 0.5*12 + 0.5*6 = 9.
    sonuc = g.ema(tablo([2, 4, 6, 8, 12]), 3)
    assert degerler(sonuc["ema3"]) == [None, None, 4.0, 6.0, 9.0]


def test_ema_girdiyi_degistirmez():
    girdi = tablo([2, 4, 6, 8, 12])
    g.ema(girdi, 3)
    assert list(girdi.columns) == ["kapanis"]


# --- RSI (Wilder) ------------------------------------------------------------

def test_rsi_elle_hesaplanan_degerler():
    # Fiyat: 10, 11, 12, 11, 13, 14 → değişim: +1, +1, -1, +2, +1. Periyot 3.
    # 4. gün: ort. kazanç (1+1+0)/3 = 2/3, ort. kayıp (0+0+1)/3 = 1/3
    #         RS = 2 → RSI = 100 - 100/3 = 66.667
    # 5. gün (Wilder): kazanç (2/3*2 + 2)/3 = 10/9, kayıp (1/3*2 + 0)/3 = 2/9
    #         RS = 5 → RSI = 100 - 100/6 = 83.333
    # 6. gün: kazanç (10/9*2 + 1)/3 = 29/27, kayıp (2/9*2)/3 = 4/27
    #         RS = 7.25 → RSI = 100 - 100/8.25 = 87.879
    sonuc = g.rsi(tablo([10, 11, 12, 11, 13, 14]), periyot=3)
    assert degerler(sonuc["rsi3"]) == [
        None, None, None,
        pytest.approx(200 / 3),
        pytest.approx(250 / 3),
        pytest.approx(100 - 100 / 8.25),
    ]


def test_rsi_varsayilan_periyot_14_ve_ilk_14_gun_nan():
    sonuc = g.rsi(tablo(range(1, 31)))
    assert "rsi14" in sonuc.columns
    # 14 değişim için 15 fiyat gerekir: ilk geçerli değer 15. gün.
    assert sonuc["rsi14"].iloc[:14].isna().all()
    assert not pd.isna(sonuc["rsi14"].iloc[14])


def test_rsi_hic_dusmeyen_seride_100_hic_yukselmeyen_seride_0():
    assert g.rsi(tablo(range(1, 31)))["rsi14"].iloc[-1] == 100.0
    assert g.rsi(tablo(range(30, 0, -1)))["rsi14"].iloc[-1] == 0.0


def test_rsi_girdiyi_degistirmez():
    girdi = tablo([10, 11, 12, 11, 13, 14])
    g.rsi(girdi, periyot=3)
    assert list(girdi.columns) == ["kapanis"]


# --- RSI sinyali -------------------------------------------------------------

def test_rsi_sinyali_esikler():
    df = tablo([1, 2, 3, 4, 5, 6])
    df["rsi14"] = [25.0, 30.0, 50.0, 70.0, 75.0, float("nan")]
    sonuc = g.rsi_sinyali(df)
    assert list(sonuc["rsi_sinyal"]) == [
        "aşırı satım",   # 25 < 30
        "nötr",          # tam 30 eşik dışı
        "nötr",
        "nötr",          # tam 70 eşik dışı
        "aşırı alım",    # 75 > 70
        "yetersiz veri", # RSI hesaplanamamış
    ]
    assert "rsi_sinyal" not in df.columns


def test_rsi_sinyali_rsi_kolonu_yoksa_kendisi_hesaplar():
    sonuc = g.rsi_sinyali(tablo(range(30, 0, -1)))
    assert sonuc["rsi_sinyal"].iloc[-1] == "aşırı satım"


def test_rsi_yatay_seride_50():
    # Ne kazanç ne kayıp var: 0/0 durumunda tarafsız değer 50.
    assert g.rsi(tablo([5] * 20))["rsi14"].iloc[-1] == 50.0


# --- MACD --------------------------------------------------------------------

def test_macd_elle_hesaplanan_degerler():
    # Küçük periyotlar: hızlı=2 (alfa 2/3), yavaş=3 (alfa 1/2), sinyal=2.
    # Fiyat: 2, 4, 6, 8, 12, 10
    # EMA2 (başlangıç gün2 = 3):  -, 3, 5, 7, 31/3, 91/9
    # EMA3 (başlangıç gün3 = 4):  -, -, 4, 6, 9, 9.5
    # MACD = EMA2 - EMA3:          -, -, 1, 1, 4/3, 11/18
    # Sinyal = MACD'nin EMA2'si (başlangıç (1+1)/2 = 1): -, -, -, 1, 11/9, 22/27
    # Histogram = MACD - sinyal:   -, -, -, 0, 1/9, -11/54
    sonuc = g.macd(tablo([2, 4, 6, 8, 12, 10]), hizli=2, yavas=3, sinyal=2)
    assert degerler(sonuc["macd"]) == [
        None, None, pytest.approx(1), pytest.approx(1),
        pytest.approx(4 / 3), pytest.approx(11 / 18),
    ]
    assert degerler(sonuc["macd_sinyal"]) == [
        None, None, None, pytest.approx(1), pytest.approx(11 / 9), pytest.approx(22 / 27),
    ]
    assert degerler(sonuc["macd_hist"]) == [
        None, None, None, pytest.approx(0), pytest.approx(1 / 9), pytest.approx(-11 / 54),
    ]


def test_macd_varsayilan_12_26_9_sabit_seride_sifir():
    sonuc = g.macd(tablo([50] * 40))
    son = sonuc.iloc[-1]
    assert son["macd"] == pytest.approx(0)
    assert son["macd_sinyal"] == pytest.approx(0)
    assert son["macd_hist"] == pytest.approx(0)
    # MACD 26. günde, sinyal 26+9-1 = 34. günde başlar.
    assert sonuc["macd"].iloc[:25].isna().all() and not pd.isna(sonuc["macd"].iloc[25])
    assert sonuc["macd_sinyal"].iloc[:33].isna().all() and not pd.isna(sonuc["macd_sinyal"].iloc[33])


def test_macd_girdiyi_degistirmez():
    girdi = tablo([2, 4, 6, 8, 12, 10])
    g.macd(girdi, hizli=2, yavas=3, sinyal=2)
    assert list(girdi.columns) == ["kapanis"]


# --- Bollinger bantları -------------------------------------------------------

def test_bollinger_elle_hesaplanan_degerler():
    # n=3, k=2, standart sapma nüfus formülüyle (ddof=0, Bollinger'ın tanımı).
    # Gün3 penceresi 2,4,6: ort 4, sapma √(8/3) ≈ 1.633 → üst 7.266, alt 0.734
    # Gün4 penceresi 4,6,8: ort 6, sapma √(8/3)
    sonuc = g.bollinger(tablo([2, 4, 6, 8]), n=3, k=2)
    s = math.sqrt(8 / 3)
    assert degerler(sonuc["bb_orta"]) == [None, None, 4.0, 6.0]
    assert degerler(sonuc["bb_ust"]) == [None, None, pytest.approx(4 + 2 * s), pytest.approx(6 + 2 * s)]
    assert degerler(sonuc["bb_alt"]) == [None, None, pytest.approx(4 - 2 * s), pytest.approx(6 - 2 * s)]


def test_bollinger_varsayilan_20_2_sabit_seride_bant_genisligi_sifir():
    son = g.bollinger(tablo([7] * 25)).iloc[-1]
    assert son["bb_ust"] == son["bb_orta"] == son["bb_alt"] == 7.0


def test_bollinger_girdiyi_degistirmez():
    girdi = tablo([2, 4, 6, 8])
    g.bollinger(girdi, n=3, k=2)
    assert list(girdi.columns) == ["kapanis"]


# --- Veri gösterge periyodundan kısa ------------------------------------------
# Beklenen: hata yok, satır sayısı aynı, kolonlar eklenir ama hepsi NaN.

KISA_VERI_DURUMLARI = [
    # (fonksiyon, gün sayısı, beklenen kolonlar)
    (lambda df: g.sma(df, 20), 19, ["sma20"]),
    (lambda df: g.ema(df, 20), 19, ["ema20"]),
    (lambda df: g.rsi(df), 14, ["rsi14"]),          # 15 fiyat gerekir
    (lambda df: g.macd(df), 25, ["macd", "macd_sinyal", "macd_hist"]),
    (lambda df: g.bollinger(df), 19, ["bb_orta", "bb_ust", "bb_alt"]),
]


@pytest.mark.parametrize("hesapla, gun, kolonlar", KISA_VERI_DURUMLARI)
def test_veri_periyottan_kisaysa_kolonlar_nan_olur_hata_vermez(hesapla, gun, kolonlar):
    girdi = tablo(range(1, gun + 1))
    sonuc = hesapla(girdi)
    assert len(sonuc) == gun
    for kolon in kolonlar:
        assert sonuc[kolon].isna().all(), kolon


@pytest.mark.parametrize("hesapla, gun, kolonlar", KISA_VERI_DURUMLARI)
def test_bos_tabloda_hata_vermez(hesapla, gun, kolonlar):
    sonuc = hesapla(tablo([]))
    assert len(sonuc) == 0
    assert set(kolonlar) <= set(sonuc.columns)


def test_macd_cizgisi_var_ama_sinyal_icin_veri_yetersiz():
    # 26–33 gün: MACD hesaplanır, 9 günlük sinyal için yeterli MACD yok.
    sonuc = g.macd(tablo(range(1, 31)))
    assert not pd.isna(sonuc["macd"].iloc[-1])
    assert sonuc["macd_sinyal"].isna().all()
    assert sonuc["macd_hist"].isna().all()


def test_kisa_veride_rsi_sinyali_yetersiz_veri_der():
    sonuc = g.rsi_sinyali(tablo(range(1, 10)))
    assert set(sonuc["rsi_sinyal"]) == {"yetersiz veri"}


# --- ATR -----------------------------------------------------------------------

def mumlu_tablo(kapanislar, yari_aralik=1.0):
    k = pd.Series([float(x) for x in kapanislar])
    df = pd.DataFrame({"acilis": k, "en_yuksek": k + yari_aralik, "en_dusuk": k - yari_aralik,
                       "kapanis": k})
    df.index = pd.date_range("2026-01-01", periods=len(df), freq="D")
    return df


def test_atr_bosluksuz_ve_araligi_2_olan_seride_2():
    sonuc = g.atr(mumlu_tablo([100] * 30), 14)
    assert degerler(sonuc["atr14"])[:13] == [None] * 13
    assert sonuc["atr14"].iloc[13:].tolist() == pytest.approx([2.0] * 17)


def test_atr_bosluklu_gunde_gercek_araligi_kullanir():
    # 15 gün sabit 100 (aralık 2), sonra 110'a boşluk: TR = max(2, |111-100|, |109-100|) = 11
    # Wilder: (2*13 + 11) / 14
    sonuc = g.atr(mumlu_tablo([100] * 15 + [110]), 14)
    assert sonuc["atr14"].iloc[-1] == pytest.approx((2 * 13 + 11) / 14)


# --- Hızlı hesap eski döngüyle birebir aynı (BIST 500 tahmini için hızlandırıldı) -------

def _eski_ema(seri, n):
    """Hızlandırmadan önceki pandas döngüsü (referans)."""
    sonuc = pd.Series(float("nan"), index=seri.index, dtype=float)
    gecerli = seri.dropna()
    if len(gecerli) < n:
        return sonuc
    alfa = 2 / (n + 1)
    onceki = gecerli.iloc[:n].mean()
    sonuc[gecerli.index[n - 1]] = onceki
    for etiket, deger in gecerli.iloc[n:].items():
        onceki = alfa * deger + (1 - alfa) * onceki
        sonuc[etiket] = onceki
    return sonuc


def _eski_rsi(kapanis, periyot):
    sonuc = pd.Series(float("nan"), index=kapanis.index, dtype=float)
    degisim = kapanis.diff().iloc[1:]
    if len(degisim) < periyot:
        return sonuc
    kazanc = degisim.clip(lower=0)
    kayip = (-degisim).clip(lower=0)
    ort_kazanc = kazanc.iloc[:periyot].mean()
    ort_kayip = kayip.iloc[:periyot].mean()

    def hesapla(k, z):
        if z == 0:
            return 100.0 if k > 0 else 50.0
        return 100 - 100 / (1 + k / z)

    sonuc[degisim.index[periyot - 1]] = hesapla(ort_kazanc, ort_kayip)
    for etiket in degisim.index[periyot:]:
        ort_kazanc = (ort_kazanc * (periyot - 1) + kazanc[etiket]) / periyot
        ort_kayip = (ort_kayip * (periyot - 1) + kayip[etiket]) / periyot
        sonuc[etiket] = hesapla(ort_kazanc, ort_kayip)
    return sonuc


def _rastgele_kapanis(n=600, tohum=3):
    import numpy as np
    rng = np.random.default_rng(tohum)
    k = 50 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    if n > 110:
        k[100:110] = k[99]  # düz dönem: kayıp 0 → RSI 100/50 dalı
    return pd.Series(k, index=pd.bdate_range("2022-01-03", periods=n))


@pytest.mark.parametrize("n", [3, 9, 12, 26])
def test_hizli_ema_eski_dongu_ile_birebir_ayni(n):
    seri = _rastgele_kapanis()
    seri.iloc[:5] = float("nan")       # baştaki boşluk (MACD çizgisi gibi)
    seri.iloc[300] = float("nan")      # aradaki boşluk atlanır
    pd.testing.assert_series_equal(g._ema_serisi(seri, n), _eski_ema(seri, n), check_exact=True)


@pytest.mark.parametrize("periyot", [2, 14])
def test_hizli_rsi_eski_dongu_ile_birebir_ayni(periyot):
    seri = _rastgele_kapanis()
    pd.testing.assert_series_equal(g._rsi_serisi(seri, periyot), _eski_rsi(seri, periyot),
                                   check_exact=True)


def test_hizli_hesap_kisa_seride_hepsi_nan():
    seri = _rastgele_kapanis(10)
    assert g._ema_serisi(seri, 12).isna().all()
    assert g._rsi_serisi(seri, 14).isna().all()
