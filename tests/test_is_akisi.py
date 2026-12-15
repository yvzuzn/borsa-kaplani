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


def test_yayin_web_klasorunden_yapilir_ki_asistan_api_ve_ai_baglamasi_yuklensin():
    yayin = adim("Cloudflare Pages'e yayınla")
    assert "workingDirectory: web" in yayin
    assert "pages deploy dist " in yayin
    ayar = Path("web/wrangler.toml").read_text(encoding="utf-8")
    assert 'pages_build_output_dir = "./dist"' in ayar
    assert '[ai]' in ayar and 'binding = "AI"' in ayar
    assert Path("web/functions/api/asistan.js").exists()


def test_bildirim_servisi_siteyi_durdurmaz_ama_is_kirmizi_biter():
    kur = adim("Bildirim servisini kur")
    assert "continue-on-error: true" in kur and "__KV_ID__" in kur and "wrangler@4 deploy" in kur
    assert "values/piyasa_verisi" in kur
    # Yeni Worker'ın ilk kurulumunda Cloudflare gecikmesi (10007) için yeniden deneme.
    assert "for deneme in" in kur and "sleep" in kur
    assert "continue-on-error: true" in adim("Bildirim verisini hazırla")
    assert "steps.bildirim.outcome == 'failure'" in adim("Bildirim servisi hatasını bildir")
    # Worker yoksa servis bağlaması Pages yayınını bozmasın; bağlama yayından önce çıkarılır.
    cikar = adim("Bildirim servisi yoksa Pages bağlamasını çıkar")
    assert "web/wrangler.toml" in cikar
    assert AKIS.index("- name: Bildirim servisini kur") < AKIS.index("- name: Cloudflare Pages'e yayınla")
    assert AKIS.index("- name: Web testleri ve derleme") < AKIS.index("- name: Bildirim servisini kur")


def test_bildirim_worker_ayari():
    toml = Path("web/bildirim/wrangler.toml").read_text(encoding="utf-8")
    assert 'id = "__KV_ID__"' in toml and "workers_dev = false" in toml and "crons" in toml
    pages = Path("web/wrangler.toml").read_text(encoding="utf-8")
    assert 'service = "borsa-kaplani-bildirim"' in pages and pages.rstrip().endswith('service = "borsa-kaplani-bildirim"')


def test_tahmin_arsivi_onbellekten_bagimsiz_karne_dalinda_kalici():
    # Önbellek silinebilir: tahmin arşivi repodaki "karne" dalına yazılır (değişmez geçmiş).
    assert "contents: write" in AKIS
    al = adim("Tahmin arşivini al")
    assert "karne" in al and "path: arsiv" in al
    kaydet = adim("Tahmin arşivini kaydet")
    assert "git push" in kaydet and "HEAD:karne" in kaydet
    assert "kapanis" in kaydet
    # Yayın kontrolü başarısız olsa da arşiv kaydedilir: kontrolden önce gelir.
    assert AKIS.index("- name: Tahmin arşivini kaydet") < AKIS.index("- name: Yayın kontrolü")


def test_model_portfoy_durumu_ayni_kalici_arsivde():
    """Model portföy geçmişi önbellek silinse de kalsın: karne dalına açılan arsiv/ klasöründe."""
    from src import karne, sanal_portfoy
    assert sanal_portfoy.ARSIV.parent == karne.ARSIV_KLASORU


def test_ogrenme_gunlugu_ayni_kalici_arsivde():
    """Düzeltme modelinin karar günlüğü önbellek silinse de kalsın (karne dalı)."""
    from src import karne, ogrenme
    assert ogrenme.ARSIV_KLASORU == karne.ARSIV_KLASORU


def test_bilanco_dali_okunur_ve_gece_toplanir():
    al = adim("Bilanço verisini al")
    assert "ref: bilanco" in al and "path: bilanco" in al and "continue-on-error: true" in al
    assert AKIS.index("- name: Bilanço verisini al") < AKIS.index("- name: Topla\n")
    gece = Path(".github/workflows/bilanco.yml").read_text(encoding="utf-8")
    assert "python -m src.bilanco" in gece and "git push origin HEAD:bilanco" in gece
    assert "contents: write" in gece and "push:" not in gece


def test_yedek_zamanlayici_worker_ve_kurulumu():
    # 2026-12-10/11: GitHub'ın kendi zamanlaması hiç tetiklenmedi; Cloudflare Cron yedeği.
    toml = Path("web/zamanlayici/wrangler.toml").read_text(encoding="utf-8")
    # Gün adla: Cloudflare'de 1 = pazar ("1-5" cumayı atlıyordu). 15:30 seans içi tahmin.
    assert '"15 7,9 * * MON-FRI"' in toml and '"30 12 * * MON-FRI"' in toml and '"45 15 * * MON-FRI"' in toml
    assert '"30 12 * * 1-5"' in AKIS and "tur=seans_ici" in AKIS
    assert "1-5" not in toml.split("crons")[1]
    assert "workers_dev = false" in toml
    kur = adim("Yedek zamanlayıcıyı kur")
    assert "continue-on-error: true" in kur
    assert "secrets.GH_TETIK_TOKEN" in kur and "wrangler@4 secret put GH_TETIK_TOKEN" in kur
    assert "wrangler@4 deploy" in kur
    # Anahtar eklenmediyse adım sessizce geçer (iş kırmızı olmaz).
    assert 'if [ -z "$GH_TETIK_TOKEN" ]' in kur


def test_bildirim_cron_hafta_ici_mon_fri():
    # Cloudflare cron'da gün 1=Pazar; "1-5" Cuma'yı kaçırır, Pazar çalışır (PR 56'da görüldü).
    toml = Path("web/bildirim/wrangler.toml").read_text(encoding="utf-8")
    assert '"*/5 7-20 * * MON-FRI"' in toml
    assert "1-5" not in toml.split("crons")[1]
