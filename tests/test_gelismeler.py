"""Şirket gelişmeleri (src/gelismeler.py): haber akışı, kaynak süzgeci, etiket ve JSON."""
import json
from datetime import date
from pathlib import Path

import pytest

from src import gelismeler as g

VERI = Path(__file__).parent / "veri"
AKIS = (VERI / "ornek_haber_akisi.xml").read_text(encoding="utf-8")
EVREN = {"THYAO", "ASELS", "BIMAS", "GARAN"}
BUGUN = date(2026, 12, 9)


# --- Akış ayrıştırma ---------------------------------------------------------

def test_akis_basligi_kaynak_tarih_ve_baglantiyi_ayirir():
    haberler = g.akis_ayristir(AKIS)
    ilk = haberler[0]
    assert ilk.baslik == "THY'nin yolcu sayısı kasımda yüzde 3,1 azaldı"  # " - Borsa Gundem" atıldı
    assert ilk.kaynak_adresi == "https://www.borsagundem.com.tr"
    assert ilk.baglanti == "https://news.google.com/rss/articles/AAA1?oc=5"
    assert ilk.zaman.isoformat() == "2026-12-08T18:05:00+03:00"  # İstanbul saati


def test_tarihi_okunamayan_haber_atlanir():
    assert all("Bozuk tarih" not in h.baslik for h in g.akis_ayristir(AKIS))
    assert len(g.akis_ayristir(AKIS)) == 10


def test_bozuk_akis_bos_liste_doner():
    assert g.akis_ayristir("<html>bu bir akış değil") == []


# --- Kaynak süzgeci -----------------------------------------------------------

@pytest.mark.parametrize("adres, ad", [
    ("https://www.aa.com.tr", "Anadolu Ajansı"),
    ("https://bigpara.hurriyet.com.tr", "Bigpara (Hürriyet)"),
    ("https://www.kap.org.tr", "KAP"),
    ("https://bilinmeyenblog.example", None),
    ("https://aa.com.tr.sahte.example", None),   # alan adı sonuna eklenmiş sahte site
    (None, None),
])
def test_yalniz_bilinen_finans_yayinlari_kabul_edilir(adres, ad):
    assert g.kaynak_adi(adres) == ad


# --- Şirkete özgü mü -----------------------------------------------------------

ADLAR = g.takma_adlar("THYAO", "Türk Hava Yolları")


def test_takma_adlar_sembol_ad_ve_kisa_ad():
    assert "THYAO" in ADLAR and "Türk Hava Yolları" in ADLAR and "THY" in ADLAR
    erd = g.takma_adlar("EREGL", "Ereğli Demir Çelik (Erdemir)")
    assert "Erdemir" in erd and "Ereğli Demir Çelik" in erd


@pytest.mark.parametrize("baslik, beklenen", [
    ("Türk Hava Yolları'na yeni uçak", True),
    ("THY'nin yolcu sayısı arttı", True),
    ("türk hava yolları kâr açıkladı", True),           # küçük harf
    ("THYAO hisselerinde hareket", True),
    ("Aselsan ihale kazandı", False),                     # başka şirket
    ("Borsada Para Girişi: THYAO, ASELS, BIMAS Öne Çıktı", False),   # 3 hisselik liste
    ("BofA’dan Türk Hava Yolları’nda (THYAO) 463 milyon TL’lik satış", False),  # aracı kurum akışı
    ("15 hissede özel emirle işlem yapıldı; THYAO listede", False),
    ("THYMUS ilacı", False),                              # THY kelime başı ama devamı var
])
def test_sirkete_ozgu(baslik, beklenen):
    assert g.sirkete_ozgu(baslik, ADLAR, EVREN) is beklenen


# --- Etiket -------------------------------------------------------------------

@pytest.mark.parametrize("baslik, ton", [
    ("THY 20 yeni uçak için sözleşme imzaladı", "olumlu"),
    ("Aselsan yeni ihale kazandı", "olumlu"),
    ("Net kârı yüzde 40 arttı", "olumlu"),
    ("Yönetim kurulu temettü dağıtımına karar verdi", "olumlu"),
    ("Şirket pay geri alım programı başlattı", "olumlu"),
    ("Yolcu sayısı kasımda yüzde 3,1 azaldı", "olumsuz"),
    ("Şirket dönemi net zararla kapattı", "olumsuz"),
    ("Rekabet Kurumu'ndan idari para cezası", "olumsuz"),
    ("Şirket hakkında konkordato talebi", "olumsuz"),
    ("Hedef fiyatı düşürdü", "olumsuz"),
    ("Satışlar artmadı", "notr"),                         # olumsuzlama: arttı değil
    ("Kasım ayı trafik sonuçları açıklandı", "notr"),
    ("Rekabet cezası aldı ama kârı arttı", "karisik"),
])
def test_etiket(baslik, ton):
    assert g.etiketle(baslik)["ton"] == ton


def test_etiket_hangi_kelimeden_geldigini_soyler():
    e = g.etiketle("Yolcu sayısı kasımda yüzde 3,1 azaldı")
    assert e["neden"] == ["azaldı"]


# --- Etiketleyicinin ölçülmesi -------------------------------------------------

def test_kural_dogrulamasi_elle_etiketli_ornekleri_sayar():
    d = g.kural_dogrulamasi(VERI / "duygu_etiketli.csv")
    assert d["ornek"] == 36
    assert d["dogru"] + d["yanlis"] + d["etiketsiz"] == d["ornek"]
    assert d["guvenilir"] is False       # gerçek başlıklarda ölçülmedi
    assert "gerçek haber başlıklarında ölçülmedi" in d["neden"]


# --- JSON verisi --------------------------------------------------------------

def _veri():
    return g.gelisme_verisi("THYAO", g.akis_ayristir(AKIS), BUGUN, adlar=ADLAR, evren=EVREN,
                            dogrulama={"ornek": 36, "guvenilir": False, "neden": "x"})


def test_onemli_gelismeler_yalniz_olumlu_olumsuz_yeniden_eskiye_ve_tekrarsiz():
    v = _veri()
    assert [(h["baslik"], h["ton"]) for h in v["onemli"]] == [
        ("THY'nin yolcu sayısı kasımda yüzde 3,1 azaldı", "olumsuz"),
        ("Türk Hava Yolları 20 yeni uçak için sözleşme imzaladı", "olumlu"),
    ]
    assert v["onemli"][0]["kaynak"] == "Ekonomim"            # aynı başlığın en yenisi
    assert v["onemli"][1]["baglanti"].startswith("https://news.google.com/")
    assert v["onemli"][1]["neden"] == ["sözleşme imzaladı"]


def test_notr_ve_karisik_haberler_digerde_eski_ve_bilinmeyen_kaynak_hic_yok():
    v = _veri()
    assert [h["ton"] for h in v["diger"]] == ["notr", "karisik"]
    tum = [h["baslik"] for h in v["onemli"] + v["diger"]]
    assert not any("eski bir gelişme" in b for b in tum)       # 30 günden eski
    assert not any("rekor kırdı" in b for b in tum)            # bilinmeyen kaynak
    assert not any("Aselsan" in b for b in tum)


def test_json_alanlari_ve_durust_notlar():
    v = _veri()
    assert v["sembol"] == "THYAO" and v["tarih"] == "2026-12-09" and v["gun"] == 30
    assert v["dogrulama"]["guvenilir"] is False
    assert "fiyata etkisi" in v["not"]
    json.dumps(v, allow_nan=False)


def test_sorgu_adresi_sembol_ve_adla_turkce_arar():
    adres = g.sorgu_adresi(["THYAO", "Türk Hava Yolları"])
    assert adres.startswith("https://news.google.com/rss/search?q=")
    assert "%22THYAO%22+OR+%22T%C3%BCrk+Hava+Yollar%C4%B1%22" in adres
    assert "hl=tr" in adres and "gl=TR" in adres


def test_hisse_adlari_web_dosyasindan_okunur():
    adlar = g.hisse_adlarini_oku(Path(__file__).parents[1] / "web" / "src" / "hisse_adlari.js")
    assert adlar["THYAO"] == "Türk Hava Yolları"
    assert adlar["EREGL"] == "Ereğli Demir Çelik (Erdemir)"
    assert len(adlar) >= 100


# --- Komut ------------------------------------------------------------------

def test_main_her_hisse_icin_json_yazar_ve_bir_hatada_digerleri_devam_eder(tmp_path):
    sorgular = []

    def getirici(adres):
        sorgular.append(adres)
        if "GARAN" in adres:
            raise g.AkisHatasi("503")
        return AKIS

    evren = tmp_path / "evren.txt"
    evren.write_text("THYAO\nASELS\nBIMAS\nGARAN\n", encoding="utf-8")
    kod = g.main(["THYAO", "GARAN", "--klasor", str(tmp_path), "--evren", str(evren),
                  "--bugun", "2026-12-09"], getirici=getirici, bekle=lambda: None)
    assert kod == 1
    veri = json.loads((tmp_path / "gelisme" / "THYAO.json").read_text(encoding="utf-8"))
    assert len(veri["onemli"]) == 2
    assert not (tmp_path / "gelisme" / "GARAN.json").exists()
    assert any("T%C3%BCrk+Hava" in s for s in sorgular)   # ad web listesinden geldi


def test_main_dosyadaki_hisseleri_kullanir(tmp_path):
    dosya = tmp_path / "liste.txt"
    dosya.write_text("ASELS\n", encoding="utf-8")
    kod = g.main(["--klasor", str(tmp_path), "--dosya", str(dosya), "--evren", str(dosya),
                  "--bugun", "2026-12-09"], getirici=lambda a: AKIS, bekle=lambda: None)
    assert kod == 0
    veri = json.loads((tmp_path / "gelisme" / "ASELS.json").read_text(encoding="utf-8"))
    assert [h["baslik"] for h in veri["onemli"]] == ["Aselsan yeni ihale kazandı"]


def test_tek_tuk_hata_adimi_kirmizi_yapmaz(tmp_path):
    semboller = [f"S{i:03d}A" for i in range(10)]
    kod = g.main([*semboller, "--klasor", str(tmp_path), "--evren", str(tmp_path / "yok.txt"),
                  "--bugun", "2026-12-09"],
                 getirici=lambda a: (_ for _ in ()).throw(g.AkisHatasi("503")) if "S000A" in a else AKIS,
                 bekle=lambda: None)
    assert kod == 0
