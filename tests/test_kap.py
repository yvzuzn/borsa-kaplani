"""KAP'tan bildirim çekme testleri (ağ yok; sahte istek fonksiyonu)."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from src.haberler import KapHatasi, kap_bildirimleri, kap_oid, metin

IST = ZoneInfo("Europe/Istanbul")
OID = "4028e4a1416e696501416f314a3960dc"


class SahteKap:
    def __init__(self, listeler=None, uye=None):
        self.cagrilar = []
        self.listeler = listeler or {}
        self.uye = uye if uye is not None else {"mkkMemberOid": OID, "title": "TÜRK HAVA YOLLARI"}

    def __call__(self, yontem, yol, govde=None):
        self.cagrilar.append((yontem, yol, govde))
        if yol.startswith("/tr/api/member/filter/"):
            return self.uye
        if yol == "/tr/api/disclosure/members/byCriteria":
            return self.listeler.get((govde["fromDate"], govde["toDate"]), [])
        raise AssertionError(yol)


def _ham(no, zaman="09.12.2026 10:15:00", ozet="Uçak kiralama sözleşmesi imzalandı.",
         konu="Özel Durum Açıklaması (Genel)", sinif="ODA"):
    return {"disclosureIndex": no, "publishDate": zaman, "summary": ozet,
            "subject": konu, "disclosureCategory": "ODA", "disclosureClass": sinif,
            "relatedStocks": "THYAO", "kapTitle": "TÜRK HAVA YOLLARI A.O."}


def test_kap_oid_sembolle_uyeyi_bulur():
    k = SahteKap()
    assert kap_oid("THYAO", k) == OID
    assert k.cagrilar == [("GET", "/tr/api/member/filter/THYAO", None)]


def test_kap_oid_bulunamazsa_anlasilir_hata():
    with pytest.raises(KapHatasi, match="XYZ"):
        kap_oid("XYZ", SahteKap(uye={}))


def test_bildirimler_alanlari_dogru_donusur():
    k = SahteKap({("2026-12-01", "2026-12-09"): [_ham(1500001)]})
    b = kap_bildirimleri("THYAO", date(2026, 12, 1), date(2026, 12, 9), k, bekle=lambda: None)
    assert len(b) == 1
    x = b[0]
    assert x.bildirim_no == 1500001 and x.sembol == "THYAO"
    assert x.zaman == datetime(2026, 12, 9, 10, 15, tzinfo=IST)
    assert x.ozet == "Uçak kiralama sözleşmesi imzalandı."
    assert x.konu == "Özel Durum Açıklaması (Genel)"
    assert x.baglanti == "https://www.kap.org.tr/tr/Bildirim/1500001"
    assert x.skor is None
    _, _, govde = k.cagrilar[-1]
    assert govde["mkkMemberOidList"] == [OID]


def test_uzun_aralik_30_gunluk_parcalara_bolunur_ve_aralarda_beklenir():
    k = SahteKap()
    beklemeler = []
    kap_bildirimleri("THYAO", date(2026, 1, 1), date(2026, 3, 31), k,
                     bekle=lambda: beklemeler.append(1))
    araliklar = [(g["fromDate"], g["toDate"]) for _, y, g in k.cagrilar if g]
    assert araliklar == [("2026-01-01", "2026-01-30"), ("2026-01-31", "2026-03-01"),
                         ("2026-03-02", "2026-03-31")]
    assert len(beklemeler) == len(k.cagrilar)  # her istekten önce bekler


def test_ayni_bildirim_iki_parcada_gelse_bir_kez_doner():
    k = SahteKap({("2026-01-01", "2026-01-30"): [_ham(7, "30.01.2026 23:59:00")],
                  ("2026-01-31", "2026-02-10"): [_ham(7, "30.01.2026 23:59:00")]})
    b = kap_bildirimleri("THYAO", date(2026, 1, 1), date(2026, 2, 10), k, bekle=lambda: None)
    assert [x.bildirim_no for x in b] == [7]


def test_metin_ozet_yoksa_konuyu_kullanir():
    k = SahteKap({("2026-12-01", "2026-12-09"): [_ham(1, ozet=None, konu="Yeni İş İlişkisi")]})
    b = kap_bildirimleri("THYAO", date(2026, 12, 1), date(2026, 12, 9), k, bekle=lambda: None)
    assert b[0].ozet == ""
    assert metin(b[0]) == "Yeni İş İlişkisi"


def test_metin_ozet_varsa_konu_ve_ozeti_birlestirir():
    k = SahteKap({("2026-12-01", "2026-12-09"): [_ham(1)]})
    b = kap_bildirimleri("THYAO", date(2026, 12, 1), date(2026, 12, 9), k, bekle=lambda: None)
    assert metin(b[0]) == "Özel Durum Açıklaması (Genel). Uçak kiralama sözleşmesi imzalandı."
