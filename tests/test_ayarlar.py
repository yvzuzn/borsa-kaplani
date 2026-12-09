from pathlib import Path

from src import ayarlar

KOK = Path(__file__).resolve().parent.parent


def test_esikler_sifirin_iki_yaninda():
    assert ayarlar.ESIK_OLUMSUZ < 0 < ayarlar.ESIK_OLUMLU


def test_veritabani_yolu_data_altinda():
    assert ayarlar.VERITABANI_YOLU == Path("data/borsa.db")


def test_guncelleme_turleri():
    assert ayarlar.GUNCELLEME_TURLERI == ("acilis", "ogle", "ogleden_sonra", "kapanis")


def test_requirements_streamlit_icermez():
    metin = (KOK / "requirements.txt").read_text(encoding="utf-8").lower()
    assert "streamlit" not in metin
