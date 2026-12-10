"""Komut satırı araçlarının ortak parçaları (disa_aktar, tahmin_aktar, haber_aktar)."""
import sys
from collections.abc import Callable
from pathlib import Path


def semboller_al(verilen: list[str], dosya, ornek: str) -> list[str] | None:
    """Komutta sembol verildiyse onlar; yoksa sembol dosyası. Dosya yoksa hata yazar, None döner."""
    if verilen:
        return list(verilen)
    from src.disa_aktar import sembol_dosyasi_oku
    try:
        return sembol_dosyasi_oku(dosya)
    except FileNotFoundError:
        print(f"✗ Sembol verilmedi ve {Path(dosya)} bulunamadı. Örn: {ornek}", file=sys.stderr)
        return None


def toplu_calistir(semboller: list[str], isle: Callable[[str], str]) -> int:
    """Her sembol için `isle(girdi)` çağırır (başarı mesajı döndürür). Bir hissenin
    hatası — beklenmeyen olanlar dahil — diğerlerini durdurmaz. Hata varsa 1 döner."""
    hatali = 0
    for girdi in semboller:
        try:
            print(f"✓ {isle(girdi)}", flush=True)
        except Exception as hata:  # noqa: BLE001 - bir hisse tüm toplu işi düşürmesin
            hatali += 1
            print(f"✗ {girdi}: {hata}", file=sys.stderr, flush=True)
    return 1 if hatali else 0
