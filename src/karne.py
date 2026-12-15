"""Tahminlerin canlı karnesi → `<klasor>/karne.json` (Performans ekranı).

    python -m src.karne            # arşive bugünkü tahminleri ekler, karneyi yazar

Her kapanış çalışmasında:
1) Bugün yapılan tahminler (ozet.json'daki ölçülmüş yükselme ihtimali ve beklenen %, yarın
   ve 5 iş günü) `arsiv/tahminler/<tarih>.json` dosyasına yazılır. Arşiv DEĞİŞMEZ: aynı gün
   ikinci çalışma ilk yazılanı ezmez. Yalnız bugünün verisiyle yapılan (en yeni tarihli)
   tahminler girer; süre sınırında yenilenemeyen eski tahmin bugün yapılmış sayılmaz.
   Arşiv GitHub Actions önbelleğinde değil, repodaki `karne` dalında durur (önbellek silinebilir).
2) Vadesi gelen tahminler veritabanındaki gerçek kapanışla puanlanır: yön isabeti (yalnız
   "yükselecek" ya da "düşecek" denenlerde), Brier skoru (yazı-tura = 0,25), beklenen %
   hatası ("değişmez" = %0 tahminine karşı) ve listenin ilk 10'unun getirisi tüm hisselere karşı.
   Günlük, haftalık ve aylık özet çıkar. Arşivde olmayan gün uydurulmaz.
"""
import argparse
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from src.ayarlar import CIKTI_KLASORU, IST, UYARI, VERITABANI_YOLU
from src.takvim import sonraki_is_gunleri

ARSIV_KLASORU = Path("arsiv")
UFUKLAR = (1, 5)
ILK_N = 10
# Etiket sınırları Tahmin ekranındaki kartlarla aynı (web/src/siralama.js: ihtimalEtiketi).
ETIKETLER = (("Yükselecek", 65, 101), ("Büyük ihtimalle yükselecek", 55, 65),
             ("Sabit kalacak", 45.000001, 55), ("Düşecek", -1, 45.000001))
BAGLAM_ALANLARI = ("sektor", "rsi14", "sma50_uzaklik", "piyasa_getiri20")
YUKARI_ESIK = 55
ASAGI_ESIK = 45
# Güven eşikleri: "yükselecek" tarafı ihtimal ≥ eşik, "düşecek" tarafı ihtimal ≤ 100 − eşik.
GUVEN_ESIKLERI = (55, 60, 65, 70, 75, 80)
GUVEN_HEDEFLERI = (65, 70)
GUVEN_MIN_N = 30        # bir dilimde isabet en az bu kadar tahminle gösterilir
GUVEN_MIN_GUN = 10      # ... ve en az bu kadar farklı günden (aynı gün hisseler birlikte hareket eder)
GUVEN_NOT = ("Güven eşiği tablosu: model ne kadar emin konuştuğunda ne kadar tuttu. 'Yükselecek' "
             "tarafı ihtimali eşiğin üstünde olanlar, 'düşecek' tarafı ihtimali 100 eksi eşiğin "
             "altında olanlar. İsabet, dilimde en az {n} tahmin ve {g} farklı gün olunca gösterilir. "
             "Aralık %95 güven aralığıdır ve günler üzerinden hesaplanır: aynı gün hisseler "
             "birlikte hareket ettiği için 100 tahmin 100 bağımsız deneme sayılmaz (5 iş günü "
             "tahminleri üst üste bindiği için aralıkları gerçekte biraz daha geniştir). Eşik "
             "yükseldikçe tahmin sayısı azalır; yüksek isabet az tahminle gelir.")
NOT = ("Karne yalnız uygulamanın o gün gerçekten yayınladığı tahminlerden hesaplanır; geçmiş "
       "uydurulmaz ve modellerin backtest sonuçlarıyla karıştırılmaz. Yön isabeti yalnız "
       "'yükselecek' (ihtimal %55 ve üstü) ya da 'düşecek' (%45 ve altı) denen hisselerde sayılır. "
       "Aynı gün hisseler çoğunlukla birlikte hareket ettiği için tek günün sonucu şansa çok "
       "açıktır; haftalık ve aylık sonuçlar daha anlamlıdır.")


# --- Arşiv ------------------------------------------------------------------------

def _dosya(arsiv: Path, tarih: str) -> Path:
    return Path(arsiv) / "tahminler" / f"{tarih}.json"


def _kayit(b: dict) -> dict | None:
    k = {"ihtimal_1": b.get("ihtimal_1"), "ihtimal_5": b.get("ihtimal_5"),
         "beklenen_1": b.get("yuzde"), "beklenen_5": b.get("yuzde_5")}
    if not any(v is not None for v in k.values()):
        return None
    # Hatalardan öğrenme (src/ogrenme.py): düzeltme devredeyse ana modelin ham ihtimali ve
    # tahminin yapıldığı koşullar da arşive girer (canlı kıyas ve canlı hata analizi için).
    for u in UFUKLAR:
        if b.get(f"ihtimal_{u}_ham") is not None:
            k[f"ihtimal_{u}_ham"] = b[f"ihtimal_{u}_ham"]
    if isinstance(b.get("baglam"), dict):
        k["baglam"] = b["baglam"]
    # Piyasadan iyi gidecekler (src/goreli.py), devredeyse: ihtimal ve o günkü sırası.
    for u in UFUKLAR:
        for a in (f"goreli_{u}", f"goreli_sira_{u}"):
            if b.get(a) is not None:
                k[a] = b[a]
    return k


def arsive_ekle(ozet: dict, arsiv: Path) -> int:
    """Bugünkü (en yeni tarihli) tahminleri arşive ekler; var olan kayda dokunmaz."""
    tahminler = {s: o.get("beklenen") for s, o in (ozet or {}).items()
                 if isinstance(o, dict) and isinstance(o.get("beklenen"), dict) and o["beklenen"].get("tarih")}
    if not tahminler:
        return 0
    bugun = max(b["tarih"] for b in tahminler.values())
    yol = _dosya(arsiv, bugun)
    mevcut = json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else {}
    eklenen = 0
    for s, b in sorted(tahminler.items()):
        # Akşam süre sınırında yenilenemeyen 15.30 (seans içi fiyatlı) tahmin kesin sayılmaz.
        if b["tarih"] != bugun or s in mevcut or b.get("seans_ici"):
            continue
        kayit = _kayit(b)
        if kayit:
            mevcut[s] = kayit
            eklenen += 1
    if eklenen:
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_text(json.dumps(dict(sorted(mevcut.items())), ensure_ascii=False, indent=0),
                       encoding="utf-8")
    return eklenen


def arsiv_oku(arsiv: Path) -> dict[str, dict]:
    klasor = Path(arsiv) / "tahminler"
    if not klasor.exists():
        return {}
    return {y.stem: json.loads(y.read_text(encoding="utf-8")) for y in sorted(klasor.glob("*.json"))}


# --- Puanlama ---------------------------------------------------------------------

def puanla(kayitlar: dict, tablolar: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, dict]:
    """Her (tarih, hisse, ufuk) için gerçekleşen % değişim. Vadesi gelmeyenler `bekleyen`."""
    satirlar, bekleyen = [], {u: 0 for u in UFUKLAR}
    for tarih, hisseler in kayitlar.items():
        gun = date.fromisoformat(tarih)
        for sembol, t in hisseler.items():
            df = tablolar.get(sembol)
            if df is None or gun not in df.index:
                continue
            i = df.index.get_loc(gun)
            for u in UFUKLAR:
                if t.get(f"ihtimal_{u}") is None and t.get(f"beklenen_{u}") is None:
                    continue
                if i + u >= len(df):
                    bekleyen[u] += 1
                    continue
                gercek = (float(df["kapanis"].iloc[i + u]) / float(df["kapanis"].iloc[i]) - 1) * 100
                # Alınabilir getiri: tahmin akşam görülür, ertesi gün açılışta alınır
                acilis = float(df["acilis"].iloc[i + 1]) if "acilis" in df else float("nan")
                acik = (float(df["kapanis"].iloc[i + u]) / acilis - 1) * 100 if acilis > 0 else None
                bag = t.get("baglam") or {}
                satirlar.append({"tarih": tarih, "sembol": sembol, "ufuk": u,
                                 "ihtimal": t.get(f"ihtimal_{u}"), "beklenen": t.get(f"beklenen_{u}"),
                                 "gercek": gercek, "ham": t.get(f"ihtimal_{u}_ham"),
                                 "goreli": t.get(f"goreli_{u}"), "acik": acik,
                                 **{a: bag.get(a) for a in BAGLAM_ALANLARI}})
    sutunlar = ["tarih", "sembol", "ufuk", "ihtimal", "beklenen", "gercek", "ham", "goreli", "acik",
                *BAGLAM_ALANLARI]
    return pd.DataFrame(satirlar, columns=sutunlar), bekleyen


def _ort(seri):
    seri = pd.Series(seri, dtype=float).dropna()
    return float(seri.mean()) if len(seri) else None


def ozetle(s: pd.DataFrame) -> dict:
    """Bir grup puanlanmış tahminin ölçüleri (yüzdeler 0–100)."""
    n = len(s)
    if not n:
        return {"n": 0, "yon_n": 0, "yon_isabet": None, "hep_yukari": None, "yukselen": None,
                "brier": None, "brier_ref": None, "mae": None, "mae_ref": None,
                "ilk10_getiri": None, "son10_getiri": None, "tum_getiri": None}
    ih = pd.to_numeric(s["ihtimal"], errors="coerce")
    r = s["gercek"].astype(float)
    yukseldi = r > 0
    kararli = (ih >= YUKARI_ESIK) | (ih <= ASAGI_ESIK)
    dogru = ((ih >= YUKARI_ESIK) & (r > 0)) | ((ih <= ASAGI_ESIK) & (r < 0))
    yon_n = int(kararli.sum())
    var = ih.notna()
    brier = _ort(((ih[var] / 100) - yukseldi[var].astype(float)) ** 2)
    bek = pd.to_numeric(s["beklenen"], errors="coerce")
    bv = bek.notna()

    ilk, son, tum = [], [], []
    for _, g in s.assign(_ih=ih).groupby("tarih"):
        tum.append(g["gercek"].mean())
        g = g.dropna(subset=["_ih"]).sort_values(["_ih", "sembol"], ascending=[False, True])
        if len(g):
            ilk.append(g["gercek"].head(ILK_N).mean())
            son.append(g["gercek"].tail(ILK_N).mean())
    return {
        "n": n, "yon_n": yon_n,
        "yon_isabet": float(dogru[kararli].mean() * 100) if yon_n else None,
        "hep_yukari": float(yukseldi[kararli].mean() * 100) if yon_n else None,
        "yukselen": float(yukseldi.mean() * 100),
        "brier": brier, "brier_ref": 0.25 if brier is not None else None,
        "mae": _ort((bek[bv] - r[bv]).abs()), "mae_ref": _ort(r[bv].abs()) if bv.any() else None,
        "ilk10_getiri": _ort(ilk), "son10_getiri": _ort(son), "tum_getiri": _ort(tum),
    }


def etiket_tablosu(s: pd.DataFrame) -> list[dict]:
    ih = pd.to_numeric(s["ihtimal"], errors="coerce")
    tablo = []
    for ad, alt, ust in ETIKETLER:
        g = s[(ih >= alt) & (ih < ust)]
        tablo.append({"etiket": ad, "n": len(g),
                      "yukselen": float((g["gercek"] > 0).mean() * 100) if len(g) else None,
                      "ort_getiri": _ort(g["gercek"])})
    return tablo


def _dilim(dogru: pd.Series, tarih: pd.Series, min_n: int, min_gun: int) -> dict:
    """Bir güven diliminde isabet ve gün kümeli %95 aralık (aynı günün tahminleri bağımlı)."""
    n, gun = int(len(dogru)), int(tarih.nunique())
    sonuc = {"n": n, "gun": gun, "yeterli": n >= min_n and gun >= min_gun,
             "isabet": None, "alt": None, "ust": None}
    if not n or not sonuc["yeterli"]:
        return sonuc
    d = dogru.astype(float).to_numpy()
    p = float(d.mean())
    kume = pd.Series(d - p).groupby(tarih.to_numpy()).sum().to_numpy()
    g = len(kume)
    se = float(np.sqrt((kume ** 2).sum() * g / max(g - 1, 1)) / n) if g > 1 else 0.5
    sonuc.update(isabet=p * 100, alt=max(0.0, p - 1.96 * se) * 100, ust=min(1.0, p + 1.96 * se) * 100)
    return sonuc


def guven_tablosu(ihtimal: pd.Series, yukseldi: pd.Series, tarih: pd.Series,
                  min_n: int = GUVEN_MIN_N, min_gun: int = GUVEN_MIN_GUN) -> dict:
    """Güven eşiğine göre isabet. ihtimal: yükselme ihtimali (%), yukseldi: gerçekte yükseldi mi,
    tarih: tahminin yapıldığı gün. Her eşik için yükselecek / düşecek / ikisi birlikte dilimleri ve
    hedef isabete (%65, %70) yeterli örnekle ulaşılan en düşük eşik."""
    ih = pd.to_numeric(pd.Series(ihtimal).reset_index(drop=True), errors="coerce")
    y = pd.Series(yukseldi).reset_index(drop=True).astype(bool)
    t = pd.Series(tarih).reset_index(drop=True).astype(str)
    var = ih.notna()
    ih, y, t = ih[var], y[var], t[var]
    esikler = []
    for e in GUVEN_ESIKLERI:
        alt = 100 - e
        yuk, dus = ih >= e, ih <= alt
        ikisi = yuk | dus
        dogru = (yuk & y) | (dus & ~y)
        esikler.append({"esik": e, "alt_sinir": alt,
                        "yukari": _dilim(y[yuk], t[yuk], min_n, min_gun),
                        "asagi": _dilim(~y[dus], t[dus], min_n, min_gun),
                        "ikisi": _dilim(dogru[ikisi], t[ikisi], min_n, min_gun)})
    hedefler = {taraf: {str(h): next((e["esik"] for e in esikler
                                      if e[taraf]["isabet"] is not None and e[taraf]["isabet"] >= h), None)
                        for h in GUVEN_HEDEFLERI}
                for taraf in ("yukari", "asagi", "ikisi")}
    return {"n": int(len(ih)), "gun": int(t.nunique()),
            "taban_yukari": float(y.mean() * 100) if len(y) else None,
            "min_n": min_n, "min_gun": min_gun, "esikler": esikler, "hedefler": hedefler}


def gecmis_guven(gecmis: Path) -> dict | None:
    """Aynı eşikler geçmiş testte (src/ogrenme.py'nin hisse geçmişleri: walk-forward; her günün
    ihtimali yalnız o gün sonucu belli olan önceki tahminlerden). Canlı karneye karışmaz."""
    from src.ogrenme import havuz_oku
    h = havuz_oku(Path(gecmis), {}) if Path(gecmis).exists() else None
    if h is None or h.empty:
        return None
    h = h.dropna(subset=["ihtimal", "gercek"])
    if h.empty:
        return None
    return {"bas": str(h["tarih"].min()), "son": str(h["tarih"].max()),
            "hisse": int(h["sembol"].nunique()),
            "ufuklar": {str(u): guven_tablosu(g["ihtimal"], g["gercek"] > 0, g["tarih"])
                        for u in UFUKLAR for g in [h[h["ufuk"] == u]]}}


def canli_kiyas(s: pd.DataFrame, ufuk: int) -> dict:
    """Düzeltilmiş ihtimal, ana modelin ham ihtimalinden canlıda iyi mi? Yalnız ham ihtimali
    arşivlenmiş (düzeltmenin devrede olduğu) tahminler. p_kotu: düzeltilmişin daha KÖTÜ
    olduğuna dair tek yönlü p (küçükse src/ogrenme.py düzeltmeyi kapatır)."""
    from src.ogrenme import _kararli_isabet, gunluk_fark_testi
    s = s[pd.to_numeric(s["ham"], errors="coerce").notna()] if "ham" in s else s.iloc[0:0]
    if s.empty:
        return {"gun": 0, "n": 0}
    y = (s["gercek"].astype(float) > 0).astype(float)
    yeni = pd.to_numeric(s["ihtimal"], errors="coerce") / 100
    ham = pd.to_numeric(s["ham"], errors="coerce") / 100
    test = gunluk_fark_testi(s["tarih"], (yeni - y) ** 2 - (ham - y) ** 2, ufuk)
    return {"gun": test["gun"], "n": len(s), "brier_yeni": _ort((yeni - y) ** 2),
            "brier_ham": _ort((ham - y) ** 2), "p_kotu": test["p"],
            "isabet_yeni": _kararli_isabet(yeni * 100, y)[0], "isabet_ham": _kararli_isabet(ham * 100, y)[0]}


def canli_goreli(s: pd.DataFrame, ufuk: int) -> dict:
    """Piyasadan iyi gidecekler listesinin canlı karnesi: her gün göreli ihtimali en yüksek 10
    hisse, ertesi gün açılışta alınıp vade sonunda satılsaydı, aynı gün listelenen bütün
    hisselerin ortalamasından ne kadar iyi/kötü getirdi. p_kotu: ilk 10'un piyasadan KÖTÜ
    olduğuna dair tek yönlü p (küçükse src/goreli.py kendini kapatır)."""
    from src.goreli import gunluk_secim
    from src.ogrenme import gunluk_fark_testi
    if "goreli" not in s or s.empty:
        return {"gun": 0, "n": 0}
    t = s.assign(skor=pd.to_numeric(s["goreli"], errors="coerce"),
                 acik=pd.to_numeric(s["acik"], errors="coerce") / 100).dropna(subset=["skor", "acik"])
    if t.empty:
        return {"gun": 0, "n": 0}
    t["ustun"] = (t["acik"] > t.groupby("tarih")["acik"].transform("median")).astype(float)
    gs = gunluk_secim(t)
    if gs.empty:
        return {"gun": 0, "n": int(len(t))}
    test = gunluk_fark_testi(gs["tarih"], -gs["fazla"], ufuk)
    return {"gun": int(len(gs)), "n": int(len(t)), "ilk": float(gs["ilk"].mean() * 100),
            "hepsi": float(gs["hepsi"].mean() * 100), "fazla": float(gs["fazla"].mean() * 100),
            "isabet": float(gs["isabet"].mean() * 100), "p_kotu": test["p"]}


def canli_hatalar(s: pd.DataFrame, ufuk: int) -> dict:
    """Canlı karnede kararlı tahminlerin koşula göre isabeti (src/ogrenme.hata_analizi)."""
    from src.ogrenme import hata_analizi
    t = s.assign(ihtimal=pd.to_numeric(s["ihtimal"], errors="coerce"),
                 gercek=(s["gercek"].astype(float) > 0).astype(float))
    for a in ("rsi14", "sma50_uzaklik", "piyasa_getiri20"):
        if a in t:
            t[a] = pd.to_numeric(t[a], errors="coerce")
    return hata_analizi(t, ufuk)


def _hafta(t: str) -> str:
    g = date.fromisoformat(t)
    return (g - timedelta(days=g.weekday())).isoformat()


def donemler(s: pd.DataFrame, tur: str) -> list[dict]:
    """tur: gun | hafta (pazartesi tarihi) | ay (YYYY-AA). Tahminin yapıldığı güne göre."""
    if s.empty:
        return []
    anahtar = {"gun": lambda t: t, "hafta": _hafta, "ay": lambda t: t[:7]}[tur]
    sonuc = []
    for donem, g in s.groupby(s["tarih"].map(anahtar), sort=True):
        sonuc.append({"donem": donem, "bas": g["tarih"].min(), "son": g["tarih"].max(),
                      "gun": int(g["tarih"].nunique()), **ozetle(g)})
    return sonuc


def _yuvarla(x):
    if isinstance(x, dict):
        return {k: _yuvarla(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_yuvarla(v) for v in x]
    if isinstance(x, float):
        return None if x != x else round(x, 4)
    return x


def karne_verisi(kayitlar: dict, tablolar: dict, simdi: datetime) -> dict:
    sonuc, bekleyen = puanla(kayitlar, tablolar)
    tarihler = sorted(kayitlar)
    ufuklar = {}
    for u in UFUKLAR:
        s = sonuc[sonuc["ufuk"] == u]
        ilk_sonuc = None
        if tarihler:
            ilk_sonuc = (s["tarih"].min() if len(s) else None)
            ilk_sonuc = sonraki_is_gunleri(date.fromisoformat(ilk_sonuc or tarihler[0]), u)[-1].isoformat()
        ufuklar[str(u)] = {"bekleyen": bekleyen[u], "ilk_sonuc": ilk_sonuc, "toplam": ozetle(s),
                           "etiketler": etiket_tablosu(s), "gunluk": donemler(s, "gun"),
                           "ogrenme": canli_kiyas(s, u), "hatalar": canli_hatalar(s, u),
                           "goreli": canli_goreli(s, u),
                           "guven": guven_tablosu(s["ihtimal"], s["gercek"].astype(float) > 0, s["tarih"]),
                           "haftalik": donemler(s, "hafta"), "aylik": donemler(s, "ay")}
    return _yuvarla({
        "zaman": simdi.astimezone(IST).isoformat(timespec="seconds"),
        "arsiv": {"ilk_tarih": tarihler[0] if tarihler else None,
                  "son_tarih": tarihler[-1] if tarihler else None,
                  "gun": len(tarihler), "tahmin": sum(len(h) for h in kayitlar.values())},
        "ufuklar": ufuklar,
        "not": NOT,
        "guven_not": GUVEN_NOT.format(n=GUVEN_MIN_N, g=GUVEN_MIN_GUN),
        "uyari": UYARI,
    })


def _temel_karnesi(bilanco: Path, klasor: Path, arsiv: Path, simdi: datetime, db_yolu,
                   tablolari_oku) -> dict | None:
    """Temel analiz kurallarının canlı karnesi (src/temel_karne.py); sorun karneyi durdurmaz."""
    from src import temel_karne
    from src.temel_aktar import temel_verisi, tufe_oku
    try:
        temeller = temel_verisi(bilanco, tufe_oku(klasor)) if Path(bilanco).exists() else {}
        temel_karne.arsive_ekle(temeller, arsiv, simdi.astimezone(IST).date())
        kayitlar = temel_karne.arsiv_oku(arsiv)
        semboller = sorted({s for k in kayitlar.values() for s in k.get("hepsi", [])})
        tablolar = tablolari_oku(semboller, db_yolu) if semboller else {}
        return _yuvarla(temel_karne.karne(kayitlar, tablolar))
    except Exception as hata:  # noqa: BLE001
        print(f"✗ Temel analiz karnesi: {hata}", file=sys.stderr)
        return None


def main(argv=None, db_yolu=VERITABANI_YOLU, simdi=None) -> int:
    from src.disa_aktar import _json_yaz
    from src.radar import tablolari_oku
    ayrac = argparse.ArgumentParser(description="Tahminleri arşivler ve canlı karneyi yazar.")
    ayrac.add_argument("--klasor", default=str(CIKTI_KLASORU))
    ayrac.add_argument("--arsiv", default=str(ARSIV_KLASORU))
    ayrac.add_argument("--dosya", default=None, help="Kullanılmaz (toplayıcı uyumu)")
    ayrac.add_argument("--bilanco", default="bilanco", help="src/bilanco.py klasörü")
    ayrac.add_argument("--gecmis", default=None, help="Hisse geçmişleri (varsayılan data/ogrenme)")
    args = ayrac.parse_args(argv)
    klasor, arsiv = Path(args.klasor), Path(args.arsiv)

    ozet_yolu = klasor / "ozet.json"
    try:
        ozet = json.loads(ozet_yolu.read_text(encoding="utf-8")) if ozet_yolu.exists() else {}
    except ValueError as hata:
        print(f"✗ ozet.json okunamadı: {hata}", file=sys.stderr)
        ozet = {}
    eklenen = arsive_ekle(ozet, arsiv)
    kayitlar = arsiv_oku(arsiv)
    semboller = sorted({s for h in kayitlar.values() for s in h})
    tablolar = tablolari_oku(semboller, db_yolu) if semboller else {}
    simdi = simdi or datetime.now(IST)
    veri = karne_verisi(kayitlar, tablolar, simdi)
    from src.ogrenme import gecmis_klasoru
    try:
        veri["guven_gecmis"] = _yuvarla(gecmis_guven(Path(args.gecmis) if args.gecmis else gecmis_klasoru(klasor)))
    except Exception as hata:  # noqa: BLE001
        print(f"✗ Geçmiş test güven tablosu: {hata}", file=sys.stderr)
        veri["guven_gecmis"] = None
    veri["temel"] = _temel_karnesi(Path(args.bilanco), klasor, arsiv, simdi, db_yolu, tablolari_oku)
    _json_yaz(klasor / "karne.json", veri)
    print(f"  arşive {eklenen} yeni tahmin; arşivde {veri['arsiv']['gun']} gün, "
          f"puanlanan: yarın {veri['ufuklar']['1']['toplam']['n']}, "
          f"5 gün {veri['ufuklar']['5']['toplam']['n']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
