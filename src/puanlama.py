"""Kural tabanlı, açıklanabilir kısa ve uzun vade puanlaması.

Her kural puana + veya − katkı yapar ve bir gerekçe cümlesi üretir. Gösterge
hesaplanamıyorsa (yetersiz geçmiş) "yetersiz veri" gerekçesi yazılır, katkısı 0.
Dilde "AL" / "SAT" kullanılmaz; sonuç "Olumlu görünüm / Nötr / Olumsuz görünüm".
"""
import math
from dataclasses import dataclass, field

import pandas as pd

from src import gostergeler as g
from src import temel as temel_kurallari
from src.tahmin import ustalar
from src.ayarlar import (
    AGIRLIKLAR, ESIK_OLUMLU, ESIK_OLUMSUZ, GETIRI_ESIK, HACIM_KAT, RSI_ASIRI_ALIM,
    RSI_ASIRI_SATIM,
)


@dataclass
class Gerekce:
    vade: str      # "kisa" | "uzun"
    katki: int
    metin: str


@dataclass
class Sinyal:
    sembol: str
    kisa_puan: int
    kisa_gorunum: str
    uzun_puan: int
    uzun_gorunum: str
    gerekceler: list = field(default_factory=list)
    aralik_alt: float = math.nan
    aralik_ust: float = math.nan


def kirp(puan: float) -> int:
    return int(max(-100, min(100, round(puan))))


def gorunum(puan: float) -> str:
    if puan >= ESIK_OLUMLU:
        return "Olumlu görünüm"
    if puan <= ESIK_OLUMSUZ:
        return "Olumsuz görünüm"
    return "Nötr"


def _bos(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x)) or pd.isna(x)


def _yuzde(x: float) -> str:
    return f"%{x * 100:+.1f}".replace(".", ",")


def _fark(x: float) -> str:
    """'üstünde/altında' ile birlikte kullanılacak işaretsiz yüzde."""
    return f"%{abs(x) * 100:.1f}".replace(".", ",")


# --- Kısa vade ------------------------------------------------------------------

def kisa_vade_puanla(df: pd.DataFrame) -> tuple[int, list[Gerekce]]:
    a = AGIRLIKLAR["kisa"]
    t = g.bollinger(g.sma(g.macd(g.rsi(df)), 20))
    son = t.iloc[-1]
    k = son["kapanis"]
    G = []

    def ekle(katki, metin):
        G.append(Gerekce("kisa", int(katki), metin))

    # RSI
    if _bos(son["rsi14"]):
        ekle(0, "RSI: yetersiz veri (en az 15 gün gerekir).")
    elif son["rsi14"] < RSI_ASIRI_SATIM:
        ekle(a["rsi"], f"RSI {son['rsi14']:.0f}: aşırı satım bölgesinde, tepki yükselişi olası.")
    elif son["rsi14"] > RSI_ASIRI_ALIM:
        ekle(-a["rsi"], f"RSI {son['rsi14']:.0f}: aşırı alım bölgesinde, geri çekilme olası.")
    else:
        ekle(0, f"RSI {son['rsi14']:.0f}: nötr bölgede.")

    # MACD
    fark = (t["macd"] - t["macd_sinyal"]).iloc[-4:]
    if fark.isna().any():
        ekle(0, "MACD: yetersiz veri (en az 37 gün gerekir).")
    else:
        isaret = (fark > 0).astype(int).diff().iloc[1:]
        if (isaret == 1).any():
            ekle(a["macd"], "MACD son 3 günde sinyal çizgisini yukarı kesti.")
        elif (isaret == -1).any():
            ekle(-a["macd"], "MACD son 3 günde sinyal çizgisini aşağı kesti.")
        elif fark.iloc[-1] > 0:
            ekle(a["macd"] // 2, "MACD sinyal çizgisinin üstünde.")
        else:
            ekle(-(a["macd"] // 2), "MACD sinyal çizgisinin altında.")

    # SMA20
    if _bos(son["sma20"]):
        ekle(0, "20 günlük ortalama: yetersiz veri.")
    elif k > son["sma20"]:
        ekle(a["sma20"], f"Fiyat 20 günlük ortalamanın {_fark(k / son['sma20'] - 1)} üstünde.")
    else:
        ekle(-a["sma20"], f"Fiyat 20 günlük ortalamanın {_fark(k / son['sma20'] - 1)} altında.")

    # Bollinger
    bant = son["bb_ust"] - son["bb_alt"]
    if _bos(bant):
        ekle(0, "Bollinger bandı: yetersiz veri.")
    elif bant <= 0:
        ekle(0, "Bollinger bandı: fiyat hareketsiz.")
    else:
        konum = (k - son["bb_alt"]) / bant
        if konum <= 0.1:
            ekle(a["bollinger"], "Fiyat Bollinger alt bandına yakın.")
        elif konum >= 0.9:
            ekle(-a["bollinger"], "Fiyat Bollinger üst bandına yakın.")
        else:
            ekle(0, "Fiyat Bollinger bandının ortasında.")

    # Hacim
    ort = df["hacim"].rolling(20, min_periods=20).mean().iloc[-1]
    if _bos(ort) or len(df) < 21:
        ekle(0, "Hacim: yetersiz veri.")
    elif ort > 0 and df["hacim"].iloc[-1] >= HACIM_KAT * ort:
        yon = 1 if k >= df["kapanis"].iloc[-2] else -1
        kat = df["hacim"].iloc[-1] / ort
        ekle(yon * a["hacim"],
             f"Hacim 20 günlük ortalamanın {kat:.1f} katı; günün "
             f"{'yükselişini' if yon > 0 else 'düşüşünü'} destekliyor.")
    else:
        ekle(0, "Hacim olağan seviyede.")

    _usta_kurallari(df, a, ekle)
    return kirp(sum(x.katki for x in G)), G


def _sayi(x: float, basamak: int = 1) -> str:
    return f"{x:.{basamak}f}".replace(".", ",")


def _usta_kurallari(df: pd.DataFrame, a: dict, ekle) -> None:
    """Büyük yatırımcıların BIST 500 backtest'inde işe yarayan kuralları (src/tahmin/ustalar.py)."""
    df = df.iloc[-300:]  # kuralların en uzunu 1 yıl + 1 gün ister; geri kalan sonucu değiştirmez
    k = float(df["kapanis"].iloc[-1])
    o = ustalar.OLCULEN["zirve_kirilimi"]
    if len(df) < ustalar.YIL + 1:
        ekle(0, "O'Neil 52 haftalık zirve kırılımı: yetersiz veri (en az 1 yıl gerekir).")
    elif ustalar.zirve_kirilimi(df).iloc[-1]:
        z = ustalar.ZARAR_KES_OLCUM
        ekle(a["oneil_zirve"],
             f"O'Neil: bugün 52 haftalık zirve yüksek hacimle kırıldı. BIST 500'de ({ustalar.DONEM}) bu "
             f"sinyalden sonraki 20 iş gününde hisseler ortalama hisseden %{_sayi(o['fazla'])} fazla "
             f"getirdi (aşırı uçlar kırpılınca %{_sayi(o['kirpik'])}); ancak sinyallerin yalnız "
             f"%{_sayi(o['isabet'], 0)}'ü ortalamayı geçti, kazanç az sayıda büyük yükselişten geliyor. "
             f"Zarar kes: %{ustalar.ZARAR_KES * 100:.0f} ({_sayi(k * (1 - ustalar.ZARAR_KES), 2)} TL) "
             f"geçmişte en kötü %5'lik kaybı %{_sayi(z['kotu5_yok'], 0)} yerine %{_sayi(z['kotu5'], 0)} "
             f"ile sınırladı.")
    else:
        ekle(0, "O'Neil 52 haftalık zirve kırılımı: bugün yok.")

    o = ustalar.OLCULEN["trend_sablonu"]
    if len(df) < 221:
        ekle(0, "Minervini trend şablonu: yetersiz veri (en az 221 gün gerekir).")
    elif ustalar.trend_sablonu(df).iloc[-1]:
        ekle(a["minervini"],
             f"Minervini trend şablonu sağlanıyor (fiyat 50/150/200 günlük ortalamaların üstünde, "
             f"zirveye yakın). BIST 500'de ({ustalar.DONEM}) sonraki 5 iş gününde ortalama hisseden "
             f"%{_sayi(o['fazla'], 2)} fazla getiri: küçük ama iki ayrı dönemde de tutarlı.")
    else:
        ekle(0, "Minervini trend şablonu: sağlanmıyor.")

    # İşe yaramayan kurallar: yalnız bilgi (sinyal var/yok + ölçülen geçmiş sonucu).
    sinyaller = {"darvas": ustalar.darvas_kirilimi, "kanal_20": lambda d: ustalar.kanal_kirilimi(d, 20),
                 "kanal_55": lambda d: ustalar.kanal_kirilimi(d, 55), "weinstein": ustalar.weinstein_2_evre}
    for anahtar, fonk in sinyaller.items():
        b = ustalar.OLCULEN_BILGI[anahtar]
        durum = "bugün var" if fonk(df).iloc[-1] else "bugün yok"
        ekle(0, f"{b['ad']}: {durum}. {_bilgi_notu(b)}")
    b = ustalar.OLCULEN_BILGI["goreli_guc"]
    gg = ustalar.goreli_guc_puani(df).iloc[-1]
    deger = ("yetersiz veri (1 yıl gerekir)" if _bos(gg)
             else f"IBD değeri {_yuzde(gg)} (son çeyrek iki kat ağırlıklı 12 aylık getiri)")
    ekle(0, f"{b['ad']}: {deger}. {_bilgi_notu(b)}")


def _bilgi_notu(b: dict) -> str:
    return (f"Bilgi, puana katılmaz: BIST 500'de ({ustalar.DONEM}) sinyalden sonraki 20 iş gününde "
            f"ortalama hisseden %{_sayi(b['fazla'], 2)} fazla (uçlar kırpılınca "
            f"%{_sayi(b['kirpik'], 2)}); {b['neden']}.")


# --- Uzun vade ------------------------------------------------------------------

def uzun_vade_puanla(df: pd.DataFrame, temel: dict | None) -> tuple[int, list[Gerekce]]:
    a = AGIRLIKLAR["uzun"]
    t = g.sma(g.sma(df, 50), 200)
    son = t.iloc[-1]
    k = son["kapanis"]
    G = []

    def ekle(katki, metin):
        G.append(Gerekce("uzun", int(katki), metin))

    if _bos(son["sma50"]) or _bos(son["sma200"]):
        ekle(0, "50/200 günlük ortalama karşılaştırması: yetersiz veri (en az 200 gün gerekir).")
    elif son["sma50"] > son["sma200"]:
        ekle(a["sma50_200"], "50 günlük ortalama 200 günlüğün üstünde (yükseliş eğilimi).")
    else:
        ekle(-a["sma50_200"], "50 günlük ortalama 200 günlüğün altında (düşüş eğilimi).")

    if _bos(son["sma200"]):
        ekle(0, "Fiyatın 200 günlük ortalamaya göre konumu: yetersiz veri.")
    elif k > son["sma200"]:
        ekle(a["sma200"], f"Fiyat 200 günlük ortalamanın {_fark(k / son['sma200'] - 1)} üstünde.")
    else:
        ekle(-a["sma200"], f"Fiyat 200 günlük ortalamanın {_fark(k / son['sma200'] - 1)} altında.")

    for gun, anahtar, ad in ((126, "getiri_6a", "6 aylık"), (252, "getiri_12a", "12 aylık")):
        if len(df) <= gun:
            ekle(0, f"{ad} getiri: yetersiz veri.")
            continue
        r = k / df["kapanis"].iloc[-1 - gun] - 1
        if r > GETIRI_ESIK:
            ekle(a[anahtar], f"{ad} getiri {_yuzde(r)}.")
        elif r < -GETIRI_ESIK:
            ekle(-a[anahtar], f"{ad} getiri {_yuzde(r)}.")
        else:
            ekle(0, f"{ad} getiri {_yuzde(r)} (belirgin değil).")

    zirve = df["en_yuksek"].iloc[-252:].max()
    uzaklik = k / zirve - 1
    if uzaklik >= -0.05:
        ekle(a["zirve"], f"52 haftalık zirveye yakın ({_yuzde(uzaklik)}).")
    elif uzaklik <= -0.30:
        ekle(-a["zirve"], f"52 haftalık zirvenin çok altında ({_yuzde(uzaklik)}).")
    else:
        ekle(0, f"52 haftalık zirveye uzaklık {_yuzde(uzaklik)}.")

    _temel_bilgisi(temel, ekle)

    return kirp(sum(x.katki for x in G)), G


KISA_ADLAR = {
    "graham": "Graham", "graham_savunmaci": "Graham savunmacı", "buffett": "Buffett",
    "lynch": "Lynch (PEG)", "piotroski": "Piotroski", "greenblatt": "Greenblatt",
    "ucuz_fk": "en düşük F/K %20", "ucuz_pddd": "en düşük PD/DD %20", "dusuk_borc": "düşük borç",
    "kar_buyume": "reel kâr büyümesi > %20", "zararda": "zarar ediyor",
}


def _temel_bilgisi(temel: dict | None, ekle) -> None:
    """Bilanço oranları ve değer kuralları (src/temel.py). Yalnız BIST backtest'inde tutan kural
    puana girer (src/temel.py: OLCULEN_TEMEL); şu an hiçbiri tutmadı, hepsi bilgi."""
    if not temel or not temel.get("oranlar"):
        ekle(0, "Bilanço verisi yok (bu hisse için mali tablo toplanamadı). Graham, Buffett, Lynch "
                "kuralları hesaplanamadı.")
        return
    o, k = temel["oranlar"], temel.get("kurallar") or {}
    parca = []
    if not _bos(o.get("fk")):
        parca.append(f"F/K {_sayi(o['fk'])}")
    elif o.get("zarar"):
        parca.append("F/K yok (şirket son 12 ayda zararda)")
    if not _bos(o.get("pddd")):
        parca.append(f"PD/DD {_sayi(o['pddd'], 2)}")
    if not _bos(o.get("roe_reel")):
        parca.append(f"reel özsermaye kârlılığı %{_sayi(o['roe_reel'] * 100)}")
    if not _bos(o.get("nb_favok")):
        parca.append(f"net borç/FAVÖK {_sayi(o['nb_favok'])}")
    ekle(0, f"Bilanço ({temel.get('donem')}): " + (", ".join(parca) or "oran hesaplanamadı") + ".")

    a = AGIRLIKLAR["uzun"]
    sagliyor, saglamiyor, bilinmiyor = [], [], []
    for ad, kisa in KISA_ADLAR.items():
        durum = k.get(ad)
        olcum = temel_kurallari.OLCULEN_TEMEL.get(ad, {})
        agirlik = a.get(f"temel_{ad}", 0)
        tutan = olcum.get("sonuc") in ("işe yarıyor", "olumsuz işaret") and agirlik
        if tutan and durum is not True:
            ekle(0, f"{temel_kurallari.KURAL_BASLIKLARI[ad]}: "
                    f"{'sağlamıyor' if durum is False else 'hesaplanamadı'}.")
            continue
        if tutan:
            isaret = 1 if olcum["sonuc"] == "işe yarıyor" else -1
            ekle(isaret * agirlik,
                 f"{temel_kurallari.KURAL_BASLIKLARI[ad]}: sağlıyor. BIST 500'de "
                 f"({temel_kurallari.TEMEL_DONEM}) sonraki {temel_kurallari.TEMEL_UFUK_AY} ayda "
                 f"ortalamaya göre %{_sayi(olcum['fazla'])} fark.")
            continue
        (sagliyor if durum is True else saglamiyor if durum is False else bilinmiyor).append(kisa)
    metin = []
    if sagliyor:
        metin.append("sağlıyor: " + ", ".join(sagliyor))
    if saglamiyor:
        metin.append("sağlamıyor: " + ", ".join(saglamiyor))
    if bilinmiyor:
        metin.append("hesaplanamadı: " + ", ".join(bilinmiyor))
    if metin:
        ekle(0, "Değer kuralları " + "; ".join(metin) + ". Bilgi, puana katılmaz: BIST 500'ün "
                f"{temel_kurallari.TEMEL_DONEM} geçmişinde bu kurallar şans eseri olabilecek "
                "düzeyin üstünde fazla getiri sağlamadı (ayrıntı: Bilanço ve temel analiz).")


# --- Aralık ve sinyal -----------------------------------------------------------

def beklenen_aralik(df: pd.DataFrame, gun: int = 5) -> tuple[float, float]:
    """Son kapanış ± ATR14 × √gun."""
    atr = g.atr(df, 14)["atr14"].iloc[-1]
    k = float(df["kapanis"].iloc[-1])
    if _bos(atr):
        return math.nan, math.nan
    yayilim = float(atr) * math.sqrt(gun)
    return k - yayilim, k + yayilim


def hisse_sinyali(sembol: str, df: pd.DataFrame, temel: dict | None) -> Sinyal:
    kp, kg = kisa_vade_puanla(df)
    up, ug = uzun_vade_puanla(df, temel)
    alt, ust = beklenen_aralik(df, 5)
    return Sinyal(sembol, kp, gorunum(kp), up, gorunum(up), kg + ug, alt, ust)
