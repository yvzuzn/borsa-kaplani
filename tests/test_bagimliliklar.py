"""Denetim 27: koddaki her dış kütüphane requirements.txt'de açıkça yazılı olmalı."""
import ast
import re
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
# İçe aktarma adı -> pip paket adı
PAKET_ADI = {"sklearn": "scikit-learn", "dotenv": "python-dotenv"}


def _ice_aktarilanlar():
    adlar = set()
    for klasor in ("src", "betikler"):
        for dosya in (KOK / klasor).rglob("*.py"):
            for dugum in ast.walk(ast.parse(dosya.read_text(encoding="utf-8"))):
                if isinstance(dugum, ast.Import):
                    adlar |= {a.name.split(".")[0] for a in dugum.names}
                elif isinstance(dugum, ast.ImportFrom) and dugum.level == 0 and dugum.module:
                    adlar.add(dugum.module.split(".")[0])
    return {a for a in adlar if a not in sys.stdlib_module_names and a != "src"}


def _gereksinimler():
    satirlar = (KOK / "requirements.txt").read_text(encoding="utf-8").splitlines()
    return {re.split(r"[<>=\[; ]", s.strip())[0].lower()
            for s in satirlar if s.strip() and not s.strip().startswith("#")}


def test_her_dis_kutuphane_requirements_icinde():
    eksik = {PAKET_ADI.get(a, a).lower() for a in _ice_aktarilanlar()} - _gereksinimler()
    assert not eksik, f"requirements.txt'de eksik: {sorted(eksik)}"


def test_kullanilmayan_paket_yok():
    kullanilan = {PAKET_ADI.get(a, a).lower() for a in _ice_aktarilanlar()}
    # pytest testler için; torch transformers'ın arka ucu (doğrudan içe aktarılmaz).
    fazla = _gereksinimler() - kullanilan - {"pytest", "torch"}
    assert not fazla, f"Kodda kullanılmayan paket: {sorted(fazla)}"
