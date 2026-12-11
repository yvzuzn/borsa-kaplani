"""KAP şirket kodları (src/kap_sirketler.py): bildirim servisi KAP'ı hisse kodu yerine şirketin
KAP kimliğiyle (mkkMemberOid) sorgular. Liste günde iki kez tek istekle alınır. Ağ yok."""
import json

import pytest

from src import kap_sirketler as ks

# 2026-12-11 Actions denemesindeki gerçek biçim (company/items/IGS/A), kısaltılmış.
SIRKETLER = [
    {"mkkMemberOid": "oid-thy", "stockCode": "THYAO", "kapMemberTitle": "TÜRK HAVA YOLLARI A.O."},
    {"mkkMemberOid": "oid-ism", "stockCode": "ISMEN, IYM", "kapMemberTitle": "İŞ YATIRIM"},
    {"mkkMemberOid": "oid-krd", "stockCode": "KRDMA, KRDMB, KRDMD", "kapMemberTitle": "KARDEMİR"},
    {"mkkMemberOid": None, "stockCode": "BOZUK"},
    {"mkkMemberOid": "oid-x", "stockCode": None},
]


def test_cok_kodlu_sirketlerin_her_kodu_ayni_kimlige_gider():
    assert ks.sirket_kodlari(lambda yol: SIRKETLER) == {
        "THYAO": "oid-thy", "ISMEN": "oid-ism", "IYM": "oid-ism",
        "KRDMA": "oid-krd", "KRDMB": "oid-krd", "KRDMD": "oid-krd",
    }


def test_dogru_uca_tek_istek():
    istenen = []
    ks.sirket_kodlari(lambda yol: istenen.append(yol) or SIRKETLER)
    assert istenen == ["/tr/api/company/items/IGS/A"]


def test_bos_ya_da_bozuk_cevap_hata():
    with pytest.raises(ks.KapHatasi):
        ks.sirket_kodlari(lambda yol: [])
    with pytest.raises(ks.KapHatasi):
        ks.sirket_kodlari(lambda yol: {"hata": 1})


def test_main_dosyaya_yazar(tmp_path):
    kod = ks.main(["--klasor", str(tmp_path), "--dosya", "x"], istek=lambda yol: SIRKETLER)
    assert kod == 0
    veri = json.loads((tmp_path / "kap_sirketler.json").read_text(encoding="utf-8"))
    assert veri["kodlar"]["THYAO"] == "oid-thy"
    assert "zaman" in veri


def test_kap_hatasinda_eski_liste_korunur_ve_is_kirmizi_olmaz(tmp_path):
    eski = {"zaman": "2026-12-10T10:00:00+03:00", "kodlar": {"THYAO": "oid-thy"}}
    (tmp_path / "kap_sirketler.json").write_text(json.dumps(eski), encoding="utf-8")

    def bozuk(yol):
        raise ks.KapHatasi("KAP 429 döndü.")

    assert ks.main(["--klasor", str(tmp_path)], istek=bozuk) == 0
    assert json.loads((tmp_path / "kap_sirketler.json").read_text(encoding="utf-8")) == eski


def test_hic_liste_yoksa_hata_kodu(tmp_path):
    def bozuk(yol):
        raise ks.KapHatasi("KAP'a ulaşılamadı.")

    assert ks.main(["--klasor", str(tmp_path)], istek=bozuk) == 1
