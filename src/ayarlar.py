"""Uygulama ayarları. Eşikler ve sabitler yalnızca burada tanımlanır."""
from pathlib import Path
from zoneinfo import ZoneInfo

IST = ZoneInfo("Europe/Istanbul")  # Borsa İstanbul saati; tüm modüller buradan alır
UYARI = "Bu bir yatırım tavsiyesi değildir."

VERITABANI_YOLU = Path("data/borsa.db")
CIKTI_KLASORU = Path("web/public/veri")
GECMIS_YIL = 5  # Hisse ekranındaki "5Y" aralığı için

ESIK_OLUMLU = 30
ESIK_OLUMSUZ = -30

GUNCELLEME_TURLERI = ("acilis", "ogle", "ogleden_sonra", "kapanis")  # src/toplayici.py --tur

# RSI sinyal eşikleri: RSI < 30 "aşırı satım", RSI > 70 "aşırı alım"
RSI_ASIRI_SATIM = 30
RSI_ASIRI_ALIM = 70

# Kural tabanlı puanlama: her kuralın en fazla katkısı (puan, ±). Toplam ±100'e kırpılır.
AGIRLIKLAR = {
    "kisa": {
        "rsi": 20,          # RSI < 30 → +, RSI > 70 → −
        "macd": 25,         # son 3 günde kesişim tam puan, yalnız konum yarım puan
        "sma20": 15,        # fiyat SMA20 üstünde/altında
        "bollinger": 10,    # alt banda yakın +, üst banda yakın −
        "hacim": 15,        # hacim 20 gün ortalamasının 1,5 katıysa günün yönünde
        # Büyük yatırımcı kuralları (src/tahmin/ustalar.py); yalnız BIST 500 backtest'inde işe yarayanlar.
        # Katkı, ölçülen fazla getirinin büyüklüğüyle orantılı: O'Neil 20 günde ~%6, Minervini 5 günde ~%0,2.
        "oneil_zirve": 20,  # 52 haftalık zirve hacimle kırıldıysa +; yoksa 0
        "minervini": 5,     # trend şablonu sağlanıyorsa +; yoksa 0
    },
    "uzun": {
        "sma50_200": 25,    # SMA50 > SMA200 +, < −
        "sma200": 20,       # fiyat SMA200 üstünde/altında
        "getiri_6a": 15,    # 6 aylık getiri > +%10 / < −%10
        "getiri_12a": 15,   # 12 aylık getiri > +%10 / < −%10
        "zirve": 10,        # 52 haftalık zirveye %5 içinde +, %30'dan uzak −
        # Temel analiz kuralları (src/temel.py): yalnız BIST backtest'inde tutan kural "temel_<ad>"
        # ağırlığıyla girer. 2026-12-11 backtest'inde (477 hisse, 2010–2026) hiçbiri tutmadı →
        # Graham, Buffett, Lynch, Piotroski, Greenblatt vb. yalnız bilgi.
    },
}
HACIM_KAT = 1.5
GETIRI_ESIK = 0.10

# Mum formasyonu testlerinde kullanılan hisseler (betikler/mum_testi.py,
# betikler/mum_birlesik_testi.py). Bugün hâlâ işlem gören büyük hisseler seçildi:
# batan ya da borsadan çıkan hisseler yok → sonuçlar iyimser olabilir (hayatta kalan yanlılığı).
MUM_TEST_HISSELERI = (
    "THYAO", "ASELS", "GARAN", "BIMAS", "EREGL", "AKBNK", "YKBNK", "ISCTR", "KCHOL", "SAHOL",
    "TUPRS", "SISE", "FROTO", "TOASO", "PGSUS", "TCELL", "KRDMD", "PETKM", "ARCLK", "ENKAI",
)
HAYATTA_KALAN_UYARISI = (
    "Test edilen hisseler bugün hâlâ işlem gören büyük hisseler; batan ya da borsadan "
    "çıkanlar yok (hayatta kalan yanlılığı), bu da sonuçları iyimser yapabilir."
)

# Haber duygu modelinin etiketleri adlarından anlaşılamıyorsa (ör. LABEL_0/LABEL_1)
# modelin kartına bakıp yaz, ör. {"olumlu": "LABEL_1", "olumsuz": "LABEL_0"}. None = adlardan bul.
DUYGU_ETIKETLERI = None
