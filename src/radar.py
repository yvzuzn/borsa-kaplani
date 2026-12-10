"""Haberler ekranı: "patlama ihtimali olanlar" ve "sert düşüş riski olanlar" + günün haberleri.

    python -m src.radar --dosya bist500.txt

İnternete çıkmaz: fiyatlar toplayıcının SQLite veritabanından (src.veri), haberler
src.gelismeler'in yazdığı gelisme/<SYM>.json dosyalarından okunur. Çıktı radar.json.

Nasıl sıralanır (süs değer yok, Yavuz'un kuralı):
1. Her hisse için her gün yalnız o güne kadarki veriyle sinyaller hesaplanır (SINYALLER).
2. Geçmişteki bütün hisse-günlerinde, sinyalden sonraki UFUK iş gününde kapanışın en az
   bir kez %ESIK yukarı (yükseliş sinyali) ya da aşağı (düşüş sinyali) gittiği oran ölçülür
   ve sıradan günlerin oranıyla karşılaştırılır.
3. Bir sinyal ancak en az EN_AZ_OLAY olayda ve oranı sıradan günden anlamlı yüksekse
   (z ≥ Z_ESIK) "geçerli" sayılır. Bugün geçerli bir sinyali olan hisseler listeye girer;
   sıra, hissenin geçerli sinyalleri içindeki en yüksek ölçülmüş orandır.
Haberler ölçülemiyor (geçmiş haber arşivi yok) → sıralamaya girmez, yalnız gösterilir.
"""
import argparse
import json
import math
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from src.ayarlar import CIKTI_KLASORU, IST, UYARI, VERITABANI_YOLU

UFUK = 20            # iş günü
ESIK = 0.10          # %10
HACIM_GUN = 20
YIL_GUN = 250        # ~1 yıl işlem günü
HACIM_KAT = 2.0      # olağandışı hacim
SERT_HAREKET = 0.05  # günlük %5
SERT_HACIM_KAT = 1.5
EN_AZ_OLAY = 30
EN_AZ_GUN = 20      # olaylar en az bu kadar farklı günde olmalı
Z_ESIK = 1.96
EN_FAZLA_ADAY = 30
HABER_SAAT = 48
EN_FAZLA_HABER = 60
ADAY_HABER_GUN = 3

# kod → (ekranda ad, yön)
SINYALLER = {
    "hacimli_yukselis": {"ad": "Olağandışı hacimle yükseliş", "yon": "yukari"},
    "zirve_kirilimi": {"ad": "1 yıllık zirve kırılımı", "yon": "yukari"},
    "hacimli_zirve": {"ad": "Hacimli zirve kırılımı", "yon": "yukari"},
    "sert_yukselis": {"ad": "Hacimli sert yükseliş (%5+)", "yon": "yukari"},
    "hacimli_dusus": {"ad": "Olağandışı hacimle düşüş", "yon": "asagi"},
    "dip_kirilimi": {"ad": "1 yıllık dip kırılımı", "yon": "asagi"},
    "hacimli_dip": {"ad": "Hacimli dip kırılımı", "yon": "asagi"},
    "sert_dusus": {"ad": "Hacimli sert düşüş (%5+)", "yon": "asagi"},
}

NOT = (
    f"Sıralama haberle değil, ölçülmüş fiyat-hacim sinyalleriyle yapılır. Her sinyal için "
    f"geçmiş ~5 yılda bu listedeki bütün hisselerde, sinyal gününden sonraki {UFUK} iş gününde "
    f"kapanışın en az bir kez %{ESIK * 100:.0f} yukarı (ya da aşağı) gittiği oran sayıldı ve "
    "sıradan günlerin oranıyla karşılaştırıldı. Yalnız sıradan günden anlamlı farklı çıkan "
    f"(en az {EN_AZ_OLAY} olay) sinyaller listeye hisse sokar. Aynı günlerde birçok hisse "
    "birlikte hareket ettiği için olaylar birbirinden bağımsız değildir; gerçek belirsizlik "
    "hesaplanandan büyüktür. Bugün hâlâ işlem gören hisseler ölçüldü (borsadan çıkanlar yok). "
    "Haberler geçmişte ölçülemediği için sıraya etki etmez, yalnız gösterilir."
)


# --- Sinyaller ve sonuçlar ---------------------------------------------------------

def sinyaller(df: pd.DataFrame) -> pd.DataFrame:
    """Her gün için, yalnız o güne kadarki veriyle hesaplanan sinyaller."""
    k = df["kapanis"].astype(float)
    h = df["hacim"].astype(float)
    ort_hacim = h.shift(1).rolling(HACIM_GUN, min_periods=HACIM_GUN).mean()
    hacim_kat = (h / ort_hacim).where(ort_hacim > 0)
    getiri = k.pct_change()
    zirve = k.shift(1).rolling(YIL_GUN, min_periods=YIL_GUN).max()
    dip = k.shift(1).rolling(YIL_GUN, min_periods=YIL_GUN).min()
    hacimli = hacim_kat >= HACIM_KAT
    sert_hacim = hacim_kat >= SERT_HACIM_KAT
    s = pd.DataFrame(index=df.index)
    s["hacim_kat"] = hacim_kat
    s["gunluk_getiri"] = getiri
    s["zirve_kirilimi"] = (k > zirve).fillna(False) & zirve.notna()
    s["dip_kirilimi"] = (k < dip).fillna(False) & dip.notna()
    s["hacimli_yukselis"] = hacimli & (getiri > 0)
    s["hacimli_dusus"] = hacimli & (getiri < 0)
    s["hacimli_zirve"] = s["zirve_kirilimi"] & hacimli
    s["hacimli_dip"] = s["dip_kirilimi"] & hacimli
    s["sert_yukselis"] = (getiri >= SERT_HAREKET) & sert_hacim
    s["sert_dusus"] = (getiri <= -SERT_HAREKET) & sert_hacim
    for kod in SINYALLER:
        s[kod] = s[kod].fillna(False).astype(bool)
    return s


def sonuclar(df: pd.DataFrame, ufuk: int = UFUK, esik: float = ESIK) -> pd.DataFrame:
    """Gün t'den sonraki `ufuk` günde kapanış en az bir kez ±esik oldu mu; t+ufuk getirisi.
    Pencere dolmamışsa NaN (ölçülmez)."""
    k = df["kapanis"].astype(float).reset_index(drop=True)
    ileri_max = k[::-1].rolling(ufuk, min_periods=ufuk).max()[::-1].shift(-1)
    ileri_min = k[::-1].rolling(ufuk, min_periods=ufuk).min()[::-1].shift(-1)
    s = pd.DataFrame({
        "yukari": (ileri_max / k - 1 >= esik).astype(float).where(ileri_max.notna()),
        "asagi": (ileri_min / k - 1 <= -esik).astype(float).where(ileri_min.notna()),
        "getiri": k.shift(-ufuk) / k - 1,
    })
    s.index = df.index
    return s


# --- Ölçüm --------------------------------------------------------------------------

def _oran(seri: pd.Series):
    return float(seri.mean()) if len(seri) else None


def _tarihli(df: pd.DataFrame) -> pd.DataFrame:
    b = pd.concat([sinyaller(df), sonuclar(df)], axis=1)
    b["tarih"] = list(df.index)
    return b[b["yukari"].notna()]


def olcum(tablolar: dict[str, pd.DataFrame]) -> dict:
    """Bütün hisse-günlerinde sinyal sonrası oranlar ve sıradan gün (taban) oranları.

    Geçerlilik yalnız "%10+ oranı yüksek" diye verilmez: oynak hisselerde her iki yön de
    sık olur (oynaklık yönü göstermez). Sinyal ayrıca yönünde, aynı gün bütün hisselerin
    ortalamasına göre fazla getiri vermeli (piyasanın genel hareketi çıkarılır) ve bu fazla,
    olayların aynı günlerde kümelenmesi hesaba katılarak (gün ortalamaları üzerinden t)
    anlamlı olmalı."""
    parcalar = [_tarihli(df) for df in tablolar.values() if len(df) >= 2]
    parcalar = [p for p in parcalar if len(p)]
    hepsi = pd.concat(parcalar, ignore_index=True) if parcalar else pd.DataFrame(
        columns=["yukari", "asagi", "getiri", "tarih", *SINYALLER])
    if len(hepsi):
        hepsi["fazla"] = hepsi["getiri"] - hepsi.groupby("tarih")["getiri"].transform("mean")
    else:
        hepsi["fazla"] = pd.Series(dtype=float)
    taban = {"n": int(len(hepsi)), "yukari_oran": _oran(hepsi["yukari"]),
             "asagi_oran": _oran(hepsi["asagi"]), "ort_getiri": _oran(hepsi["getiri"])}
    sonuc = {}
    for kod, bilgi in SINYALLER.items():
        alt = hepsi[hepsi[kod].astype(bool)] if len(hepsi) else hepsi
        n = int(len(alt))
        kayit = {**bilgi, "n": n, "gun": int(alt["tarih"].nunique()) if n else 0,
                 "yukari_oran": _oran(alt["yukari"]), "asagi_oran": _oran(alt["asagi"]),
                 "ort_getiri": _oran(alt["getiri"]), "ort_fazla": _oran(alt["fazla"]),
                 "t": None, "gecerli": False}
        if n >= EN_AZ_OLAY and kayit["gun"] >= EN_AZ_GUN:
            gunluk = alt.groupby("tarih")["fazla"].mean()
            sapma = float(gunluk.std(ddof=1))
            if sapma > 0:
                t = float(gunluk.mean()) / (sapma / math.sqrt(len(gunluk)))
                kayit["t"] = round(t, 2)
                yon = bilgi["yon"]
                isaret = 1 if yon == "yukari" else -1
                # Kararlılık: dönemin ilk ve ikinci yarısında ayrı ayrı da aynı yönde olmalı.
                orta = gunluk.index[len(gunluk) // 2]
                yarilar = [float(gunluk[gunluk.index < orta].mean()), float(gunluk[gunluk.index >= orta].mean())]
                kayit["yari_fazla"] = [_yuzde(x) for x in yarilar]
                oran_iyi = kayit[f"{yon}_oran"] > taban[f"{yon}_oran"]
                kayit["gecerli"] = bool(oran_iyi and t * isaret >= Z_ESIK
                                        and all(x * isaret > 0 for x in yarilar))
        sonuc[kod] = kayit
    donem = None
    if len(tablolar):
        bas = min(df.index[0] for df in tablolar.values() if len(df))
        son = max(df.index[-1] for df in tablolar.values() if len(df))
        donem = {"bas": str(bas), "son": str(son)}
    return {"ufuk_gun": UFUK, "esik_yuzde": ESIK * 100, "hisse": len(tablolar),
            "donem": donem, "taban": taban, "sinyaller": sonuc}


# --- Bugünkü adaylar --------------------------------------------------------------

def _yuzde(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x) * 100, 2)


def adaylar(tablolar: dict[str, pd.DataFrame], olc: dict, haberler: dict | None = None,
            bugun=None) -> tuple[list[dict], list[dict]]:
    """Son işlem gününde geçerli sinyali olan hisseler, yön başına ölçülmüş orana göre sıralı.
    Son günü en güncel günden eski olan hisseler (veri gelmemiş) alınmaz."""
    haberler = haberler or {}
    dolu = {s: df for s, df in tablolar.items() if len(df)}
    if not dolu:
        return [], []
    son_gun = max(df.index[-1] for df in dolu.values())
    yon_listesi = {"yukari": [], "asagi": []}
    for sembol, df in dolu.items():
        if df.index[-1] != son_gun or len(df) < 2:
            continue
        s = sinyaller(df).iloc[-1]
        for yon in yon_listesi:
            gecerli = [(olc["sinyaller"][kod][f"{yon}_oran"], kod) for kod, b in SINYALLER.items()
                       if b["yon"] == yon and bool(s[kod]) and olc["sinyaller"][kod]["gecerli"]]
            if not gecerli:
                continue
            oran, kod = max(gecerli)
            m = olc["sinyaller"][kod]
            yon_listesi[yon].append({
                "sembol": sembol,
                "fiyat": round(float(df["kapanis"].iloc[-1]), 4),
                "degisim_yuzde": _yuzde(s["gunluk_getiri"]),
                "hacim_kat": None if pd.isna(s["hacim_kat"]) else round(float(s["hacim_kat"]), 2),
                "sinyaller": [k for k, b in SINYALLER.items() if b["yon"] == yon and bool(s[k])],
                "olcum_sinyali": kod,
                "oran": _yuzde(oran),
                "taban": _yuzde(olc["taban"][f"{yon}_oran"]),
                "ters_oran": _yuzde(m["asagi_oran" if yon == "yukari" else "yukari_oran"]),
                "ters_taban": _yuzde(olc["taban"]["asagi_oran" if yon == "yukari" else "yukari_oran"]),
                "ort_getiri": _yuzde(m.get("ort_getiri")),
                "ort_fazla": _yuzde(m.get("ort_fazla")),
                "n": m["n"],
                "haberler": _aday_haberleri(haberler.get(sembol, []), son_gun),
            })
    for yon, liste in yon_listesi.items():
        liste.sort(key=lambda a: (-(a["oran"] or 0), -(a["hacim_kat"] or 0), a["sembol"]))
        yon_listesi[yon] = liste[:EN_FAZLA_ADAY]
    return yon_listesi["yukari"], yon_listesi["asagi"]


def _aday_haberleri(haberler: list[dict], son_gun) -> list[dict]:
    sinir = pd.Timestamp(son_gun) - pd.Timedelta(days=ADAY_HABER_GUN)
    sec = [h for h in haberler if _zaman(h) and _zaman(h).replace(tzinfo=None) >= sinir]
    return sec[:2]


# --- Haberler ---------------------------------------------------------------------

def _zaman(h):
    try:
        return datetime.fromisoformat(h["zaman"])
    except (KeyError, TypeError, ValueError):
        return None


def haberleri_oku(klasor) -> dict[str, list[dict]]:
    """gelisme/<SYM>.json dosyalarındaki önemli (olumlu/olumsuz) haberler."""
    sonuc = {}
    for yol in sorted((Path(klasor) / "gelisme").glob("*.json")):
        try:
            veri = json.loads(yol.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        onemli = veri.get("onemli") if isinstance(veri, dict) else None
        if onemli:
            sonuc[yol.stem] = [h for h in onemli if isinstance(h, dict) and h.get("baslik")]
    return sonuc


def gunun_haberleri(haberler: dict[str, list[dict]], simdi: datetime, saat: int = HABER_SAAT) -> list[dict]:
    sinir = simdi - timedelta(hours=saat)
    liste = []
    for sembol, hs in haberler.items():
        for h in hs:
            z = _zaman(h)
            if z is None:
                continue
            z = z if z.tzinfo else z.replace(tzinfo=IST)
            if sinir <= z <= simdi + timedelta(hours=1):
                liste.append({"sembol": sembol, **{k: h.get(k) for k in
                              ("baslik", "zaman", "kaynak", "baglanti", "ton", "neden")}, "_z": z})
    liste.sort(key=lambda x: x["_z"], reverse=True)
    for x in liste:
        del x["_z"]
    return liste[:EN_FAZLA_HABER]


# --- Komut ------------------------------------------------------------------------

def tablolari_oku(semboller: list[str], db_yolu) -> dict[str, pd.DataFrame]:
    from src.disa_aktar import _soneksiz, sicrama_sonrasi
    from src.veri import _oku, sembol_normallestir
    if not Path(db_yolu).exists():
        return {}
    conn = sqlite3.connect(db_yolu)
    try:
        sonuc = {}
        for girdi in semboller:
            try:
                sembol = sembol_normallestir(girdi)
            except Exception:  # noqa: BLE001 - geçersiz satır listeyi düşürmesin
                continue
            df = _oku(conn, sembol)
            if len(df):
                df, _ = sicrama_sonrasi(df)  # düzeltilmemiş bölünme öncesi kullanılmaz
                sonuc[_soneksiz(sembol)] = df
        return sonuc
    except sqlite3.DatabaseError as hata:
        print(f"✗ Veritabanı okunamadı: {hata}", file=sys.stderr)
        return {}
    finally:
        conn.close()


def radar_verisi(tablolar, haberler, simdi: datetime) -> dict:
    olc = olcum(tablolar)
    yukari, asagi = adaylar(tablolar, olc, haberler)
    son_gun = max(df.index[-1] for df in tablolar.values() if len(df))
    return {
        "tarih": str(son_gun),
        "zaman": simdi.isoformat(timespec="seconds"),
        "yukari": yukari,
        "asagi": asagi,
        "haberler": gunun_haberleri(haberler, simdi),
        "olcum": olc,
        "not": NOT,
        "uyari": UYARI,
    }


def main(argv=None, db_yolu=VERITABANI_YOLU, simdi=None) -> int:
    from src.disa_aktar import _json_yaz
    from src.komut import semboller_al
    ayrac = argparse.ArgumentParser(description="Patlama / sert düşüş adayları ve günün haberleri.")
    ayrac.add_argument("semboller", nargs="*")
    ayrac.add_argument("--klasor", default=str(CIKTI_KLASORU))
    ayrac.add_argument("--dosya", default="bist500.txt")
    args = ayrac.parse_args(argv)
    semboller = semboller_al(args.semboller, args.dosya, "python -m src.radar --dosya bist500.txt")
    if semboller is None:
        return 2
    tablolar = tablolari_oku(semboller, db_yolu)
    if not tablolar:
        print("✗ Veritabanında fiyat yok; önce fiyat adımı çalışmalı.", file=sys.stderr)
        return 1
    simdi = (simdi or datetime.now(IST)).astimezone(IST)
    veri = radar_verisi(tablolar, haberleri_oku(args.klasor), simdi)
    _json_yaz(Path(args.klasor) / "radar.json", veri)
    o = veri["olcum"]
    print(f"  taban ort getiri %{_yuzde(o['taban']['ort_getiri'])}")
    print(f"✓ radar: {o['hisse']} hisse, taban yukarı %{_yuzde(o['taban']['yukari_oran'])}, "
          f"aşağı %{_yuzde(o['taban']['asagi_oran'])}; {len(veri['yukari'])} patlama, "
          f"{len(veri['asagi'])} düşüş adayı, {len(veri['haberler'])} haber")
    for kod, s in o["sinyaller"].items():
        print(f"  {kod}: n={s['n']} yukarı %{_yuzde(s['yukari_oran'])} aşağı %{_yuzde(s['asagi_oran'])} "
              f"ort %{_yuzde(s['ort_getiri'])} fazla %{_yuzde(s['ort_fazla'])} gün={s['gun']} t={s['t']} "
              f"yarılar={s.get('yari_fazla')} {'GEÇERLİ' if s['gecerli'] else '-'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
