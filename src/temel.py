"""Temel analiz: bilançodan oranlar ve büyük yatırımcıların değer kuralları.

Girdi `src/bilanco.py`'nin kaydıdır (çeyrek çeyrek, gelir tablosu yıl başından birikimli).

İleriye bakma yok: backtest'te bir çeyrek yalnız `yayin_tarihi`nden sonra bilinir sayılır. Tarihler
SPK'nın yasal son günlerine göre temkinli seçildi (3 ve 9 ay +60 gün, 6 ay +75 gün, yıllık +100 gün);
şirketler çoğunlukla daha erken açıklar, yani bilgi en geç bu tarihte kesin elde vardır. Canlı
kullanımda toplanmış her çeyrek açıklanmış demektir (toplayıcı yalnız açıklananı bulabilir).

Enflasyon: Türkiye'de yıllık %20–85 enflasyon nominal büyümeyi ve özsermaye kârlılığını şişirir.
- Büyüme REEL hesaplanır: (bu yılın son 12 ay değeri ÷ geçen yılınki) ÷ (TÜFE oranı) − 1.
- Sanayi şirketleri 2023/12'den beri enflasyon muhasebesi (TMS 29) uygular: kâr zaten parasal
  kayıp düşülmüş, reel kabul edilir. Öncesinde (ve TMS 29 uygulamayan bankalarda) özsermaye
  kârlılığı reele çevrilir: (1 + ROE) ÷ (1 + yıllık TÜFE) − 1.
"""
from __future__ import annotations

import math
from datetime import date, timedelta

import numpy as np
import pandas as pd

SANAYI, BANKA = "XI_29", "UFRS"
YAYIN_GECIKME = {3: 60, 6: 75, 9: 60, 12: 100}   # gün; dönem sonundan açıklanma tarihine (temkinli)
TMS29_BASLANGIC = (2023, 12)
AKIS = ("satis", "brut_kar", "faaliyet_kari", "net_kar", "amortisman", "isletme_nakit",
        "yatirim_harcamasi")
DILIM = 0.20   # sıralamalı kurallarda en iyi %20

KURAL_ADLARI = ("graham", "graham_savunmaci", "buffett", "lynch", "piotroski", "greenblatt",
                "ucuz_fk", "ucuz_pddd", "dusuk_borc", "kar_buyume", "zararda")
KURAL_BASLIKLARI = {
    "graham": "Graham: F/K ≤ 15 ve F/K × PD/DD ≤ 22,5",
    "graham_savunmaci": "Graham savunmacı yatırımcı: Graham ölçütü + cari oran ≥ 2",
    "buffett": "Buffett: reel özsermaye kârlılığı 2 yıl üst üste ≥ %15, borç düşük",
    "lynch": "Lynch: PEG (F/K ÷ reel kâr büyümesi) < 1",
    "piotroski": "Piotroski F-skoru ≥ 7 (8 ölçütten)",
    "greenblatt": "Greenblatt sihirli formül: kazanç getirisi + sermaye getirisi en iyi %20",
    "ucuz_fk": "En düşük F/K'lı %20 (kârlı şirketler)",
    "ucuz_pddd": "En düşük PD/DD'li %20",
    "dusuk_borc": "Net borç / FAVÖK < 1",
    "kar_buyume": "Reel net kâr büyümesi > %20",
    "zararda": "Son 12 ayda zarar eden şirket",
}


# --- Dönemler ----------------------------------------------------------------------------

def _ayir(donem: str) -> tuple[int, int]:
    y, a = donem.split("/")
    return int(y), int(a)


def _donem_sonu(donem: str) -> date:
    y, a = _ayir(donem)
    return date(y, a, 31 if a in (3, 12) else 30)


def yayin_tarihi(donem: str) -> date:
    return _donem_sonu(donem) + timedelta(days=YAYIN_GECIKME[_ayir(donem)[1]])


def _onceki(donem: str, ceyrek: int = 1) -> str:
    y, a = _ayir(donem)
    sira = y * 4 + a // 3 - 1 - ceyrek
    return f"{sira // 4}/{(sira % 4 + 1) * 3}"


def tablo(kayit: dict) -> pd.DataFrame:
    donemler = kayit.get("donemler") or {}
    df = pd.DataFrame.from_dict(donemler, orient="index", dtype=float)
    return df.loc[sorted(df.index, key=_ayir)] if len(df) else df


def son12(df: pd.DataFrame, kalem: str) -> pd.Series:
    """Birikimli gelir tablosu kaleminden son 12 ay (yıllık + bu yıl − geçen yılın aynı dönemi)."""
    if kalem not in df:
        return pd.Series(np.nan, index=df.index)
    s = df[kalem]
    cikti = {}
    for d in df.index:
        y, a = _ayir(d)
        if a == 12:
            cikti[d] = s.get(d, np.nan)
        else:
            cikti[d] = s.get(d, np.nan) + s.get(f"{y - 1}/12", np.nan) - s.get(f"{y - 1}/{a}", np.nan)
    return pd.Series(cikti, dtype=float)


# --- Oranlar ------------------------------------------------------------------------------

def _bol(a, b):
    if a is None or b is None or (isinstance(a, float) and math.isnan(a)) or \
            (isinstance(b, float) and math.isnan(b)) or b == 0:
        return None
    return float(a) / float(b)


def _deger(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else float(x)


def _tufe_orani(tufe: dict | None, eski: str, yeni: str) -> float | None:
    if not tufe:
        return None
    a, b = _donem_sonu(eski), _donem_sonu(yeni)
    e, y = tufe.get(f"{a.year}-{a.month:02d}"), tufe.get(f"{b.year}-{b.month:02d}")
    return y / e if e and y else None


def _tms29(grup: str, donem: str) -> bool:
    return grup == SANAYI and _ayir(donem) >= TMS29_BASLANGIC


def oranlar(kayit: dict, pd_: float | None, tarih: date | None = None,
            tufe: dict | None = None) -> dict | None:
    """Bir hissenin `tarih`te bilinen son bilançosuyla oranları. `pd_` o günkü piyasa değeri (TL).

    `tarih` verilirse (backtest) yalnız yayın tarihi geçmiş çeyrekler kullanılır."""
    df = tablo(kayit)
    if not len(df):
        return None
    if tarih is not None:
        df = df.loc[[d for d in df.index if yayin_tarihi(d) <= tarih]]
        if not len(df):
            return None
    grup = kayit.get("grup") or SANAYI
    banka = grup == BANKA
    d = df.index[-1]
    t12 = {k: son12(df, k) for k in AKIS}
    # Gelir tablosu: son 12 ayı hesaplanabilen en yeni çeyrek (arada eksik çeyrek varsa bir
    # öncekine düşülür, en çok 3 çeyrek geriye). Bilanço kalemleri her zaman en yeni çeyrekten.
    da = next((x for x in reversed(df.index[-4:]) if not math.isnan(t12["net_kar"].get(x, np.nan))), d)
    once = _onceki(da, 4)

    def a12(kalem, donem=da):
        return _deger(t12[kalem].get(donem, np.nan))

    def bil(kalem, donem=d):
        return _deger(df[kalem].get(donem, np.nan)) if kalem in df else None

    net = a12("net_kar")
    ozk = bil("ozkaynak")
    o = {"donem": d, "akis_donem": da, "banka": banka, "enflasyon_muhasebesi": _tms29(grup, d),
         "net_kar_12a": net, "satis_12a": a12("satis"), "ozkaynak": ozk,
         "zarar": None if net is None else net < 0}
    o["roe"] = _bol(net, ozk) if ozk is not None and ozk > 0 else None
    o["roa"] = _bol(net, bil("toplam_varlik"))

    def reel_roe(roe, donem):
        if roe is None:
            return None
        if _tms29(grup, donem):
            return roe
        oran = _tufe_orani(tufe, _onceki(donem, 4), donem)
        return None if oran is None else (1 + roe) / oran - 1

    o["roe_reel"] = reel_roe(o["roe"], d)
    roe_once = _bol(a12("net_kar", once), bil("ozkaynak", once))
    o["roe_reel_once"] = reel_roe(roe_once, once) if (bil("ozkaynak", once) or 0) > 0 else None

    # Büyüme (reel) ve PEG
    tufe_orani = _tufe_orani(tufe, once, d)

    def buyume(kalem):
        simdi, eski = a12(kalem), a12(kalem, once)
        if simdi is None or eski is None or eski <= 0 or tufe_orani is None:
            return None
        return simdi / eski / tufe_orani - 1

    o["satis_buyume"] = buyume("satis")
    o["kar_buyume"] = buyume("net_kar")

    # Marjlar
    satis = a12("satis")
    o["brut_marj"] = None if banka else _bol(a12("brut_kar"), satis)
    o["faaliyet_marj"] = None if banka else _bol(a12("faaliyet_kari"), satis)
    o["net_marj"] = _bol(net, satis)

    # Borç (bankalarda anlamsız)
    if banka:
        o.update(net_borc=None, favok=None, faaliyet_kari_12a=None, nb_favok=None, cari_oran=None,
                 sermaye_getirisi=None, piotroski=None, piotroski_olcut=0)
        return fiyatla(o, pd_)
    borc = [bil(k) for k in ("kv_borc", "uv_borc")]
    nakit = [bil(k) for k in ("nakit", "kv_fin_yatirim")]
    net_borc = (sum(x or 0 for x in borc) - sum(x or 0 for x in nakit)
                if any(x is not None for x in borc) else None)
    fk_, am = a12("faaliyet_kari"), a12("amortisman")
    favok = None if fk_ is None else fk_ + (am or 0)
    o["net_borc"], o["favok"] = net_borc, favok
    o["nb_favok"] = _bol(net_borc, favok) if favok and favok > 0 else None
    o["faaliyet_kari_12a"] = fk_
    o["cari_oran"] = _bol(bil("donen_varlik"), bil("kv_yukumluluk"))
    yatirilan = None if ozk is None or net_borc is None else ozk + net_borc
    o["sermaye_getirisi"] = _bol(fk_, yatirilan) if yatirilan and yatirilan > 0 else None
    o["piotroski"], o["piotroski_olcut"] = _piotroski(df, da, once, t12)
    return fiyatla(o, pd_)


def fiyatla(o: dict, pd_: float | None) -> dict:
    """Piyasa değerine bağlı oranlar (F/K, PD/DD, PEG, kazanç getirisi). Backtest'te bilanço
    oranları çeyrek başına bir kez hesaplanır, her ay yalnız bu kısım yenilenir."""
    o = dict(o)
    net, ozk = o.get("net_kar_12a"), o.get("ozkaynak")
    o["piyasa_degeri"] = pd_
    o["fk"] = _bol(pd_, net) if net is not None and net > 0 else None
    o["pddd"] = _bol(pd_, ozk) if ozk is not None and ozk > 0 else None
    kb = o.get("kar_buyume")
    o["peg"] = o["fk"] / (kb * 100) if o["fk"] and kb is not None and kb > 0 else None
    nb, fk_ = o.get("net_borc"), o.get("faaliyet_kari_12a")
    ev = None if pd_ is None or nb is None else pd_ + nb
    o["kazanc_getirisi"] = _bol(fk_, ev) if ev and ev > 0 else None
    return o


def _piotroski(df, d, once, t12) -> tuple[int | None, int]:
    """Piotroski F-skoru (2000). Hisse ihracı ölçütü yok: Türkiye'de bedelsiz sermaye artırımı
    sermayeyi büyütür ama ortağı sulandırmaz, ayırmak mümkün değil. 8 ölçüt."""
    def v(kalem, donem):
        if kalem in AKIS:
            return _deger(t12[kalem].get(donem, np.nan))
        return _deger(df[kalem].get(donem, np.nan)) if kalem in df and donem in df.index else None

    varlik, varlik_o = v("toplam_varlik", d), v("toplam_varlik", once)
    net, net_o = v("net_kar", d), v("net_kar", once)
    cfo = v("isletme_nakit", d)
    olcutler = []

    def ekle(kosul):
        if kosul is not None:
            olcutler.append(bool(kosul))

    roa, roa_o = _bol(net, varlik), _bol(net_o, varlik_o)
    ekle(None if roa is None else roa > 0)
    ekle(None if cfo is None else cfo > 0)
    ekle(None if roa is None or roa_o is None else roa > roa_o)
    ekle(None if cfo is None or net is None else cfo > net)
    kal, kal_o = _bol(v("uv_borc", d), varlik), _bol(v("uv_borc", once), varlik_o)
    ekle(None if kal is None or kal_o is None else kal <= kal_o)
    co, co_o = _bol(v("donen_varlik", d), v("kv_yukumluluk", d)), \
        _bol(v("donen_varlik", once), v("kv_yukumluluk", once))
    ekle(None if co is None or co_o is None else co > co_o)
    bm, bm_o = _bol(v("brut_kar", d), v("satis", d)), _bol(v("brut_kar", once), v("satis", once))
    ekle(None if bm is None or bm_o is None else bm > bm_o)
    dh, dh_o = _bol(v("satis", d), varlik), _bol(v("satis", once), varlik_o)
    ekle(None if dh is None or dh_o is None else dh > dh_o)
    if len(olcutler) < 8:
        return None, len(olcutler)
    return sum(olcutler), 8


# --- Kurallar --------------------------------------------------------------------------------

def _ve(*kosullar):
    """Üç değerli VE: biri False ise False, biri bilinmiyorsa None."""
    if any(k is False for k in kosullar):
        return False
    if any(k is None for k in kosullar):
        return None
    return True


def kurallar(o: dict) -> dict:
    """Hisse başına (kesitten bağımsız) kurallar: True / False / None (hesaplanamadı)."""
    fk, pddd, banka = o.get("fk"), o.get("pddd"), o.get("banka")
    zarar = o.get("zarar")
    if fk is None and zarar:
        graham = False
    elif fk is None or pddd is None:
        graham = None
    else:
        graham = fk <= 15 and fk * pddd <= 22.5
    nb = o.get("nb_favok")
    if banka:
        dusuk_borc = None
    elif o.get("net_borc") is not None and o["net_borc"] <= 0:
        dusuk_borc = True
    elif o.get("favok") is not None and o["favok"] <= 0:
        dusuk_borc = False
    else:
        dusuk_borc = None if nb is None else nb < 1
    borc_uygun = True if banka else (
        None if dusuk_borc is None and nb is None else (dusuk_borc or (nb is not None and nb < 2)))
    roe, roe_o = o.get("roe_reel"), o.get("roe_reel_once")
    peg, kb = o.get("peg"), o.get("kar_buyume")
    if peg is not None:
        lynch = peg < 1
    elif zarar or (kb is not None and kb <= 0):
        lynch = False
    else:
        lynch = None
    p = o.get("piotroski")
    return {
        "graham": graham,
        "graham_savunmaci": None if banka else _ve(graham, None if o.get("cari_oran") is None
                                                   else o["cari_oran"] >= 2),
        "buffett": _ve(None if roe is None else roe >= 0.15,
                       None if roe_o is None else roe_o >= 0.15, borc_uygun),
        "lynch": lynch,
        "piotroski": None if p is None else p >= 7,
        "dusuk_borc": dusuk_borc,
        "kar_buyume": None if kb is None and not zarar else bool(kb is not None and kb > 0.20),
        "zararda": zarar,
    }


def _en_iyi_dilim(seri: pd.Series, artan: bool) -> pd.Series:
    """Geçerli değerlerin en iyi %20'si True, kalanı False, değersiz None."""
    gecerli = seri.dropna()
    cikti = pd.Series([None] * len(seri), index=seri.index, dtype=object)
    if not len(gecerli):
        return cikti
    n = max(1, round(DILIM * len(gecerli)))
    secilen = set(gecerli.sort_values(ascending=artan, kind="mergesort").index[:n])
    for i in gecerli.index:
        cikti[i] = i in secilen
    return cikti


def sirali_kurallar(kesit: pd.DataFrame) -> pd.DataFrame:
    """Aynı gündeki tüm hisselere göre (kesit) kurallar: ucuz F/K, ucuz PD/DD, Greenblatt."""
    def kolon(ad):
        if ad not in kesit:
            return pd.Series(np.nan, index=kesit.index, dtype=float)
        return pd.to_numeric(kesit[ad], errors="coerce").astype(float)

    fk, pddd = kolon("fk"), kolon("pddd")
    cikti = pd.DataFrame(index=kesit.index)
    cikti["ucuz_fk"] = _en_iyi_dilim(fk.where(fk > 0), artan=True)
    cikti["ucuz_pddd"] = _en_iyi_dilim(pddd.where(pddd > 0), artan=True)
    ey, roc = kolon("kazanc_getirisi"), kolon("sermaye_getirisi")
    gecerli = ey.notna() & roc.notna()
    birlesik = (ey[gecerli].rank(ascending=False) + roc[gecerli].rank(ascending=False))
    cikti["greenblatt"] = _en_iyi_dilim(birlesik.reindex(kesit.index), artan=True)
    return cikti


def kesit_kurallari(oran_tablosu: dict[str, dict]) -> dict[str, dict]:
    """{sembol: oranlar} → {sembol: {kural: True/False/None}} (hisse + kesit kuralları)."""
    if not oran_tablosu:
        return {}
    kesit = pd.DataFrame.from_dict(oran_tablosu, orient="index")
    sira = sirali_kurallar(kesit)
    cikti = {}
    for s, o in oran_tablosu.items():
        k = kurallar(o)
        for ad in sira.columns:
            v = sira.at[s, ad]
            k[ad] = None if v is None or (isinstance(v, float) and math.isnan(v)) else bool(v)
        cikti[s] = {ad: k.get(ad) for ad in KURAL_ADLARI}
    return cikti


# --- BIST 500 backtest sonuçları (betikler/temel_testi.py, GitHub Actions, 2026-12-11) ----------
# 477 hisse, 2010-04 – 2026-09; her ay sonu o gün bilinen son bilanço + gerçek piyasa değeri; sonraki 12 ayın
# getirisi aynı ay tüm hisselerin ortalamasıyla kıyaslandı. Ayrıntı: docs/sonuclar/2026-12-11-temel-analiz.md.
# Bonferroni eşiği (33 test) 0,0015: HİÇBİR kural geçemedi → hiçbiri puana girmez, hepsi bilgi.
# sonuc: "işe yarıyor" (puana +), "olumsuz işaret" (puana −) ya da "anlamsız" (bilgi).
TEMEL_DONEM = "2010–2026"
TEMEL_UFUK_AY = 12
OLCULEN_TEMEL = {
    "graham": {"fazla": 0.16, "kirpik": -1.33, "isabet": 38.7, "p": 0.949, "ay": 189, "sonuc": "anlamsız"},
    "graham_savunmaci": {"fazla": 5.90, "kirpik": 2.39, "isabet": 39.9, "p": 0.0659, "ay": 189, "sonuc": "anlamsız"},
    "buffett": {"fazla": 6.22, "kirpik": 4.33, "isabet": 41.0, "p": 0.278, "ay": 148, "sonuc": "anlamsız"},
    "lynch": {"fazla": -3.43, "kirpik": -5.49, "isabet": 34.0, "p": 0.117, "ay": 177, "sonuc": "anlamsız"},
    "piotroski": {"fazla": 1.75, "kirpik": -1.87, "isabet": 36.2, "p": 0.75, "ay": 107, "sonuc": "anlamsız"},
    "greenblatt": {"fazla": 4.14, "kirpik": 1.61, "isabet": 39.3, "p": 0.128, "ay": 189, "sonuc": "anlamsız"},
    "ucuz_fk": {"fazla": 0.85, "kirpik": -1.01, "isabet": 38.1, "p": 0.764, "ay": 189, "sonuc": "anlamsız"},
    "ucuz_pddd": {"fazla": 1.82, "kirpik": 0.04, "isabet": 37.9, "p": 0.527, "ay": 189, "sonuc": "anlamsız"},
    "dusuk_borc": {"fazla": 3.42, "kirpik": 0.28, "isabet": 37.8, "p": 0.174, "ay": 189, "sonuc": "anlamsız"},
    "kar_buyume": {"fazla": -2.97, "kirpik": -5.22, "isabet": 33.5, "p": 0.224, "ay": 177, "sonuc": "anlamsız"},
    "zararda": {"fazla": 1.04, "kirpik": -2.45, "isabet": 32.8, "p": 0.687, "ay": 189, "sonuc": "anlamsız"},
}
