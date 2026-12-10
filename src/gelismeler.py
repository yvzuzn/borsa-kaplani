"""Şirketlerin son önemli gelişmeleri: haber başlıkları, kaynak ve olumlu/olumsuz etiketi.

Kaynak: Google Haberler'in herkese açık, ücretsiz RSS arama akışı (anahtar gerekmez).
Akıştan yalnız BİLİNEN finans/haber yayınlarının (GUVENILIR_KAYNAKLAR) haberleri alınır;
bilinmeyen siteler hiç gösterilmez. Her haberin yayın adı ve bağlantısı JSON'a yazılır.
KAP neden değil: kap.org.tr hisse başına sorgu istiyor ve 5 hissede bile 429 döndü
(BIST 500 için olmaz); KAP bildirimleri bu yayınlarda zaten haber olarak çıkıyor.

Olumlu/olumsuz etiketi başlıktaki açık anahtar kelimelerden gelir (hangi kelime
olduğu da yazılır). Dil modeli değildir; gerçek başlıklarda doğruluğu ve haberin
fiyata etkisi ölçülmedi. Ekranda bu sade bir notla yazılır (Yavuz: "güvenme" uyarısı yok).

Kullanım (proje klasöründen, internet gerekir):
    python -m src.gelismeler THYAO ASELS
    python -m src.gelismeler --dosya bist500.txt
"""
import argparse
import csv
import re
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote_plus, urlparse

from src.ayarlar import CIKTI_KLASORU, IST, UYARI

KOK = Path(__file__).resolve().parents[1]
ADLAR_DOSYASI = KOK / "web" / "src" / "hisse_adlari.js"
EVREN_DOSYASI = KOK / "bist500.txt"
DOGRULAMA_DOSYASI = KOK / "tests" / "veri" / "duygu_etiketli.csv"

GUN = 30            # bu kadar günlük haber
EN_FAZLA_ONEMLI = 6
EN_FAZLA_DIGER = 4
ES_ZAMANLI = 4      # aynı anda en fazla bu kadar istek
ISTEK_ARASI_SN = 1.0
HATA_PAYI = 0.2    # hisselerin bundan fazlası alınamazsa adım hatalı sayılır

# Alan adı → ekranda görünen ad. Yalnız bilinen, künyesi olan yayınlar.
GUVENILIR_KAYNAKLAR = {
    "kap.org.tr": "KAP",
    "aa.com.tr": "Anadolu Ajansı",
    "reuters.com": "Reuters",
    "bloomberght.com": "Bloomberg HT",
    "dunya.com": "Dünya",
    "ekonomim.com": "Ekonomim",
    "bigpara.hurriyet.com.tr": "Bigpara (Hürriyet)",
    "hurriyet.com.tr": "Hürriyet",
    "milliyet.com.tr": "Milliyet",
    "sabah.com.tr": "Sabah",
    "haberturk.com": "Habertürk",
    "ntv.com.tr": "NTV",
    "cnnturk.com": "CNN Türk",
    "trthaber.com": "TRT Haber",
    "sozcu.com.tr": "Sözcü",
    "cumhuriyet.com.tr": "Cumhuriyet",
    "borsagundem.com.tr": "Borsa Gündem",
    "paratic.com": "Paratic",
    "foreks.com": "Foreks",
    "tr.investing.com": "Investing.com Türkiye",
    "ekonomist.com.tr": "Ekonomist",
    "fortuneturkey.com": "Fortune Türkiye",
    "forbes.com.tr": "Forbes Türkiye",
    "paraanaliz.com": "Para Analiz",
    "matriksdata.com": "Matriks",
    "finans.mynet.com": "Mynet Finans",
}

# Bilinen kısa adlar (başlıklarda şirket adı yerine geçer).
EK_ADLAR = {"THYAO": ["THY"], "PGSUS": ["Pegasus"], "EREGL": ["Erdemir"], "KRDMD": ["Kardemir"]}

# Şirket gelişmesi olmayan, piyasa akışı haberleri (aracı kurum alım-satımları, listeler).
GURULTU = ("özel emir", "aracı kurum", "bofa", "hsbc", "citi", "net alım", "net satış",
           "en çok alı", "en çok sat", "en fazla alım", "en fazla satış", "para girişi",
           "para çıkışı", "takas", "yabancı payı", "alım-satım", "alım satım", "lik satış",
           "lik alım", "hisse karnesi", "en çok kazandıran", "en çok kaybettiren")

# (gösterilen ad, kalıp). Kalıplar küçük harfe çevrilmiş başlıkta aranır.
OLUMLU = [
    ("rekor", r"\brekor"),
    ("arttı", r"\b(art(tı|ış|ırdı|ırıyor)|yüksel(di|diğini|tti))"),
    ("büyüdü", r"\bbüyü(dü|me kaydetti)"),
    ("sözleşme imzaladı", r"sözleşme(si)? imzala"),
    ("anlaşma", r"anlaşma(sı)? (imzala|yap)|\banlaştı"),
    ("yeni iş ilişkisi", r"yeni iş ilişkisi"),
    ("ihale kazandı", r"ihale(yi|si)? kazan"),
    ("sipariş", r"sipariş(i)? (aldı|al|kazan)|\bsipariş"),
    ("temettü", r"temettü|kâr payı|kar payı"),
    ("pay geri alımı", r"geri alım"),
    ("bedelsiz", r"\bbedelsiz"),
    ("kâra geçti", r"kâra geçti|kara geçti"),
    ("al tavsiyesi", r"['\"]?al['\"]? (tavsiye|öneri)|endeksin üzerinde getiri"),
    ("hedef fiyat artırımı", r"hedef fiyat\w* (yükselt|artır)"),
    ("not artırımı", r"not(unu|u)? (yükselt|artır)"),
]
OLUMSUZ = [
    ("zarar", r"\bzarar"),
    ("azaldı", r"\bazal(dı|ış|ttı)"),
    ("düştü", r"\bdüş(tü|üş|ürdü)|\bgerile(di|me)"),
    ("ceza", r"\bceza"),
    ("dava", r"\bdava\b|dava aç"),
    ("soruşturma", r"soruşturma"),
    ("iflas", r"iflas"),
    ("konkordato", r"konkordato"),
    ("grev", r"\bgrev"),
    ("kaza", r"\bkaza\b|\bkazası"),
    ("yangın", r"\byangın"),
    ("iptal", r"\biptal"),
    ("haciz", r"\bhaciz"),
    ("tedbir", r"tedbir|işlem yasağı|brüt takas"),
    ("bedelli sermaye artırımı", r"\bbedelli"),
    ("sat tavsiyesi", r"['\"]?sat['\"]? (tavsiye|öneri)|endeksin altında getiri"),
    ("hedef fiyat indirimi", r"hedef fiyat\w* (düşür|indir)"),
    ("not indirimi", r"not(unu|u)? (düşür|indir)"),
]

NOT = ("Haberler Google Haberler akışından, yalnız listedeki bilinen yayınlardan alınır; "
       "başlığa dokununca haberin kendi sitesi açılır. Olumlu/olumsuz etiketi başlıktaki "
       "anahtar kelimeden otomatik verilir, yanılabilir; haberin fiyata etkisi ölçülmedi.")


class AkisHatasi(Exception):
    pass


@dataclass(frozen=True)
class Haber:
    baslik: str
    kaynak_adresi: str | None
    zaman: datetime
    baglanti: str


def kucuk(metin: str) -> str:
    """Türkçe küçük harf; kesme işaretleri tek biçime."""
    return (metin.replace("I", "ı").replace("İ", "i").lower()
            .replace("’", "'").replace("‘", "'").replace("`", "'"))


# --- Akış -------------------------------------------------------------------

def akis_ayristir(xml_metni: str) -> list[Haber]:
    try:
        kok = ET.fromstring(xml_metni)
    except ET.ParseError:
        return []
    haberler = []
    for oge in kok.iter("item"):
        baslik = (oge.findtext("title") or "").strip()
        kaynak = oge.find("source")
        kaynak_ad = (kaynak.text or "").strip() if kaynak is not None else ""
        if kaynak_ad and baslik.endswith(f" - {kaynak_ad}"):
            baslik = baslik[: -len(kaynak_ad) - 3].strip()
        try:
            zaman = parsedate_to_datetime(oge.findtext("pubDate") or "").astimezone(IST)
        except (TypeError, ValueError):
            continue
        if not baslik:
            continue
        haberler.append(Haber(baslik, kaynak.get("url") if kaynak is not None else None,
                              zaman, (oge.findtext("link") or "").strip()))
    return haberler


def kaynak_adi(adres: str | None) -> str | None:
    if not adres:
        return None
    alan = (urlparse(adres).hostname or "").lower().removeprefix("www.")
    for kok_alan, ad in GUVENILIR_KAYNAKLAR.items():
        if alan == kok_alan or alan.endswith("." + kok_alan):
            return ad
    return None


def sorgu_adresi(adlar: list[str]) -> str:
    q = " OR ".join(f'"{a}"' for a in adlar) + f" when:{GUN}d"
    return f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=tr&gl=TR&ceid=TR:tr"


# --- Şirket eşleşmesi ------------------------------------------------------------

def takma_adlar(sembol: str, ad: str | None) -> list[str]:
    adlar = [sembol]
    if ad:
        ana = ad.split("(")[0].strip()
        adlar.append(ana)
        kelimeler = ana.split()
        if len(kelimeler) > 2:
            adlar.append(" ".join(kelimeler[:2]))
        adlar += [p.strip() for p in re.findall(r"\(([^)]+)\)", ad)]
    adlar += EK_ADLAR.get(sembol, [])
    return list(dict.fromkeys(a for a in adlar if a))


def _geciyor(ad: str, baslik: str) -> bool:
    if ad.isupper():  # sembol ve kısaltma: büyük harfle ve kelime olarak (THY'nin olur, THYMUS olmaz)
        return re.search(rf"(?<![A-Za-zÇĞİÖŞÜçğıöşü]){re.escape(ad)}(?![A-ZÇĞİÖŞÜa-zçğıöşü])",
                         baslik) is not None
    return re.search(rf"(?<!\w){re.escape(kucuk(ad))}", kucuk(baslik)) is not None


def sirkete_ozgu(baslik: str, adlar: list[str], evren: set[str]) -> bool:
    """Başlık şirketi anıyor mu ve bir liste/piyasa akışı haberi değil mi?"""
    if not any(_geciyor(a, baslik) for a in adlar):
        return False
    k = kucuk(baslik)
    if any(s in k for s in GURULTU):
        return False
    anilan = {s for s in re.findall(r"\b[A-ZÇĞİÖŞÜ0-9]{4,6}\b", baslik) if s in evren}
    return len(anilan) <= 2


# --- Etiket -------------------------------------------------------------------

def etiketle(baslik: str) -> dict:
    k = kucuk(baslik)
    olumlu = [ad for ad, kalip in OLUMLU if re.search(kalip, k)]
    olumsuz = [ad for ad, kalip in OLUMSUZ if re.search(kalip, k)]
    if olumlu and olumsuz:
        return {"ton": "karisik", "neden": olumlu + olumsuz}
    if olumlu:
        return {"ton": "olumlu", "neden": olumlu}
    if olumsuz:
        return {"ton": "olumsuz", "neden": olumsuz}
    return {"ton": "notr", "neden": []}


def kural_dogrulamasi(csv_yolu=DOGRULAMA_DOSYASI) -> dict:
    """Etiketleyiciyi elle etiketlenmiş örnek metinlerde sayar (etiket 1/0/-1)."""
    dogru = yanlis = etiketsiz = 0
    with open(csv_yolu, encoding="utf-8") as f:
        for satir in csv.DictReader(f):
            beklenen = {"1": "olumlu", "-1": "olumsuz", "0": "notr"}[satir["etiket"].strip()]
            ton = etiketle(satir["metin"])["ton"]
            if ton in ("notr", "karisik") and beklenen != "notr":
                etiketsiz += 1
            elif ton == beklenen or (ton == "karisik" and beklenen == "notr"):
                dogru += 1
            else:
                yanlis += 1
    ornek = dogru + yanlis + etiketsiz
    return {
        "ornek": ornek, "dogru": dogru, "yanlis": yanlis, "etiketsiz": etiketsiz,
        "guvenilir": False,
        "neden": (f"Elle etiketlenmiş {ornek} örnek şirket açıklamasında {dogru} doğru, {yanlis} "
                  f"yanlış, {etiketsiz} etiketsiz (örnekler yazılı bildirim metni); etiket "
                  "gerçek haber başlıklarında ölçülmedi."),
    }


# --- JSON ---------------------------------------------------------------------

def _anahtar(baslik: str) -> str:
    return re.sub(r"\W+", " ", kucuk(baslik)).strip()


def gelisme_verisi(sembol, haberler, bugun: date, adlar, evren, dogrulama) -> dict:
    sinir = bugun - timedelta(days=GUN)
    gorulen = set()
    onemli, diger = [], []
    for h in sorted(haberler, key=lambda h: h.zaman, reverse=True):
        kaynak = kaynak_adi(h.kaynak_adresi)
        if (not kaynak or not (sinir < h.zaman.date() <= bugun)
                or not sirkete_ozgu(h.baslik, adlar, evren)):
            continue
        anahtar = _anahtar(h.baslik)
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        e = etiketle(h.baslik)
        kayit = {"baslik": h.baslik, "zaman": h.zaman.isoformat(timespec="minutes"),
                 "kaynak": kaynak, "kaynak_adresi": h.kaynak_adresi, "baglanti": h.baglanti, **e}
        (onemli if e["ton"] in ("olumlu", "olumsuz") else diger).append(kayit)
    return {
        "sembol": sembol,
        "tarih": bugun.isoformat(),
        "gun": GUN,
        "kaynak": "Google Haberler akışı (yalnız bilinen finans ve haber yayınları)",
        "onemli": onemli[:EN_FAZLA_ONEMLI],
        "diger": diger[:EN_FAZLA_DIGER],
        "dogrulama": dogrulama,
        "not": NOT,
        "uyari": UYARI,
    }


# --- Ağ ve komut ---------------------------------------------------------------

def hisse_adlarini_oku(yol=ADLAR_DOSYASI) -> dict[str, str]:
    """web/src/hisse_adlari.js içindeki `KOD: "Ad"` çiftleri (tek kaynak, iki yerde liste yok)."""
    try:
        metin = Path(yol).read_text(encoding="utf-8")
    except OSError:
        return {}
    return dict(re.findall(r'\b([A-Z0-9]{3,6}):\s*"([^"]+)"', metin))


def akis_getir(adres: str) -> str:
    import requests

    try:
        r = requests.get(adres, timeout=20, headers={"User-Agent": "BorsaKaplani/0.1 (kisisel kullanim)"})
    except requests.RequestException as e:
        raise AkisHatasi(f"haber akışına ulaşılamadı: {e}") from e
    if r.status_code != 200:
        raise AkisHatasi(f"haber akışı {r.status_code} döndü")
    return r.text


def _evren_oku(yol) -> set[str]:
    from src.disa_aktar import sembol_dosyasi_oku
    try:
        return set(sembol_dosyasi_oku(yol))
    except FileNotFoundError:
        return set()


def main(argv=None, getirici=None, bekle=None) -> int:
    from src.disa_aktar import IZLENECEKLER_DOSYASI, _json_yaz, _soneksiz
    from src.komut import semboller_al

    ayrac = argparse.ArgumentParser(description="Şirketlerin son önemli gelişmelerini toplar.")
    ayrac.add_argument("semboller", nargs="*")
    ayrac.add_argument("--klasor", default=str(CIKTI_KLASORU))
    ayrac.add_argument("--dosya", default=str(IZLENECEKLER_DOSYASI))
    ayrac.add_argument("--evren", default=str(EVREN_DOSYASI),
                       help="Başlıkta kaç hisse anıldığını saymak için hisse listesi")
    ayrac.add_argument("--bugun", type=date.fromisoformat, default=None)
    args = ayrac.parse_args(argv)
    bugun = args.bugun or datetime.now(IST).date()
    semboller = semboller_al(args.semboller, args.dosya, "python -m src.gelismeler THYAO")
    if semboller is None:
        return 2
    getirici = getirici or akis_getir
    bekle = bekle or (lambda: time.sleep(ISTEK_ARASI_SN))
    isimler = hisse_adlarini_oku()
    evren = _evren_oku(args.evren) | {_soneksiz(s) for s in semboller}
    dogrulama = kural_dogrulamasi()

    def isle(girdi):
        sembol = _soneksiz(girdi)
        adlar = takma_adlar(sembol, isimler.get(sembol))
        adres = sorgu_adresi(adlar)
        for deneme in range(2):  # geçici hata (429/503) için bir kez daha
            bekle()
            try:
                xml = getirici(adres)
                break
            except AkisHatasi:
                if deneme:
                    raise
                bekle()
        veri = gelisme_verisi(sembol, akis_ayristir(xml), bugun, adlar, evren, dogrulama)
        _json_yaz(Path(args.klasor) / "gelisme" / f"{sembol}.json", veri)
        return f"{sembol}: {len(veri['onemli'])} önemli, {len(veri['diger'])} diğer haber"

    def guvenli(girdi):
        try:
            return True, isle(girdi)
        except Exception as hata:  # noqa: BLE001 - bir hisse diğerlerini durdurmasın
            return False, f"{girdi}: {hata}"

    hatali = 0
    with ThreadPoolExecutor(max_workers=ES_ZAMANLI) as havuz:
        for basarili, mesaj in havuz.map(guvenli, semboller):
            if basarili:
                print(f"✓ {mesaj}")
            else:
                hatali += 1
                print(f"✗ {mesaj}", file=sys.stderr)
    # Tek tük geçici akış hatası işi kırmızı yapmasın; o hissenin eski dosyası sitede kalır.
    return 1 if hatali > HATA_PAYI * len(semboller) else 0


if __name__ == "__main__":
    sys.exit(main())
