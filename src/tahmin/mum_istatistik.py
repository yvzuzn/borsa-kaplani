"""Mum formasyonlarının BIST geçmişindeki başarısı ve bugünkü mumun puanı.

Yöntem (önceki mum testleriyle aynı dürüstlük kuralları):
- Formasyondan `UFUK` iş günü sonraki kapanış getirisi ölçülür.
- Aynı hissede `UFUK` gün içinde tekrar eden olay tek sayılır (örtüşen getiri yok).
- Aynı gün farklı hisselerde görülen aynı formasyon tek gözlem sayılır (o günün
  piyasa hareketi hepsinde ortak).
- İki aşama: tarihlerin ilk %60'ı KEŞİF, kalan %40'ı DOĞRULAMA. Keşifte
  Bonferroni düzeltmeli tek yönlü binom testi (taban: herhangi bir günün o yöne
  gitme oranı), geçenler hiç bakılmamış doğrulama döneminde yeniden test edilir.
  İkisini de geçen "İşe yarıyor" sayılır.

Mum puanı (10 üzerinden) = 10 × geçmişte aynı durumdan sonra fiyatın yükseldiği oran:
bugünkü mumda "İşe yarıyor" çıkmış formasyon varsa onun DOĞRULAMA dönemindeki
yükselme oranı (görmediği veride ölçülen), yoksa aynı dönemde tüm günlerin yükselme oranı.
İşe yaramayan formasyon puanı değiştirmez: ağırlığı backtestle sıfır çıkmıştır.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest

from src.tahmin.mum_katalog import GRUPLAR, KATALOG, KODLAR, SOZLUK, tespit

UFUK = 5
DOSYA = Path(__file__).with_name("mum_istatistik.json")  # betikler/mum_tum_testi.py üretir
MIN_OLAY = 20
KESIF_PAYI = 0.6
ESIK = 0.05
ISE_YARIYOR = "İşe yarıyor"


def ileri_getiri(df: pd.DataFrame, ufuk: int = UFUK) -> pd.Series:
    k = df["kapanis"].astype(float)
    return k.shift(-ufuk) / k - 1


def olaylar(df: pd.DataFrame, sembol: str, ufuk: int = UFUK) -> pd.DataFrame:
    """Hissede görülen her formasyon için bir satır (index: formasyonun son günü)."""
    t = tespit(df)
    getiri = ileri_getiri(df, ufuk)
    gecerli = getiri.notna().to_numpy()
    parcalar = []
    for kod in KODLAR:
        konumlar, son = [], None
        for k in np.flatnonzero(t[kod].to_numpy() & gecerli):
            if son is None or k - son >= ufuk:
                konumlar.append(k)
                son = k
        if konumlar:
            gunler = pd.to_datetime(df.index[konumlar])
            parcalar.append(pd.DataFrame({"kod": kod, "sembol": sembol,
                                          "ileri_getiri": getiri.iloc[konumlar].to_numpy()},
                                         index=gunler))
    if not parcalar:
        return pd.DataFrame(columns=["kod", "sembol", "ileri_getiri"])
    return pd.concat(parcalar).sort_index()


def _gune_indir(o: pd.DataFrame) -> pd.DataFrame:
    if o.empty:
        return o
    g = o.rename_axis("_gun").reset_index()
    g = g.groupby(["kod", "_gun"], sort=False)["ileri_getiri"].mean().reset_index()
    return g.set_index("_gun").sort_index()


def _test(getiri: pd.Series, yon: int, tum: pd.Series) -> dict:
    n = len(getiri)
    k = int((np.sign(getiri) == yon).sum())
    baz = float((np.sign(tum) == yon).mean()) if len(tum) else float("nan")
    p = float(binomtest(k, n, baz, alternative="greater").pvalue) if n and 0 < baz < 1 else 1.0
    return {"n": n, "isabet": k / n * 100 if n else float("nan"), "baz": baz * 100, "p": p}


def _yukselis(getiri: pd.Series) -> float:
    return float((getiri > 0).mean() * 100) if len(getiri) else float("nan")


def istatistik(olay: pd.DataFrame, tum_getiriler: pd.Series, bolme=None,
               esik: float = ESIK) -> dict:
    """`olay`: olaylar() çıktılarının birleşimi; `tum_getiriler`: tüm hisselerin tüm
    günlerinin ileri getirisi (index tarih). `bolme`: doğrulamanın başladığı tarih
    (verilmezse tarihlerin %60'ı)."""
    tum = tum_getiriler.dropna()
    tum.index = pd.to_datetime(tum.index)
    if bolme is None:
        tarihler = np.sort(tum.index.unique())
        bolme = tarihler[int(len(tarihler) * KESIF_PAYI)]
    bolme = pd.Timestamp(bolme)
    tum_k, tum_d = tum[tum.index < bolme], tum[tum.index >= bolme]
    o = _gune_indir(olay)

    ham = {}
    for f in KATALOG:
        kod, yon = f["kod"], f["yon"]
        g = o.loc[o["kod"] == kod, "ileri_getiri"] if not o.empty else pd.Series(dtype=float)
        gk, gd = g[g.index < bolme], g[g.index >= bolme]
        r = {"olay": len(g), "yukselis": _yukselis(g),
             "ort_getiri": float(g.mean() * 100) if len(g) else float("nan"),
             "dogrulama_olay": len(gd), "dogrulama_yukselis": _yukselis(gd),
             "kesif_olay": len(gk)}
        if yon != 0:
            hep = _test(g, yon, tum)
            k, d = _test(gk, yon, tum_k), _test(gd, yon, tum_d)
            r.update(isabet=hep["isabet"], baz_isabet=hep["baz"],
                     yonlu_getiri=float((g * yon).mean() * 100) if len(g) else float("nan"),
                     kesif_isabet=k["isabet"], kesif_baz=k["baz"], kesif_p=k["p"],
                     dogrulama_isabet=d["isabet"], dogrulama_baz=d["baz"], dogrulama_p=d["p"])
        ham[kod] = r

    yonlu = [k for k in KODLAR if SOZLUK[k]["yon"] != 0]
    test_edilen = [k for k in yonlu if ham[k]["kesif_olay"] >= MIN_OLAY]
    kesif_esigi = esik / max(len(test_edilen), 1)
    gecen = [k for k in test_edilen
             if ham[k]["kesif_isabet"] > ham[k]["kesif_baz"] and ham[k]["kesif_p"] < kesif_esigi]
    dogrulama_esigi = esik / max(len(gecen), 1)

    for kod, r in ham.items():
        if SOZLUK[kod]["yon"] == 0:
            r["sonuc"] = "Yön iddiası yok"
        elif r["kesif_olay"] < MIN_OLAY:
            r["sonuc"] = "Yetersiz örnek"
        elif kod not in gecen:
            r["sonuc"] = "İşe yaramıyor"
        elif r["dogrulama_olay"] < MIN_OLAY:
            r["sonuc"] = "Doğrulama için yetersiz örnek"
        elif r["dogrulama_isabet"] > r["dogrulama_baz"] and r["dogrulama_p"] < dogrulama_esigi:
            r["sonuc"] = ISE_YARIYOR
        else:
            r["sonuc"] = "Doğrulamada tutmadı"

    return {
        "ufuk": UFUK,
        "bolme": bolme.date().isoformat(),
        "donem": [tum.index.min().date().isoformat(), tum.index.max().date().isoformat()]
        if len(tum) else None,
        "baz_yukselis": _yukselis(tum),
        "tum_gun": int(len(tum)),
        "dogrulama_baz_yukselis": _yukselis(tum_d),
        "dogrulama_gun": int(len(tum_d)),
        "kesif_esigi": kesif_esigi, "dogrulama_esigi": dogrulama_esigi,
        "test_edilen": len(test_edilen), "kesifte_gecen": len(gecen),
        "formasyonlar": ham,
    }


def _v(x: float, b: int = 0) -> str:
    return f"{x:.{b}f}".replace(".", ",")


def mum_puani(bugun: list[str], ist: dict) -> dict:
    """Bugünkü mumda görülen formasyonlara göre 10 üzerinden puan ve dayanağı."""
    f = ist["formasyonlar"]
    ise = [k for k in bugun if f.get(k, {}).get("sonuc") == ISE_YARIYOR]
    if ise:
        n = sum(f[k]["dogrulama_olay"] for k in ise)
        oran = sum(f[k]["dogrulama_yukselis"] * f[k]["dogrulama_olay"] for k in ise) / n
        parca = "; ".join(
            f"{SOZLUK[k]['ad']}: doğrulama döneminde {f[k]['dogrulama_olay']} günde "
            f"%{_v(f[k]['dogrulama_yukselis'])} yükseldi" for k in ise)
        dayanak = (f"BIST geçmişinde işe yaradığı doğrulanan formasyon(lar), {ist['ufuk']} iş günü "
                   f"sonrası. {parca}.")
    else:
        # Kıyas aynı dönemde: işe yarayan formasyonun puanı da doğrulama döneminden ölçülür.
        n = ist.get("dogrulama_gun", ist.get("tum_gun"))
        oran = ist.get("dogrulama_baz_yukselis", ist.get("baz_yukselis"))
        tum = (f"doğrulama döneminde (son %40) tüm günlerde fiyat {ist['ufuk']} iş günü sonra "
               f"%{_v(oran)} oranında yükseldi")
        if bugun:
            adlar = ", ".join(SOZLUK[k]["ad"] for k in bugun if k in SOZLUK)
            dayanak = (f"Bugünkü formasyon(lar) ({adlar}) geçmişte rastgele bir günden anlamlı "
                       f"biçimde farklı çıkmadı, puanı değiştirmez; {tum}.")
        else:
            dayanak = f"Son mumda tanımlı formasyon yok; {tum}."
    return {"puan": oran / 10, "oran": oran, "ornek": int(n), "dayanak": dayanak,
            "kullanilan": ise}


ACIKLAMA = ("Her formasyon BIST hisselerinin geçmiş verisinde arandı; formasyondan 5 iş günü "
            "sonra fiyatın nereye gittiği ölçüldü. Önce tarihlerin ilk %60'ında (keşif) rastgele "
            "bir günle karşılaştırıldı, geçenler hiç bakılmamış son %40'ta (doğrulama) yeniden "
            "test edildi. Çok sayıda formasyon denendiği için eşikler Bonferroni ile düzeltildi. "
            "Aynı gün birçok hissede görülen formasyon tek gözlem sayıldı.")


def katalog_json(ist: dict | None, hisse_sayisi: int | None = None) -> dict:
    """Uygulamanın 'Tüm mum formasyonları' listesi: açıklamalar + geçmiş başarı."""
    f = (ist or {}).get("formasyonlar", {})
    return {
        "aciklama": ACIKLAMA,
        "gruplar": GRUPLAR,
        "hisse_sayisi": hisse_sayisi if hisse_sayisi is not None else (ist or {}).get("hisse_sayisi"),
        **{k: (ist or {}).get(k) for k in ("ufuk", "bolme", "donem", "baz_yukselis", "kesif_esigi",
                                           "dogrulama_esigi", "test_edilen", "kesifte_gecen")},
        "formasyonlar": [{**m, **f.get(m["kod"], {})} for m in KATALOG],
    }


def istatistik_oku(yol: Path = DOSYA) -> dict | None:
    """Kayıtlı backtest sonucu; dosya yoksa None (o zaman mum puanı verilmez)."""
    try:
        return json.loads(Path(yol).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def mum_yorumu(bugun: list[str], ist: dict | None) -> str:
    """Analiz özetindeki "Mum grafiği yorumu": son mumdaki formasyonlar, ne anlama
    geldikleri ve BIST geçmişinde gerçekte ne olduğu."""
    if not bugun:
        metin = "Son mumda tanımlı bir mum formasyonu oluşmadı; mum grafiği şu an yön işareti vermiyor."
    else:
        parcalar = []
        for k in bugun:
            m = SOZLUK[k]
            p = f"{m['ad']} ({m['sinyal']}): {m['yapi']} {m['yorum']}"
            r = (ist or {}).get("formasyonlar", {}).get(k)
            if r is None:
                p += " Bu formasyon BIST geçmişinde henüz test edilmedi."
            elif r["olay"]:
                p += (f" BIST geçmişinde {r['olay']} kez görüldü; {ist['ufuk']} iş günü sonra "
                      f"fiyat %{_v(r['yukselis'])} oranında yükseldi (tüm günlerde "
                      f"%{_v(ist['baz_yukselis'])}). Sonuç: {r['sonuc']}.")
            else:
                p += " BIST geçmişinde hiç görülmedi."
            parcalar.append(p)
        metin = " ".join(parcalar)
    if ist:
        puan = mum_puani(bugun, ist)
        metin += (f" Mum puanı 10 üzerinden {_v(puan['puan'], 1)}: "
                  f"{puan['dayanak']}")
    return metin
