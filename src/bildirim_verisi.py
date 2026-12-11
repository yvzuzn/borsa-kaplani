"""Bildirim servisine (Cloudflare Worker, web/bildirim/) yüklenecek veri.

    python -m src.bildirim_verisi --klasor web/public/veri --cikti bildirim.json --tur kapanis

İnternete çıkmaz: toplayıcının yazdığı ozet.json, radar.json ve piyasa.json okunur.
- rsi: her hissenin son günlük RSI'ı (RSI alarmları sunucuda bununla kontrol edilir).
- kap_oid: hisse → KAP şirket kimliği (src.kap_sirketler); KAP duyuru bildirimi bununla sorar.
- aksam: yalnız kapanış çalışmasında; akşam özeti bildirimi (patlama / sert düşüş adayları
  Haberler ekranındaki ölçülmüş sinyallerden, BIST 100 günlük değişimi). Servis bunu aynı
  gün bir kez gönderir. İş akışı dosyayı Workers KV'ye "piyasa_verisi" anahtarıyla yükler.
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from src.ayarlar import CIKTI_KLASORU, IST

AYLAR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
GOSTERILEN_ADAY = 3


def _oku(yol: Path):
    try:
        return json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _sayi_tr(x: float, ondalik: int) -> str:
    yazi = f"{abs(x):,.{ondalik}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return yazi


def _liste(adaylar: list[dict]) -> str:
    adlar = [a["sembol"] for a in adaylar[:GOSTERILEN_ADAY]]
    kalan = len(adaylar) - len(adlar)
    return ", ".join(adlar) + (f" ve {kalan} hisse daha" if kalan > 0 else "")


def aksam_ozeti(radar: dict | None, piyasa: dict | None) -> dict | None:
    if not radar or not radar.get("tarih"):
        return None
    tarih = radar["tarih"]
    _, ay, gun = (int(x) for x in tarih.split("-"))
    parcalar = []
    xu = next((g for g in (piyasa or {}).get("gostergeler", []) if g.get("kod") == "XU100"), None)
    if xu and xu.get("degisim_yuzde") is not None and xu.get("deger") is not None:
        d = xu["degisim_yuzde"]
        isaret = "+" if d > 0 else "-" if d < 0 else ""
        parcalar.append(f"BIST 100 {isaret}%{_sayi_tr(d, 1)} ({_sayi_tr(xu['deger'], 1)}).")
    yukari, asagi = radar.get("yukari") or [], radar.get("asagi") or []
    if yukari:
        parcalar.append(f"Patlama adayı {len(yukari)}: {_liste(yukari)}.")
    if asagi:
        parcalar.append(f"Sert düşüş riski {len(asagi)}: {_liste(asagi)}.")
    if not yukari and not asagi:
        parcalar.append("Bugün ölçülmüş sinyali olan patlama ya da sert düşüş adayı yok.")
    return {"tarih": tarih, "baslik": f"Akşam özeti · {gun} {AYLAR[ay - 1]}",
            "govde": " ".join(parcalar), "adres": "#/haberler"}


def bildirim_verisi(klasor: Path, aksam: bool) -> dict:
    klasor = Path(klasor)
    ozet = _oku(klasor / "ozet.json") or {}
    rsi = {s: {"rsi": round(float(o["rsi"]), 2), "tarih": o.get("tarih")}
           for s, o in sorted(ozet.items()) if isinstance(o, dict) and o.get("rsi") is not None}
    return {
        "zaman": datetime.now(IST).isoformat(timespec="seconds"),
        "rsi": rsi,
        "kap_oid": ((_oku(klasor / "kap_sirketler.json") or {}).get("kodlar") or {}),
        "aksam": aksam_ozeti(_oku(klasor / "radar.json"), _oku(klasor / "piyasa.json")) if aksam else None,
    }


def main(argv=None) -> int:
    ayrac = argparse.ArgumentParser(description="Bildirim servisi için RSI ve akşam özeti.")
    ayrac.add_argument("--klasor", default=str(CIKTI_KLASORU))
    ayrac.add_argument("--cikti", default="bildirim.json")
    ayrac.add_argument("--tur", default="kapanis")
    args = ayrac.parse_args(argv)
    if not (Path(args.klasor) / "ozet.json").exists():
        print("✗ ozet.json yok; önce toplayıcı çalışmalı.", file=sys.stderr)
        return 1
    veri = bildirim_verisi(Path(args.klasor), aksam=args.tur == "kapanis")
    Path(args.cikti).write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")
    print(f"✓ bildirim verisi: {len(veri['rsi'])} hisse RSI"
          + (f", akşam özeti: {veri['aksam']['govde']}" if veri["aksam"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
