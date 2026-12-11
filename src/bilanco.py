"""Bilanço toplayıcı: geçmiş ve yeni çeyrek mali tabloları + piyasa değeri → `bilanco/<SYM>.json`.

    python -m src.bilanco --dosya bist500.txt      # eksik geçmişi doldurur, yeni çeyrekleri ekler
    python -m src.bilanco THYAO ASELS

Kaynak: İş Yatırım'ın ücretsiz mali tablo servisi (sitedeki "Mali Tablolar" sayfasının kullandığı
JSON). Bir istekte 4 dönem gelir; 2009'dan bugüne her hisse ~18 istek. Değerler TL'dir (dolar
raporlayan şirketler, ör. THYAO, İş Yatırım'da TL'ye çevrilmiş gelir). Sanayi şirketleri "XI_29",
bankalar "UFRS" biçimindedir; ilk toplamada sanayi denenir, boşsa banka.

Piyasa değeri (PD) ve fiyat da aynı siteden (HisseTekil): PD = düzeltilmemiş kapanış × sermaye, yani
o günün gerçek piyasa değeri; fiyat ise temettü ve bedelsize göre düzeltilmiş kapanış (getiri için).
Yalnız ay sonları ve son gün saklanır.

Gelir tablosu kalemleri yıl başından bu yana BİRİKMİŞTİR (3 ay, 6 ay, 9 ay, 12 ay); çeyreklik ve
son 12 aylık değerleri src/temel.py hesaplar.

Kalıcılık: GitHub Actions önbelleği silinebildiği için dosyalar repodaki `bilanco` dalında durur
(.github/workflows/bilanco.yml). Her gece: önce hiç toplanmamış hisseler (tüm geçmiş), sonra
diğerlerinde yalnız yeni bitmiş çeyrek ve son kayıtlı çeyrek (düzeltme gelirse tazelenir).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path

from src.ayarlar import IST

ADRES = "https://www.isyatirim.com.tr/_layouts/15/IsYatirim.Website/Common/Data.aspx/"
BASLIK = {"User-Agent": "Mozilla/5.0", "Accept": "application/json, text/plain, */*"}
KLASOR = Path("bilanco")
ILK_YIL = 2009
SANAYI, BANKA = "XI_29", "UFRS"
ISCI = 4            # aynı anda en çok 4 istek (sunucuyu yormamak için)
SURE_DK = 100       # gece işi süre sınırı; kalan hisseler ertesi gece

# İş Yatırım kalem kodları. Sanayi: XI_29 tablosu; banka: UFRS tablosu.
KALEMLER = {
    SANAYI: {
        "toplam_varlik": "1BL", "donen_varlik": "1A", "nakit": "1AA", "kv_fin_yatirim": "1AB",
        "kv_yukumluluk": "2A", "kv_borc": "2AA", "uv_borc": "2BA", "ozkaynak": "2O",
        "sermaye": "2OA", "satis": "3C", "brut_kar": "3D", "faaliyet_kari": "3DF",
        "net_kar": "3Z", "amortisman": "4B", "isletme_nakit": "4C", "yatirim_harcamasi": "4CAI",
    },
    BANKA: {
        "toplam_varlik": "1Z", "ozkaynak": "2O", "sermaye": "2OA", "satis": "3CE",
        "net_kar": "3ZA",
    },
}
ZORUNLU = "toplam_varlik"   # bu kalem yoksa dönem açıklanmamış sayılır


# --- Dönemler -----------------------------------------------------------------------

def _donem(yil: int, ay: int) -> str:
    return f"{yil}/{ay}"


def _ayir(donem: str) -> tuple[int, int]:
    y, a = donem.split("/")
    return int(y), int(a)


def biten_donemler(bugun: date, ilk_yil: int = ILK_YIL) -> list[str]:
    """Bugüne kadar sonu gelmiş çeyrekler, yeniden eskiye (ör. 2025/3, 2024/12, ...)."""
    cikti = []
    for yil in range(bugun.year, ilk_yil - 1, -1):
        for ay in (12, 9, 6, 3):
            son_gun = 31 if ay in (3, 12) else 30
            if date(yil, ay, son_gun) < bugun:
                cikti.append(_donem(yil, ay))
    return cikti


# --- İndirme ------------------------------------------------------------------------

def _sayi(x):
    if x is None or x == "":
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def mali_tablo_indir(oturum, sembol: str, grup: str, donemler: list[str]) -> list[dict]:
    q = {"companyCode": sembol, "exchange": "TRY", "financialGroup": grup}
    for i, d in enumerate(donemler[:4], 1):
        q[f"year{i}"], q[f"period{i}"] = _ayir(d)
    r = oturum.get(ADRES + "MaliTablo", params=q, headers=BASLIK, timeout=60)
    r.raise_for_status()
    return r.json().get("value") or []


def kalemleri_ayikla(satirlar: list[dict], donemler: list[str], grup: str) -> dict[str, dict]:
    """İş Yatırım satırları → {dönem: {kalem: değer}}; açıklanmamış dönem atlanır."""
    kodlar = {s.get("itemCode"): s for s in satirlar}
    cikti = {}
    for i, d in enumerate(donemler[:4], 1):
        alanlar = {}
        for ad, kod in KALEMLER[grup].items():
            v = _sayi(kodlar.get(kod, {}).get(f"value{i}"))
            if v is not None:
                alanlar[ad] = v
        if grup == BANKA:
            if "net_kar" not in alanlar:          # eski banka tablolarında yalnız toplam
                v = _sayi(kodlar.get("3Z", {}).get(f"value{i}"))
                if v is not None:
                    alanlar["net_kar"] = v
            azinlik = _sayi(kodlar.get("2OVA", {}).get(f"value{i}")) or 0.0
            if "ozkaynak" in alanlar:
                alanlar["ozkaynak"] -= azinlik
        if alanlar.get(ZORUNLU):
            cikti[d] = alanlar
    return cikti


def fiyat_indir(oturum, sembol: str, baslangic: date, bitis: date) -> list[dict]:
    q = {"hisse": sembol, "startdate": baslangic.strftime("%d-%m-%Y"),
         "enddate": bitis.strftime("%d-%m-%Y")}
    r = oturum.get(ADRES + "HisseTekil", params=q, headers=BASLIK, timeout=60)
    r.raise_for_status()
    return r.json().get("value") or []


def fiyat_ozeti(satirlar: list[dict]) -> list[list]:
    """Günlük satırlar → [[tarih, düzeltilmiş kapanış, piyasa değeri], ...] ay sonları + son gün."""
    gunler = []
    for s in satirlar:
        try:
            t = datetime.strptime(s["HGDG_TARIH"], "%d-%m-%Y").date()
        except (KeyError, TypeError, ValueError):
            continue
        k = _sayi(s.get("HGDG_KAPANIS"))
        if k is None:
            continue
        gunler.append((t, k, _sayi(s.get("PD"))))
    gunler.sort()
    cikti = []
    for i, (t, k, pd_) in enumerate(gunler):
        son = i == len(gunler) - 1
        if son or (gunler[i + 1][0].year, gunler[i + 1][0].month) != (t.year, t.month):
            cikti.append([t.isoformat(), k, pd_])
    return cikti


# --- Bir hisse ------------------------------------------------------------------------

def hisse_topla(sembol: str, eski: dict | None, bugun: date, oturum, ilk_yil: int = ILK_YIL) -> dict:
    biten = biten_donemler(bugun, ilk_yil)
    kayit = dict(eski) if eski else {"sembol": sembol, "grup": None, "donemler": {}, "fiyat": []}
    kayit["donemler"] = dict(kayit.get("donemler") or {})

    if eski and eski.get("donemler"):
        son = max(eski["donemler"], key=_ayir)
        yeni = [d for d in biten if _ayir(d) > _ayir(son)]
        istenecek = [yeni[:3] + [son]] if yeni else []   # yeni çeyrekler + son kayıtlı (düzeltme)
        # Son 2 yıldaki boşluklar (servis o çeyreği geç doldurabiliyor) her gece yeniden denenir.
        ilk = min(eski["donemler"], key=_ayir)
        sinir = max((_ayir(son)[0] - 2, _ayir(son)[1]), _ayir(ilk))
        eksik = [d for d in biten if sinir < _ayir(d) < _ayir(son) and d not in kayit["donemler"]]
        if eksik:
            istenecek.append(eksik[:4])
    else:
        istenecek = [biten[i:i + 4] for i in range(0, len(biten), 4)]

    grup = kayit.get("grup")
    for parca in istenecek:
        if grup is None:
            for aday in (SANAYI, BANKA):
                satirlar = mali_tablo_indir(oturum, sembol, aday, parca)
                if satirlar:
                    grup = aday
                    break
            else:
                continue
        else:
            satirlar = mali_tablo_indir(oturum, sembol, grup, parca)
        kayit["donemler"].update(kalemleri_ayikla(satirlar, parca, grup))
    kayit["grup"] = grup

    kayit["fiyat"] = fiyat_ozeti(fiyat_indir(oturum, sembol, date(ilk_yil, 1, 1), bugun))
    kayit["guncelleme"] = bugun.isoformat()
    return kayit


# --- Dosyalar ------------------------------------------------------------------------

def oku(klasor: Path, sembol: str) -> dict | None:
    yol = Path(klasor) / f"{sembol}.json"
    if not yol.exists():
        return None
    return json.loads(yol.read_text(encoding="utf-8"))


def kaydet(klasor: Path, kayit: dict) -> None:
    klasor = Path(klasor)
    klasor.mkdir(parents=True, exist_ok=True)
    kayit = {**kayit, "donemler": dict(sorted(kayit.get("donemler", {}).items(),
                                              key=lambda x: _ayir(x[0])))}
    (klasor / f"{kayit['sembol']}.json").write_text(
        json.dumps(kayit, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def hepsini_oku(klasor: Path) -> dict[str, dict]:
    klasor = Path(klasor)
    if not klasor.exists():
        return {}
    return {y.stem: json.loads(y.read_text(encoding="utf-8")) for y in sorted(klasor.glob("*.json"))}


# --- Komut ------------------------------------------------------------------------

def main(argv=None, toplayici=hisse_topla, bugun: date | None = None, saat=time.monotonic) -> int:
    from src.komut import semboller_al
    ayrac = argparse.ArgumentParser(description="Bilanço toplayıcı (İş Yatırım)")
    ayrac.add_argument("semboller", nargs="*")
    ayrac.add_argument("--dosya", default="bist500.txt")
    ayrac.add_argument("--klasor", default=str(KLASOR))
    ayrac.add_argument("--isci", type=int, default=ISCI)
    ayrac.add_argument("--sure", type=float, default=SURE_DK, help="Dakika (0 = sınırsız)")
    args = ayrac.parse_args(argv)
    semboller = semboller_al(args.semboller, args.dosya, "python -m src.bilanco THYAO")
    if semboller is None:
        return 2
    semboller = [s.strip().upper().removesuffix(".IS") for s in semboller]
    klasor = Path(args.klasor)
    bugun = bugun or datetime.now(IST).date()
    eskiler = {s: oku(klasor, s) for s in semboller}
    # Hiç toplanmamışlar önce (tüm geçmiş), sonra en eski güncellenenler.
    sira = sorted(semboller, key=lambda s: (eskiler[s] is not None,
                                            (eskiler[s] or {}).get("guncelleme") or ""))
    bitis = saat() + args.sure * 60 if args.sure > 0 else None

    import requests
    oturum = requests.Session()
    sayac = {"tamam": 0, "hata": 0, "atlanan": 0}

    def tek(sembol):
        if bitis is not None and saat() > bitis:
            sayac["atlanan"] += 1
            return
        try:
            kayit = toplayici(sembol, eskiler[sembol], bugun, oturum)
            kaydet(klasor, kayit)
            sayac["tamam"] += 1
            print(f"✓ {sembol}: {len(kayit['donemler'])} dönem, {kayit.get('grup')}", flush=True)
        except Exception as hata:  # noqa: BLE001 - bir hisse tüm işi düşürmesin
            sayac["hata"] += 1
            print(f"✗ {sembol}: {hata}", file=sys.stderr, flush=True)

    with ThreadPoolExecutor(max(1, args.isci)) as havuz:
        list(havuz.map(tek, sira))
    print(f"  bilanço: {sayac['tamam']} hisse, {sayac['hata']} hata, "
          f"{sayac['atlanan']} süre dolduğu için sonraki geceye", flush=True)
    # Tek tük hata normaldir (işlem görmeyen / yeni hisse); hepsi hatalıysa iş kırmızı biter.
    return 1 if sayac["hata"] and not sayac["tamam"] else 0


if __name__ == "__main__":
    sys.exit(main())
