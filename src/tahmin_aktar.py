"""Tahmin sayfası için JSON üretimi → `<klasor>/tahmin/<SEMBOL>.json`.

Dosyada: en iyi modelin 1–20 iş günlük tahmin bandı (%80), 5 günlük yön
olasılığı ve bu modelin geçmişte ne kadar tuttuğu, modellerin backtest
tablosu, kısa/uzun vade puanları ve gerekçeleri, son günün mum formasyonu.
"En iyi model": referansı ("yarın = bugün") istatistiksel olarak geçen model;
hiçbiri geçemezse referansın kendisi ve bunu açıkça söyleyen bir not.

Kullanım (proje klasöründen, internet gerekir):
    python -m src.tahmin_aktar THYAO ASELS
    python -m src.tahmin_aktar           # semboller izlenecekler.txt'den
    python -m src.tahmin_aktar --isci 1  # paralel değil, tek süreç

Hesap (backtest, LightGBM, ARIMA) makinenin tüm çekirdeklerinde paralel yapılır: BIST 500
böylece GitHub Actions'ın ücretsiz süresine sığar. Veri okuma ve dosya yazma ana süreçte,
sembol sırasıyla yapılır; sonuçlar tek süreçle birebir aynıdır.
"""
import argparse
import json
import multiprocessing
import os
import sys
import time
from collections import deque
from datetime import datetime
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from src.ayarlar import CIKTI_KLASORU, HAYATTA_KALAN_UYARISI, IST, UYARI
from src.disa_aktar import IZLENECEKLER_DOSYASI, _json_yaz, _sayi, _soneksiz, sicrama_sonrasi
from src.komut import semboller_al
from src.puanlama import gorunum, hisse_sinyali, kisa_vade_puanla
from src.tahmin.backtest import GUVEN, ReferansModel, son_yillar, walk_forward
from src.tahmin.karsilastirma import karsilastir
from src.tahmin.modeller import ArimaModel
from src.tahmin.dogrulama import bant_isabeti, gorunum_dogrula, kapsama_hukmu
from src.tahmin.beklenen import beklenen_ozeti, kisa_ozet
from src.tahmin.ertesi_gun import ertesi_gun_araligi
from src.tahmin import mum_istatistik as mi
from src.tahmin.etken_puanlari import analiz_ozeti
from src.tahmin.mum_katalog import SOZLUK as MUM_SOZLUK, tespit as mum_tespit
from src.tahmin.yon import (
    LightGBMYonModel, benzer_gun_orani, guncel_olasilik, kalibrasyon_hukmu, olasilik_kalibrasyonu, walk_forward_yon,
    yon_degerlendir, yon_hukmu,
)
from src.ogrenme import gecmis_klasoru, hisse_gecmisi
from src import seans_ici
from src.takvim import sonraki_is_gunleri
from src.veri import gunluk_veri_getir, kayitli_veri, sembol_normallestir
from src import temel as temel_kurallari
from src.temel_aktar import temel_verisi, tufe_oku

UFUK = 20
# Tahmin adımının süre sınırı (dakika). 2026-12-10: BIST 500'ün tamamı 2 çekirdekli ücretsiz
# GitHub makinesinde ~110 dk sürüyor (hisse başı ~13 sn), iş 90 dk'da iptal oldu. Sınır dolunca
# yeni hisse başlatılmaz; kalanlar eski tahminleriyle kalır, sonraki çalışmada önce onlar yapılır
# (sıra src.toplayici.tahmin_sirasi).
# Repo herkese açık yapıldı (Yavuz, 2026-12-10): Actions dakikası sınırsız, makine 4 çekirdek;
# 500 hissenin hepsi her akşam (~30–40 dk beklenir). Sınır artık yalnız emniyet (iş 120 dk).
TAHMIN_SURE_DK = 90
YON_UFUK = 5
EGITIM_GUN = 250
ADIM = 20
BACKTEST_YIL = 2
GECMIS_GUN = 60
REFERANS = "Referans (yarın = bugün)"
ARIMA = "ARIMA(1,1,1)"
ALFA = 0.05
# Her hisse için yapılan anlamlılık testleri: ARIMA–referans, 5 günlük yön,
# 1 günlük yön, kısa vade görünümü, beklenen değişim (1 ve 5 gün × yön ve hata = 4).
# Bonferroni: eşik = ALFA / (hisse × test).
HISSE_BASI_TEST = 8
KISA_VADE_UFUK = 10
UZUN_DOGRULAMA = {
    "guvenilir": False,
    "neden": ("Uzun vade (3–12 ay) görünümü geçmişte test edilmedi: 5 yıllık veride bu "
              "uzunlukta yeterli bağımsız örnek yok."),
}


class YetersizVeri(ValueError):
    """Hisse backtest'e yetecek kadar işlem görmedi (ör. yeni halka arz): tahmin üretilmez."""


OGRENME_ALANI = "_ogrenme"
EN_AZ_GUN = EGITIM_GUN + YON_UFUK + 1  # 1 yıllık eğitim + 5 günlük yön hedefi


def _is_gunleri(son, ufuk):
    return [g.isoformat() for g in sonraki_is_gunleri(son, ufuk)]


def referans_bandi(df: pd.DataFrame, ufuk: int = UFUK, pencere: int = EGITIM_GUN) -> list[dict]:
    """Orta çizgi bugünkü kapanış; h gün için %80 bant, son `pencere` gündeki
    h günlük yüzde değişimlerin %10 ve %90 dilimleri."""
    k = df["kapanis"].astype(float)
    son = float(k.iloc[-1])
    kuyruk = (1 - GUVEN) / 2
    bant = []
    for h, tarih in zip(range(1, ufuk + 1), _is_gunleri(df.index[-1], ufuk)):
        degisim = (k / k.shift(h) - 1).iloc[-pencere:].dropna()
        alt_q, ust_q = degisim.quantile([kuyruk, 1 - kuyruk])
        bant.append({"gun": h, "tarih": tarih, "orta": son,
                     "alt": son * (1 + alt_q), "ust": son * (1 + ust_q)})
    return bant


def _arima_bandi(df: pd.DataFrame, ufuk: int = UFUK, bir_gun_isabeti: dict | None = None
                 ) -> list[dict]:
    """ARIMA bandı. Yalnız 1 gün sonrası walk-forward ile test edildi; sonraki günler
    geçmişte test edilmediği için güvenilmez işaretlenir."""
    model = ArimaModel()
    model.fit(df.iloc[-EGITIM_GUN:])
    yol = model.ileri(df, ufuk)
    test_edilmedi = {"isabet": None, "ornek": 0, "guvenilir": False,
                     "neden": "ARIMA'nın çok günlük bandı geçmişte test edilmedi."}
    return [{"gun": h, "tarih": t, "orta": p.deger, "alt": p.alt, "ust": p.ust,
             **(bir_gun_isabeti if h == 1 and bir_gun_isabeti else test_edilmedi)}
            for h, (t, p) in enumerate(zip(_is_gunleri(df.index[-1], ufuk), yol), start=1)]


def _isabet_alanlari(h: dict) -> dict:
    return {k: h[k] for k in ("isabet", "ornek", "guvenilir", "neden")}


def _son_yil(s: pd.DataFrame) -> pd.DataFrame:
    return son_yillar(s, BACKTEST_YIL)


def _temizle(x):
    """JSON için: NaN → None, numpy sayıları → float/int/bool."""
    if isinstance(x, dict):
        return {k: _temizle(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_temizle(v) for v in x]
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        return _sayi(x)
    return x


def _yon_ozeti(df: pd.DataFrame, ufuk: int, esik: float) -> tuple[dict, pd.DataFrame]:
    """`ufuk` günlük yön: güncel olasılık + son yılların walk-forward başarısı."""
    sonuc = _son_yil(walk_forward_yon(df, LightGBMYonModel(), EGITIM_GUN, ADIM, ufuk))
    d = yon_degerlendir(sonuc, ufuk, esik=esik)
    k = olasilik_kalibrasyonu(sonuc)
    olasilik, _ = guncel_olasilik(df, LightGBMYonModel(), EGITIM_GUN, ufuk)
    benzer = benzer_gun_orani(sonuc, olasilik)
    return {"ufuk": ufuk, "olasilik": olasilik, "anlamli": d["anlamli"],
            "gerceklesen": benzer["oran"], "gerceklesen_ornek": benzer["ornek"],
            "olasilik_guvenilir": k["guvenilir"], "kalibrasyon_hatasi": k["kalibrasyon_hatasi"],
            "olasilik_hukmu": kalibrasyon_hukmu(k),
            "dogruluk": d["dogruluk"], "p_degeri": d["p_degeri"], "esik": esik,
            "hep_cogunluk_dogrulugu": d["hep_cogunluk_dogrulugu"],
            "hukum": yon_hukmu(d)}, sonuc


def mum_ozeti(df: pd.DataFrame, ist: dict | None) -> dict:
    """Son mumdaki formasyonlar, açıklamaları, BIST geçmişindeki başarıları, yorum ve puan."""
    son = mum_tespit(df).iloc[-1]
    bugun = [k for k, var in son.items() if var]
    f = (ist or {}).get("formasyonlar") or {}
    detay = [{**{a: MUM_SOZLUK[k][a] for a in ("kod", "ad", "grup", "yon", "sinyal", "yapi", "yorum")},
              "olay": f.get(k, {}).get("olay"), "yukselis": f.get(k, {}).get("yukselis"),
              "sonuc": f.get(k, {}).get("sonuc", "Test edilmedi")} for k in bugun]
    if f:
        not_ = (f"Formasyonlar {ist.get('hisse_sayisi', '?')} BIST hissesinin "
                f"{_tarih(ist['donem'][0])}–{_tarih(ist['donem'][1])} verisinde test edildi; puana "
                f"yalnız geçmişte işe yaradığı doğrulanan formasyonlar etki eder. "
                f"{HAYATTA_KALAN_UYARISI}")
    else:
        not_ = ("Mum formasyonlarının BIST geçmişi henüz ölçülmedi (betikler/mum_tum_testi.py); "
                "formasyonlar yalnız bilgi olarak gösterilir, puana katılmaz.")
    return {"formasyonlar": [MUM_SOZLUK[k]["ad"] for k in bugun], "detay": detay,
            "yorum": mi.mum_yorumu(bugun, ist if f else None),
            "puan": mi.mum_puani(bugun, ist) if f else None, "not": not_}


def _tarih(iso: str) -> str:
    y, a, g = iso.split("-")
    return f"{g}.{a}.{y}"


def tahmin_verisi(df: pd.DataFrame, sembol: str, temel: dict | None = None,
                  hisse_sayisi: int = 1, mum_ist: dict | None = None) -> dict:
    """`hisse_sayisi`: aynı çalıştırmada test edilen hisse sayısı (çoklu test düzeltmesi).
    `mum_ist`: mum formasyonlarının BIST backtest'i (verilmezse kayıtlı dosyadan okunur)."""
    test_sayisi = HISSE_BASI_TEST * max(1, hisse_sayisi)
    esik = ALFA / test_sayisi
    sembol = _soneksiz(sembol)
    if len(df) < EN_AZ_GUN:
        raise YetersizVeri(f"en az {EN_AZ_GUN} işlem günü gerekir, {len(df)} gün var "
                           f"(yeni hisse; geçmişte test edilemeyen tahmin üretilmez)")
    df = df.copy()
    df.index = pd.to_datetime(df.index)

    # 1) Modellerin backtest'i (son 2 yıl, aynı walk-forward ayarları)
    sonuclar = {
        REFERANS: _son_yil(walk_forward(df, ReferansModel(), EGITIM_GUN, ADIM)),
        ARIMA: _son_yil(walk_forward(df, ArimaModel(), EGITIM_GUN, ADIM)),
    }
    tablo = karsilastir(sonuclar, referans=REFERANS, esik=esik)
    gecen = [ad for ad, s in tablo["Sonuç"].items() if s == "Referansı geçti"]
    satirlar = [{
        "model": ad, "mae": r["MAE (TL)"], "mape": r["MAPE (%)"],
        "yon_dogrulugu": None if ad == REFERANS else r["Yön doğruluğu (%)"],
        "aralik_isabeti": r["%80 aralık isabeti (%)"], "mae_farki": r["MAE farkı (%)"],
        "aralik_guvenilir": kapsama_hukmu(round(r["%80 aralık isabeti (%)"] * len(sonuclar[ad]) / 100),
                                          len(sonuclar[ad]))["guvenilir"],
        "sonuc": r["Sonuç"],
    } for ad, r in tablo.iterrows()]

    # 2) En iyi model ve bandı
    if ARIMA in gecen:
        model = {"ad": ARIMA, "referansi_gecen_var": True,
                 "not": "ARIMA geçmişte 'yarın = bugün' tahmininden anlamlı biçimde iyi çıktı."}
        arima_1g = sonuclar[ARIMA]
        icinde = int(((arima_1g["gercek"] >= arima_1g["alt"])
                      & (arima_1g["gercek"] <= arima_1g["ust"])).sum())
        bant = _arima_bandi(df, bir_gun_isabeti=_isabet_alanlari(
            kapsama_hukmu(icinde, len(arima_1g))))
    else:
        model = {"ad": REFERANS, "referansi_gecen_var": False,
                 "not": ("Hiçbir model 'yarın = bugün' tahminini geçemedi. Bu yüzden orta çizgi "
                         "bugünkü fiyat; bant, son 1 yıldaki fiyat oynaklığından hesaplanan "
                         "%80 olasılıklı aralık.")}
        bant = referans_bandi(df)
        isabetler = bant_isabeti(df, [b["gun"] for b in bant], pencere=EGITIM_GUN)
        bant = [{**b, **_isabet_alanlari(h)} for b, h in zip(bant, isabetler)]

    # 3) Yön olasılığı (LightGBM, 5 gün) ve geçmiş başarısı
    yon, yon_sonuc = _yon_ozeti(df, YON_UFUK, esik)
    onem = yon_sonuc.attrs.get("ozellik_onemleri", pd.Series(dtype=float)).head(5)
    yon["onemli_ozellikler"] = [{"ad": a, "pay": v} for a, v in onem.items()]

    # 3b) Ertesi gün: %80 yüzde aralığı + geçmiş isabeti, 1 günlük yön olasılığı
    ertesi = ertesi_gun_araligi(df)
    ogrenme = [hisse_gecmisi(df, yon_sonuc, YON_UFUK, yon["olasilik"], yon["gerceklesen"])]
    if ertesi is not None:
        ertesi["yon"], yon1_sonuc = _yon_ozeti(df, 1, esik)
        ogrenme.append(hisse_gecmisi(df, yon1_sonuc, 1, ertesi["yon"]["olasilik"],
                                     ertesi["yon"]["gerceklesen"]))

    # 3c) Beklenen % değişim (1 ve 5 gün), %80 aralığı ve geçmiş isabeti
    beklenen = beklenen_ozeti(df, esik)

    # 4) Kural tabanlı kısa/uzun vade
    s = hisse_sinyali(sembol, df, temel)
    sinyal = {"kisa_puan": s.kisa_puan, "kisa_gorunum": s.kisa_gorunum,
              "uzun_puan": s.uzun_puan, "uzun_gorunum": s.uzun_gorunum,
              "kisa_dogrulama": gorunum_dogrula(
                  df, lambda d: gorunum(kisa_vade_puanla(d)[0]), ufuk=KISA_VADE_UFUK,
                  baslangic=60, esik=esik),
              "uzun_dogrulama": UZUN_DOGRULAMA,
              "gerekceler": [{"vade": g.vade, "katki": g.katki, "metin": g.metin}
                             for g in s.gerekceler]}

    # 5) Son mumdaki formasyonlar: BIST backtest'iyle ağırlıklandırılmış mum puanı
    mum = mum_ozeti(df, mi.istatistik_oku() if mum_ist is None else mum_ist)

    gecmis = [{"tarih": t.date().isoformat(), "kapanis": v}
              for t, v in df["kapanis"].iloc[-GECMIS_GUN:].items()]
    bt_gun = len(sonuclar[REFERANS])
    veri = {
        "sembol": sembol,
        "tarih": df.index[-1].date().isoformat(),
        "son_kapanis": float(df["kapanis"].iloc[-1]),
        "model": model,
        "bant": bant,
        "gecmis": gecmis,
        "yon": yon,
        "ertesi_gun": ertesi,
        "beklenen": beklenen,
        "backtest": {"donem": [sonuclar[REFERANS].index[0].date().isoformat(),
                               sonuclar[REFERANS].index[-1].date().isoformat()],
                     "gun_sayisi": bt_gun, "satirlar": satirlar},
        "sinyal": sinyal,
        "mum": mum,
        "coklu_test": {"test_sayisi": test_sayisi, "esik": esik,
                       "not": (f"Bu çalıştırmada {test_sayisi} anlamlılık testi yapıldı; şans eseri "
                               f"'geçti' çıkmasın diye her test %{ALFA * 100:g} yerine "
                               f"{esik:.4f} eşiğiyle değerlendirildi (Bonferroni).")},
        "uyari": UYARI,
    }
    # 5b) Bilanço ve temel analiz (hisse detayındaki bölüm): oranlar, kurallar ve BIST backtest'i
    if temel and temel.get("oranlar"):
        veri["temel"] = {**temel, "olcum": temel_kurallari.OLCULEN_TEMEL,
                         "basliklar": temel_kurallari.KURAL_BASLIKLARI,
                         "donem": temel.get("donem"), "test_donemi": temel_kurallari.TEMEL_DONEM,
                         "ufuk_ay": temel_kurallari.TEMEL_UFUK_AY}
    # 6) Analiz özeti: her etken 10 üzerinden (geçmişte gerçekleşen yükselme oranından)
    veri["analiz"] = analiz_ozeti(veri)
    veri = _temizle(veri)
    # 7) Hatalardan öğrenme (src/ogrenme.py) için geçmiş tahminler ve o günkü koşullar.
    # Yayınlanan dosyaya girmez: main() ayrı bir CSV'ye yazar.
    veri[OGRENME_ALANI] = pd.concat(ogrenme, ignore_index=True)
    return veri


def liste_ozeti(veri: dict) -> dict | None:
    """ozet.json'daki `beklenen` alanı: beklenen % (1 ve 5 gün) + ölçülmüş yükselme
    ihtimali (Tahmin ekranındaki sıralı liste bununla sıralar)."""
    o = dict(kisa_ozet(veri.get("beklenen")) or {})
    if veri.get("tarih"):
        o["tarih"] = veri["tarih"]  # süre sınırında yenilenemeyen hisse listede eski görünür
    if (veri.get("seans_ici") or {}).get("zaman"):
        o["seans_ici"] = veri["seans_ici"]["zaman"]  # liste: "seans bitmeden alınan veriyle" notu
    yonler = {5: veri.get("yon"), 1: (veri.get("ertesi_gun") or {}).get("yon")}
    for ufuk, y in sorted(yonler.items(), reverse=True):
        if y and y.get("gerceklesen") is not None:
            o[f"ihtimal_{ufuk}"] = y["gerceklesen"]
            o[f"ihtimal_{ufuk}_ornek"] = y["gerceklesen_ornek"]
    return _temizle(o) if set(o) - {"tarih"} else None


def ozete_beklenen_yaz(klasor: Path, sembol: str, kisa: dict | None) -> None:
    """İzleme/Piyasa listesi için `ozet.json`'daki hissenin `beklenen` alanını günceller."""
    yol = klasor / "ozet.json"
    ozetler = json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else {}
    if sembol not in ozetler:
        return  # fiyat özeti olmayan hisseye yarım satır eklenmez
    ozetler[sembol]["beklenen"] = _temizle(kisa)
    _json_yaz(yol, ozetler)


def _hesapla(df: pd.DataFrame, sembol: str, hisse_sayisi: int, temel: dict | None = None) -> dict:
    """İşçi süreçte çalışır; hata sınıfı ve mesajı ana sürece aynen taşınır."""
    return tahmin_verisi(df, sembol, temel=temel, hisse_sayisi=hisse_sayisi)


class _Hemen:
    """Tek işçide havuz kurmadan aynı arayüz (`submit(...).result()`)."""

    def __init__(self, fonk, *args):
        self.fonk, self.args = fonk, args

    def result(self):
        return self.fonk(*self.args)


def _tek_surec_havuzu():
    class Havuz:
        def submit(self, fonk, *args):
            return _Hemen(fonk, *args)

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False
    return Havuz()


_TEK_IS_PARCACIGI = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")


def _isci_baslat():
    # Her işçi tek çekirdek kullansın (numpy/BLAS kendi iş parçacıklarını açmasın).
    for ad in _TEK_IS_PARCACIGI:
        os.environ[ad] = "1"


def main(argv=None, getirici=None, saat=time.monotonic, temelci=None,
         seans_ici_ozetci=None, simdi=None) -> int:
    ayrac = argparse.ArgumentParser(description="Tahmin sayfası için JSON dosyaları üretir.")
    ayrac.add_argument("semboller", nargs="*")
    ayrac.add_argument("--klasor", default=str(CIKTI_KLASORU))
    ayrac.add_argument("--dosya", default=str(IZLENECEKLER_DOSYASI))
    ayrac.add_argument("--isci", type=int, default=os.cpu_count() or 1,
                       help="Paralel süreç sayısı (varsayılan: çekirdek sayısı)")
    ayrac.add_argument("--bilanco", default="bilanco", help="src/bilanco.py klasörü")
    ayrac.add_argument("--sure", type=float, default=TAHMIN_SURE_DK,
                       help="Dakika; dolunca yeni hisse başlatılmaz (0 = sınırsız)")
    ayrac.add_argument("--seans-ici", action="store_true",
                       help="Seans bitmeden: bugünün seans içi fiyatı geçici gün mumu olur (src/seans_ici.py); "
                            "süre 16.10'da biter")
    args = ayrac.parse_args(argv)
    semboller = semboller_al(args.semboller, args.dosya, "python -m src.tahmin_aktar THYAO")
    if semboller is None:
        return 2
    klasor = Path(args.klasor)
    ogrenme_klasoru = gecmis_klasoru(klasor)
    # Uygulamadaki "Tüm mum formasyonları" listesi: açıklamalar + BIST geçmişindeki başarı
    _json_yaz(klasor / "mum_formasyonlari.json", _temizle(mi.katalog_json(mi.istatistik_oku())))
    isci = max(1, min(args.isci, len(semboller)))
    seans_mumlari = {}
    if getirici is None and not args.seans_ici:
        getirici = gunluk_veri_getir
    if args.seans_ici:
        # Yavuz 2026-12-15: ertesi gün tahmini 16.30'da hazır olsun (alım seans bitmeden yapılır).
        simdi = (simdi or datetime.now(IST)).astimezone(IST)
        seans_mumlari = seans_ici.seans_ici_mumlari([sembol_normallestir(s) for s in semboller], simdi,
                                                    ozetci=seans_ici_ozetci)
        # Fiyat adımı yalnız akşam: 500 hisseyi Yahoo'dan tek tek indirmek yerine veritabanındaki
        # kesin kapanışlar (src.veri.kayitli_veri) + fiyat özetinden geçici gün mumu.
        getirici = seans_ici.seans_ici_getirici(seans_mumlari, getirici or kayitli_veri)
        sure = seans_ici.tahmin_suresi_dk(simdi)
        args.sure = min(args.sure, sure) if args.sure > 0 else sure
        print(f"  seans içi: {len(seans_mumlari)} hissenin bugünkü fiyatı alındı", flush=True)
    bitis = saat() + args.sure * 60 if args.sure > 0 else None
    print(f"  {len(semboller)} hisse, {isci} paralel süreç, süre sınırı "
          f"{f'{args.sure:g} dk' if bitis else 'yok'}", flush=True)

    # Bilanço ve temel analiz (src/temel_aktar.py): `bilanco` dalından, bir kez. Yoksa gerekçede
    # "Bilanço verisi yok" yazar. Reel büyüme için TÜFE portföy karnesinin kiyas.json'ından.
    try:
        temeller = (temelci or (lambda: temel_verisi(Path(args.bilanco), tufe_oku(klasor))))()
    except Exception as hata:  # noqa: BLE001 - bilanço sorunu tahminleri durdurmasın
        print(f"✗ Bilanço verisi okunamadı: {hata}", file=sys.stderr, flush=True)
        temeller = {}
    print(f"  bilanço: {len(temeller)} hissenin temel analizi", flush=True)

    def gonder(havuz, girdi):
        try:
            sembol = sembol_normallestir(girdi)
            # Düzeltilmemiş bölünme/bedelsiz sıçraması varsa yalnız sonrasındaki veri kullanılır.
            df, sicramalar = sicrama_sonrasi(getirici(sembol))
            return sembol, sicramalar, havuz.submit(_hesapla, df, sembol, len(semboller),
                                                     temeller.get(_soneksiz(sembol)))
        except Exception as hata:  # noqa: BLE001 - bir hisse tüm toplu işi düşürmesin
            return hata

    def isle(is_):
        if isinstance(is_, Exception):
            raise is_
        sembol, sicramalar, gelecek = is_
        try:
            veri = gelecek.result()
        except ValueError as hata:
            if not sicramalar and not isinstance(hata, YetersizVeri):
                raise
            # Backtest'e yetecek veri yok (sıçrama sonrası kısa veri ya da yeni hisse): eski
            # tahmin yayında kalmasın; hisse atlanır, hata sayılmaz.
            ad = _soneksiz(sembol)
            (klasor / "tahmin" / f"{ad}.json").unlink(missing_ok=True)
            (ogrenme_klasoru / f"{ad}.csv").unlink(missing_ok=True)
            ozete_beklenen_yaz(klasor, ad, None)
            if sicramalar:
                return (f"{ad} atlandı: {sicramalar[-1]['tarih']} sıçraması sonrası veri "
                        f"yetersiz ({hata})")
            return f"{ad} atlandı: {hata}"
        if sicramalar:
            veri["veri_baslangici"] = sicramalar[-1]["tarih"]
        m = seans_mumlari.get(sembol)
        if m is not None and veri.get("tarih") == m["tarih"].isoformat():
            veri["seans_ici"] = {"zaman": m["zaman"]}
        gecmis = veri.pop(OGRENME_ALANI, None)
        if gecmis is not None:
            ogrenme_klasoru.mkdir(parents=True, exist_ok=True)
            gecmis.to_csv(ogrenme_klasoru / f"{veri['sembol']}.csv", index=False, float_format="%.6g")
        yol = klasor / "tahmin" / f"{veri['sembol']}.json"
        _json_yaz(yol, veri)
        ozete_beklenen_yaz(klasor, veri["sembol"], liste_ozeti(veri))
        return f"{veri['sembol']} → {yol}"

    hatali = 0

    def yaz(girdi, is_):
        nonlocal hatali
        try:
            print(f"✓ {isle(is_)}", flush=True)
        except Exception as hata:  # noqa: BLE001
            hatali += 1
            print(f"✗ {girdi}: {hata}", file=sys.stderr, flush=True)

    atlanan = []
    if isci > 1:
        # "spawn" süreçleri numpy'ı başlatıcıdan ÖNCE yükleyebiliyor: ortam değişkeni ana
        # süreçte verilir ki işçiler doğarken BLAS tek iş parçacıklı açılsın (2 çekirdekte
        # 2 işçi × 2 BLAS iş parçacığı birbirini yavaşlatıyordu).
        for ad in _TEK_IS_PARCACIGI:
            os.environ.setdefault(ad, "1")
    # "spawn": fork, ana süreçte açılmış LightGBM/OpenMP iş parçacıkları yüzünden kilitleniyor.
    with (ProcessPoolExecutor(isci, mp_context=multiprocessing.get_context("spawn"),
                              initializer=_isci_baslat) if isci > 1
          else _tek_surec_havuzu()) as havuz:
        # Veri okuma ve yazma ana süreçte, sembol sırasıyla (SQLite ve ozet.json'a tek süreç);
        # hesap işçilerde. Kuyrukta en çok 2 × işçi hisse bekler, süre dolunca yenisi eklenmez.
        kuyruk = deque()
        for girdi in semboller:
            if bitis is not None and saat() >= bitis:
                atlanan.append(girdi)
                continue
            kuyruk.append((girdi, gonder(havuz, girdi)))
            if len(kuyruk) >= 2 * isci:
                yaz(*kuyruk.popleft())
        while kuyruk:
            yaz(*kuyruk.popleft())
    if atlanan:
        print(f"! {len(atlanan)} hisse süre sınırı ({args.sure:g} dk) yüzünden bu çalışmada "
              f"yenilenmedi, eski tahminleri duruyor; sonraki çalışmada önce bunlar yapılır: "
              f"{', '.join(atlanan[:10])}{' …' if len(atlanan) > 10 else ''}", flush=True)
    return 1 if hatali else 0


if __name__ == "__main__":
    sys.exit(main())
