"""KAP şirket kodları: hisse kodu → KAP kimliği (mkkMemberOid).

    python -m src.kap_sirketler --klasor web/public/veri

Bildirim servisi (web/bildirim/kap.js) telefonun izlediği hisselerin yeni KAP duyurularını
5 dakikada bir TEK istekle sorar; KAP bu sorguda hisse kodunu değil şirket kimliğini ister.
Liste KAP'ın herkese açık şirket listesinden tek istekle alınır (2026-12-11: 756 şirket,
0,4 sn). Çıktı kap_sirketler.json; bildirim_verisi onu servise "kap_oid" olarak yükler.
KAP'a ulaşılamazsa önceki liste korunur.
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from src.ayarlar import CIKTI_KLASORU, IST
from src.haberler import KAP_ADRES, KapHatasi

DOSYA = "kap_sirketler.json"
SIRKET_LISTESI = "/tr/api/company/items/IGS/A"

__all__ = ["KapHatasi", "sirket_kodlari", "main"]


def kap_get():
    """Gerçek istek: yol -> JSON (bu uç oturum çerezi istemiyor)."""
    import requests

    def iste(yol):
        try:
            r = requests.get(KAP_ADRES + yol, timeout=60,
                             headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
        except requests.RequestException as e:
            raise KapHatasi(f"KAP'a ulaşılamadı: {e}") from e
        if r.status_code != 200:
            raise KapHatasi(f"KAP {r.status_code} döndü.")
        try:
            return r.json()
        except ValueError as e:
            raise KapHatasi("KAP JSON yerine başka bir şey döndü.") from e

    return iste


def sirket_kodlari(istek) -> dict[str, str]:
    liste = istek(SIRKET_LISTESI)
    if not isinstance(liste, list):
        raise KapHatasi("KAP şirket listesi beklenmeyen biçimde.")
    kodlar = {}
    for s in liste:
        oid = (s or {}).get("mkkMemberOid")
        if not oid:
            continue
        for kod in str(s.get("stockCode") or "").split(","):
            kod = kod.strip()
            if kod.isalnum() and kod.isupper():
                kodlar[kod] = oid
    if not kodlar:
        raise KapHatasi("KAP şirket listesi boş geldi.")
    return dict(sorted(kodlar.items()))


def main(argv=None, istek=None) -> int:
    ayrac = argparse.ArgumentParser(description="KAP şirket kodlarını indirir.")
    ayrac.add_argument("--klasor", default=str(CIKTI_KLASORU))
    ayrac.add_argument("--dosya", default=None, help="Kullanılmaz (toplayıcı uyumu için)")
    args = ayrac.parse_args(argv)
    yol = Path(args.klasor) / DOSYA
    try:
        kodlar = sirket_kodlari(istek or kap_get())
    except KapHatasi as hata:
        if yol.exists():
            print(f"! KAP şirket listesi alınamadı ({hata}); önceki liste kullanılıyor.", file=sys.stderr)
            return 0
        print(f"✗ KAP şirket listesi alınamadı: {hata}", file=sys.stderr)
        return 1
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps({"zaman": datetime.now(IST).isoformat(timespec="seconds"), "kodlar": kodlar},
                              ensure_ascii=False), encoding="utf-8")
    print(f"✓ KAP şirket kodları: {len(kodlar)} hisse")
    return 0


if __name__ == "__main__":
    sys.exit(main())
