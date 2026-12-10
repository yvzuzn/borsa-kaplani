"""src/yahoo_ozet.py: Yahoo fiyat özeti (resmi önceki kapanış). Ağ yok, istek sahte."""
from src import yahoo_ozet as yo


def test_parcalara_bolup_sembol_basina_alanlari_dondurur(monkeypatch):
    monkeypatch.setattr(yo, "PARCA", 2)
    istenen = []

    def istek(semboller):
        istenen.append(list(semboller))
        return {"quoteResponse": {"result": [
            {"symbol": s, "regularMarketPrice": 1.0, "regularMarketPreviousClose": 2.0,
             "regularMarketTime": 1796887238, "longName": "atılır"} for s in semboller]}}
    ozet = yo.fiyat_ozetleri(["A.IS", "B.IS", "C.IS"], istek=istek)
    assert istenen == [["A.IS", "B.IS"], ["C.IS"]]
    assert ozet["C.IS"] == {"regularMarketPrice": 1.0, "regularMarketPreviousClose": 2.0,
                            "regularMarketTime": 1796887238}


def test_hata_veren_parca_atlanir_digerleri_doner(monkeypatch):
    monkeypatch.setattr(yo, "PARCA", 1)

    def istek(semboller):
        if semboller == ["BOZUK.IS"]:
            raise OSError("429")
        return {"quoteResponse": {"result": [{"symbol": semboller[0], "regularMarketPrice": 5.0}]}}
    assert yo.fiyat_ozetleri(["BOZUK.IS", "A.IS"], istek=istek) == {"A.IS": {"regularMarketPrice": 5.0}}


def test_temel_ozetleri_fk_pddd_ve_ozsermaye_karliligi():
    def istek(semboller):
        return {"quoteResponse": {"result": [
            {"symbol": "A.IS", "trailingPE": 8.0, "priceToBook": 1.2,
             "epsTrailingTwelveMonths": 3.0, "bookValue": 15.0},
            {"symbol": "B.IS", "priceToBook": 0.7, "epsTrailingTwelveMonths": -1.0, "bookValue": 0},
        ]}}
    t = yo.temel_ozetleri(["A.IS", "B.IS"], istek=istek)
    assert t["A.IS"] == {"fk": 8.0, "pddd": 1.2, "ozk": 0.2}
    # zararda F/K yok (Yahoo vermez) → negatif hisse başı kârla belirtilir; defter 0 → ROE yok
    assert t["B.IS"] == {"fk": None, "pddd": 0.7, "ozk": None, "zarar": True}


def test_bilanco_baska_para_biriminde_ise_oranlar_verilmez():
    # 2026-12-10 THYAO: fiyat TRY, bilanço USD → Yahoo PD/DD 18,6 (gerçekte ~1'in altında)
    def istek(semboller):
        return {"quoteResponse": {"result": [
            {"symbol": "THYAO.IS", "currency": "TRY", "financialCurrency": "USD",
             "priceToBook": 18.6, "epsTrailingTwelveMonths": -9.37, "bookValue": 16.85}]}}
    assert yo.temel_ozetleri(["THYAO.IS"], istek=istek)["THYAO.IS"] == {
        "fk": None, "pddd": None, "ozk": None, "para_birimi": "USD"}
