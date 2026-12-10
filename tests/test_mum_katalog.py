"""Tüm mum formasyonlarının tespiti (src/tahmin/mum_katalog.py).

Her formasyon için elle kurulmuş mumlar: önce 12 günlük düzenli bir trend
(gövde 1, aralık 2), sonra formasyonun mumları. Formasyon son günde görülmeli.
"""
import pandas as pd
import pytest

from src.tahmin.mum_katalog import GRUPLAR, KATALOG, KODLAR, SOZLUK, tespit

# Düşüş: açılış 120 − i, kapanış 119 − i (son kapanış 108)
D = [(120 - i, 120 - i + 0.5, 119 - i - 0.5, 119 - i) for i in range(12)]
# Yükseliş: açılış 100 + i, kapanış 101 + i (son kapanış 112)
Y = [(100 + i, 101 + i + 0.5, 100 + i - 0.5, 101 + i) for i in range(12)]

UZUN_KIRMIZI = (108, 108.2, 104.8, 105)
UZUN_YESIL = (112, 115.2, 111.8, 115)

ORNEKLER = {
    # --- Tekli ---
    "cekic": D + [(100, 101.05, 95, 101)],
    "asilan_adam": Y + [(112, 113.05, 107, 113)],
    "ters_cekic": D + [(100, 106, 99.95, 101)],
    "kayan_yildiz": Y + [(112, 118, 111.95, 113)],
    "boga_marubozu": D + [(108, 111.05, 107.95, 111)],
    "ayi_marubozu": D + [(108, 108.05, 104.95, 105)],
    "kapanis_marubozu_boga": D + [(108, 111.02, 107.5, 111)],
    "kapanis_marubozu_ayi": D + [(108, 108.5, 104.98, 105)],
    "kemer_boga": D + [(108, 111.5, 107.98, 111)],
    "kemer_ayi": Y + [(112, 112.02, 108.5, 109)],
    "tirasli_tepe": D + [(108, 108.82, 107.5, 108.8)],
    "tirasli_dip": D + [(108, 108.5, 107.18, 107.2)],
    "topac": D + [(108, 109, 107, 108.3)],
    "yuksek_dalga": D + [(108, 110, 106, 108.5)],
    "doji": D + [(108, 109, 107, 108.05)],
    "uzun_bacakli_doji": D + [(108, 110, 106, 108.1)],
    "yusufcuk_doji": D + [(108, 108.05, 105, 108)],
    "mezar_tasi_doji": Y + [(112, 115, 111.95, 112)],
    "dort_fiyat_doji": D + [(108, 108, 108, 108)],
    # --- İkili ---
    "yutan_boga": D + [(108, 108.3, 106.7, 107), (106.8, 109.3, 106.5, 109)],
    "yutan_ayi": Y + [(112, 113.3, 111.7, 113), (113.2, 113.5, 110.5, 111)],
    "hamile_boga": D + [UZUN_KIRMIZI, (105.5, 106.8, 105.3, 106.5)],
    "hamile_ayi": Y + [UZUN_YESIL, (114.5, 114.7, 113.2, 113.5)],
    "hamile_hac_boga": D + [UZUN_KIRMIZI, (106, 107, 105.5, 106.05)],
    "hamile_hac_ayi": Y + [UZUN_YESIL, (113.5, 114.5, 113, 113.55)],
    "delen_mum": D + [UZUN_KIRMIZI, (104.5, 107, 104.3, 106.8)],
    "kara_bulut": Y + [UZUN_YESIL, (115.5, 115.7, 113, 113.2)],
    "cimbiz_dip": D + [(108, 108.2, 106.5, 107), (107, 108, 106.52, 107.8)],
    "cimbiz_tepe": Y + [(112, 113.5, 111.8, 113), (113, 113.48, 112, 112.2)],
    "tekme_boga": D + [(108, 108.02, 104.98, 105), (108.5, 111.52, 108.48, 111.5)],
    "tekme_ayi": D + [(108, 111.02, 107.98, 111), (107.5, 107.52, 104.48, 104.5)],
    "karsi_saldiri_boga": D + [UZUN_KIRMIZI, (102, 105.2, 101.8, 105.02)],
    "karsi_saldiri_ayi": Y + [UZUN_YESIL, (118, 118.2, 114.8, 114.98)],
    "guvercin_yuvasi": D + [UZUN_KIRMIZI, (107, 107.3, 105.5, 106)],
    "inen_sahin": Y + [UZUN_YESIL, (113, 114.5, 112.8, 114)],
    "eslesen_dip": D + [(108, 108.2, 106.8, 107), (107.6, 107.8, 106.9, 107.02)],
    "eslesen_tepe": Y + [(112, 113.2, 111.8, 113), (112.4, 113.1, 112.2, 112.98)],
    "ayrilan_boga": Y + [(112, 112.2, 110.8, 111), (112.02, 114.8, 111.9, 114.6)],
    "ayrilan_ayi": D + [(108, 109.2, 107.8, 109), (107.98, 108.1, 105.2, 105.4)],
    "boyun_ustu": D + [UZUN_KIRMIZI, (103.5, 104.85, 103.3, 104.82)],
    "boyun_ici": D + [UZUN_KIRMIZI, (103.5, 105.3, 103.3, 105.2)],
    "itme": D + [UZUN_KIRMIZI, (103.5, 106.4, 103.3, 106.2)],
    "yukselen_pencere": Y + [(112, 113.2, 111.8, 113), (114, 115.2, 113.8, 115)],
    "dusen_pencere": D + [(108, 108.2, 106.8, 107), (106, 106.2, 104.8, 105)],
    "doji_yildizi_boga": D + [UZUN_KIRMIZI, (104, 104.5, 103.5, 104.05)],
    "doji_yildizi_ayi": Y + [UZUN_YESIL, (116, 116.5, 115.5, 116.05)],
    # --- Üçlü ---
    "hikkake_boga": D + [(108, 110, 106, 107), (107, 109, 107, 108), (107.5, 108.5, 106.5, 107)],
    "hikkake_ayi": D + [(108, 110, 106, 107), (107, 109, 107, 108), (108.2, 109.5, 107.5, 109)],
    "sabah_yildizi": D + [UZUN_KIRMIZI, (104, 104.6, 103.6, 104.3), (104.5, 107.2, 104.4, 107)],
    "aksam_yildizi": Y + [UZUN_YESIL, (116, 116.4, 115.4, 115.7), (115.5, 115.6, 112.8, 113)],
    "sabah_doji_yildizi": D + [UZUN_KIRMIZI, (104, 104.5, 103.5, 104.05), (104.5, 107.2, 104.4, 107)],
    "aksam_doji_yildizi": Y + [UZUN_YESIL, (116, 116.5, 115.5, 116.05), (115.5, 115.6, 112.8, 113)],
    "terk_bebek_boga": D + [UZUN_KIRMIZI, (104, 104.3, 103.7, 104.02), (105, 107.2, 104.9, 107)],
    "terk_bebek_ayi": Y + [UZUN_YESIL, (116, 116.3, 115.7, 116.02), (115, 115.1, 112.8, 113)],
    "uc_beyaz_asker": D + [(108, 110.05, 107.8, 110), (109, 112.05, 108.8, 112), (111, 114.05, 110.8, 114)],
    "uc_kara_karga": Y + [(112, 112.2, 109.95, 110), (111, 111.2, 107.95, 108), (109, 109.2, 105.95, 106)],
    "ozdes_uc_karga": Y + [(112, 112.2, 109.95, 110), (110.02, 110.2, 107.95, 108), (108, 108.1, 105.95, 106)],
    "uc_icten_yukari": D + [UZUN_KIRMIZI, (105.5, 106.8, 105.3, 106.5), (106.5, 108.5, 106.3, 108.3)],
    "uc_icten_asagi": Y + [UZUN_YESIL, (114.5, 114.7, 113.2, 113.5), (113.5, 113.7, 111.5, 111.7)],
    "uc_distan_yukari": D + [(108, 108.3, 106.7, 107), (106.8, 109.3, 106.5, 109), (109, 110.2, 108.8, 110)],
    "uc_distan_asagi": Y + [(112, 113.3, 111.7, 113), (113.2, 113.5, 110.5, 111), (111, 111.2, 109.8, 110)],
    "uclu_yildiz_boga": D + [(108, 108.5, 107.5, 108.05), (107, 107.5, 106.5, 107.05), (108, 108.5, 107.5, 108.05)],
    "uclu_yildiz_ayi": Y + [(112, 112.5, 111.5, 112.05), (113, 113.5, 112.5, 113.05), (112, 112.5, 111.5, 112.05)],
    "ilerleme_blogu": Y + [(112, 115.1, 111.9, 115), (114, 116.5, 113.9, 116), (115.5, 117.5, 115.4, 116.5)],
    "duraksama": Y + [(112, 115.1, 111.9, 115), (114.5, 117.6, 114.4, 117.5), (117.5, 118.2, 117.4, 117.8)],
    "cubuk_sandvic": D + [(108, 108.2, 106.8, 107), (107.5, 108.8, 107.3, 108.5), (109, 109.2, 106.9, 107.02)],
    "uc_nehir": D + [UZUN_KIRMIZI, (106, 106.2, 103, 105.5), (104.5, 105.2, 104, 105)],
    "bosluklu_iki_karga": Y + [UZUN_YESIL, (116.5, 116.7, 115.8, 116), (117, 117.2, 115.3, 115.5)],
    "iki_karga": Y + [UZUN_YESIL, (116.5, 116.7, 115.8, 116), (116.3, 116.4, 113.3, 113.5)],
    "guneyde_uc_yildiz": D + [(108, 108.2, 103.5, 105), (106, 106.2, 104, 105),
                              (105.2, 105.22, 104.68, 104.7)],
    "kirlangic": D + [(108, 108.02, 104.98, 105), (105, 105.02, 101.98, 102),
                      (101, 102.5, 100.5, 100.8), (103, 103.05, 100, 100.2)],
    "kopus_boga": D + [UZUN_KIRMIZI, (104, 104.2, 102.8, 103), (103, 103.1, 101.5, 102),
                       (102, 102.05, 100.4, 100.5), (100.5, 104.6, 100.4, 104.5)],
    "kopus_ayi": Y + [UZUN_YESIL, (116, 117.2, 115.8, 117), (117, 118.5, 116.9, 118),
                      (118, 119.6, 117.95, 119.5), (119.5, 119.6, 115.4, 115.5)],
    "merdiven_dip": D + [(108, 108.2, 105.8, 106), (106.5, 106.7, 103.8, 104), (104.5, 104.7, 101.8, 102),
                         (102, 103.5, 100.8, 101), (102.5, 104, 102.3, 103.8)],
    "merdiven_tepe": Y + [(112, 114.2, 111.8, 114), (113.5, 116.2, 113.3, 116), (115.5, 118.2, 115.3, 118),
                          (118, 119.2, 116.5, 119), (117.5, 117.7, 116, 116.2)],
    # --- Devam ---
    "yukselen_uc_metod": Y + [UZUN_YESIL, (114.5, 114.7, 113.9, 114), (114, 114.2, 113.3, 113.5),
                              (113.5, 113.7, 112.8, 113), (113.2, 116.2, 113.1, 116)],
    "dusen_uc_metod": D + [UZUN_KIRMIZI, (105.5, 106.1, 105.3, 106), (106, 106.5, 105.8, 106.4),
                           (106.4, 107, 106.2, 106.8), (106.6, 106.7, 103.8, 104)],
    "mat_tutma": Y + [UZUN_YESIL, (116, 116.6, 115.8, 116.3), (116, 116.2, 115.3, 115.5),
                      (115.5, 115.7, 114.8, 115), (115.3, 118.2, 115.2, 118)],
    "tasuki_yukari": Y + [(112, 113.2, 111.8, 113), (114, 115.2, 113.8, 115), (114.5, 114.6, 113.4, 113.5)],
    "tasuki_asagi": D + [(108, 108.2, 106.8, 107), (106, 106.2, 104.8, 105), (105.5, 106.6, 105.4, 106.5)],
    "yan_yana_yukari": Y + [(112, 113.2, 111.8, 113), (114, 115.2, 113.8, 115), (114.02, 115.3, 113.9, 115.1)],
    "yan_yana_asagi": D + [(108, 108.2, 106.8, 107), (105, 106.2, 104.8, 106), (105.02, 106.3, 104.9, 106.1)],
    "uc_cizgili_vurus_boga": Y + [(112, 113.2, 111.8, 113), (113, 114.2, 112.8, 114), (114, 115.2, 113.8, 115),
                                  (115.5, 115.6, 111.5, 111.7)],
    "uc_cizgili_vurus_ayi": D + [(108, 108.2, 106.8, 107), (107, 107.2, 105.8, 106), (106, 106.2, 104.8, 105),
                                 (104.5, 108.5, 104.4, 108.3)],
    "bosluklu_uc_yukari": Y + [(112, 113.2, 111.8, 113), (114, 115.2, 113.8, 115), (114.5, 114.6, 112.3, 112.5)],
    "bosluklu_uc_asagi": D + [(108, 108.2, 106.8, 107), (106, 106.2, 104.8, 105), (105.5, 107.7, 105.4, 107.5)],
}


def mumlar(satirlar):
    df = pd.DataFrame(satirlar, columns=["acilis", "en_yuksek", "en_dusuk", "kapanis"], dtype=float)
    df["hacim"] = 1000.0
    df.index = pd.bdate_range("2026-01-05", periods=len(df))
    return df


def son_gun(satirlar):
    t = tespit(mumlar(satirlar)).iloc[-1]
    return {k for k in KODLAR if t[k]}


def test_katalogdaki_her_formasyonun_ornegi_var():
    assert set(ORNEKLER) == set(KODLAR)


@pytest.mark.parametrize("kod", KODLAR)
def test_formasyon_son_gunde_bulunur(kod):
    assert kod in son_gun(ORNEKLER[kod])


def test_katalog_alanlari_dolu_ve_tutarli():
    assert len(KODLAR) == len(set(KODLAR))
    for f in KATALOG:
        assert f["grup"] in GRUPLAR
        assert f["yon"] in (-1, 0, 1)
        assert f["mum_sayisi"] >= 1
        for alan in ("ad", "sinyal", "yapi", "yorum"):
            assert f[alan].strip(), (f["kod"], alan)
    assert SOZLUK["cekic"]["ad"] == "Çekiç (Hammer)"


def test_yavuzun_listesindeki_tum_formasyonlar_var():
    gereken = {
        "cekic", "ters_cekic", "asilan_adam", "kayan_yildiz", "boga_marubozu", "ayi_marubozu",
        "kemer_boga", "kemer_ayi", "tirasli_tepe", "tirasli_dip", "topac", "yuksek_dalga", "doji",
        "uzun_bacakli_doji", "yusufcuk_doji", "mezar_tasi_doji", "dort_fiyat_doji",
        "yutan_boga", "yutan_ayi", "hamile_boga", "hamile_ayi", "hamile_hac_boga",
        "hamile_hac_ayi", "delen_mum", "kara_bulut", "cimbiz_dip", "cimbiz_tepe", "tekme_boga",
        "tekme_ayi", "karsi_saldiri_boga", "karsi_saldiri_ayi", "guvercin_yuvasi", "inen_sahin",
        "eslesen_dip", "eslesen_tepe", "ayrilan_boga", "ayrilan_ayi", "boyun_ustu", "boyun_ici",
        "itme", "yukselen_pencere", "dusen_pencere", "sabah_yildizi", "aksam_yildizi",
        "sabah_doji_yildizi", "aksam_doji_yildizi", "terk_bebek_boga", "terk_bebek_ayi",
        "uc_beyaz_asker", "uc_kara_karga", "ozdes_uc_karga", "uc_icten_yukari", "uc_icten_asagi",
        "uc_distan_yukari", "uc_distan_asagi", "uclu_yildiz_boga", "uclu_yildiz_ayi",
        "ilerleme_blogu", "duraksama", "cubuk_sandvic", "merdiven_dip", "merdiven_tepe",
        "kirlangic", "uc_nehir", "bosluklu_iki_karga", "yukselen_uc_metod", "dusen_uc_metod",
        "mat_tutma", "tasuki_yukari", "tasuki_asagi", "yan_yana_yukari", "yan_yana_asagi",
        "uc_cizgili_vurus_boga", "uc_cizgili_vurus_ayi", "bosluklu_uc_yukari", "bosluklu_uc_asagi",
    }
    assert gereken <= set(KODLAR)


def test_cekic_yukselisten_sonra_cekic_degil_asilan_adam():
    s = son_gun(Y + [(112, 113.05, 107, 113)])
    assert "cekic" not in s and "asilan_adam" in s


def test_siradan_mumda_donus_formasyonu_yok():
    s = son_gun(D + [(107.6, 108.5, 107, 108.2)])  # sıradan küçük yeşil mum
    assert s == set()


def test_ileriye_bakmaz():
    satirlar = ORNEKLER["sabah_yildizi"]
    once = tespit(mumlar(satirlar))
    sonra = tespit(mumlar(satirlar + [(110, 111, 109, 110.5), (110, 112, 100, 101)]))
    pd.testing.assert_frame_equal(once, sonra.iloc[:len(once)])


def test_tablo_kolonlari_ve_bastaki_gunler():
    t = tespit(mumlar(D))
    assert list(t.columns) == KODLAR
    assert t.dtypes.eq(bool).all()
    assert not t.iloc[:5].any().any()  # ortalama ve trend için yeterli geçmiş yokken formasyon yok
