"""Hisse ekranı için JSON üretimi (src/disa_aktar.py) testleri. Ağ yok."""
import json
from datetime import date, timedelta

import pandas as pd
import pytest

from src import disa_aktar
from src.veri import KOLONLAR, BosVeriHatasi


def fiyat_tablosu(gun_sayisi, baslangic=100.0):
    """Her gün 1 TL artan, veri.py ile aynı kolonlara sahip tablo."""
    tarihler = [date(2026, 1, 1) + timedelta(days=i) for i in range(gun_sayisi)]
    kapanis = [baslangic + i for i in range(gun_sayisi)]
    return pd.DataFrame(
        {
            "acilis": [k - 0.5 for k in kapanis],
            "en_yuksek": [k + 1 for k in kapanis],
            "en_dusuk": [k - 1 for k in kapanis],
            "kapanis": kapanis,
            "hacim": [1000] * gun_sayisi,
        },
        index=pd.Index(tarihler, name="tarih"),
    )[KOLONLAR]


def test_sembol_soneksiz_ve_buyuk_harf():
    sonuc = disa_aktar.hisse_verisi_olustur(fiyat_tablosu(60), "thyao.is")
    assert sonuc["sembol"] == "THYAO"


def test_her_gun_fiyat_ve_gosterge_alanlarini_icerir():
    sonuc = disa_aktar.hisse_verisi_olustur(fiyat_tablosu(60), "THYAO")
    gunler = sonuc["gunler"]
    assert len(gunler) == 60
    son = gunler[-1]
    for alan in ("tarih", "acilis", "en_yuksek", "en_dusuk", "kapanis", "hacim",
                 "sma20", "sma50", "bb_ust", "bb_orta", "bb_alt",
                 "rsi14", "macd", "macd_sinyal", "macd_hist"):
        assert alan in son, alan
    assert son["tarih"] == "2026-03-01"
    assert son["kapanis"] == 159.0
    # SMA20 son 20 kapanışın ortalaması: 140..159 → 149.5
    assert son["sma20"] == pytest.approx(149.5)


def test_hesaplanamayan_gostergeler_null_olur():
    sonuc = disa_aktar.hisse_verisi_olustur(fiyat_tablosu(30), "THYAO")
    ilk = sonuc["gunler"][0]
    assert ilk["sma20"] is None and ilk["rsi14"] is None
    assert sonuc["gunler"][-1]["sma50"] is None
    metin = json.dumps(sonuc)
    assert "NaN" not in metin


def test_ozet_son_fiyat_gunluk_degisim_ve_rsi_sinyali():
    sonuc = disa_aktar.hisse_verisi_olustur(fiyat_tablosu(60), "THYAO")
    ozet = sonuc["ozet"]
    assert ozet["tarih"] == "2026-03-01"
    assert ozet["fiyat"] == 159.0
    # 158 → 159: %0.6329
    assert ozet["degisim_yuzde"] == pytest.approx(100 / 158, abs=1e-3)
    # Sürekli artan seride RSI 100 → "aşırı alım"
    assert ozet["rsi"] == pytest.approx(100)
    assert ozet["rsi_sinyal"] == "aşırı alım"


def test_tek_gunluk_veride_degisim_ve_rsi_bos():
    ozet = disa_aktar.hisse_verisi_olustur(fiyat_tablosu(1), "THYAO")["ozet"]
    assert ozet["degisim_yuzde"] is None
    assert ozet["rsi"] is None
    assert ozet["rsi_sinyal"] == "yetersiz veri"


def test_bos_veride_hata():
    with pytest.raises(BosVeriHatasi):
        disa_aktar.hisse_verisi_olustur(fiyat_tablosu(0), "THYAO")


def test_dosya_yazar_ve_listeyi_gunceller(tmp_path):
    disa_aktar.hisse_dosyasi_yaz(tmp_path, "THYAO", fiyat_tablosu(40))
    disa_aktar.hisse_dosyasi_yaz(tmp_path, "asels", fiyat_tablosu(40))
    disa_aktar.hisse_dosyasi_yaz(tmp_path, "THYAO", fiyat_tablosu(41))

    veri = json.loads((tmp_path / "hisse" / "THYAO.json").read_text(encoding="utf-8"))
    assert len(veri["gunler"]) == 41
    assert (tmp_path / "hisse" / "ASELS.json").exists()
    liste = json.loads((tmp_path / "liste.json").read_text(encoding="utf-8"))
    assert liste == ["ASELS", "THYAO"]
    assert not list(tmp_path.rglob("*.tmp"))


def test_main_veri_getiriciyi_kullanir_hatali_sembolu_atlar(tmp_path, capsys):
    def getirici(sembol):
        if sembol.startswith("YOK"):
            raise BosVeriHatasi("YOK.IS için fiyat verisi bulunamadı.")
        return fiyat_tablosu(30)

    kod = disa_aktar.main(["thyao", "YOK", "--klasor", str(tmp_path)], getirici=getirici)

    assert kod == 1
    assert (tmp_path / "hisse" / "THYAO.json").exists()
    assert not (tmp_path / "hisse" / "YOK.json").exists()
    cikti = capsys.readouterr()
    assert "THYAO" in cikti.out and "YOK" in cikti.err


def test_main_hepsi_basariliysa_sifir_doner(tmp_path):
    kod = disa_aktar.main(["THYAO", "--klasor", str(tmp_path)], getirici=lambda s: fiyat_tablosu(30))
    assert kod == 0


# --- İzleme listesi için özet ve sembol dosyası -------------------------------

def test_ozet_dosyasi_her_hissenin_ozetini_tutar(tmp_path):
    disa_aktar.hisse_dosyasi_yaz(tmp_path, "THYAO", fiyat_tablosu(40))
    disa_aktar.hisse_dosyasi_yaz(tmp_path, "ASELS", fiyat_tablosu(30, baslangic=50))

    ozet = json.loads((tmp_path / "ozet.json").read_text(encoding="utf-8"))
    assert set(ozet) == {"THYAO", "ASELS"}
    assert ozet["THYAO"]["fiyat"] == 139.0
    assert ozet["ASELS"]["fiyat"] == 79.0
    assert set(ozet["THYAO"]) == {"tarih", "fiyat", "degisim_yuzde", "rsi", "rsi_sinyal",
                                  "ertesi_gun", "supheli_sicrama", "veri_baslangici"}
    assert ozet["THYAO"]["ertesi_gun"] is None  # 40 günlük veri yetmez


def test_sembol_dosyasi_okunur_yorum_ve_bos_satir_atlanir(tmp_path):
    dosya = tmp_path / "izlenecekler.txt"
    dosya.write_text("# izlenecek hisseler\nTHYAO\n\n asels \nthyao\n", encoding="utf-8")
    assert disa_aktar.sembol_dosyasi_oku(dosya) == ["THYAO", "ASELS"]


def test_main_sembol_verilmezse_dosyadan_okur(tmp_path):
    dosya = tmp_path / "liste.txt"
    dosya.write_text("THYAO\nGARAN\n", encoding="utf-8")
    cekilen = []

    def getirici(sembol):
        cekilen.append(sembol)
        return fiyat_tablosu(30)

    kod = disa_aktar.main(["--klasor", str(tmp_path / "cikti"), "--dosya", str(dosya)], getirici=getirici)
    assert kod == 0
    assert cekilen == ["THYAO.IS", "GARAN.IS"]


def test_main_sembol_de_dosya_da_yoksa_anlasilir_hata(tmp_path, capsys):
    kod = disa_aktar.main(["--klasor", str(tmp_path), "--dosya", str(tmp_path / "yok.txt")])
    assert kod == 2
    assert "yok.txt" in capsys.readouterr().err


def test_ozet_ertesi_gun_araligi_ve_isabeti():
    o = disa_aktar.hisse_verisi_olustur(fiyat_tablosu(400), "THYAO")["ozet"]["ertesi_gun"]
    assert set(o) == {"tarih", "alt_yuzde", "ust_yuzde", "isabet", "gun_sayisi", "guvenilir"}
    assert isinstance(o["guvenilir"], bool)  # denetim #21: kapsama hükmü izleme listesine de gider
    assert 0 < o["alt_yuzde"] <= o["ust_yuzde"]  # hep artan seri
    assert 0 <= o["isabet"] <= 100


def test_main_beklenmeyen_hata_digerlerini_durdurmaz(tmp_path, capsys):
    from src import disa_aktar

    def getirici(sembol):
        if sembol == "ASELS.IS":
            raise KeyError("kolon yok")
        return fiyat_tablosu(30)

    kod = disa_aktar.main(["ASELS", "THYAO", "--klasor", str(tmp_path)], getirici=getirici)
    assert kod == 1
    assert (tmp_path / "hisse" / "THYAO.json").exists()
    assert "ASELS" in capsys.readouterr().err


def test_ozet_yenilenince_tahmin_adiminin_beklenen_alani_korunur(tmp_path):
    # Beklenen değişim yalnız kapanışta tahmin adımında yazılır; gün içi fiyat
    # güncellemesi onu silmemeli.
    disa_aktar.hisse_dosyasi_yaz(tmp_path, "THYAO", fiyat_tablosu(40))
    yol = tmp_path / "ozet.json"
    ozet = json.loads(yol.read_text(encoding="utf-8"))
    ozet["THYAO"]["beklenen"] = {"yuzde": 0.8, "guvenilir": False}
    yol.write_text(json.dumps(ozet), encoding="utf-8")
    disa_aktar.hisse_dosyasi_yaz(tmp_path, "THYAO", fiyat_tablosu(41))
    yeni = json.loads(yol.read_text(encoding="utf-8"))["THYAO"]
    assert yeni["beklenen"] == {"yuzde": 0.8, "guvenilir": False}
    assert yeni["fiyat"] == 140.0


# --- Şüpheli sıçrama: BIST'te günlük fiyat sınırı ±%10; aşan değişim düzeltilmemiş
# bölünme/bedelsiz işaretidir (ör. IZFAS 2025-12-09'da +%38,8 görülmüştü). ---

def _sicramali(tarih_index, oran):
    df = fiyat_tablosu(60)
    df.iloc[tarih_index:, :4] = df.iloc[tarih_index:, :4] * oran
    return df


def test_fiyat_sinirini_asan_gun_supheli_sicrama_olarak_yazilir():
    df = _sicramali(40, 1.388)
    s = disa_aktar.supheli_sicramalar(df)
    assert [x["tarih"] for x in s] == [df.index[40].isoformat()]
    assert s[0]["degisim_yuzde"] == pytest.approx((140 * 1.388 / 139 - 1) * 100, rel=1e-3)
    ozet = disa_aktar.hisse_verisi_olustur(df, "IZFAS")["ozet"]
    assert ozet["supheli_sicrama"] == s


def test_normal_gunlerde_supheli_sicrama_bos():
    assert disa_aktar.supheli_sicramalar(fiyat_tablosu(60)) == []
    df = _sicramali(40, 1.09)  # tavana yakın (+%9,8) sınırın içinde
    assert disa_aktar.supheli_sicramalar(df) == []


def test_eski_yillardaki_sicrama_sayilmaz():
    df = _sicramali(5, 0.5)
    assert disa_aktar.supheli_sicramalar(df, gun=30) == []


def test_main_supheli_sicramayi_gunluge_yazar(tmp_path, capsys):
    df = _sicramali(40, 1.388)
    disa_aktar.main(["IZFAS", "--klasor", str(tmp_path)], getirici=lambda s: df)
    cikti = capsys.readouterr()
    assert "IZFAS" in cikti.err and "sıçrama" in cikti.err


# --- Yavuz kararı (2026-12-09): sıçramalı hissede sıçrama öncesi veri atılır ---

def test_sicrama_sonrasi_son_sicramadan_itibaren_keser():
    df = _sicramali(40, 1.388)
    kesik, s = disa_aktar.sicrama_sonrasi(df)
    assert kesik.index[0] == df.index[40]
    assert len(kesik) == 20
    assert [x["tarih"] for x in s] == [df.index[40].isoformat()]


def test_sicrama_yoksa_veri_aynen_kalir():
    df = fiyat_tablosu(60)
    kesik, s = disa_aktar.sicrama_sonrasi(df)
    assert s == [] and kesik.equals(df)


def test_hisse_verisi_sicrama_oncesini_kullanmaz_ve_baslangici_yazar():
    df = _sicramali(40, 1.388)
    v = disa_aktar.hisse_verisi_olustur(df, "IZFAS")
    assert v["gunler"][0]["tarih"] == df.index[40].isoformat()
    assert v["ozet"]["veri_baslangici"] == df.index[40].isoformat()
    assert v["ozet"]["supheli_sicrama"][0]["degisim_yuzde"] > 10.5
    normal = disa_aktar.hisse_verisi_olustur(fiyat_tablosu(60), "THYAO")["ozet"]
    assert normal["veri_baslangici"] is None
