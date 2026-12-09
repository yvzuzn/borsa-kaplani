"""Yayından önce son kontrol: bu çalıştırma gerçekten veri üretti mi?

    python -m src.yayin_kontrol --klasor web/public/veri

Toplayıcı çökerse ya da hiç veri yazamazsa iyi çalışan sitenin yerine boş bir site
yayınlanmasın diye GitHub Actions bu komut 0 dönmezse yayınlamaz (denetim 2 #2).
Geçmesi için: `meta.json` bu çalıştırmada yazılmış (en fazla EN_FAZLA_DAKIKA önce)
ve `ozet.json` en az bir hisse içeriyor olmalı.
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from src.ayarlar import CIKTI_KLASORU, IST

EN_FAZLA_DAKIKA = 90


def _oku(yol: Path):
    return json.loads(yol.read_text(encoding="utf-8"))


def kontrol(klasor, simdi: datetime | None = None,
            en_fazla_dakika: int = EN_FAZLA_DAKIKA) -> tuple[bool, str]:
    klasor = Path(klasor)
    simdi = (simdi or datetime.now(IST)).astimezone(IST)
    try:
        meta = _oku(klasor / "meta.json")
        zaman = datetime.fromisoformat(meta["zaman"])
    except (OSError, ValueError, KeyError, TypeError) as hata:
        return False, f"meta.json okunamadı ({hata}); toplayıcı çökmüş olabilir."
    yas = (simdi - zaman).total_seconds() / 60
    if not -5 <= yas <= en_fazla_dakika:
        return False, f"meta.json eski ({zaman.isoformat()}); bu çalıştırmada yazılmamış."
    try:
        ozet = _oku(klasor / "ozet.json")
    except (OSError, ValueError) as hata:
        return False, f"ozet.json okunamadı ({hata})."
    if not isinstance(ozet, dict) or not ozet:
        return False, "ozet.json boş; yayınlanacak fiyat yok."
    return True, f"Yayına hazır: {len(ozet)} hisse, meta {zaman.isoformat()}."


def main(argv=None, simdi: datetime | None = None) -> int:
    ayrac = argparse.ArgumentParser(description="Yayından önce veri kontrolü.")
    ayrac.add_argument("--klasor", default=str(CIKTI_KLASORU))
    args = ayrac.parse_args(argv)
    ok, mesaj = kontrol(args.klasor, simdi)
    print(("✓ " if ok else "✗ ") + mesaj, file=sys.stdout if ok else sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
