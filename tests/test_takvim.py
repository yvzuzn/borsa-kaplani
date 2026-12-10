"""BIST işlem günü takvimi (src/takvim.py): hafta sonu ve resmî tatiller."""
from datetime import date

from src import takvim


def test_hafta_sonu_ve_resmi_tatil_islem_gunu_degil():
    assert takvim.is_gunu_mu(date(2026, 12, 9))          # çarşamba
    assert not takvim.is_gunu_mu(date(2026, 12, 12))     # cumartesi
    assert not takvim.is_gunu_mu(date(2026, 10, 29))     # Cumhuriyet Bayramı
    assert not takvim.is_gunu_mu(date(2026, 5, 27))      # Kurban Bayramı


def test_sonraki_is_gunu_tatili_atlar():
    assert takvim.sonraki_is_gunu(date(2026, 12, 11)) == date(2026, 12, 14)  # cuma → pazartesi
    # 2026-05-26 salı (arife) → bayram 27–30 Mayıs → 1 Haziran pazartesi
    assert takvim.sonraki_is_gunu(date(2026, 5, 26)) == date(2026, 6, 1)


def test_sonraki_is_gunleri_listesi():
    assert takvim.sonraki_is_gunleri(date(2026, 10, 27), 3) == [
        date(2026, 10, 28), date(2026, 10, 30), date(2026, 11, 2)]


def test_ilk_is_gunu_bugun_is_gunuyse_kendisi():
    assert takvim.ilk_is_gunu(date(2026, 12, 9)) == date(2026, 12, 9)
    assert takvim.ilk_is_gunu(date(2026, 1, 1)) == date(2026, 1, 2)


def test_onceki_is_gunu_hafta_sonu_ve_tatili_atlar():
    from src.takvim import onceki_is_gunu
    assert onceki_is_gunu(date(2026, 12, 10)) == date(2026, 12, 9)
    assert onceki_is_gunu(date(2026, 12, 7)) == date(2026, 12, 4)  # pazartesi → cuma
    assert onceki_is_gunu(date(2026, 1, 2)) == date(2025, 12, 31)  # 1 Ocak tatil
