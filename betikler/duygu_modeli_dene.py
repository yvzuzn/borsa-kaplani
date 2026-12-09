"""Türkçe duygu modelini elle etiketlenmiş KAP tarzı özetlerle sınar.

Etiket: 1 olumlu, -1 olumsuz, 0 nötr. Skor |s| < NOTR_ESIK ise nötr sayılır.
Proje klasöründen:  python betikler/duygu_modeli_dene.py
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.duygu import MODEL_ADI, BertSkorlayici  # noqa: E402

NOTR_ESIK = 0.2
DOSYA = Path(__file__).resolve().parents[1] / "tests" / "veri" / "duygu_etiketli.csv"


def sinif(s: float) -> int:
    return 0 if abs(s) < NOTR_ESIK else (1 if s > 0 else -1)


if __name__ == "__main__":
    satirlar = list(csv.DictReader(DOSYA.open(encoding="utf-8")))
    skorlar = BertSkorlayici()([s["metin"] for s in satirlar])
    dogru3 = dogru2 = n2 = 0
    for s, sk in zip(satirlar, skorlar):
        e = int(s["etiket"])
        dogru3 += sinif(sk) == e
        if e != 0:
            n2 += 1
            dogru2 += (sk > 0) == (e > 0)
        print(f"{e:+d} {sk:+.2f}  {s['metin'][:70]}")
    print(f"\nModel: {MODEL_ADI}")
    print(f"Olumlu/olumsuz ayrımı (nötrler hariç, {n2} metin): %{dogru2 / n2 * 100:.0f}")
    print(f"3 sınıf (nötr eşiği ±{NOTR_ESIK}, {len(satirlar)} metin): %{dogru3 / len(satirlar) * 100:.0f}")
    print(f"Nötr metinlerin ortalama |skoru|: "
          f"{sum(abs(sk) for s, sk in zip(satirlar, skorlar) if s['etiket'] == '0') / (len(satirlar) - n2):.2f}")
