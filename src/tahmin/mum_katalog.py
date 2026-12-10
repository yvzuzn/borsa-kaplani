"""Bilinen mum formasyonlarının tamamı: tanım, açıklama ve tespit.

Kapsam: Yavuz'un listesi (tekli, ikili, üçlü/çoklu dönüş, devam) + TA-Lib'deki
formasyonlar (iki karga, güneyde üç yıldız, kopuş, kapanış marubozu, doji yıldızı,
hikkake). "Boğa / Ayı" gibi iki yönlü formasyonlar ayrı satırdır, çünkü beklenen
yönleri zıttır ve ayrı ayrı test edilir.

Tespit yalnız o güne kadarki mumlara bakar (ileriye bakmaz). Ölçüler göreli:
- "uzun gövde": son 10 günün ortalama gövdesinin 1,3 katından büyük
- "kısa gövde": ortalama gövdenin 0,6 katından küçük
- "doji": gövde, günün aralığının (en yüksek − en düşük) %10'u ya da daha az
- "eşit": fark, son 10 günün ortalama aralığının %5'i ya da daha az
- trend: formasyonun ilk mumundan önceki kapanış, 5 gün öncesinin altındaysa
  "düşüş", üstündeyse "yükseliş"
Formasyonun geçmişte işe yarayıp yaramadığı src/tahmin/mum_istatistik.py'de ölçülür.
"""
from types import SimpleNamespace

import numpy as np
import pandas as pd

ORT_GUN = 10
UZUN_KAT = 1.3
KISA_KAT = 0.6
DOJI_PAY = 0.1
ESIT_PAY = 0.05
TREND_GUN = 5

GRUPLAR = {
    "tekli": "Tekli mum formasyonları",
    "ikili": "İkili mum formasyonları",
    "uclu": "Üçlü ve çoklu dönüş formasyonları",
    "devam": "Çoklu trend devam formasyonları",
}


def _f(kod, ad, grup, yon, sinyal, yapi, yorum, mum_sayisi):
    return {"kod": kod, "ad": ad, "grup": grup, "yon": yon, "sinyal": sinyal,
            "yapi": yapi, "yorum": yorum, "mum_sayisi": mum_sayisi}


# yon: +1 yükseliş bekler, −1 düşüş bekler, 0 yön iddiası yok
KATALOG = [
    # --- Tekli ---
    _f("cekic", "Çekiç (Hammer)", "tekli", 1, "Yükseliş dönüşü",
       "Üstte küçük gövde, gövdenin en az 2 katı alt fitil, üst fitil yok ya da kısa; düşüşten sonra.",
       "Düşüş dibinde satıcılar fiyatı bastırır ama alıcılar kapanışa kadar geri alır.", 1),
    _f("ters_cekic", "Ters Çekiç (Inverted Hammer)", "tekli", 1, "Yükseliş dönüşü",
       "Altta küçük gövde, uzun üst fitil, alt fitil yok ya da kısa; düşüşten sonra.",
       "Düşüş sonunda alıcıların ilk kez yukarı atak denediğini gösterir; sonraki mumla teyit gerekir.", 1),
    _f("asilan_adam", "Asılan Adam (Hanging Man)", "tekli", -1, "Düşüş dönüşü",
       "Çekiçle aynı şekil, ama yükseliş trendinin zirvesinde.",
       "Yükseliş sırasında sert satış denemesi yaşandığını ve alıcıların zayıfladığını bildirir.", 1),
    _f("kayan_yildiz", "Kayan Yıldız (Shooting Star)", "tekli", -1, "Düşüş dönüşü",
       "Ters çekiçle aynı şekil, ama yükseliş zirvesinde.",
       "Fiyatın gün içi zirveden sert reddedildiğini ve satış baskısının başladığını gösterir.", 1),
    _f("boga_marubozu", "Boğa Marubozu", "tekli", 1, "Güçlü yükseliş",
       "Fitilsiz ya da yok denecek kadar kısa fitilli uzun yeşil gövde.",
       "Açılıştan kapanışa kadar alıcıların tam hâkimiyet kurduğunu gösterir.", 1),
    _f("ayi_marubozu", "Ayı Marubozu", "tekli", -1, "Güçlü düşüş",
       "Fitilsiz ya da yok denecek kadar kısa fitilli uzun kırmızı gövde.",
       "Açılıştan kapanışa kadar satıcıların piyasayı tamamen kontrol ettiğini gösterir.", 1),
    _f("kapanis_marubozu_boga", "Kapanış Marubozu (boğa)", "tekli", 1, "Güçlü yükseliş",
       "Uzun yeşil gövde, kapanış tarafında (üstte) fitil yok; altta fitil olabilir.",
       "Kapanışın günün en yükseğinde olması alıcıların günü tam kontrolle bitirdiğini gösterir.", 1),
    _f("kapanis_marubozu_ayi", "Kapanış Marubozu (ayı)", "tekli", -1, "Güçlü düşüş",
       "Uzun kırmızı gövde, kapanış tarafında (altta) fitil yok; üstte fitil olabilir.",
       "Kapanışın günün en düşüğünde olması satıcıların günü tam kontrolle bitirdiğini gösterir.", 1),
    _f("kemer_boga", "Kemeri Tutma (boğa, Belt Hold)", "tekli", 1, "Dönüş / güç",
       "Günün en düşüğünden açılıp (alt fitil yok) yükselen uzun yeşil gövde; düşüşten sonra.",
       "Trend sonunda alıcıların açılıştan itibaren kontrolü aldığını gösteren dönüş sinyalidir.", 1),
    _f("kemer_ayi", "Kemeri Tutma (ayı, Belt Hold)", "tekli", -1, "Dönüş / güç",
       "Günün en yükseğinden açılıp (üst fitil yok) düşen uzun kırmızı gövde; yükselişten sonra.",
       "Trend sonunda satıcıların açılıştan itibaren kontrolü aldığını gösteren dönüş sinyalidir.", 1),
    _f("tirasli_tepe", "Tıraşlı Tepe (Shaven Head)", "tekli", 1, "Momentum",
       "Yalnız üst fitili olmayan yeşil mum: kapanış günün en yükseğinde.",
       "Kapanışın en yüksek fiyata yapışık olduğunu, alım baskısının sürdüğünü gösterir.", 1),
    _f("tirasli_dip", "Tıraşlı Dip (Shaven Bottom)", "tekli", -1, "Momentum",
       "Yalnız alt fitili olmayan kırmızı mum: kapanış günün en düşüğünde.",
       "Kapanışın en düşük fiyata yapışık olduğunu, satış baskısının sürdüğünü gösterir.", 1),
    _f("topac", "Topaç (Spinning Top)", "tekli", 0, "Kararsızlık",
       "Küçük gövde, gövdeden uzun üst ve alt fitiller.",
       "Mevcut trendin ivme kaybettiğini ve tarafların dengelendiğini işaret eder.", 1),
    _f("yuksek_dalga", "Yüksek Dalga (High Wave)", "tekli", 0, "Yüksek kararsızlık",
       "Çok küçük gövde, aşırı uzun alt ve üst fitiller (günün aralığı ortalamanın 1,3 katından büyük).",
       "Sert gün içi oynaklığa rağmen yön kararı verilemediğini gösterir; trend değişiminin habercisi sayılır.", 1),
    _f("doji", "Standart Doji", "tekli", 0, "Kararsızlık",
       "Açılış ve kapanış eşit ya da çok yakın: artı (+) görünümü.",
       "Alıcı ve satıcı arasında tam denge kurulduğunu gösterir.", 1),
    _f("uzun_bacakli_doji", "Uzun Bacaklı Doji (Rickshaw Man)", "tekli", 0, "Güçlü kararsızlık",
       "Gövdesi ortada, çok uzun üst ve alt fitilli doji.",
       "Zirve ya da diplerde sert yön değişimi öncesi piyasada yön kaybı yaşandığını gösterir.", 1),
    _f("yusufcuk_doji", "Yusufçuk Doji (Dragonfly Doji)", "tekli", 1, "Yükseliş dönüşü",
       "Açılış, kapanış ve en yüksek fiyat eşit; uzun alt fitil (T şekli); düşüşten sonra. TA-Lib'deki Takuri de bu şekildir.",
       "Düşüş dibinde gün içi satışların tamamen karşılandığını gösterir.", 1),
    _f("mezar_tasi_doji", "Mezar Taşı Doji (Gravestone Doji)", "tekli", -1, "Düşüş dönüşü",
       "Açılış, kapanış ve en düşük fiyat eşit; uzun üst fitil (ters T); yükselişten sonra.",
       "Yükseliş tepesinde alıcıların gün içi kazanımlarının tamamını geri verdiğini gösterir.", 1),
    _f("dort_fiyat_doji", "Dört Fiyat Doji (Four-Price Doji)", "tekli", 0, "Sığ piyasa",
       "Açılış, kapanış, en yüksek ve en düşük tamamen eşit (yatay çizgi).",
       "Tavan/taban kilitli hisselerde ya da işlem hacminin neredeyse sıfır olduğu tahtalarda görülür.", 1),
    # --- İkili ---
    _f("yutan_boga", "Boğa Yutan (Bullish Engulfing)", "ikili", 1, "Güçlü yükseliş dönüşü",
       "Küçük kırmızı mumun gövdesini tamamen içine alan büyük yeşil mum; düşüşten sonra.",
       "Düşüş dibinde alıcıların bir önceki günün tüm satışını silip kontrolü aldığını gösterir.", 2),
    _f("yutan_ayi", "Ayı Yutan (Bearish Engulfing)", "ikili", -1, "Güçlü düşüş dönüşü",
       "Küçük yeşil mumun gövdesini tamamen içine alan büyük kırmızı mum; yükselişten sonra.",
       "Yükseliş tepesinde sert dağıtım ve satış baskısının başladığını gösterir.", 2),
    _f("hamile_boga", "Boğa Hamile (Bullish Harami)", "ikili", 1, "Trend dönüşü",
       "Uzun kırmızı mumun gövdesi içinde kalan küçük yeşil mum; düşüşten sonra.",
       "Düşüşün hızının aniden kesildiğini işaret eder; üçüncü mumla teyit gerekir.", 2),
    _f("hamile_ayi", "Ayı Hamile (Bearish Harami)", "ikili", -1, "Trend dönüşü",
       "Uzun yeşil mumun gövdesi içinde kalan küçük kırmızı mum; yükselişten sonra.",
       "Yükselişin hızının aniden kesildiğini işaret eder; üçüncü mumla teyit gerekir.", 2),
    _f("hamile_hac_boga", "Hamile Haç (boğa, Harami Cross)", "ikili", 1, "Güçlü dönüş",
       "Uzun kırmızı mumun gövdesi içinde kalan doji; düşüşten sonra.",
       "Standart hamileye göre çok daha keskin bir trend yorulması sinyalidir.", 2),
    _f("hamile_hac_ayi", "Hamile Haç (ayı, Harami Cross)", "ikili", -1, "Güçlü dönüş",
       "Uzun yeşil mumun gövdesi içinde kalan doji; yükselişten sonra.",
       "Standart hamileye göre çok daha keskin bir trend yorulması sinyalidir.", 2),
    _f("delen_mum", "Delen Mum (Piercing Line)", "ikili", 1, "Yükseliş dönüşü",
       "Uzun kırmızı mumdan sonra aşağı boşlukla açılıp ilk gövdenin orta noktasının üstünde kapanan yeşil mum.",
       "Düşüş trendi dibinde alıcıların güçlü tepki verdiğini gösterir.", 2),
    _f("kara_bulut", "Kara Bulut Örtüsü (Dark Cloud Cover)", "ikili", -1, "Düşüş dönüşü",
       "Uzun yeşil mumdan sonra yukarı boşlukla açılıp ilk gövdenin orta noktasının altında kapanan kırmızı mum.",
       "Zirvede açılış iyimserliğinin satıcılar tarafından sert biçimde bozulduğunu gösterir.", 2),
    _f("cimbiz_dip", "Cımbız Dip (Tweezer Bottom)", "ikili", 1, "Trend dönüşü",
       "Dipleri aynı hizada olan art arda iki mum (kırmızı, sonra yeşil); düşüşten sonra.",
       "Fiyatın aynı destek seviyesinden iki kez reddedildiğini gösterir.", 2),
    _f("cimbiz_tepe", "Cımbız Tepe (Tweezer Top)", "ikili", -1, "Trend dönüşü",
       "Tepeleri aynı hizada olan art arda iki mum (yeşil, sonra kırmızı); yükselişten sonra.",
       "Fiyatın aynı direnç seviyesinden iki kez reddedildiğini gösterir.", 2),
    _f("tekme_boga", "Tekmeleme (boğa, Bullish Kicking)", "ikili", 1, "Çok güçlü dönüş",
       "Ayı marubozudan sonra, arada boşluk bırakarak yukarıda oluşan boğa marubozu.",
       "Piyasa yönünün ani bir haber ya da şokla tamamen tersine döndüğünü gösterir.", 2),
    _f("tekme_ayi", "Tekmeleme (ayı, Bearish Kicking)", "ikili", -1, "Çok güçlü dönüş",
       "Boğa marubozudan sonra, arada boşluk bırakarak aşağıda oluşan ayı marubozu.",
       "Piyasa yönünün ani bir haber ya da şokla tamamen tersine döndüğünü gösterir.", 2),
    _f("karsi_saldiri_boga", "Karşı Saldırı (boğa, Counterattack)", "ikili", 1, "Trend dönüşü",
       "Uzun kırmızı mumdan sonra aynı kapanış fiyatında biten uzun yeşil mum; düşüşten sonra.",
       "Önceki günün sert satışına alıcıların aynı güçle yanıt verdiğini gösterir.", 2),
    _f("karsi_saldiri_ayi", "Karşı Saldırı (ayı, Counterattack)", "ikili", -1, "Trend dönüşü",
       "Uzun yeşil mumdan sonra aynı kapanış fiyatında biten uzun kırmızı mum; yükselişten sonra.",
       "Önceki günün sert alımına satıcıların aynı güçle yanıt verdiğini gösterir.", 2),
    _f("guvercin_yuvasi", "Güvercin Yuvası (Homing Pigeon)", "ikili", 1, "Yükseliş dönüşü",
       "Uzun kırmızı mumun gövdesi içinde kalan küçük ikinci kırmızı mum; düşüşten sonra.",
       "İki mum da kırmızı olsa da satış momentumunun ciddi biçimde zayıfladığını işaret eder.", 2),
    _f("inen_sahin", "İnen Şahin (Descending Hawk)", "ikili", -1, "Düşüş dönüşü",
       "Uzun yeşil mumun gövdesi içinde kalan küçük ikinci yeşil mum; yükselişten sonra.",
       "Alım iştahının azaldığını ve yükselişin tıkanmaya başladığını gösterir.", 2),
    _f("eslesen_dip", "Eşleşen Dip (Matching Low)", "ikili", 1, "Trend dönüşü",
       "Kapanışları aynı seviyede olan iki kırmızı mum; düşüşten sonra.",
       "Satıcıların yeni dip yapamadığını, bölgenin taban oluşturduğunu gösterir.", 2),
    _f("eslesen_tepe", "Eşleşen Tepe (Matching High)", "ikili", -1, "Trend dönüşü",
       "Kapanışları aynı seviyede olan iki yeşil mum; yükselişten sonra.",
       "Alıcıların yeni tepe yapamadığını, bölgenin tavan oluşturduğunu gösterir.", 2),
    _f("ayrilan_boga", "Ayrılan Çizgiler (boğa, Separating Lines)", "ikili", 1, "Trend devamı",
       "Yükselişte kırmızı mumdan sonra aynı açılış fiyatından başlayıp yukarı uzanan uzun yeşil mum.",
       "Kısa bir ters hareketten sonra alıcıların tekrar hâkimiyet kurduğunu gösterir.", 2),
    _f("ayrilan_ayi", "Ayrılan Çizgiler (ayı, Separating Lines)", "ikili", -1, "Trend devamı",
       "Düşüşte yeşil mumdan sonra aynı açılış fiyatından başlayıp aşağı uzanan uzun kırmızı mum.",
       "Kısa bir tepki alımından sonra satıcıların tekrar hâkimiyet kurduğunu gösterir.", 2),
    _f("boyun_ustu", "Boyun Üstü (On-Neck)", "ikili", -1, "Düşüş devamı",
       "Düşüşte uzun kırmızı mumdan sonra aşağı boşlukla açılan yeşil mum, ilk mumun en düşüğü hizasında kapanır.",
       "Delen mum olmaya yetmeyen zayıf tepki alımıdır; genellikle düşüşün süreceğini işaret eder.", 2),
    _f("boyun_ici", "Boyun İçi (In-Neck)", "ikili", -1, "Düşüş devamı",
       "Düşüşte uzun kırmızı mumdan sonra aşağı boşlukla açılan yeşil mum, ilk mumun kapanışının hemen üstünde kapanır.",
       "Delen mum olmaya yetmeyen zayıf tepki alımıdır; genellikle düşüşün süreceğini işaret eder.", 2),
    _f("itme", "İtme (Thrusting)", "ikili", -1, "Düşüş devamı",
       "Düşüşte uzun kırmızı mumdan sonra aşağı boşlukla açılan yeşil mum, ilk gövdenin içine girer ama orta noktasının altında kalır.",
       "Delen mum olmaya yetmeyen tepki alımıdır; genellikle düşüşün süreceğini işaret eder.", 2),
    _f("yukselen_pencere", "Yükselen Pencere (Rising Window)", "ikili", 1, "Trend devamı",
       "Yükselişte iki mum arasında fitillerin bile değmediği yukarı fiyat boşluğu.",
       "Güçlü momentum gösterir; boşluk bölgesi sonraki hareketlerde destek görevi görür.", 2),
    _f("dusen_pencere", "Düşen Pencere (Falling Window)", "ikili", -1, "Trend devamı",
       "Düşüşte iki mum arasında fitillerin bile değmediği aşağı fiyat boşluğu.",
       "Güçlü momentum gösterir; boşluk bölgesi sonraki hareketlerde direnç görevi görür.", 2),
    _f("doji_yildizi_boga", "Doji Yıldızı (boğa, Doji Star)", "ikili", 1, "Dönüş uyarısı",
       "Düşüşte uzun kırmızı mumdan sonra gövdesi aşağı boşlukla ayrılan doji.",
       "Satışın kararsızlığa dönüştüğünü gösterir; sabah doji yıldızının ilk iki mumudur, teyit gerekir.", 2),
    _f("doji_yildizi_ayi", "Doji Yıldızı (ayı, Doji Star)", "ikili", -1, "Dönüş uyarısı",
       "Yükselişte uzun yeşil mumdan sonra gövdesi yukarı boşlukla ayrılan doji.",
       "Alımın kararsızlığa dönüştüğünü gösterir; akşam doji yıldızının ilk iki mumudur, teyit gerekir.", 2),
    # --- Üçlü ve çoklu dönüş ---
    _f("hikkake_boga", "Hikkake (boğa)", "uclu", 1, "Tuzak / dönüş",
       "İçeride kalan bir mumdan (iç çubuk) sonra hem en yükseği hem en düşüğü daha aşağıda olan mum: aşağı kırılım denemesi.",
       "İç çubuktan aşağı kırılımlar sık sık tuzak çıkar; fiyatın geri dönüp yukarı gitmesi beklenir.", 3),
    _f("hikkake_ayi", "Hikkake (ayı)", "uclu", -1, "Tuzak / dönüş",
       "İçeride kalan bir mumdan (iç çubuk) sonra hem en yükseği hem en düşüğü daha yukarıda olan mum: yukarı kırılım denemesi.",
       "İç çubuktan yukarı kırılımlar sık sık tuzak çıkar; fiyatın geri dönüp aşağı gitmesi beklenir.", 3),
    _f("sabah_yildizi", "Sabah Yıldızı (Morning Star)", "uclu", 1, "Güçlü yükseliş dönüşü",
       "Uzun kırmızı mum, altta boşlukla küçük gövdeli yıldız ve ilk mumun gövdesinin ortasını geçen yeşil mum.",
       "Düşüşün bittiğini, kararsızlık evresinden sonra alıcıların kontrolü aldığını gösterir.", 3),
    _f("aksam_yildizi", "Akşam Yıldızı (Evening Star)", "uclu", -1, "Güçlü düşüş dönüşü",
       "Uzun yeşil mum, üstte boşlukla küçük gövdeli yıldız ve ilk mumun gövdesinin ortasının altına inen kırmızı mum.",
       "Zirvede yorulma sonrası sert satış dalgasının başladığını gösterir.", 3),
    _f("sabah_doji_yildizi", "Sabah Doji Yıldızı", "uclu", 1, "Çok güçlü dönüş",
       "Sabah yıldızı, ortadaki mum doji.",
       "Standart yıldızdan daha net kararsızlık ve dönüş sinyali üretir.", 3),
    _f("aksam_doji_yildizi", "Akşam Doji Yıldızı", "uclu", -1, "Çok güçlü dönüş",
       "Akşam yıldızı, ortadaki mum doji.",
       "Standart yıldızdan daha net kararsızlık ve dönüş sinyali üretir.", 3),
    _f("terk_bebek_boga", "Terk Edilmiş Bebek (boğa, Abandoned Baby)", "uclu", 1, "En güçlü dönüş",
       "Düşüşte ortadaki doji hem önceki hem sonraki mumla fitiller dahil boşluk bırakır, üçüncü mum yeşil.",
       "Nadir görülür; trendin kesin ve sert biçimde yön değiştirdiğini işaret eder.", 3),
    _f("terk_bebek_ayi", "Terk Edilmiş Bebek (ayı, Abandoned Baby)", "uclu", -1, "En güçlü dönüş",
       "Yükselişte ortadaki doji hem önceki hem sonraki mumla fitiller dahil boşluk bırakır, üçüncü mum kırmızı.",
       "Nadir görülür; trendin kesin ve sert biçimde yön değiştirdiğini işaret eder.", 3),
    _f("uc_beyaz_asker", "Üç Beyaz Asker (Three White Soldiers)", "uclu", 1, "Güçlü yükseliş",
       "Her biri bir öncekinin gövdesi içinden açılıp en yükseğe yakın kapanan art arda üç uzun yeşil mum.",
       "İstikrarlı alımlarla yeni yükseliş trendinin başladığını gösterir.", 3),
    _f("uc_kara_karga", "Üç Kara Karga (Three Black Crows)", "uclu", -1, "Güçlü düşüş",
       "Her biri bir öncekinin gövdesi içinden açılıp en düşüğe yakın kapanan art arda üç uzun kırmızı mum.",
       "Sert ve kararlı satış dalgasının başladığını bildirir.", 3),
    _f("ozdes_uc_karga", "Özdeş Üç Karga (Identical Three Crows)", "uclu", -1, "Sert düşüş",
       "Her yeni kırmızı mum bir öncekinin kapanışından açılır.",
       "Gün içi tepki alımı bile olmadan süren panik satışını gösterir.", 3),
    _f("uc_icten_yukari", "Üç İçten Yukarı (Three Inside Up)", "uclu", 1, "Teyitli dönüş",
       "Boğa hamileden sonra ilk mumun açılışının üstünde kapanan üçüncü mum.",
       "Hamilenin belirsizliğini ortadan kaldıran doğrulanmış dönüş yapısıdır.", 3),
    _f("uc_icten_asagi", "Üç İçten Aşağı (Three Inside Down)", "uclu", -1, "Teyitli dönüş",
       "Ayı hamileden sonra ilk mumun açılışının altında kapanan üçüncü mum.",
       "Hamilenin belirsizliğini ortadan kaldıran doğrulanmış dönüş yapısıdır.", 3),
    _f("uc_distan_yukari", "Üç Dıştan Yukarı (Three Outside Up)", "uclu", 1, "Teyitli dönüş",
       "Boğa yutandan sonra daha yukarıda kapanan üçüncü mum.",
       "Yutan mum sinyalinin boğa tuzağı olmadığını onaylar.", 3),
    _f("uc_distan_asagi", "Üç Dıştan Aşağı (Three Outside Down)", "uclu", -1, "Teyitli dönüş",
       "Ayı yutandan sonra daha aşağıda kapanan üçüncü mum.",
       "Yutan mum sinyalinin ayı tuzağı olmadığını onaylar.", 3),
    _f("uclu_yildiz_boga", "Üçlü Yıldız (boğa, Tri-Star)", "uclu", 1, "Nadir dönüş",
       "Düşüşte art arda üç doji; ortadaki aşağı boşlukla ayrılır.",
       "Uzun süreli düşüşün tamamen tükendiğini gösterir.", 3),
    _f("uclu_yildiz_ayi", "Üçlü Yıldız (ayı, Tri-Star)", "uclu", -1, "Nadir dönüş",
       "Yükselişte art arda üç doji; ortadaki yukarı boşlukla ayrılır.",
       "Uzun süreli yükselişin tamamen tükendiğini gösterir.", 3),
    _f("ilerleme_blogu", "İlerleme Bloğu (Advance Block)", "uclu", -1, "Düşüş uyarısı",
       "Art arda üç yeşil mum; her yeni gövde küçülür, üst fitiller uzar.",
       "Üç beyaz askere benzer ama alıcıların her adımda güç kaybettiğini, kâr satışının yaklaştığını gösterir.", 3),
    _f("duraksama", "Duraksama (Deliberation / Stalled Pattern)", "uclu", -1, "Yükseliş sonu",
       "İki uzun yeşil mumdan sonra üçüncü mumun küçük gövdeli (topaç/yıldız) kalması.",
       "Yükseliş ivmesinin tıkandığını ve düzeltme riskinin arttığını bildirir.", 3),
    _f("cubuk_sandvic", "Çubuk Sandviç (Stick Sandwich)", "uclu", 1, "Yükseliş dönüşü",
       "İki kırmızı mumun arasında yeşil mum; kırmızıların kapanışları aynı seviyede.",
       "Destek seviyesinin iki kez başarıyla korunduğunu gösterir.", 3),
    _f("uc_nehir", "Eşsiz Üç Nehir Dibi (Unique Three River Bottom)", "uclu", 1, "Yükseliş dönüşü",
       "Uzun kırmızı mum, yeni dip yapan küçük kırmızı çekiç ve onun dibine inmeyen küçük yeşil mum.",
       "Düşüş baskısının kademeli olarak eridiğini gösterir.", 3),
    _f("bosluklu_iki_karga", "Yukarı Boşluklu İki Karga (Upside Gap Two Crows)", "uclu", -1, "Düşüş dönüşü",
       "Uzun yeşil mumdan sonra yukarı boşluklu küçük kırmızı mum ve onu içine alan ikinci kırmızı mum.",
       "Zirvede açılan boşluğun alıcılar tarafından korunamadığını gösterir.", 3),
    _f("iki_karga", "İki Karga (Two Crows)", "uclu", -1, "Düşüş dönüşü",
       "Uzun yeşil mum, yukarı boşluklu kırmızı mum, sonra onun gövdesinden açılıp ilk mumun gövdesine inen kırmızı mum.",
       "Zirvedeki boşluğun hızla geri verilmesi, satıcıların güç kazandığını gösterir.", 3),
    _f("guneyde_uc_yildiz", "Güneyde Üç Yıldız (Three Stars in the South)", "uclu", 1, "Yükseliş dönüşü",
       "Düşüşte uzun alt fitilli uzun kırmızı mum, daha küçük ve dibi daha yukarıda kırmızı mum, sonra fitilsiz küçük kırmızı mum.",
       "Her mum bir öncekinden küçük ve dibi yukarıda: satış baskısının tükendiğini gösterir.", 3),
    _f("kirlangic", "Kırlangıç Yavrusunu Gizleme (Concealing Baby Swallow)", "uclu", 1, "Yükseliş dönüşü",
       "Düşüşte iki kırmızı marubozu, aşağı boşlukla açılıp uzun üst fitille ikincinin gövdesine uzanan kırmızı mum ve onu fitilleriyle yutan dördüncü kırmızı mum.",
       "Tamamı kırmızı olsa da satıcıların tükenişini gösteren nadir bir dip formasyonudur.", 4),
    _f("kopus_boga", "Kopuş (boğa, Breakaway)", "uclu", 1, "Dönüş",
       "Düşüşte uzun kırmızı mum, aşağı boşluklu kırmızı mum, düşmeye devam eden iki mum ve boşluğun içinde kapanan uzun yeşil mum (5 mum).",
       "Hızlanan düşüşün sonunda boşluğun doldurulmaya başlaması dönüşün işaretidir.", 5),
    _f("kopus_ayi", "Kopuş (ayı, Breakaway)", "uclu", -1, "Dönüş",
       "Yükselişte uzun yeşil mum, yukarı boşluklu yeşil mum, yükselmeye devam eden iki mum ve boşluğun içinde kapanan uzun kırmızı mum (5 mum).",
       "Hızlanan yükselişin sonunda boşluğun doldurulmaya başlaması dönüşün işaretidir.", 5),
    _f("merdiven_dip", "Merdiven Dip (Ladder Bottom)", "uclu", 1, "Güçlü dönüş",
       "Üç düşen kırmızı mum, üst fitilli dördüncü kırmızı mum ve onun gövdesinin üstünden açılıp en yükseğini geçen yeşil mum (5 mum).",
       "Aşırı satım bölgesinde pozisyon değişimini işaret eder.", 5),
    _f("merdiven_tepe", "Merdiven Tepe (Ladder Top)", "uclu", -1, "Güçlü dönüş",
       "Üç yükselen yeşil mum, alt fitilli dördüncü yeşil mum ve onun gövdesinin altından açılıp en düşüğünü kıran kırmızı mum (5 mum).",
       "Aşırı alım bölgesinde pozisyon değişimini işaret eder.", 5),
    # --- Devam ---
    _f("yukselen_uc_metod", "Yükselen Üç Metod (Rising Three Methods)", "devam", 1, "Yükseliş devamı",
       "Uzun yeşil mum, onun aralığında kalan 3 küçük kırmızı düzeltme mumu ve ilk mumun üstünde kapanan uzun yeşil mum.",
       "Kâr satışlarının ana yükselişi bozamadığını, alıcıların tekrar devreye girdiğini gösterir.", 5),
    _f("dusen_uc_metod", "Düşen Üç Metod (Falling Three Methods)", "devam", -1, "Düşüş devamı",
       "Uzun kırmızı mum, onun aralığında kalan 3 küçük yeşil tepki mumu ve ilk mumun altında kapanan uzun kırmızı mum.",
       "Tepki alımlarının zayıf kaldığını ve satış dalgasının sürdüğünü gösterir.", 5),
    _f("mat_tutma", "Mat Tutma (Mat Hold)", "devam", 1, "Güçlü yükseliş devamı",
       "Uzun yeşil mum, yukarı boşlukla başlayan ve ilk gövdenin üst yarısında kalan 3 küçük mum, sonra en yüksekleri aşan yeşil mum.",
       "Satıcıların fiyatı ilk mumun içine bile çekemediğini gösteren çok güçlü devam yapısıdır.", 5),
    _f("tasuki_yukari", "Yukarı Boşluklu Tasuki (Upside Tasuki Gap)", "devam", 1, "Trend devamı",
       "Boşluklu iki yeşil mumdan sonra gelen kırmızı mum boşluğun içine girer ama kapatamaz.",
       "Boşluk bölgesinin güçlü destek olarak çalıştığını teyit eder.", 3),
    _f("tasuki_asagi", "Aşağı Boşluklu Tasuki (Downside Tasuki Gap)", "devam", -1, "Trend devamı",
       "Boşluklu iki kırmızı mumdan sonra gelen yeşil mum boşluğun içine girer ama kapatamaz.",
       "Boşluk bölgesinin güçlü direnç olarak çalıştığını teyit eder.", 3),
    _f("yan_yana_yukari", "Yan Yana Beyaz Çizgiler (yukarı)", "devam", 1, "Trend devamı",
       "Yukarı boşluktan sonra benzer boyut ve açılışta art arda iki yeşil mum.",
       "Yükseliş trendinde alım ilgisinin istikrarlı sürdüğünü gösterir.", 3),
    _f("yan_yana_asagi", "Yan Yana Beyaz Çizgiler (aşağı)", "devam", -1, "Trend devamı",
       "Aşağı boşluktan sonra benzer boyut ve açılışta art arda iki yeşil mum.",
       "Düşüş trendinde kısa pozisyon kapatma tepkisinden sonra düşüşün süreceğini gösterir.", 3),
    _f("uc_cizgili_vurus_boga", "Üç Çizgili Vuruş (boğa, Three-Line Strike)", "devam", 1, "Trend devamı",
       "Art arda üç yükselen yeşil mumdan sonra üçünü tek seferde yutan dev kırmızı mum.",
       "İlk bakışta dönüş gibi görünse de ani stop patlatma hareketi sayılır; ana trend yönünde devam beklenir.", 4),
    _f("uc_cizgili_vurus_ayi", "Üç Çizgili Vuruş (ayı, Three-Line Strike)", "devam", -1, "Trend devamı",
       "Art arda üç düşen kırmızı mumdan sonra üçünü tek seferde yutan dev yeşil mum.",
       "İlk bakışta dönüş gibi görünse de ani stop patlatma hareketi sayılır; ana trend yönünde devam beklenir.", 4),
    _f("bosluklu_uc_yukari", "Yukarı Boşluklu Üç Metod (Upside Gap Three Methods)", "devam", 1, "Yükseliş devamı",
       "Boşluklu iki yeşil mumdan sonra boşluğu kapatıp ilk gövdenin içinde kapanan kırmızı mum.",
       "Boşluğun doldurulması kâr satışıdır; ana yükselişin süreceği beklenir.", 3),
    _f("bosluklu_uc_asagi", "Aşağı Boşluklu Üç Metod (Downside Gap Three Methods)", "devam", -1, "Düşüş devamı",
       "Boşluklu iki kırmızı mumdan sonra boşluğu kapatıp ilk gövdenin içinde kapanan yeşil mum.",
       "Boşluğun doldurulması tepki alımıdır; ana düşüşün süreceği beklenir.", 3),
]
KODLAR = [f["kod"] for f in KATALOG]
SOZLUK = {f["kod"]: f for f in KATALOG}


def _cubuklar(df: pd.DataFrame) -> pd.DataFrame:
    o, h, l, c = (df[k].astype(float) for k in ("acilis", "en_yuksek", "en_dusuk", "kapanis"))
    g = (c - o).abs()
    ar = h - l
    gu = pd.concat([o, c], axis=1).max(axis=1)
    ga = pd.concat([o, c], axis=1).min(axis=1)
    og = g.shift(1).rolling(ORT_GUN, min_periods=ORT_GUN).mean()
    oa = ar.shift(1).rolling(ORT_GUN, min_periods=ORT_GUN).mean()
    return pd.DataFrame({"o": o, "h": h, "l": l, "c": c, "g": g, "ar": ar, "gu": gu, "ga": ga,
                         "ust": h - gu, "alt": ga - l, "og": og, "oa": oa,
                         "hacim": df["hacim"].astype(float) if "hacim" in df else 1.0})


def _mum(b: pd.DataFrame, k: int) -> SimpleNamespace:
    """k gün önceki mumun özellikleri (bugünün satırına hizalı)."""
    s = b.shift(k)
    m = SimpleNamespace(**{a: s[a] for a in s.columns})
    m.yesil = (s["c"] > s["o"]).fillna(False)
    m.kirmizi = (s["c"] < s["o"]).fillna(False)
    m.uzun = (s["g"] > UZUN_KAT * s["og"]).fillna(False)
    m.kisa = (s["g"] < KISA_KAT * s["og"]).fillna(False)
    m.doji = ((s["ar"] > 0) & (s["g"] <= DOJI_PAY * s["ar"])).fillna(False)
    m.orta = (s["o"] + s["c"]) / 2
    m.maru = m.uzun & (s["ust"] <= ESIT_PAY * s["ar"]) & (s["alt"] <= ESIT_PAY * s["ar"])
    return m


def tespit(df: pd.DataFrame) -> pd.DataFrame:
    """Her gün için her formasyonun var/yok tablosu (kolonlar KODLAR sırasıyla).
    Değer, formasyonun SON mumu o gün oluştuysa True'dur."""
    b = _cubuklar(df)
    c = b["c"]
    m0, m1, m2, m3, m4 = (_mum(b, k) for k in range(5))
    tol = ESIT_PAY * b["oa"]

    def esit(x, y):
        return ((x - y).abs() <= tol).fillna(False)

    def dus(n):  # formasyonun ilk mumundan önce düşüş
        return (c.shift(n) < c.shift(n + TREND_GUN)).fillna(False)

    def yuk(n):
        return (c.shift(n) > c.shift(n + TREND_GUN)).fillna(False)

    def icinde(x, alt, ust):
        return (x >= alt) & (x <= ust)

    a = m0  # bugün
    r = {}
    # --- Tekli ---
    kucuk = ~a.doji & (a.g <= a.ar / 3)
    cekic_sekli = kucuk & (a.alt >= 2 * a.g) & (a.ust <= DOJI_PAY * a.ar)
    ters_sekli = kucuk & (a.ust >= 2 * a.g) & (a.alt <= DOJI_PAY * a.ar)
    r["cekic"] = cekic_sekli & dus(1)
    r["ters_cekic"] = ters_sekli & dus(1)
    r["asilan_adam"] = cekic_sekli & yuk(1)
    r["kayan_yildiz"] = ters_sekli & yuk(1)
    r["boga_marubozu"] = a.maru & a.yesil
    r["ayi_marubozu"] = a.maru & a.kirmizi
    ust_yok = a.ust <= ESIT_PAY * a.ar
    alt_yok = a.alt <= ESIT_PAY * a.ar
    r["kapanis_marubozu_boga"] = a.uzun & a.yesil & ust_yok & ~alt_yok
    r["kapanis_marubozu_ayi"] = a.uzun & a.kirmizi & alt_yok & ~ust_yok
    r["kemer_boga"] = a.uzun & a.yesil & alt_yok & ~ust_yok & dus(1)
    r["kemer_ayi"] = a.uzun & a.kirmizi & ust_yok & ~alt_yok & yuk(1)
    r["tirasli_tepe"] = ~a.doji & ~a.uzun & a.yesil & ust_yok & ~alt_yok
    r["tirasli_dip"] = ~a.doji & ~a.uzun & a.kirmizi & alt_yok & ~ust_yok
    r["topac"] = kucuk & (a.ust > a.g) & (a.alt > a.g)
    r["yuksek_dalga"] = (~a.doji & (a.g <= 0.2 * a.ar) & (a.ust >= 0.35 * a.ar)
                         & (a.alt >= 0.35 * a.ar) & (a.ar >= UZUN_KAT * a.oa))
    r["doji"] = a.doji
    r["uzun_bacakli_doji"] = (a.doji & (a.ust >= 0.35 * a.ar) & (a.alt >= 0.35 * a.ar)
                              & (a.ar >= UZUN_KAT * a.oa))
    r["yusufcuk_doji"] = a.doji & (a.ust <= DOJI_PAY * a.ar) & dus(1)
    r["mezar_tasi_doji"] = a.doji & (a.alt <= DOJI_PAY * a.ar) & yuk(1)
    r["dort_fiyat_doji"] = (a.ar == 0) & (a.h > 0) & (b["hacim"] > 0)

    # --- İkili: p = dün, a = bugün ---
    p = m1
    govde_icinde = (a.gu <= p.gu) & (a.ga >= p.ga)
    r["yutan_boga"] = p.kirmizi & a.yesil & (a.o <= p.c) & (a.c >= p.o) & (a.g > p.g) & dus(2)
    r["yutan_ayi"] = p.yesil & a.kirmizi & (a.o >= p.c) & (a.c <= p.o) & (a.g > p.g) & yuk(2)
    r["hamile_boga"] = (p.kirmizi & p.uzun & a.yesil & ~a.doji & govde_icinde
                        & (a.g <= 0.5 * p.g) & dus(2))
    r["hamile_ayi"] = (p.yesil & p.uzun & a.kirmizi & ~a.doji & govde_icinde
                       & (a.g <= 0.5 * p.g) & yuk(2))
    r["hamile_hac_boga"] = p.kirmizi & p.uzun & a.doji & govde_icinde & dus(2)
    r["hamile_hac_ayi"] = p.yesil & p.uzun & a.doji & govde_icinde & yuk(2)
    r["delen_mum"] = (p.kirmizi & p.uzun & a.yesil & (a.o < p.l) & (a.c > p.orta)
                      & (a.c < p.o) & dus(2))
    r["kara_bulut"] = (p.yesil & p.uzun & a.kirmizi & (a.o > p.h) & (a.c < p.orta)
                       & (a.c > p.o) & yuk(2))
    r["cimbiz_dip"] = p.kirmizi & a.yesil & esit(a.l, p.l) & dus(2)
    r["cimbiz_tepe"] = p.yesil & a.kirmizi & esit(a.h, p.h) & yuk(2)
    r["tekme_boga"] = p.maru & p.kirmizi & a.maru & a.yesil & (a.l > p.h)
    r["tekme_ayi"] = p.maru & p.yesil & a.maru & a.kirmizi & (a.h < p.l)
    r["karsi_saldiri_boga"] = p.kirmizi & p.uzun & a.yesil & a.uzun & esit(a.c, p.c) & dus(2)
    r["karsi_saldiri_ayi"] = p.yesil & p.uzun & a.kirmizi & a.uzun & esit(a.c, p.c) & yuk(2)
    r["guvercin_yuvasi"] = (p.kirmizi & p.uzun & a.kirmizi & govde_icinde & (a.g < p.g)
                            & dus(2))
    r["inen_sahin"] = p.yesil & p.uzun & a.yesil & govde_icinde & (a.g < p.g) & yuk(2)
    r["eslesen_dip"] = p.kirmizi & a.kirmizi & esit(a.c, p.c) & dus(2)
    r["eslesen_tepe"] = p.yesil & a.yesil & esit(a.c, p.c) & yuk(2)
    r["ayrilan_boga"] = p.kirmizi & a.yesil & a.uzun & esit(a.o, p.o) & yuk(2)
    r["ayrilan_ayi"] = p.yesil & a.kirmizi & a.uzun & esit(a.o, p.o) & dus(2)
    boyun = p.kirmizi & p.uzun & a.yesil & (a.o < p.l) & dus(2)
    r["boyun_ustu"] = boyun & esit(a.c, p.l)
    r["boyun_ici"] = boyun & (a.c >= p.c) & (a.c <= p.c + 0.1 * p.g)
    r["itme"] = boyun & (a.c > p.c + 0.1 * p.g) & (a.c < p.orta)
    r["yukselen_pencere"] = (a.l > p.h) & yuk(2)
    r["dusen_pencere"] = (a.h < p.l) & dus(2)
    r["doji_yildizi_boga"] = p.kirmizi & p.uzun & a.doji & (a.gu < p.c) & dus(2)
    r["doji_yildizi_ayi"] = p.yesil & p.uzun & a.doji & (a.ga > p.c) & yuk(2)

    # --- Üçlü: x = 2 gün önce, y = dün, z = bugün ---
    x, y, z = m2, m1, m0
    ic_cubuk = (y.h < x.h) & (y.l > x.l)
    r["hikkake_boga"] = ic_cubuk & (z.h < y.h) & (z.l < y.l)
    r["hikkake_ayi"] = ic_cubuk & (z.h > y.h) & (z.l > y.l)
    sabah = x.kirmizi & x.uzun & y.kisa & (y.gu < x.c) & z.yesil & (z.c > x.orta) & dus(3)
    aksam = x.yesil & x.uzun & y.kisa & (y.ga > x.c) & z.kirmizi & (z.c < x.orta) & yuk(3)
    r["sabah_yildizi"] = sabah & ~y.doji
    r["aksam_yildizi"] = aksam & ~y.doji
    r["sabah_doji_yildizi"] = sabah & y.doji
    r["aksam_doji_yildizi"] = aksam & y.doji
    r["terk_bebek_boga"] = (x.kirmizi & x.uzun & y.doji & (y.h < x.l) & z.yesil & (z.l > y.h)
                            & (z.c > x.orta) & dus(3))
    r["terk_bebek_ayi"] = (x.yesil & x.uzun & y.doji & (y.l > x.h) & z.kirmizi & (z.h < y.l)
                           & (z.c < x.orta) & yuk(3))
    uc = [x, y, z]
    r["uc_beyaz_asker"] = (
        np.logical_and.reduce([m.yesil & ~m.kisa & (m.ust <= 0.2 * m.ar) for m in uc])
        & icinde(y.o, x.o, x.c) & icinde(z.o, y.o, y.c) & (y.c > x.c) & (z.c > y.c))
    r["uc_kara_karga"] = (
        np.logical_and.reduce([m.kirmizi & ~m.kisa & (m.alt <= 0.2 * m.ar) for m in uc])
        & icinde(y.o, x.c, x.o) & icinde(z.o, y.c, y.o) & (y.c < x.c) & (z.c < y.c))
    r["ozdes_uc_karga"] = (
        np.logical_and.reduce([m.kirmizi & ~m.kisa for m in uc])
        & esit(y.o, x.c) & esit(z.o, y.c) & (y.c < x.c) & (z.c < y.c))
    y_icinde_x = (y.gu <= x.gu) & (y.ga >= x.ga) & (y.g <= 0.5 * x.g)
    r["uc_icten_yukari"] = (x.kirmizi & x.uzun & y.yesil & y_icinde_x & (z.c > x.o)
                            & dus(3))
    r["uc_icten_asagi"] = (x.yesil & x.uzun & y.kirmizi & y_icinde_x & (z.c < x.o) & yuk(3))
    r["uc_distan_yukari"] = (x.kirmizi & y.yesil & (y.o <= x.c) & (y.c >= x.o) & (y.g > x.g)
                             & (z.c > y.c) & dus(3))
    r["uc_distan_asagi"] = (x.yesil & y.kirmizi & (y.o >= x.c) & (y.c <= x.o) & (y.g > x.g)
                            & (z.c < y.c) & yuk(3))
    uc_doji = x.doji & y.doji & z.doji
    r["uclu_yildiz_boga"] = uc_doji & (y.gu < x.ga) & (y.gu < z.ga) & dus(3)
    r["uclu_yildiz_ayi"] = uc_doji & (y.ga > x.gu) & (y.ga > z.gu) & yuk(3)
    r["ilerleme_blogu"] = (x.yesil & y.yesil & z.yesil & (y.c > x.c) & (z.c > y.c)
                           & icinde(y.o, x.o, x.c) & icinde(z.o, y.o, y.c)
                           & (y.g < x.g) & (z.g < y.g) & (y.ust > x.ust) & (z.ust > y.ust)
                           & yuk(3))
    r["duraksama"] = (x.yesil & x.uzun & y.yesil & y.uzun & (y.c > x.c) & z.yesil & z.kisa
                      & (z.o >= y.c - tol) & (z.c > y.c) & yuk(3))
    r["cubuk_sandvic"] = (x.kirmizi & y.yesil & (y.l > x.c) & z.kirmizi & esit(z.c, x.c)
                          & dus(3))
    r["uc_nehir"] = (x.kirmizi & x.uzun & y.kirmizi & (y.o <= x.o) & (y.c >= x.c) & (y.l < x.l)
                     & (y.alt >= 2 * y.g) & z.yesil & z.kisa & (z.c < y.c) & (z.l >= y.l)
                     & dus(3))
    iki_karga_bas = x.yesil & x.uzun & y.kirmizi & (y.ga > x.c) & z.kirmizi & yuk(3)
    r["bosluklu_iki_karga"] = iki_karga_bas & (z.o > y.o) & (z.c < y.c)
    r["iki_karga"] = (iki_karga_bas & (z.o < y.o) & (z.o > y.c) & (z.c > x.o) & (z.c < x.c))
    r["guneyde_uc_yildiz"] = (
        x.kirmizi & x.uzun & (x.alt >= 0.5 * x.g)
        & y.kirmizi & (y.g < x.g) & (y.o <= x.o) & (y.l > x.l)
        & z.kirmizi & z.kisa & (z.ust <= DOJI_PAY * z.ar) & (z.alt <= DOJI_PAY * z.ar)
        & (z.h <= y.h) & (z.l >= y.l) & dus(3))

    # --- Dört mumlu: w, x, y, z ---
    w = m3
    r["kirlangic"] = (w.maru & w.kirmizi & x.maru & x.kirmizi & y.kirmizi & (y.o < x.c)
                      & (y.h > x.c) & z.kirmizi & (z.o > y.h) & (z.c < y.l) & dus(4))
    r["uc_cizgili_vurus_boga"] = (w.yesil & x.yesil & y.yesil & (x.c > w.c) & (y.c > x.c)
                                  & z.kirmizi & (z.o > y.c) & (z.c < w.o))
    r["uc_cizgili_vurus_ayi"] = (w.kirmizi & x.kirmizi & y.kirmizi & (x.c < w.c) & (y.c < x.c)
                                 & z.yesil & (z.o < y.c) & (z.c > w.o))

    # --- Beş mumlu: v, w, x, y, z ---
    v = m4
    r["kopus_boga"] = (v.kirmizi & v.uzun & w.kirmizi & (w.gu < v.ga)
                       & (x.h < w.h) & (x.l < w.l) & y.kirmizi & (y.h < x.h) & (y.l < x.l)
                       & z.yesil & (z.c > w.o) & (z.c < v.c) & dus(5))
    r["kopus_ayi"] = (v.yesil & v.uzun & w.yesil & (w.ga > v.gu)
                      & (x.h > w.h) & (x.l > w.l) & y.yesil & (y.h > x.h) & (y.l > x.l)
                      & z.kirmizi & (z.c < w.o) & (z.c > v.c) & yuk(5))
    r["merdiven_dip"] = (v.kirmizi & w.kirmizi & x.kirmizi & (w.o < v.o) & (x.o < w.o)
                         & (w.c < v.c) & (x.c < w.c) & y.kirmizi & (y.ust > y.g)
                         & z.yesil & (z.o > y.o) & (z.c > y.h) & dus(5))
    r["merdiven_tepe"] = (v.yesil & w.yesil & x.yesil & (w.o > v.o) & (x.o > w.o)
                          & (w.c > v.c) & (x.c > w.c) & y.yesil & (y.alt > y.g)
                          & z.kirmizi & (z.o < y.o) & (z.c < y.l) & yuk(5))
    ara = [w, x, y]
    r["yukselen_uc_metod"] = (
        v.yesil & v.uzun
        & np.logical_and.reduce([m.kirmizi & m.kisa & (m.h <= v.h) & (m.l >= v.l) for m in ara])
        & (x.c < w.c) & (y.c < x.c) & z.yesil & z.uzun & (z.o > y.c) & (z.c > v.c) & yuk(5))
    r["dusen_uc_metod"] = (
        v.kirmizi & v.uzun
        & np.logical_and.reduce([m.yesil & m.kisa & (m.h <= v.h) & (m.l >= v.l) for m in ara])
        & (x.c > w.c) & (y.c > x.c) & z.kirmizi & z.uzun & (z.o < y.c) & (z.c < v.c) & dus(5))
    r["mat_tutma"] = (
        v.yesil & v.uzun & (w.ga > v.c)
        & np.logical_and.reduce([m.kisa & (m.ga > v.orta) for m in ara])
        & z.yesil & (z.o > y.c)
        & (z.c > pd.concat([w.h, x.h, y.h], axis=1).max(axis=1)) & yuk(5))

    # --- Üç mumlu devam ---
    r["tasuki_yukari"] = (x.yesil & y.yesil & (y.ga > x.gu) & z.kirmizi
                          & icinde(z.o, y.o, y.c) & (z.c < y.ga) & (z.c > x.gu) & yuk(3))
    r["tasuki_asagi"] = (x.kirmizi & y.kirmizi & (y.gu < x.ga) & z.yesil
                         & icinde(z.o, y.c, y.o) & (z.c > y.gu) & (z.c < x.ga) & dus(3))
    benzer = ((y.g - z.g).abs() <= 0.25 * pd.concat([y.g, z.g], axis=1).max(axis=1))
    yan_yana = y.yesil & z.yesil & esit(z.o, y.o) & benzer
    r["yan_yana_yukari"] = yan_yana & (y.ga > x.gu) & (z.ga > x.gu) & yuk(3)
    r["yan_yana_asagi"] = yan_yana & (y.gu < x.ga) & (z.gu < x.ga) & dus(3)
    r["bosluklu_uc_yukari"] = (x.yesil & y.yesil & (y.ga > x.gu) & z.kirmizi
                               & icinde(z.o, y.o, y.c) & icinde(z.c, x.o, x.c) & yuk(3))
    r["bosluklu_uc_asagi"] = (x.kirmizi & y.kirmizi & (y.gu < x.ga) & z.yesil
                              & icinde(z.o, y.c, y.o) & icinde(z.c, x.c, x.o) & dus(3))

    sonuc = pd.DataFrame({k: pd.Series(np.asarray(r[k], dtype=bool), index=df.index)
                          for k in KODLAR}, index=df.index)
    return sonuc.fillna(False).astype(bool)
