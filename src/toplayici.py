"""Toplayıcı: GitHub Actions'ta günde 4 kez çalışan tek komut.

    python -m src.toplayici --tur kapanis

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
import sys
from datetime import datetime
from pathlib import Path

from src.ayarlar import CIKTI_KLASORU, GUNCELLEME_TURLERI, IST
from src.disa_aktar import IZLENECEKLER_DOSYASI, _json_yaz

YALNIZ_KAPANISTA = {"haber", "tahmin"}

# 2026-12-09 (Yavuz): duygu modeli Hugging Face'te yalnız TensorFlow dosyası olarak duruyor,
# transformers açamıyor → haber adımı kapalı. Yeni model backtest ile doğrulanınca True yap.
HABER_ACIK = False


def varsayilan_adimlar():
    from src import disa_aktar, tahmin_aktar
    adimlar = [("fiyat", disa_aktar.main)]
    if HABER_ACIK:
        from src import haber_aktar
        adimlar.append(("haber", haber_aktar.main))
    adimlar.append(("tahmin", tahmin_aktar.main))
    return adimlar


def main(argv=None, adimlar=None, simdi=None) -> int:
    ayrac = argparse.ArgumentParser(description="Verileri toplar ve web için JSON üretir.")
    ayrac.add_argument("--tur", required=True, choices=GUNCELLEME_TURLERI)
    ayrac.add_argument("--klasor", default=str(CIKTI_KLASORU))
    ayrac.add_argument("--dosya", default=str(IZLENECEKLER_DOSYASI))
    args = ayrac.parse_args(argv)

    if not Path(args.dosya).exists():
        print(f"✗ Sembol listesi {args.dosya} bulunamadı.", file=sys.stderr)
        return 2

    sonuclar = {}
    for ad, adim in (adimlar if adimlar is not None else varsayilan_adimlar()):
        if ad in YALNIZ_KAPANISTA and args.tur != "kapanis":
            continue
        print(f"— {ad}")
        try:
            sonuclar[ad] = int(adim(["--klasor", args.klasor, "--dosya", args.dosya]) or 0)
        except Exception as hata:  # bir adım çökse de diğerleri çalışsın
            print(f"✗ {ad} adımı çöktü: {hata}", file=sys.stderr)
            sonuclar[ad] = 1

    zaman = (simdi or datetime.now(IST)).astimezone(IST)
    _json_yaz(Path(args.klasor) / "meta.json",
              {"zaman": zaman.isoformat(timespec="seconds"), "tur": args.tur, "adimlar": sonuclar})
    return 1 if any(sonuclar.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
