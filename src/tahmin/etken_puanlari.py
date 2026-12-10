"""Analiz özeti: değerlendirmeye katılan her etkenin 10 üzerinden puanı ve ortalaması.

Puan keyfi değildir: puan = 10 × (geçmişte aynı durumdan sonra fiyatın gerçekten
yükseldiği oran). 5 = yazı tura; 5'in üstü geçmişte bu durumda daha sık yükseldiğini,
altı daha sık düştüğünü gösterir. Her puanın yanında dayanağı (kaç örnekte ölçüldüğü)
yazılır. Geçmişte test edilemeyen bir etken (uzun vade) puanlanmaz.

Yeni etken eklemek için `analiz_ozeti` içinde `etken(...)` satırı eklemek yeter.
"""
import math


def _v(x: float, b: int = 0) -> str:
    return f"{x:.{b}f}".replace(".", ",")


def _gecerli(x) -> bool:
    return x is not None and not (isinstance(x, float) and math.isnan(x))


def etken(ad: str, oran, ornek, dayanak: str) -> dict | None:
    """`oran`: yükselme yüzdesi (0–100). Ölçülemediyse None döner (etken atlanır)."""
    if not _gecerli(oran) or not ornek:
        return None
    return {"ad": ad, "puan": oran / 10, "oran": oran, "ornek": int(ornek), "dayanak": dayanak}


def _yon_etkeni(y: dict | None, ad: str, sure: str) -> dict | None:
    if not y:
        return None
    o, n = y.get("gerceklesen"), y.get("gerceklesen_ornek")
    return etken(ad, o, n, (
        f"Model geçmiş 2 yılda bugünküne en yakın olasılığı verdiği {n} günde fiyat {sure} "
        f"%{_v(o) if _gecerli(o) else '–'} oranında yükseldi."))


def _beklenen_etkeni(b: dict | None) -> dict | None:
    g5 = next((g for g in (b or {}).get("gunler", []) if g.get("ufuk") == 5), None)
    if not g5:
        return None
    o, n = g5.get("ayni_yon_yukselis"), g5.get("ayni_yon_ornek")
    yon = "artış" if (g5.get("yuzde") or 0) > 0 else "düşüş"
    return etken("Beklenen değişim modeli (5 iş günü)", o, n, (
        f"Model geçmiş 2 yılda bugünkü gibi {yon} beklediği {n} günde fiyat 5 iş günü sonra "
        f"%{_v(o) if _gecerli(o) else '–'} oranında yükseldi."))


def _gosterge_etkeni(s: dict | None) -> dict | None:
    d = (s or {}).get("kisa_dogrulama") or {}
    gorunum = (s or {}).get("kisa_gorunum")
    g = d.get(gorunum) or {}
    o, n = g.get("yukselis"), g.get("ornek")
    ufuk = d.get("ufuk", 10)
    return etken(f"Göstergeler (kısa vade, {ufuk} iş günü)", o, n, (
        f"Göstergeler bu hissede geçmişte \"{gorunum}\" dediği {n} başlangıçta fiyat {ufuk} iş "
        f"günü sonra %{_v(o) if _gecerli(o) else '–'} oranında yükseldi."))


def _mum_etkeni(m: dict | None) -> dict | None:
    p = (m or {}).get("puan")
    if not p:
        return None
    return etken("Mum grafiği (5 iş günü)", p.get("oran"), p.get("ornek"), p.get("dayanak", ""))


ORTALAMA_NOTU = (
    "Her puan = 10 × geçmişte aynı durumdan sonra fiyatın yükseldiği oran (5 = yazı tura). "
    "Ortalama, bu puanların basit ortalamasıdır; ortalamanın kendisi ayrıca test edilmedi. "
    "Uzun vade (3–12 ay) görünümü geçmişte test edilemediği için puanlanmadı.")


def _gosterge_nedeni(s: dict | None) -> str:
    kisa = [g for g in (s or {}).get("gerekceler", []) if g.get("vade") == "kisa" and g.get("katki")]
    kisa.sort(key=lambda g: -abs(g["katki"]))
    if not kisa:
        return "Kısa vadede belirgin bir gösterge sinyali yok."
    parca = "; ".join(f"{g['metin']} ({'+' if g['katki'] > 0 else ''}{g['katki']})" for g in kisa[:4])
    return f"Kısa vade görünümü: {(s or {}).get('kisa_gorunum', '–')}. En etkili göstergeler: {parca}."


def _model_nedeni(veri: dict) -> str:
    parca = []
    if (veri.get("yon") or {}).get("hukum"):
        parca.append(f"5 günlük yön modeli: {veri['yon']['hukum']}")
    e = ((veri.get("ertesi_gun") or {}).get("yon") or {})
    if e.get("hukum"):
        parca.append(f"Ertesi gün yön modeli: {e['hukum']}")
    return " ".join(parca) or "Model sonucu yok."


def analiz_ozeti(veri: dict) -> dict:
    etkenler = [e for e in (
        _yon_etkeni(veri.get("yon"), "Yön modeli (5 iş günü)", "5 iş günü sonra"),
        _yon_etkeni((veri.get("ertesi_gun") or {}).get("yon"), "Yön modeli (ertesi gün)",
                    "ertesi gün"),
        _beklenen_etkeni(veri.get("beklenen")),
        _gosterge_etkeni(veri.get("sinyal")),
        _mum_etkeni(veri.get("mum")),
    ) if e]
    ortalama = sum(e["puan"] for e in etkenler) / len(etkenler) if etkenler else None
    nedenler = [
        {"baslik": "Modeller", "metin": _model_nedeni(veri)},
        {"baslik": "Göstergeler", "metin": _gosterge_nedeni(veri.get("sinyal"))},
        {"baslik": "Mum grafiği yorumu",
         "metin": (veri.get("mum") or {}).get("yorum") or "Mum yorumu yok."},
    ]
    return {"etkenler": etkenler, "ortalama": ortalama, "ortalama_not": ORTALAMA_NOTU,
            "nedenler": nedenler}
