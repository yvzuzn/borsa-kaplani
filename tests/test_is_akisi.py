"""GitHub Actions iş akışının yayın kuralları (.github/workflows/toplayici.yml).

Denetim 2 #1: önceki çalıştırmanın JSON'ları (tahminler dahil) bir sonrakine taşınmalı.
Denetim 2 #2: toplayıcı çökerse site yayınlanmamalı (`if: always()` ile yayın yok).
"""
from pathlib import Path

import pytest

YOL = Path(".github/workflows/toplayici.yml")
if not YOL.exists():
    pytest.skip(f"{YOL} bu klasörde yok (bilgisayara uzaktan yazılamıyor; elle kopyala).",
                allow_module_level=True)
AKIS = YOL.read_text(encoding="utf-8")


def adim(ad: str) -> str:
    """`- name: <ad>` ile başlayan adımın metni (bir sonraki adıma kadar)."""
    bas = AKIS.index(f"- name: {ad}\n")
    son = AKIS.find("\n      - ", bas)
    return AKIS[bas:son if son != -1 else None]


def test_onceki_json_ciktilari_onbellekten_geri_yuklenir_ve_kaydedilir():
    geri = adim("Önceki veriyi geri yükle")
    assert "actions/cache/restore@" in geri and "web/public/veri" in geri and "data/" in geri
    kaydet = adim("Veriyi önbelleğe kaydet")
    assert "actions/cache/save@" in kaydet and "web/public/veri" in kaydet


def test_tek_hisse_hatasi_onbellegi_ve_yayini_engellemez_ama_is_kirmizi_biter():
    assert "continue-on-error: true" in adim("Topla")
    assert "steps.topla.outcome == 'failure'" in adim("Toplayıcı hatasını bildir")


def test_yayin_yalniz_kontrol_gecerse():
    assert "python -m src.yayin_kontrol" in adim("Yayın kontrolü")
    assert "if: always()" not in AKIS
    # Önbelleğe yalnız kontrolden geçen veri kaydedilir.
    assert "steps.kontrol.outcome == 'success'" in adim("Veriyi önbelleğe kaydet")
