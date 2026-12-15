"""Model (sanal) portföy: uygulamanın önerileriyle gerçek para koymadan al-sat.

Kurallar ilk günden yazılıdır ve değişmez (KURALLAR); geçmişe dönük doldurma yoktur:
portföy ilk kapanış çalışmasında 100.000 TL nakitle başlar, ilk alışlar ertesi işlem
gününün açılışındadır. Her kapanış çalışmasında (tahminlerden sonra) tek gün işlenir:

1. Önceki akşam yazılan emirler bugünün açılış fiyatından gerçekleşir (önce satışlar).
2. Pozisyonlar bugünün kapanışıyla değerlenir; değer ve BIST 100 kaydedilir.
3. Yarının emirleri yazılır: zarar kes / süresi dolup listeden çıkan satılır, boş yerler
   öneri listesinin başındaki hisselerle doldurulur.

Durum kalıcı arşivde (`arsiv/sanal_portfoy.json`, iş akışında ayrı `arsiv` dalı) durur;
Actions önbelleği silinse de geçmiş kaybolmaz. Web için `<klasor>/sanal_portfoy.json`.

    python -m src.sanal_portfoy
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd

from src.ayarlar import CIKTI_KLASORU, VERITABANI_YOLU

BASLANGIC_SERMAYESI = 100_000.0
EN_FAZLA_HISSE = 5
ESIK = 55            # ölçülmüş 5 günlük yükselme ihtimali (%): "Büyük ihtimalle yükselecek" ve üstü
TUTMA_GUNU = 5       # en az bu kadar işlem günü tutulur (tahmin ufku 5 iş günü)
ZARAR_KES = 0.15     # ustalar backtest'i: BIST'te %8 dar, %15 daha iyi (docs, PR 31)
KOMISYON = 0.002     # her yönde binde 2 (aracı kurum + BSMV)
ARSIV = Path("arsiv/sanal_portfoy.json")

KURALLAR = [
    f"Başlangıç: {BASLANGIC_SERMAYESI:,.0f} TL sanal nakit".replace(",", "."),
    f"Seçim: her akşam 5 iş günlük ölçülmüş yükselme ihtimali %{ESIK} ve üstü olan, tahmini "
    "o gün yenilenmiş hisseler; ihtimali en yüksek olan önce",
    f"En çok {EN_FAZLA_HISSE} hisse; her yeni alış boş yer başına eşit nakit, tam adet",
    "Alış ve satış kararı akşam verilir, ertesi işlem gününün açılış fiyatından yapılır",
    f"Satış: en az {TUTMA_GUNU} işlem günü tutulup öneri listesinden çıkınca, ya da kapanış "
    f"alış fiyatının %{ZARAR_KES * 100:.0f} altına inince (zarar kes)",
    f"Komisyon + BSMV: her işlemde binde {KOMISYON * 1000:.0f}",
    "Karşılaştırma: aynı günden başlayan BIST 100 endeksi",
]


def yeni_durum() -> dict:
    return {"baslangic": None, "son_gun": None, "nakit": BASLANGIC_SERMAYESI,
            "pozisyonlar": [], "emirler": [], "islemler": [], "iptaller": [], "gunluk": []}


def _tl(x: float) -> float:
    return round(float(x), 2)


# --- Öneri listesi -----------------------------------------------------------------

def karar_gunu(ozetler: dict) -> str | None:
    """Tahminlerin en yeni tarihi (o akşamın son işlem günü)."""
    tarihler = [(o.get("beklenen") or {}).get("tarih") for o in ozetler.values() if isinstance(o, dict)]
    tarihler = [t for t in tarihler if isinstance(t, str)]
    return max(tarihler) if tarihler else None


def adaylar(ozetler: dict, gun: str) -> list[str]:
    """O gün tahmini yenilenen, ihtimali eşiği geçen hisseler; ihtimal, sonra beklenen % sırası."""
    satir = []
    for sembol, o in ozetler.items():
        b = (o or {}).get("beklenen") or {} if isinstance(o, dict) else {}
        ihtimal = b.get("ihtimal_5")
        if b.get("tarih") != gun or b.get("seans_ici") or not isinstance(ihtimal, (int, float)) or ihtimal < ESIK:
            continue
        beklenen = b.get("yuzde_5") if isinstance(b.get("yuzde_5"), (int, float)) else float("-inf")
        satir.append((-ihtimal, -beklenen, sembol))
    return [s for *_, s in sorted(satir)]


# --- Bir günün işlenmesi -----------------------------------------------------------

def _gunler(df: pd.DataFrame) -> list[str]:
    return [t.isoformat() if hasattr(t, "isoformat") else str(t) for t in df.index]


def _ilk_bar(df: pd.DataFrame | None, sonra: str, en_gec: str):
    """`sonra`dan sonraki, `en_gec`e kadar olan ilk gün (tarih, açılış)."""
    if df is None or not len(df):
        return None
    for t, acilis in zip(_gunler(df), df["acilis"]):
        if sonra < t <= en_gec and pd.notna(acilis):
            return t, float(acilis)
    return None


def _son_kapanis(df: pd.DataFrame | None, gun: str):
    if df is None or not len(df):
        return None
    for t, k in reversed(list(zip(_gunler(df), df["kapanis"]))):
        if t <= gun and pd.notna(k):
            return t, float(k)
    return None


def _emirleri_gerceklestir(d: dict, gun: str, fiyatlar: dict) -> None:
    kalan = []
    satislar = [e for e in d["emirler"] if e["tur"] == "satis"]
    alislar = [e for e in d["emirler"] if e["tur"] == "alis"]
    for e in satislar:
        bar = _ilk_bar(fiyatlar.get(e["sembol"]), e["karar"], gun)
        poz = next((p for p in d["pozisyonlar"] if p["sembol"] == e["sembol"]), None)
        if poz is None:
            continue
        if bar is None:
            kalan.append(e)  # işlem görmedi (ör. durduruldu): ilk işlem gününde satılır
            continue
        t, fiyat = bar
        gelir = poz["adet"] * fiyat * (1 - KOMISYON)
        d["nakit"] = _tl(d["nakit"] + gelir)
        d["pozisyonlar"].remove(poz)
        d["islemler"].append({"tarih": t, "tur": "satis", "sembol": poz["sembol"], "adet": poz["adet"],
                              "fiyat": fiyat, "tutar": _tl(gelir), "kz": _tl(gelir - poz["maliyet"]),
                              "neden": e["neden"]})
    for e in alislar:
        bar = _ilk_bar(fiyatlar.get(e["sembol"]), e["karar"], gun)
        if bar is None:
            d["iptaller"].append({"tarih": gun, "sembol": e["sembol"],
                                  "neden": "Ertesi gün işlem görmedi, alış yapılmadı"})
            continue
        bos = EN_FAZLA_HISSE - len(d["pozisyonlar"])
        if bos <= 0:
            continue
        t, fiyat = bar
        adet = int((d["nakit"] / bos) // (fiyat * (1 + KOMISYON)))
        if adet <= 0:
            d["iptaller"].append({"tarih": gun, "sembol": e["sembol"], "neden": "Nakit yetmedi"})
            continue
        maliyet = adet * fiyat * (1 + KOMISYON)
        d["nakit"] = _tl(d["nakit"] - maliyet)
        d["pozisyonlar"].append({"sembol": e["sembol"], "adet": adet, "alis_fiyati": fiyat,
                                 "alis_tarihi": t, "maliyet": _tl(maliyet)})
        d["islemler"].append({"tarih": t, "tur": "alis", "sembol": e["sembol"], "adet": adet,
                              "fiyat": fiyat, "tutar": _tl(maliyet), "neden": e["neden"]})
    d["emirler"] = kalan


def _degerle(d: dict, gun: str, fiyatlar: dict, endeks) -> None:
    deger = d["nakit"]
    for p in d["pozisyonlar"]:
        son = _son_kapanis(fiyatlar.get(p["sembol"]), gun)
        if son:
            p["son_tarih"], p["son_fiyat"] = son
        deger += p["adet"] * p.get("son_fiyat", p["alis_fiyati"])
    d["gunluk"].append({"tarih": gun, "deger": _tl(deger),
                        "endeks": None if endeks is None else float(endeks)})


def _islem_gunu_sayisi(df: pd.DataFrame | None, alis: str, gun: str) -> int:
    return 0 if df is None else sum(1 for t in _gunler(df) if alis <= t <= gun)


def _emirleri_yaz(d: dict, gun: str, fiyatlar: dict, liste: list[str]) -> None:
    satilacak = {e["sembol"] for e in d["emirler"] if e["tur"] == "satis"}
    ust = liste[:EN_FAZLA_HISSE]
    for p in d["pozisyonlar"]:
        if p["sembol"] in satilacak:
            continue
        df = fiyatlar.get(p["sembol"])
        son = _son_kapanis(df, gun)
        neden = None
        if son and son[1] <= p["alis_fiyati"] * (1 - ZARAR_KES) + 1e-9:
            neden = f"Zarar kes: alış fiyatının %{ZARAR_KES * 100:.0f} altına indi"
        elif _islem_gunu_sayisi(df, p["alis_tarihi"], gun) >= TUTMA_GUNU and p["sembol"] not in ust:
            neden = f"{TUTMA_GUNU} işlem günü doldu, öneri listesinden çıktı"
        if neden:
            d["emirler"].append({"tur": "satis", "sembol": p["sembol"], "karar": gun, "neden": neden})
            satilacak.add(p["sembol"])
    kalan = {p["sembol"] for p in d["pozisyonlar"]} - satilacak
    bos = EN_FAZLA_HISSE - len(kalan)
    elde = {p["sembol"] for p in d["pozisyonlar"]}
    for s in liste:
        if bos <= 0:
            break
        if s in elde:
            continue
        d["emirler"].append({"tur": "alis", "sembol": s, "karar": gun, "neden": "Öneri listesinde"})
        bos -= 1


def gun_isle(durum: dict, gun: str, fiyatlar: dict, liste: list[str], endeks=None) -> dict:
    """Bir kapanış gününü işler; yeni durum döndürür. Aynı ya da eski gün tekrar işlenmez."""
    if durum.get("son_gun") and gun <= durum["son_gun"]:
        return durum
    d = json.loads(json.dumps(durum))
    if d["baslangic"] is None:
        d["baslangic"] = gun
    _emirleri_gerceklestir(d, gun, fiyatlar)
    _degerle(d, gun, fiyatlar, endeks)
    _emirleri_yaz(d, gun, fiyatlar, liste)
    d["son_gun"] = gun
    return d


def ozet(d: dict) -> dict:
    gunluk = d.get("gunluk") or []
    deger = gunluk[-1]["deger"] if gunluk else d.get("nakit", BASLANGIC_SERMAYESI)
    getiri = deger / BASLANGIC_SERMAYESI * 100 - 100
    ilk = next((g["endeks"] for g in gunluk if g.get("endeks")), None)
    son = next((g["endeks"] for g in reversed(gunluk) if g.get("endeks")), None)
    endeks = None if not ilk or not son else son / ilk * 100 - 100
    satislar = [i for i in d.get("islemler", []) if i["tur"] == "satis"]
    return {
        "baslangic": d.get("baslangic"), "son_gun": d.get("son_gun"), "deger": _tl(deger),
        "nakit": _tl(d.get("nakit", 0)), "getiri_yuzde": round(getiri, 2),
        "endeks_yuzde": None if endeks is None else round(endeks, 2),
        "fark_puan": None if endeks is None else round(getiri - endeks, 2),
        "satis_sayisi": len(satislar), "kazanan": sum(1 for i in satislar if i["kz"] > 0),
    }


# --- Komut -------------------------------------------------------------------------

def _oku(yol: Path):
    try:
        return json.loads(yol.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def _endeks(piyasa: dict | None, gun: str):
    for g in (piyasa or {}).get("gostergeler", []):
        if g.get("kod") == "XU100" and g.get("tarih") == gun:
            return g.get("deger")
    return None


def veritabanindan_oku(semboller, db_yolu=VERITABANI_YOLU) -> dict:
    from src.radar import tablolari_oku
    return tablolari_oku(list(semboller), db_yolu)


def main(argv=None, fiyat_okuyucu=None) -> int:
    from src.disa_aktar import _json_yaz
    ayrac = argparse.ArgumentParser(description="Model (sanal) portföyün bir gününü işler.")
    ayrac.add_argument("--klasor", default=str(CIKTI_KLASORU))
    ayrac.add_argument("--dosya", default=None, help="(toplayıcı uyumu; kullanılmaz)")
    ayrac.add_argument("--arsiv", default=str(ARSIV))
    args = ayrac.parse_args(argv)
    klasor, arsiv = Path(args.klasor), Path(args.arsiv)

    ozetler = _oku(klasor / "ozet.json") or {}
    gun = karar_gunu(ozetler)
    if gun is None:
        print("! Tahmin yok; model portföy bu çalışmada işlenmedi.", file=sys.stderr)
        return 0
    durum = _oku(arsiv) or (_oku(klasor / "sanal_portfoy.json") or {}).get("durum") or yeni_durum()
    liste = adaylar(ozetler, gun)
    gerekli = {p["sembol"] for p in durum["pozisyonlar"]} | {e["sembol"] for e in durum["emirler"]}
    fiyatlar = (fiyat_okuyucu or veritabanindan_oku)(sorted(gerekli | set(liste[:EN_FAZLA_HISSE])))
    yeni = gun_isle(durum, gun, fiyatlar, liste, _endeks(_oku(klasor / "piyasa.json"), gun))
    if yeni is durum and durum.get("son_gun"):
        print(f"  {gun} zaten işlenmiş; model portföy değişmedi.")
    _json_yaz(arsiv, yeni)
    _json_yaz(klasor / "sanal_portfoy.json", {"durum": yeni, "ozet": ozet(yeni), "kurallar": KURALLAR})
    o = ozet(yeni)
    print(f"✓ Model portföy {gun}: {o['deger']:.2f} TL (%{o['getiri_yuzde']:+.2f}), "
          f"{len(yeni['pozisyonlar'])} hisse, yarın {len(yeni['emirler'])} emir")
    return 0


if __name__ == "__main__":
    sys.exit(main())
