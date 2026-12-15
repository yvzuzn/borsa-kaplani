"""Toplayıcı: GitHub Actions'ta günde 4 kez çalışan tek komut.

    python -m src.toplayici --tur kapanis

Piyasa adımı her çalışmada bist500.txt ile; portföy karnesinin kıyas verisi (src.kiyas_aktar:
BIST 100, dolar, gram altın, TÜFE) her çalışmada; fiyat (izlenecekler + bist500.txt) ve
tahmin (izlenecekler + bist500.txt, tüm çekirdeklerde paralel) yalnız kapanışta; KAP haberi yalnız izlenecekler.txt;
şirket gelişmeleri (izlenecekler + bist500.txt, src.gelismeler) ve Haberler ekranı
(src.radar: patlama / sert düşüş adayları) açılış ve kapanışta.
"seans_ici" (15.30): tahmin + düzeltme modeli o günün seans içi son fiyatıyla (src.seans_ici),
ertesi gün tahmini 16.30'a hazır; akşam kapanış çalışması kesin kapanışla üstüne yazar.

Sırayla: fiyatlar ve hisse ekranı JSON'u (src.disa_aktar); yalnız kapanış
çalıştırmasında KAP bildirim duygusu (src.haber_aktar; Yavuz'un kararı: KAP'tan
günde 1 kez) ve tahminler (src.tahmin_aktar).
Bir adımın hatası diğerlerini durdurmaz; sonuç `meta.json`'a yazılır ve herhangi
bir adım hata verdiyse çıkış kodu 1 olur.

Not: Gün içi çalıştırmalar fiyat olarak yalnız kesinleşmiş kapanışları kaydeder
(yarım mum kaydedilmez, bkz. src.veri). Önceki çalıştırmanın JSON'ları iş akışında
önbellekten geri yüklenir; gün içi çalıştırma onları korur, yalnız yenilerini yazar.
"""
import argparse
import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from src.ayarlar import CIKTI_KLASORU, GUNCELLEME_TURLERI, IST
from src.disa_aktar import IZLENECEKLER_DOSYASI, _json_yaz, sembol_dosyasi_oku

# Fiyat (hisse dosyaları) yalnız kapanışta: gün içinde yarım mum kaydedilmediği için gün içi
# çalışmada yeni gün verisi zaten yok. Gün içi güncel fiyatlar piyasa adımından gelir.
# Böylece BIST 500 ücretsiz kotaya sığar.
YALNIZ_KAPANISTA = {"fiyat", "haber", "tahmin", "ogrenme", "karne", "sanal"}
# Hatalardan öğrenme (src.ogrenme): tahminlerden sonra, karneden önce. Ana modelin geçmiş
# yanılgılarından öğrenen düzeltme modeli her akşam bütün geçmişle yeniden eğitilir; yalnız
# geçmişte anlamlı iyileştirdiyse o akşamki ihtimalleri düzeltir. Karar günlüğü karne dalında.
# Performans karnesi (src.karne): o akşamki tahminler arşive (repodaki "karne" dalı, iş akışı
# getirir/kaydeder) girer, vadesi gelen eski tahminler gerçek kapanışla puanlanır. Tahminden sonra.
# Model (sanal) portföy (src.sanal_portfoy): tahminlerden sonra, günde bir kez kapanışta; durumu
# aynı kalıcı arşivde (karne dalı → arsiv/sanal_portfoy.json).
# Şirket gelişmeleri (haber başlıkları, src.gelismeler): sabah seans öncesi ve akşam; bütün
# hisseler (izlenenler + BIST 500). Google Haberler akışı ücretsiz; günde 2 × ~500 istek.
YALNIZ_ACILIS_VE_KAPANISTA = {"gelisme", "radar", "kap"}
# Seans içi tahmin (Yavuz 2026-12-15: ertesi gün tahmini her iş günü 16.30'da hazır olsun, alım
# seans bitmeden yapılır): 15.30'daki "seans_ici" çalışması tahmini o günün seans içi son fiyatıyla
# üretir (src.seans_ici; geçici mum veritabanına yazılmaz) ve düzeltme modelini uygular. Karne,
# model portföy ve arşiv yalnız akşam, kesin kapanışla; akşam tahminleri bunların üstüne yazar.
SEANS_ICINDE_DE = {"tahmin", "ogrenme"}
# KAP şirket kodları (src.kap_sirketler): telefona KAP duyuru bildirimi için; tek istek.
# Haberler ekranı (src.radar): patlama / sert düşüş adayları veritabanındaki kesin kapanışlardan,
# haberler gelişme dosyalarından; internete çıkmaz, saniyeler sürer. Gelişmelerden sonra çalışır.
# Evrenler: fiyat/gösterge ve Piyasa ekranı BIST 500 (Yavuz, 2026-12-09); ağır tahminler
# (backtest, LightGBM, ARIMA) da BIST 500 (Yavuz, 2026-12-10; önceden BIST 100). Gösterge
# hesabı hızlandırıldı ve tahmin paralel çalışır, böylece ücretsiz Actions süresine sığar.
# KAP haberi yalnız izlenenlerde: KAP 5 hissede bile 429 döndü.
# Her listeye izlenecekler.txt hisseleri de eklenir (Piyasa hariç).
EVREN_DOSYASI = Path("bist500.txt")
TAHMIN_EVRENI = Path("bist500.txt")
# Tahmin adımının süre sınırı var (src.tahmin_aktar.TAHMIN_SURE_DK): önce izlenenler, sonra
# BIST 100, sonra kalan hisseler tahmini en eski olan önce. Böylece yetişemeyen hisseler
# sonraki akşamlarda sırayla yenilenir.
TAHMIN_ONCELIK = Path("bist100.txt")
YALNIZ_IZLENENLERLE = {"haber"}
YALNIZ_EVRENLE = {"piyasa"}  # Piyasa ekranı: endeks, döviz, altın + BIST 500 (src.piyasa_aktar)
TAHMIN_EVRENIYLE = {"tahmin"}


def birlesik_semboller(izlenen_dosya, evren_dosya) -> list[str]:
    """Önce izlenenler, sonra evren; tekrarlar bir kez. Evren yoksa uyarı."""
    semboller = sembol_dosyasi_oku(izlenen_dosya)
    try:
        evren = sembol_dosyasi_oku(evren_dosya)
    except FileNotFoundError:
        print(f"! {evren_dosya} bulunamadı; yalnız izlenen hisseler toplanacak.", file=sys.stderr)
        evren = []
    return semboller + [s for s in evren if s not in semboller]

def tahmin_sirasi(izlenen_dosya, oncelik_dosya, evren_dosya, klasor) -> list[str]:
    """İzlenenler, öncelik listesindeki (BIST 100) evren hisseleri, sonra kalanlar: tahmin
    dosyası hiç olmayan önce, sonra en eski yazılmış önce."""
    from src.disa_aktar import sembol_dosyasi_oku
    tum = birlesik_semboller(izlenen_dosya, evren_dosya)
    izlenen = sembol_dosyasi_oku(izlenen_dosya)
    try:
        oncelik = [s for s in sembol_dosyasi_oku(oncelik_dosya) if s in tum and s not in izlenen]
    except FileNotFoundError:
        oncelik = []
    on = izlenen + oncelik
    kalan = [s for s in tum if s not in on]
    tahmin = Path(klasor) / "tahmin"

    # 15.30'da seans içi fiyatla yenilenen hisseler (dosyası en yeni) akşam önce: süre sınırında
    # seans içi tahminiyle kalıp kesin sayılmasınlar.
    try:
        ozet = json.loads((Path(klasor) / "ozet.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        ozet = {}
    seans_icinde = {s for s, o in ozet.items()
                    if isinstance(o, dict) and ((o.get("beklenen") or {}).get("seans_ici"))}

    def yas(s):
        yol = tahmin / f"{s}.json"
        if s in seans_icinde or not yol.exists():
            return float("-inf")
        return yol.stat().st_mtime
    return on + sorted(kalan, key=yas)  # sorted kararlı: eşitlerde liste sırası


# 2026-12-09 (Yavuz): duygu modeli Hugging Face'te yalnız TensorFlow dosyası olarak duruyor,
# transformers açamıyor → haber adımı kapalı. Yeni model backtest ile doğrulanınca True yap.
HABER_ACIK = False


def varsayilan_adimlar():
    from src import (disa_aktar, gelismeler, kap_sirketler, karne, kiyas_aktar, ogrenme, piyasa_aktar, radar,
                     sanal_portfoy, tahmin_aktar)
    adimlar = [("piyasa", piyasa_aktar.main), ("kiyas", kiyas_aktar.main), ("kap", kap_sirketler.main),
               ("fiyat", disa_aktar.main), ("gelisme", gelismeler.main),
               ("radar", radar.main)]
    if HABER_ACIK:
        from src import haber_aktar
        adimlar.append(("haber", haber_aktar.main))
    adimlar.append(("tahmin", tahmin_aktar.main))
    adimlar.append(("ogrenme", ogrenme.main))
    adimlar.append(("karne", karne.main))
    adimlar.append(("sanal", sanal_portfoy.main))
    return adimlar


def _bugun_seans_ici_yapildi(klasor: Path, simdi: datetime) -> bool:
    """Önceki çalışmanın meta.json'u: bugün seans içi tahmin başarıyla yapıldı mı?"""
    try:
        meta = json.loads((klasor / "meta.json").read_text(encoding="utf-8"))
        zaman = datetime.fromisoformat(meta["zaman"]).astimezone(IST)
    except (OSError, ValueError, KeyError, TypeError):
        return False
    return (meta.get("tur") == "seans_ici" and zaman.date() == simdi.date()
            and (meta.get("adimlar") or {}).get("tahmin") == 0)


def main(argv=None, adimlar=None, simdi=None) -> int:
    ayrac = argparse.ArgumentParser(description="Verileri toplar ve web için JSON üretir.")
    ayrac.add_argument("--tur", required=True, choices=GUNCELLEME_TURLERI)
    ayrac.add_argument("--klasor", default=str(CIKTI_KLASORU))
    ayrac.add_argument("--dosya", default=str(IZLENECEKLER_DOSYASI), help="İzlenen hisseler")
    ayrac.add_argument("--evren", default=str(EVREN_DOSYASI), help="Fiyat ve Piyasa evreni (BIST 500)")
    ayrac.add_argument("--tahmin-evren", default=str(TAHMIN_EVRENI), help="Tahmin evreni (BIST 500)")
    ayrac.add_argument("--tahmin-oncelik", default=str(TAHMIN_ONCELIK),
                       help="Tahminde izlenenlerden sonra önce yapılacaklar (BIST 100)")
    args = ayrac.parse_args(argv)

    if not Path(args.dosya).exists():
        print(f"✗ Sembol listesi {args.dosya} bulunamadı.", file=sys.stderr)
        return 2

    zaman = (simdi or datetime.now(IST)).astimezone(IST)
    seans_ici = args.tur == "seans_ici"
    if seans_ici:
        from src.seans_ici import seans_acik_mi
        seans_ici = seans_acik_mi(zaman) and not _bugun_seans_ici_yapildi(Path(args.klasor), zaman)
        if not seans_ici:
            # Gecikmiş çalışma (GitHub zamanlaması saatlerce gecikebiliyor) akşamın kesin
            # tahminlerini ezmesin; hafta sonu ve tatilde de seans yok.
            # İki tetikleyici (yedek zamanlayıcı + GitHub) başlatırsa ikincisi tekrar hesaplamaz.
            print(f"  seans kapalı ya da bugünün seans içi tahmini zaten yapıldı ({zaman:%d.%m %H:%M}): "
                  "seans içi tahmin yapılmadı", flush=True)

    sonuclar = {}
    with tempfile.TemporaryDirectory() as gecici:
        birlesik = Path(gecici) / "semboller.txt"
        birlesik.write_text("\n".join(birlesik_semboller(args.dosya, args.evren)) + "\n", encoding="utf-8")
        tahminlik = Path(gecici) / "tahmin.txt"
        tahminlik.write_text("\n".join(tahmin_sirasi(args.dosya, args.tahmin_oncelik,
                                                    args.tahmin_evren, args.klasor)) + "\n",
                             encoding="utf-8")
        for ad, adim in (adimlar if adimlar is not None else varsayilan_adimlar()):
            if ad in YALNIZ_KAPANISTA and args.tur != "kapanis" and not (seans_ici and ad in SEANS_ICINDE_DE):
                continue
            if ad in YALNIZ_ACILIS_VE_KAPANISTA and args.tur not in ("acilis", "kapanis"):
                continue
            if ad in YALNIZ_IZLENENLERLE:
                dosya = args.dosya
            elif ad in YALNIZ_EVRENLE and Path(args.evren).exists():
                dosya = args.evren
            elif ad in TAHMIN_EVRENIYLE:
                dosya = str(tahminlik)
            else:
                dosya = str(birlesik)
            print(f"— {ad}", flush=True)
            ek = ["--seans-ici"] if seans_ici and ad == "tahmin" else []
            try:
                sonuclar[ad] = int(adim(["--klasor", args.klasor, "--dosya", dosya, *ek]) or 0)
            except Exception as hata:  # bir adım çökse de diğerleri çalışsın
                print(f"✗ {ad} adımı çöktü: {hata}", file=sys.stderr)
                sonuclar[ad] = 1

    _json_yaz(Path(args.klasor) / "meta.json",
              {"zaman": zaman.isoformat(timespec="seconds"), "tur": args.tur, "adimlar": sonuclar})
    return 1 if any(sonuclar.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
