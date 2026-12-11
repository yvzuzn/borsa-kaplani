"""Arayüz değişikliği birleşince site hemen yayınlansın (.github/workflows/arayuz_yayini.yml).

Toplayıcı yalnız günde 4 kez yayın yapıyordu; birleşen arayüz değişikliği (ör. alt sekmeler)
bir sonraki çalışmaya kadar telefona gelmiyordu.
"""
from pathlib import Path

YOL = Path(".github/workflows/arayuz_yayini.yml")


def akis() -> str:
    return YOL.read_text(encoding="utf-8")


def test_main_dalina_web_degisikligi_gelince_calisir():
    a = akis()
    assert "push:" in a and "branches: [main]" in a and '"web/**"' in a
    assert "workflow_dispatch:" in a
    # Toplayıcının kuyruğunu bozmasın: ayrı eşzamanlılık grubu.
    assert "group: arayuz-yayini" in a and "group: toplayici" not in a


def test_son_veriyi_onbellekten_alir_ve_kaydetmez():
    a = akis()
    assert "actions/cache/restore@" in a and "restore-keys: veri-" in a and "web/public/veri/" in a
    assert "actions/cache/save@" not in a
    # Veri yoksa boş site yayınlanmaz.
    assert "web/public/veri/meta.json" in a and "web/public/veri/ozet.json" in a and "jq -e" in a


def test_toplayici_ile_ayni_bicimde_yayinlar():
    a = akis()
    assert "npm test" in a and "npm run build" in a
    assert "workingDirectory: web" in a and "pages deploy dist --project-name=borsa-kaplani --branch=main" in a
    # Bildirim Worker'ı yoksa servis bağlaması yayını bozmasın.
    assert "borsa-kaplani-bildirim/settings" in a and "web/wrangler.toml" in a


def test_onbellek_yollari_toplayiciyla_ayni():
    """actions/cache sürümü yol listesinden hesaplanır; farklı liste önbelleği bulamaz."""
    def yollar(metin):
        bas = metin.index("uses: actions/cache/restore@")
        blok = metin[metin.index("path: |", bas):metin.index("key:", bas)]
        return [s.strip() for s in blok.splitlines()[1:] if s.strip()]
    toplayici = Path(".github/workflows/toplayici.yml").read_text(encoding="utf-8")
    assert yollar(akis()) == yollar(toplayici)
