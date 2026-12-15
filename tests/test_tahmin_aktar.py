"""Tahmin sayfası JSON üretimi (src/tahmin_aktar.py). Ağ yok."""
import json

import numpy as np
import pandas as pd
import pytest

from src import tahmin_aktar as ta


def ohlcv(n=600, tohum=11):
    rng = np.random.default_rng(tohum)
    k = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    a = k * np.exp(rng.normal(0, 0.005, n))
    return pd.DataFrame({
        "acilis": a, "en_yuksek": np.maximum(a, k) * 1.01, "en_dusuk": np.minimum(a, k) * 0.99,
        "kapanis": k, "hacim": rng.integers(1e5, 1e6, n).astype(float),
    }, index=pd.Index(pd.bdate_range("2024-07-01", periods=n).date, name="tarih"))


def sahte_mum_istatistigi():
    """Gerçek backtest dosyasına bağlı kalmamak için: her formasyon 'İşe yaramıyor'."""
    from src.tahmin.mum_katalog import KODLAR
    return {"ufuk": 5, "baz_yukselis": 51.0, "tum_gun": 1000, "hisse_sayisi": 500,
            "dogrulama_baz_yukselis": 52.0, "dogrulama_gun": 400,
            "donem": ["2021-12-01", "2026-12-01"], "bolme": "2024-12-01",
            "formasyonlar": {k: {"olay": 30, "yukselis": 51.0, "sonuc": "İşe yaramıyor",
                                 "dogrulama_olay": 12, "dogrulama_yukselis": 50.0}
                             for k in KODLAR}}


@pytest.fixture(scope="module")
def veri():
    v = ta.tahmin_verisi(ohlcv(), "thyao.is", mum_ist=sahte_mum_istatistigi())
    v.pop(ta.OGRENME_ALANI)  # öğrenme geçmişi ayrı dosyaya gider (ayrı testte)
    return v


# --- Referans bant ----------------------------------------------------------------

def test_referans_bandi_gecmis_degisimlerin_yuzdeliklerinden():
    # Her gün tam %1 artan seride h gün sonrası değişim hep 1.01^h − 1 → bant tek çizgi.
    k = 100 * 1.01 ** np.arange(300)
    df = pd.DataFrame({"kapanis": k}, index=pd.bdate_range("2025-01-01", periods=300))
    bant = ta.referans_bandi(df, ufuk=3)
    son = k[-1]
    assert [b["orta"] for b in bant] == pytest.approx([son] * 3)
    assert [b["alt"] for b in bant] == pytest.approx([son * 1.01 ** h for h in (1, 2, 3)])
    assert [b["ust"] for b in bant] == pytest.approx([son * 1.01 ** h for h in (1, 2, 3)])


def test_bant_tarihleri_sonraki_is_gunleri():
    df = pd.DataFrame({"kapanis": np.linspace(100, 110, 300)},
                      index=pd.bdate_range("2025-01-01", periods=300))
    bant = ta.referans_bandi(df, ufuk=3)
    son = df.index[-1]
    beklenen = [(son + pd.offsets.BDay(h)).date().isoformat() for h in (1, 2, 3)]
    assert [b["tarih"] for b in bant] == beklenen
    assert [b["gun"] for b in bant] == [1, 2, 3]


# --- Bütün dosya ------------------------------------------------------------------

def test_dosya_alanlari(veri):
    assert veri["sembol"] == "THYAO"
    for alan in ("tarih", "son_kapanis", "model", "bant", "gecmis", "yon", "backtest",
                 "sinyal", "mum", "uyari"):
        assert alan in veri
    assert veri["uyari"] == "Bu bir yatırım tavsiyesi değildir."


def test_bant_20_gun_ve_genisleyen(veri):
    bant = veri["bant"]
    assert len(bant) == 20
    assert all(b["alt"] <= b["orta"] <= b["ust"] for b in bant)
    assert (bant[-1]["ust"] - bant[-1]["alt"]) > (bant[0]["ust"] - bant[0]["alt"])


def test_en_iyi_model_referansi_gecemediyse_referans_ve_durust_not(veri):
    m = veri["model"]
    assert m["ad"] in ("Referans (yarın = bugün)", "ARIMA(1,1,1)")
    if m["ad"].startswith("Referans"):
        assert m["referansi_gecen_var"] is False
        assert "geçemedi" in m["not"]


def test_backtest_tablosu_satirlari(veri):
    bt = veri["backtest"]
    adlar = [s["model"] for s in bt["satirlar"]]
    assert adlar[0].startswith("Referans") and "ARIMA(1,1,1)" in adlar
    for s in bt["satirlar"]:
        assert set(s) >= {"model", "mae", "mape", "yon_dogrulugu", "aralik_isabeti", "sonuc"}
    assert bt["gun_sayisi"] > 100


def test_yon_olasiligi_ve_guvenilirlik(veri):
    y = veri["yon"]
    assert 0 <= y["olasilik"] <= 1
    assert y["ufuk"] == 5
    assert isinstance(y["anlamli"], bool)
    assert y["hukum"]
    assert set(y) >= {"dogruluk", "p_degeri", "hep_cogunluk_dogrulugu"}
    # Denetim 2 #3: yüzdenin kendisi de doğrulanır.
    assert isinstance(y["olasilik_guvenilir"], bool)
    assert y["olasilik_hukmu"]


def test_sinyal_ve_gerekceler(veri):
    s = veri["sinyal"]
    assert s["kisa_gorunum"] in ("Olumlu görünüm", "Nötr", "Olumsuz görünüm")
    assert {g["vade"] for g in s["gerekceler"]} == {"kisa", "uzun"}


def test_mum_alani_formasyon_detayi_yorum_ve_puan(veri):
    m = veri["mum"]
    assert isinstance(m["formasyonlar"], list) and isinstance(m["detay"], list)
    assert len(m["detay"]) == len(m["formasyonlar"])
    for d in m["detay"]:
        assert {"kod", "ad", "yapi", "yorum", "sinyal", "sonuc"} <= set(d)
    assert m["yorum"]
    assert m["puan"]["puan"] == pytest.approx(5.2)  # hiçbiri işe yaramıyor → tüm günlerin oranı
    assert "500 BIST hissesi" in m["not"]


def test_analiz_ozeti_etken_puanlari_ve_mum_grafigi_yorumu(veri):
    a = veri["analiz"]
    assert any(e["ad"].startswith("Mum grafiği") for e in a["etkenler"])
    assert all(0 <= e["puan"] <= 10 for e in a["etkenler"])
    assert a["ortalama"] == pytest.approx(sum(e["puan"] for e in a["etkenler"]) / len(a["etkenler"]), abs=1e-3)
    assert "Mum grafiği yorumu" in [n["baslik"] for n in a["nedenler"]]


def test_mum_istatistigi_yoksa_puan_yok_formasyon_yine_gorunur():
    v = ta.tahmin_verisi(ohlcv(), "ZZZZ", mum_ist={})
    assert v["mum"]["puan"] is None
    assert "henüz" in v["mum"]["not"]
    assert not any(e["ad"].startswith("Mum") for e in v["analiz"]["etkenler"])


def test_gecmis_son_60_kapanis(veri):
    assert len(veri["gecmis"]) == 60
    assert veri["gecmis"][-1]["kapanis"] == pytest.approx(veri["son_kapanis"])


def test_json_gecerli_nan_yok(veri):
    metin = json.dumps(veri, ensure_ascii=False, allow_nan=False)
    assert "NaN" not in metin


def test_main_dosya_yazar_ve_hatali_hisseyi_atlar(tmp_path):
    df = ohlcv(400)

    def getirici(sembol):
        if sembol == "BOZUK.IS":
            from src.veri import BosVeriHatasi
            raise BosVeriHatasi("yok")
        return df

    kod = ta.main(["THYAO", "BOZUK", "--klasor", str(tmp_path)], getirici=getirici)
    assert kod == 1
    yol = tmp_path / "tahmin" / "THYAO.json"
    assert yol.exists()
    assert json.loads(yol.read_text(encoding="utf-8"))["sembol"] == "THYAO"
    assert not (tmp_path / "tahmin" / "BOZUK.json").exists()


def test_main_tum_mum_formasyonlari_listesini_yazar(tmp_path, monkeypatch):
    from src.tahmin import mum_istatistik as mi
    monkeypatch.setattr(mi, "istatistik_oku", lambda *a, **k: sahte_mum_istatistigi())
    ta.main(["--klasor", str(tmp_path), "--dosya", str(tmp_path / "yok.txt"), "THYAO"],
            getirici=lambda s: ohlcv(400))
    j = json.loads((tmp_path / "mum_formasyonlari.json").read_text(encoding="utf-8"))
    assert len(j["formasyonlar"]) >= 80
    assert j["hisse_sayisi"] == 500


# --- Ertesi gün -------------------------------------------------------------------

def test_ertesi_gun_araligi_isabeti_ve_1_gunluk_yon(veri):
    e = veri["ertesi_gun"]
    assert e["alt_yuzde"] < 0 < e["ust_yuzde"]
    assert e["alt"] < veri["son_kapanis"] < e["ust"]
    assert 0 <= e["isabet"] <= 100 and e["gun_sayisi"] > 0
    y = e["yon"]
    assert y["ufuk"] == 1
    assert 0 <= y["olasilik"] <= 1
    assert isinstance(y["olasilik_guvenilir"], bool)
    assert isinstance(y["anlamli"], bool)
    assert "GEÇEMEDİ" in y["hukum"] or "GEÇTİ" in y["hukum"] or "İŞE YARAMIYOR" in y["hukum"]


# --- Denetim #4: gösterilen her aralık/görünüm doğrulanmış ya da işaretli -------------

def test_bant_her_gun_icin_gecmis_isabeti_ve_guvenilirlik_tasir(veri):
    for b in veri["bant"]:
        assert set(b) >= {"isabet", "ornek", "guvenilir", "neden"}
        assert isinstance(b["guvenilir"], bool)
        if not b["guvenilir"]:
            assert b["neden"]


def test_ertesi_gun_araligi_kapsama_hukmu_tasir(veri):
    e = veri["ertesi_gun"]
    assert isinstance(e["guvenilir"], bool)
    assert "neden" in e


def test_kisa_vade_gorunumu_gecmiste_dogrulanir(veri):
    d = veri["sinyal"]["kisa_dogrulama"]
    assert d["ufuk"] == 10
    for g in ("Olumlu görünüm", "Olumsuz görünüm"):
        assert set(d[g]) >= {"ornek", "isabet", "taban", "guvenilir", "p_degeri"}


def test_uzun_vade_gorunumu_dogrulanmadi_diye_isaretli(veri):
    u = veri["sinyal"]["uzun_dogrulama"]
    assert u["guvenilir"] is False
    assert "test edilmedi" in u["neden"]


def test_dogrulanmamis_atr_araligi_disari_verilmez(veri):
    assert "aralik_5g" not in veri["sinyal"]


# --- Denetim #5: çoklu test düzeltmesi -------------------------------------------------

def test_tek_hissede_esik_hisse_basi_test_sayisina_bolunur(veri):
    beklenen = 0.05 / ta.HISSE_BASI_TEST
    assert veri["coklu_test"]["esik"] == pytest.approx(beklenen, abs=1e-4)  # JSON 4 basamak
    assert veri["yon"]["esik"] == pytest.approx(beklenen, abs=1e-4)
    assert veri["ertesi_gun"]["yon"]["esik"] == pytest.approx(beklenen, abs=1e-4)
    assert veri["sinyal"]["kisa_dogrulama"]["Olumlu görünüm"]["esik"] == pytest.approx(beklenen, abs=1e-4)


def test_main_esigi_hisse_sayisina_gore_duzeltir(tmp_path):
    df = ohlcv(400)
    ta.main(["THYAO", "ASELS", "GARAN", "--klasor", str(tmp_path)], getirici=lambda s: df)
    v = json.loads((tmp_path / "tahmin" / "THYAO.json").read_text(encoding="utf-8"))
    assert v["coklu_test"]["test_sayisi"] == 3 * ta.HISSE_BASI_TEST
    assert v["coklu_test"]["esik"] == pytest.approx(0.05 / (3 * ta.HISSE_BASI_TEST), abs=1e-4)  # JSON 4 basamak


# --- Denetim #12 ve #13 ----------------------------------------------------------------

def test_backtest_satirlarinda_aralik_kapsama_hukmu(veri):
    for s in veri["backtest"]["satirlar"]:
        assert isinstance(s["aralik_guvenilir"], bool)


def test_mum_notu_hayatta_kalan_yanliligini_soyler(veri):
    assert "hayatta kalan" in veri["mum"]["not"]


# --- Denetim #19 -------------------------------------------------------------------------

def test_main_sembol_dosyasi_yoksa_kod_2(tmp_path, capsys):
    kod = ta.main(["--klasor", str(tmp_path), "--dosya", str(tmp_path / "yok.txt")], getirici=lambda s: None)
    assert kod == 2
    assert "bulunamadı" in capsys.readouterr().err


def test_main_bir_hissede_beklenmeyen_hata_digerlerini_durdurmaz(tmp_path, capsys):
    df = ohlcv(400)

    def getirici(sembol):
        if sembol == "ASELS.IS":
            raise np.linalg.LinAlgError("tekil matris")
        return df

    kod = ta.main(["ASELS", "THYAO", "--klasor", str(tmp_path)], getirici=getirici)
    assert kod == 1
    assert (tmp_path / "tahmin" / "THYAO.json").exists()
    assert "tekil matris" in capsys.readouterr().err


def test_arima_referansi_gecerse_arima_bandi_ve_yalniz_1_gun_dogrulanmis(monkeypatch):
    # Denetim #25: bu dal gerçek veride hiç çalışmamıştı.
    gercek = ta.karsilastir

    def gecmis_gibi(sonuclar, referans, esik):
        t = gercek(sonuclar, referans=referans, esik=esik)
        t.loc[ta.ARIMA, "Sonuç"] = "Referansı geçti"
        return t

    monkeypatch.setattr(ta, "karsilastir", gecmis_gibi)
    v = ta.tahmin_verisi(ohlcv(), "THYAO")
    assert v["model"]["ad"] == ta.ARIMA and v["model"]["referansi_gecen_var"] is True
    assert len(v["bant"]) == ta.UFUK
    assert isinstance(v["bant"][0]["guvenilir"], bool) and v["bant"][0]["ornek"] > 100
    assert all(b["guvenilir"] is False and "test edilmedi" in b["neden"] for b in v["bant"][1:])


# --- Beklenen yüzde değişim -------------------------------------------------------------

def test_beklenen_degisim_bir_ve_bes_gun_isabetiyle(veri):
    b = veri["beklenen"]
    assert b["model"] and b["aciklama"]
    assert [g["ufuk"] for g in b["gunler"]] == [1, 5]
    for g in b["gunler"]:
        assert g["alt_yuzde"] <= g["yuzde"] <= g["ust_yuzde"]
        assert isinstance(g["guvenilir"], bool)
        assert g["etiket"]
        assert g["esik"] == pytest.approx(0.05 / ta.HISSE_BASI_TEST, abs=1e-4)
        if not g["guvenilir"]:
            assert g["etiket"].startswith("Güvenilmez")


def test_main_beklenen_kisa_ozetini_ozet_jsona_yazar(tmp_path):
    df = ohlcv(600)
    (tmp_path / "ozet.json").write_text(json.dumps({"THYAO": {"fiyat": 1.0}}), encoding="utf-8")
    ta.main(["THYAO", "--klasor", str(tmp_path)], getirici=lambda s: df)
    ozet = json.loads((tmp_path / "ozet.json").read_text(encoding="utf-8"))
    assert ozet["THYAO"]["fiyat"] == 1.0
    k = ozet["THYAO"]["beklenen"]
    assert set(k) >= {"yuzde", "guvenilir", "tarih"}
    v = json.loads((tmp_path / "tahmin" / "THYAO.json").read_text(encoding="utf-8"))
    assert k["yuzde"] == pytest.approx(v["beklenen"]["gunler"][0]["yuzde"])
    # Tahmin ekranındaki sıralı liste için ölçülmüş yükselme ihtimali (1 ve 5 gün)
    assert k["ihtimal_5"] == pytest.approx(v["yon"]["gerceklesen"])
    assert k["ihtimal_5_ornek"] == v["yon"]["gerceklesen_ornek"]
    assert k["ihtimal_1"] == pytest.approx(v["ertesi_gun"]["yon"]["gerceklesen"])


def test_yon_olculmus_yukselme_ihtimalini_yazar(veri):
    for y in (veri["yon"], veri["ertesi_gun"]["yon"]):
        assert 0 <= y["gerceklesen"] <= 100
        assert y["gerceklesen_ornek"] > 0


def test_liste_ozeti_beklenen_yoksa_da_ihtimali_tasir():
    v = {"beklenen": None, "yon": {"gerceklesen": 61.0, "gerceklesen_ornek": 40},
         "ertesi_gun": None}
    assert ta.liste_ozeti(v) == {"ihtimal_5": 61.0, "ihtimal_5_ornek": 40}
    assert ta.liste_ozeti({"beklenen": None, "yon": {}, "ertesi_gun": None}) is None


# --- Sıçrama öncesi atılır (Yavuz, 2026-12-09) -----------------------------------------

def _sicramali_ohlcv(n, kesim, oran=1.388):
    df = ohlcv(n)
    df.iloc[kesim:, :4] = df.iloc[kesim:, :4] * oran
    return df


def test_main_sicrama_sonrasi_veriyle_tahmin_yapar(tmp_path):
    df = _sicramali_ohlcv(600, 100)
    kod = ta.main(["IZFAS", "--klasor", str(tmp_path)], getirici=lambda s: df)
    assert kod == 0
    v = json.loads((tmp_path / "tahmin" / "IZFAS.json").read_text(encoding="utf-8"))
    assert v["veri_baslangici"] == df.index[100].isoformat()


def test_main_sicrama_sonrasi_veri_azsa_eski_tahmini_siler_ve_basarili_sayar(tmp_path, capsys):
    eski = tmp_path / "tahmin" / "CVKMD.json"
    eski.parent.mkdir()
    eski.write_text('{"eski": true}', encoding="utf-8")
    (tmp_path / "ozet.json").write_text('{"CVKMD": {"fiyat": 1, "beklenen": {"yuzde": 3}}}', encoding="utf-8")
    df = _sicramali_ohlcv(400, 340)
    kod = ta.main(["CVKMD", "--klasor", str(tmp_path)], getirici=lambda s: df)
    assert kod == 0
    assert not eski.exists()
    assert json.loads((tmp_path / "ozet.json").read_text(encoding="utf-8"))["CVKMD"]["beklenen"] is None
    assert "atlandı" in capsys.readouterr().out


# --- Paralel çalışma (BIST 500 tahmini ücretsiz süreye sığsın diye) ------------------

def test_main_paralel_ve_tek_isci_birebir_ayni_dosyalar(tmp_path):
    veriler = {"THYAO.IS": ohlcv(400, 1), "ASELS.IS": ohlcv(400, 2), "GARAN.IS": ohlcv(400, 3)}
    (tmp_path / "tek").mkdir()
    (tmp_path / "cok").mkdir()
    for ad in ("tek", "cok"):
        (tmp_path / ad / "ozet.json").write_text(
            '{"THYAO": {"fiyat": 1}, "ASELS": {"fiyat": 2}, "GARAN": {"fiyat": 3}}', encoding="utf-8")
    assert ta.main(["THYAO", "ASELS", "GARAN", "--klasor", str(tmp_path / "tek"), "--isci", "1"],
                   getirici=veriler.__getitem__) == 0
    assert ta.main(["THYAO", "ASELS", "GARAN", "--klasor", str(tmp_path / "cok"), "--isci", "2"],
                   getirici=veriler.__getitem__) == 0
    for s in ("THYAO", "ASELS", "GARAN"):
        tek = (tmp_path / "tek" / "tahmin" / f"{s}.json").read_text(encoding="utf-8")
        cok = (tmp_path / "cok" / "tahmin" / f"{s}.json").read_text(encoding="utf-8")
        assert tek == cok
    assert ((tmp_path / "tek" / "ozet.json").read_text(encoding="utf-8")
            == (tmp_path / "cok" / "ozet.json").read_text(encoding="utf-8"))


def test_main_paralelde_mesajlar_sembol_sirasiyla(tmp_path, capsys):
    df = ohlcv(400)
    ta.main(["GARAN", "AKBNK", "THYAO", "--klasor", str(tmp_path), "--isci", "2"],
            getirici=lambda s: df)
    satirlar = [s for s in capsys.readouterr().out.splitlines() if s.startswith("✓")]
    assert [s.split()[1] for s in satirlar] == ["GARAN", "AKBNK", "THYAO"]


# --- Süre sınırı (2026-12-10: BIST 500 ilk çalışmada 90 dk'yı aştı, iş iptal oldu) -------

def test_main_sure_dolunca_kalan_hisseler_atlanir_hata_sayilmaz(tmp_path, capsys):
    df = ohlcv(400)
    zaman = iter(range(0, 10_000, 30))  # her saat okuması 30 sn ilerler
    kod = ta.main(["THYAO", "ASELS", "GARAN", "AKBNK", "--klasor", str(tmp_path), "--isci", "1",
                   "--sure", "1"], getirici=lambda s: df, saat=lambda: next(zaman))
    assert kod == 0
    yazilan = sorted(p.stem for p in (tmp_path / "tahmin").glob("*.json"))
    assert "THYAO" in yazilan and "AKBNK" not in yazilan
    assert "süre sınırı" in capsys.readouterr().out


def test_main_varsayilan_sure_siniri_is_zaman_asimina_pay_birakir():
    # Repo açık (2026-12-10, Yavuz): dakika sınırsız, 4 çekirdek → 500 hissenin hepsi her akşam.
    # Sınır yalnız emniyet: iş 120 dk'da kesilir, öncesindeki ~10 dk + sonrasındaki ~5 dk'ya pay.
    assert 60 <= ta.TAHMIN_SURE_DK <= 100


def test_liste_ozeti_tahmin_tarihini_tasir():
    # Süre sınırıyla bazı hisseler eski tahminde kalır; sıralı liste bunu tarihten anlar.
    v = {"tarih": "2026-12-10", "yon": {"gerceklesen": 61.0, "gerceklesen_ornek": 40}}
    assert ta.liste_ozeti(v)["tarih"] == "2026-12-10"


def test_main_yeni_hisse_bir_yildan_kisa_veride_atlanir_hata_sayilmaz(tmp_path, capsys):
    # 2026-12-10: 34 yeni halka arz (< 251 işlem günü) işi kırmızı bitiriyordu; backtest
    # yapılamayan hisseye tahmin uydurulmaz, atlandığı yazılır, iş başarılı sayılır.
    eski = tmp_path / "tahmin" / "VEYAS.json"
    eski.parent.mkdir()
    eski.write_text('{"eski": true}', encoding="utf-8")
    kod = ta.main(["VEYAS", "THYAO", "--klasor", str(tmp_path), "--isci", "1"],
                  getirici=lambda s: ohlcv(78) if s == "VEYAS.IS" else ohlcv(400))
    assert kod == 0
    assert not eski.exists()
    assert (tmp_path / "tahmin" / "THYAO.json").exists()
    cikti = capsys.readouterr().out
    assert "VEYAS atlandı" in cikti and "78" in cikti


def test_main_temel_veriyi_bir_kez_okur_gerekceye_ve_detaya_yazar(tmp_path):
    cagri = []

    def temelci():
        cagri.append(1)
        return {"THYAO": {"donem": "2026/9", "oranlar": {"fk": 8.0, "pddd": 1.5},
                          "kurallar": {"graham": True}, "ceyrekler": []}}
    df = ohlcv(600)
    ta.main(["THYAO", "ASELS", "--klasor", str(tmp_path), "--isci", "1"],
            getirici=lambda s: df, temelci=temelci)
    assert cagri == [1]
    oku = lambda ad: json.loads((tmp_path / "tahmin" / f"{ad}.json").read_text(encoding="utf-8"))  # noqa: E731
    metin = lambda ad: " ".join(g["metin"] for g in oku(ad)["sinyal"]["gerekceler"])  # noqa: E731
    assert "F/K 8,0" in metin("THYAO")
    assert "Bilanço verisi yok" in metin("ASELS")
    t = oku("THYAO")["temel"]
    assert t["kurallar"]["graham"] is True and t["olcum"]["graham"]["sonuc"]
    assert "temel" not in oku("ASELS")


def test_main_bilanco_klasorunden_okur(tmp_path):
    from src import bilanco as b
    from tests.test_temel_aktar import _kayit
    b.kaydet(tmp_path / "bil", _kayit("THYAO"))
    ta.main(["THYAO", "--klasor", str(tmp_path), "--isci", "1", "--bilanco", str(tmp_path / "bil")],
            getirici=lambda s: ohlcv(600))
    v = json.loads((tmp_path / "tahmin" / "THYAO.json").read_text(encoding="utf-8"))
    assert v["temel"]["oranlar"]["fk"] == pytest.approx(10.0)


def test_ogrenme_icin_gecmis_tahminler_ayri_csvye_yazilir(tmp_path):
    """Hatalardan öğrenme (src/ogrenme.py): her ufkun sızıntısız geçmiş ihtimali + bugünkü
    tahmin + koşullar. Yayınlanan tahmin dosyasına girmez."""
    df = ohlcv(600)
    ta.main(["THYAO", "--klasor", str(tmp_path)], getirici=lambda s: df)
    v = json.loads((tmp_path / "tahmin" / "THYAO.json").read_text(encoding="utf-8"))
    assert ta.OGRENME_ALANI not in v
    g = pd.read_csv(tmp_path / "_ogrenme" / "THYAO.csv")
    assert set(g["ufuk"]) == {1, 5}
    for u, y in ((5, v["yon"]), (1, v["ertesi_gun"]["yon"])):
        gu = g[g["ufuk"] == u]
        bugun = gu.iloc[-1]
        assert bugun["tarih"] == v["tarih"] and np.isnan(bugun["gercek"])
        assert bugun["ihtimal"] == pytest.approx(y["gerceklesen"], abs=1e-3)
        assert gu["gercek"].iloc[:-1].isin([0, 1]).all()
        assert gu["ihtimal"].notna().sum() > 100


# --- Seans içi tahmin (Yavuz 2026-12-15: ertesi gün tahmini her iş günü 16.30'da hazır) ---

def test_seans_ici_tahmin_bugunun_seans_ici_fiyatiyla_yapilir_ve_isaretlenir(tmp_path):
    from datetime import datetime, time as saat_
    from src.ayarlar import IST
    from src.takvim import sonraki_is_gunu
    df = ohlcv(400)
    bugun = sonraki_is_gunu(df.index[-1])
    simdi = datetime.combine(bugun, saat_(15, 30), IST)
    son = float(df["kapanis"].iloc[-1])
    ozet = {"regularMarketPrice": son * 1.01, "regularMarketTime": int(simdi.timestamp()),
            "regularMarketOpen": son, "regularMarketDayHigh": son * 1.02, "regularMarketDayLow": son * 0.99,
            "regularMarketVolume": 5000}
    (tmp_path / "ozet.json").write_text('{"THYAO": {"fiyat": 1}}', encoding="utf-8")
    kod = ta.main(["THYAO", "--klasor", str(tmp_path), "--isci", "1", "--seans-ici"],
                  getirici=lambda s: df, seans_ici_ozetci=lambda s: {"THYAO.IS": ozet}, simdi=simdi)
    assert kod == 0
    veri = json.loads((tmp_path / "tahmin" / "THYAO.json").read_text(encoding="utf-8"))
    assert veri["tarih"] == bugun.isoformat()
    assert veri["son_kapanis"] == pytest.approx(son * 1.01)
    assert veri["seans_ici"]["zaman"] == simdi.isoformat()
    assert veri["ertesi_gun"]["tarih"] == sonraki_is_gunu(bugun).isoformat()
    ozet_json = json.loads((tmp_path / "ozet.json").read_text(encoding="utf-8"))
    assert ozet_json["THYAO"]["beklenen"]["seans_ici"] == simdi.isoformat()


def test_aksam_tahmini_seans_ici_isareti_tasimaz(tmp_path):
    (tmp_path / "ozet.json").write_text('{"THYAO": {"fiyat": 1}}', encoding="utf-8")
    ta.main(["THYAO", "--klasor", str(tmp_path), "--isci", "1"], getirici=lambda s: ohlcv(400))
    veri = json.loads((tmp_path / "tahmin" / "THYAO.json").read_text(encoding="utf-8"))
    assert "seans_ici" not in veri
    ozet_json = json.loads((tmp_path / "ozet.json").read_text(encoding="utf-8"))
    assert "seans_ici" not in ozet_json["THYAO"]["beklenen"]


def test_seans_icinde_varsayilan_veri_veritabanindan_okunur(tmp_path, monkeypatch):
    # 15.30'da fiyat adımı yok: 500 hisseyi tek tek Yahoo'dan indirmek yerine veritabanı
    # (önceki akşamın kesin kapanışları) + fiyat özetinden geçici mum.
    okunan = []
    monkeypatch.setattr(ta, "kayitli_veri", lambda s: okunan.append(s) or ohlcv(400))
    monkeypatch.setattr(ta, "gunluk_veri_getir", lambda s: pytest.fail("seans içinde indirme olmamalı"))
    ta.main(["THYAO", "--klasor", str(tmp_path), "--isci", "1", "--seans-ici"],
            seans_ici_ozetci=lambda s: {})
    assert okunan == ["THYAO.IS"]
