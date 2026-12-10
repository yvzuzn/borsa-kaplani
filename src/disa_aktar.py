"""Hisse ekranı için JSON üretimi.

Fiyatlar `src.veri.gunluk_veri_getir`, göstergeler `src.gostergeler` ile
hesaplanır; burada yalnızca birleştirilip web uygulamasının okuyacağı
`<klasor>/hisse/<SEMBOL>.json` ve `<klasor>/liste.json` dosyalarına yazılır.

Ayrıca `<klasor>/ozet.json` her hissenin son özetini tutar (izleme listesi
tablosu bunu okur; büyük hisse dosyalarını tek tek indirmez).

Kullanım (proje klasöründen, internet gerekir):
    python -m src.disa_aktar THYAO ASELS GARAN
    python -m src.disa_aktar              # semboller izlenecekler.txt'den
"""
import argparse
import json
import os
import sys
from pathlib import Path

import pandas as pd

from src import gostergeler as g
from src.ayarlar import CIKTI_KLASORU
from src.komut import semboller_al, toplu_calistir
from src.veri import KOLONLAR, BosVeriHatasi, gunluk_veri_getir, sembol_normallestir

GOSTERGE_KOLONLARI = [
    "sma20", "sma50", "sma200",
    "bb_ust", "bb_orta", "bb_alt",
    "rsi14", "macd", "macd_sinyal", "macd_hist",
]
ONDALIK = 4
IZLENECEKLER_DOSYASI = Path("izlenecekler.txt")


def _soneksiz(sembol: str) -> str:
    return sembol_normallestir(sembol).removesuffix(".IS")


def _sayi(deger):
    """NaN → None, diğerleri yuvarlanmış float."""
    if deger is None or pd.isna(deger):
        return None
    return round(float(deger), ONDALIK)


def _gostergeleri_ekle(df: pd.DataFrame) -> pd.DataFrame:
    df = g.sma(df, 20)
    df = g.sma(df, 50)
    df = g.sma(df, 200)
    df = g.bollinger(df, 20, 2)
    df = g.rsi_sinyali(df, 14)
    return g.macd(df, 12, 26, 9)


TAHMIN_ALANLARI = ("beklenen",)  # ozet.json'a src.tahmin_aktar yazar


def _ertesi_gun_ozeti(df: pd.DataFrame):
    """İzleme listesi için kısa ertesi gün özeti (yeterli veri yoksa None)."""
    from src.tahmin.ertesi_gun import ertesi_gun_araligi

    a = ertesi_gun_araligi(df)
    if a is None:
        return None
    return {"tarih": a["tarih"], "alt_yuzde": _sayi(a["alt_yuzde"]),
            "ust_yuzde": _sayi(a["ust_yuzde"]), "isabet": _sayi(a["isabet"]),
            "gun_sayisi": a["gun_sayisi"], "guvenilir": a["guvenilir"]}


# BIST pay piyasasında günlük fiyat sınırı ±%10; bunu aşan kapanış değişimi Yahoo'nun
# düzeltmediği bölünme/bedelsiz işaretidir ve getiri/tahmin hesaplarını bozar.
FIYAT_SINIRI_YUZDE = 10.5  # kuruş yuvarlaması payı
SICRAMA_KONTROL_GUN = 500  # yaklaşık son 2 yıl (eski yıllarda sınır farklı olabilir)


def supheli_sicramalar(df: pd.DataFrame, esik: float = FIYAT_SINIRI_YUZDE,
                       gun: int = SICRAMA_KONTROL_GUN) -> list[dict]:
    """Son `gun` işlem gününde |günlük değişim| > esik olan günler."""
    degisim = df["kapanis"].astype(float).pct_change().iloc[-gun:] * 100
    return [{"tarih": pd.Timestamp(t).date().isoformat(), "degisim_yuzde": _sayi(d)}
            for t, d in degisim.items() if not pd.isna(d) and abs(d) > esik]


def sicrama_sonrasi(df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    """Şüpheli sıçrama varsa veriyi son sıçrama gününden itibaren keser (Yavuz, 2026-12-09:
    düzeltme oranını tahmin etmek uydurma sayı olur; sıçrama sonrası veri tutarlıdır)."""
    sicramalar = supheli_sicramalar(df)
    if not sicramalar:
        return df, []
    son = sicramalar[-1]["tarih"]
    return df[[pd.Timestamp(t).date().isoformat() >= son for t in df.index]], sicramalar


def hisse_verisi_olustur(df: pd.DataFrame, sembol: str) -> dict:
    """Günlük OHLCV tablosundan grafik ve özet için sözlük üretir."""
    sembol = _soneksiz(sembol)
    if df.empty:
        raise BosVeriHatasi(f"{sembol} için fiyat verisi yok.")

    df, sicramalar = sicrama_sonrasi(df)
    tablo = _gostergeleri_ekle(df)
    gunler = []
    for tarih, satir in tablo.iterrows():
        gun = {"tarih": pd.Timestamp(tarih).date().isoformat()}
        for kolon in KOLONLAR + GOSTERGE_KOLONLARI:
            gun[kolon] = _sayi(satir[kolon])
        gunler.append(gun)

    son = tablo.iloc[-1]
    degisim = None
    if len(tablo) > 1:
        onceki = tablo["kapanis"].iloc[-2]
        if onceki and not pd.isna(onceki):
            degisim = (son["kapanis"] / onceki - 1) * 100

    return {
        "sembol": sembol,
        "ozet": {
            "tarih": gunler[-1]["tarih"],
            "fiyat": _sayi(son["kapanis"]),
            "degisim_yuzde": _sayi(degisim),
            "rsi": _sayi(son["rsi14"]),
            "rsi_sinyal": son["rsi_sinyal"],
            "ertesi_gun": _ertesi_gun_ozeti(df),
            "supheli_sicrama": sicramalar,
            "veri_baslangici": gunler[0]["tarih"] if sicramalar else None,
        },
        "gunler": gunler,
    }


def _json_yaz(yol: Path, veri) -> None:
    """Önce geçici dosyaya yazar, sonra yerine taşır (yarım dosya kalmaz)."""
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_name(yol.name + ".tmp")
    gecici.write_text(
        json.dumps(veri, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
        encoding="utf-8",
    )
    os.replace(gecici, yol)


def hisse_dosyasi_yaz(klasor, sembol: str, df: pd.DataFrame) -> Path:
    """`hisse/<SEMBOL>.json` yazar ve sembolü `liste.json`'a ekler."""
    klasor = Path(klasor)
    veri = hisse_verisi_olustur(df, sembol)
    yol = klasor / "hisse" / f"{veri['sembol']}.json"
    _json_yaz(yol, veri)

    liste_yolu = klasor / "liste.json"
    liste = set(json.loads(liste_yolu.read_text(encoding="utf-8"))) if liste_yolu.exists() else set()
    liste.add(veri["sembol"])
    _json_yaz(liste_yolu, sorted(liste))

    ozet_yolu = klasor / "ozet.json"
    ozetler = json.loads(ozet_yolu.read_text(encoding="utf-8")) if ozet_yolu.exists() else {}
    # Tahmin adımının (yalnız kapanışta) yazdığı alanlar gün içi güncellemede korunur.
    eski = ozetler.get(veri["sembol"], {})
    ozetler[veri["sembol"]] = {**{k: eski[k] for k in TAHMIN_ALANLARI if k in eski}, **veri["ozet"]}
    _json_yaz(ozet_yolu, dict(sorted(ozetler.items())))
    return yol


def sembol_dosyasi_oku(yol) -> list[str]:
    """Her satırda bir sembol. '#' ile başlayan ve boş satırlar atlanır,
    tekrarlar bir kez alınır. Semboller soneksiz döner (THYAO)."""
    semboller = []
    for satir in Path(yol).read_text(encoding="utf-8").splitlines():
        satir = satir.split("#", 1)[0].strip()
        if satir:
            sembol = _soneksiz(satir)
            if sembol not in semboller:
                semboller.append(sembol)
    return semboller


def main(argv=None, getirici=gunluk_veri_getir) -> int:
    ayrac = argparse.ArgumentParser(description="Hisse ekranı için JSON dosyaları üretir.")
    ayrac.add_argument("semboller", nargs="*", help="Örn. THYAO ASELS. Boşsa --dosya okunur.")
    ayrac.add_argument("--klasor", default=str(CIKTI_KLASORU), help="Çıktı klasörü")
    ayrac.add_argument("--dosya", default=str(IZLENECEKLER_DOSYASI), help="Sembol listesi dosyası")
    args = ayrac.parse_args(argv)

    semboller = semboller_al(args.semboller, args.dosya, "python -m src.disa_aktar THYAO")
    if semboller is None:
        return 2

    def isle(girdi):
        sembol = sembol_normallestir(girdi)
        df = getirici(sembol)
        yol = hisse_dosyasi_yaz(args.klasor, sembol, df)
        for x in supheli_sicramalar(df):
            print(f"! {_soneksiz(sembol)}: {x['tarih']} günü %{x['degisim_yuzde']:+.1f} — ±%10 fiyat "
                  "sınırını aşan sıçrama (düzeltilmemiş bölünme/bedelsiz olabilir); öncesi kullanılmıyor", file=sys.stderr)
        return f"{_soneksiz(sembol)} → {yol}"

    return toplu_calistir(semboller, isle)


if __name__ == "__main__":
    sys.exit(main())
