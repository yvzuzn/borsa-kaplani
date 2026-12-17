"""Portföy karnesinin kıyas verisi (src/kiyas_aktar.py): BIST 100, dolar/TL, gram altın
günlük serileri ve TCMB sayfasındaki aylık TÜFE değişimlerinden zincirlenen endeks."""
import json
from datetime import datetime

import pandas as pd
import pytest

from src import kiyas_aktar as k
from src.ayarlar import IST

ZAMAN = datetime(2026, 12, 10, 18, 45, tzinfo=IST)

# TCMB "Tüketici Fiyatları" sayfasının tablo biçimi (en yeni ay üstte).
TCMB_HTML = """
<html><body><table class="table">
<thead><tr><th>Ay-Yıl</th><th>TÜFE (Yıllık % Değişim)</th><th>TÜFE (Aylık % Değişim)</th></tr></thead>
<tbody>
<tr><td>11-2026</td><td>30.08</td><td>1.11</td></tr>
<tr><td>10-2026</td><td>29.77</td><td>2.58</td></tr>
<tr><td>
 09-2026 </td><td> 29,73 </td><td> -0,50 </td></tr>
</tbody></table></body></html>
"""


def test_tufe_aylik_degisimleri_tcmb_tablosundan_eskiden_yeniye_okunur():
    assert k.tufe_ayliklari(TCMB_HTML) == [("2026-09", -0.50), ("2026-10", 2.58), ("2026-11", 1.11)]


def test_tufe_tablosu_yoksa_hata():
    with pytest.raises(ValueError):
        k.tufe_ayliklari("<html>bakım çalışması</html>")


def test_tufe_endeksi_aylik_degisimlerle_zincirlenir_ay_sonuna_yazilir():
    seri = k.tufe_endeksi([("2026-09", -0.50), ("2026-10", 2.58), ("2026-11", 1.11)])
    # Başlangıç: ilk aydan önceki ayın son günü = 100
    assert seri[0] == ["2026-08-31", 100.0]
    assert seri[1] == ["2026-09-30", pytest.approx(99.5)]
    assert seri[2] == ["2026-10-31", pytest.approx(99.5 * 1.0258)]
    assert seri[3] == ["2026-11-30", pytest.approx(99.5 * 1.0258 * 1.0111)]


def test_tufe_eksik_ay_varsa_hata():
    # Zincirde boşluk olursa endeks yanlış olur; uydurmak yerine hata.
    with pytest.raises(ValueError):
        k.tufe_endeksi([("2026-08", 1.0), ("2026-10", 1.0)])


def gunluk(degerler: dict) -> pd.DataFrame:
    uzunluk = max(len(v) for v in degerler.values())
    tarihler = pd.date_range(end="2026-12-10", periods=uzunluk, freq="B")
    return pd.DataFrame({s: [None] * (uzunluk - len(v)) + v for s, v in degerler.items()}, index=tarihler)


def test_piyasa_serileri_gram_altin_ons_carpi_dolar_bolu_31_1035():
    tablo = gunluk({"XU100.IS": [10000.0, 10100.0], "USDTRY=X": [40.0, 41.0], "GC=F": [3110.35, 3200.0]})
    s = k.piyasa_serileri(tablo)
    assert s["XU100"] == [["2026-12-09", 10000.0], ["2026-12-10", 10100.0]]
    assert s["USDTRY"] == [["2026-12-09", 40.0], ["2026-12-10", 41.0]]
    assert s["ALTIN"][0] == ["2026-12-09", pytest.approx(3110.35 * 40 / 31.1035, rel=1e-6)]
    assert s["ALTIN"][1] == ["2026-12-10", pytest.approx(3200.0 * 41 / 31.1035, rel=1e-6)]


def test_piyasa_serileri_bos_gunleri_atlar_altinda_son_bilinen_doları_kullanir():
    # Yahoo'da dolar bir gün boşsa altın o gün önceki dolarla hesaplanır; endeksin boş günü yazılmaz.
    tablo = gunluk({"XU100.IS": [10000.0, None, 10200.0], "USDTRY=X": [40.0, None, 41.0],
                    "GC=F": [3000.0, 3100.0, 3200.0]})
    s = k.piyasa_serileri(tablo)
    assert [t for t, _ in s["XU100"]] == ["2026-12-08", "2026-12-10"]
    assert [t for t, _ in s["USDTRY"]] == ["2026-12-08", "2026-12-10"]
    assert s["ALTIN"][1] == ["2026-12-09", pytest.approx(3100.0 * 40 / 31.1035, rel=1e-6)]


def test_piyasa_serisi_olmayan_sembol_atlanir():
    s = k.piyasa_serileri(gunluk({"XU100.IS": [10000.0]}))
    assert set(s) == {"XU100"}


def test_main_kiyas_json_yazar(tmp_path):
    tablo = gunluk({"XU100.IS": [10000.0, 10100.0], "USDTRY=X": [40.0, 41.0], "GC=F": [3110.35, 3200.0]})
    kod = k.main(["--klasor", str(tmp_path), "--dosya", "yok.txt"],
                 indirici=lambda semboller: tablo, tufe_getir=lambda: TCMB_HTML, simdi=ZAMAN)
    assert kod == 0
    veri = json.loads((tmp_path / "kiyas.json").read_text(encoding="utf-8"))
    assert veri["zaman"] == "2026-12-10T18:45:00+03:00"
    assert set(veri["seriler"]) == {"XU100", "USDTRY", "ALTIN", "TUFE"}
    assert veri["seriler"]["XU100"]["noktalar"][-1] == ["2026-12-10", 10100.0]
    assert veri["seriler"]["TUFE"]["son_ay"] == "2026-11"
    assert veri["seriler"]["TUFE"]["aylik"] is True
    assert veri["seriler"]["XU100"]["aylik"] is False
    for s in veri["seriler"].values():
        assert s["ad"] and s["kaynak"]


def test_main_bir_kaynak_duserse_onceki_dosyadaki_seri_korunur(tmp_path):
    eski = {"zaman": "2026-12-09T18:45:00+03:00",
            "seriler": {"TUFE": {"ad": "TÜFE", "kaynak": "TCMB", "aylik": True, "son_ay": "2026-10",
                                 "noktalar": [["2026-09-30", 100.0], ["2026-10-31", 102.0]]}}}
    (tmp_path / "kiyas.json").write_text(json.dumps(eski), encoding="utf-8")
    tablo = gunluk({"XU100.IS": [10000.0], "USDTRY=X": [40.0], "GC=F": [3000.0]})

    def dusen():
        raise ConnectionError("TCMB yanıt vermedi")

    kod = k.main(["--klasor", str(tmp_path)], indirici=lambda s: tablo, tufe_getir=dusen, simdi=ZAMAN)
    # TÜFE aylık; korunan seri en fazla 2 ay geride ise güncel sayılır, toplayıcı hata vermez.
    assert kod == 0
    veri = json.loads((tmp_path / "kiyas.json").read_text(encoding="utf-8"))
    assert veri["seriler"]["TUFE"]["son_ay"] == "2026-10"
    assert veri["seriler"]["XU100"]["noktalar"] == [["2026-12-10", 10000.0]]


def test_main_korunan_tufe_eskiyse_hata_bildirilir(tmp_path):
    eski = {"seriler": {"TUFE": {"ad": "TÜFE", "kaynak": "TCMB", "aylik": True, "son_ay": "2026-09",
                                 "noktalar": [["2026-09-30", 100.0]]}}}
    (tmp_path / "kiyas.json").write_text(json.dumps(eski), encoding="utf-8")
    tablo = gunluk({"XU100.IS": [10000.0], "USDTRY=X": [40.0], "GC=F": [3000.0]})

    def dusen():
        raise ConnectionError("TCMB yanıt vermedi")

    kod = k.main(["--klasor", str(tmp_path)], indirici=lambda s: tablo, tufe_getir=dusen, simdi=ZAMAN)
    assert kod == 1
    assert json.loads((tmp_path / "kiyas.json").read_text(encoding="utf-8"))["seriler"]["TUFE"]["son_ay"] == "2026-09"


def test_main_gunluk_seri_korunsa_da_hata_bildirilir(tmp_path):
    eski = {"seriler": {"XU100": {"ad": "BIST 100", "kaynak": "Yahoo", "aylik": False,
                                  "noktalar": [["2026-12-09", 9900.0]]}}}
    (tmp_path / "kiyas.json").write_text(json.dumps(eski), encoding="utf-8")
    tablo = gunluk({"USDTRY=X": [40.0], "GC=F": [3000.0]})
    kod = k.main(["--klasor", str(tmp_path)], indirici=lambda s: tablo, tufe_getir=lambda: TCMB_HTML, simdi=ZAMAN)
    assert kod == 1


def test_main_hic_veri_yoksa_dosyaya_dokunmaz(tmp_path):
    def dusen(*a):
        raise ConnectionError("yok")

    kod = k.main(["--klasor", str(tmp_path)], indirici=dusen, tufe_getir=dusen, simdi=ZAMAN)
    assert kod == 1
    assert not (tmp_path / "kiyas.json").exists()
