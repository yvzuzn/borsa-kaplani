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
