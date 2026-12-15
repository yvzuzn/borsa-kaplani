# Borsa Kaplanı – Uygulama Planı (Sürüm 2: iPhone web uygulaması)

> **Uygulayıcı için:** Bu planı görev görev uygula (superpowers:executing-plans veya superpowers:subagent-driven-development). Her görev bittiğinde başındaki `- [ ]` işaretini `- [x]` yap (CLAUDE.md kuralı). **Yavuz "başla" diyene kadar kod yazılmaz.**

**Amaç:** Borsa İstanbul hisselerini izleyen, teknik göstergelerle yorumlayan, her hisse için kısa ve uzun vadeli görünüm veren, portföy kâr/zararını gösteren ve iPhone 15'te uygulama gibi çalışan ücretsiz bir web uygulaması (PWA).

**Mimari:** Python toplayıcı GitHub Actions'ta günde 4 kez çalışır. yfinance'tan veri çeker, göstergeleri ve puanları hesaplar, sonuçları JSON dosyaları olarak üretir ve web uygulamasıyla birlikte Cloudflare Pages'e yayınlar. Web uygulaması (Vite + saf JavaScript) bu JSON'ları okur. Portföy yalnızca telefonda (IndexedDB) saklanır.

**Teknoloji:** Python 3.11+, pandas, yfinance, SQLite, pytest · Node 20+, Vite, Vitest + jsdom, lightweight-charts, vite-plugin-pwa · GitHub Actions, Cloudflare Pages (hepsi ücretsiz katman).

**Tasarım:** [docs/tasarim.md](docs/tasarim.md) (sürüm 2) – her görevde bu belge esas alınır.

**Görev boyutu:** Her görev yaklaşık 30 dakikalıktır ve TDD sırasıyla yapılır: önce başarısız test, sonra kod, sonra testlerin geçtiğinin görülmesi, sonra commit.

## Genel kurallar (her görev için geçerli)

- Hiçbir parça ücretli bir hizmete bağlı olamaz.
- Klasörler: `src/` Python, `tests/` pytest, `web/` PWA, `web/tests/` Vitest, `data/` yerel veri (git'e girmez), `.github/workflows/`.
- BIST sembolleri Python tarafında `.IS` sonekiyle tutulur (`THYAO.IS`). JSON'da ve ekranda soneksiz gösterilir (`THYAO`).
- Testlerde ağ yok: Python'da yfinance, web'de `fetch` mock'lanır.
- Yeni paket eklenirse `requirements.txt` veya `web/package.json` güncellenir. Python yalnızca venv içinde çalışır.
- Ekrandaki tüm metinler Türkçedir. Sayılar Türkçe biçimde gösterilir (`1.234,56 TL`, `+%8,9`).
- Her ekranın altında şu metin bulunur: **"Bu uygulamadaki yorum ve tahminler bilgilendirme amaçlıdır, yatırım tavsiyesi değildir."**
- Görünüm dili: "Olumlu görünüm / Nötr / Olumsuz görünüm". "AL" veya "SAT" kullanılmaz.
- Eşikler ve ağırlıklar Python'da yalnızca `src/ayarlar.py`, web'de yalnızca `web/src/ayarlar.js` içinde tanımlanır.
- Portföy verisi hiçbir ağ isteğinde gönderilmez.

## İnceleme odağı (testlerde kolayca kaçabilecek durumlar)

1. **yfinance'ın boş veya eksik veri döndürmesi.** Beklenen: o hisse atlanır, `meta.json`'da sayılır, toplayıcı çökmez. Hepsi boşsa önceki yayın bozulmaz. → Görev 1.6, 1.8, 1.10.
2. **200 günden kısa geçmiş.** Beklenen: SMA200 kuralları "yetersiz veri" gerekçesi üretir, puana katılmaz. → Görev 2.4, 5.2, 5.3.
3. **Telefon çevrimdışı veya veri alınamıyor.** Beklenen: son kayıtlı veri ve "Çevrimdışı – son veri: SS:DD" gösterilir, uygulama boş ekran vermez. → Görev 3.2, 3.5.
4. **Aynı hisseden birden fazla alım ve hatalı girişler** (adet 0/negatif, fiyat 0, listede olmayan sembol, `thyao` gibi küçük harf). Beklenen: ortalama maliyetle birleştirilir, geçersiz giriş açıklayıcı hatayla reddedilir. → Görev 4.1, 4.2.
5. **Bedelsiz/bölünme ve listeden çıkan hisse.** Beklenen: göstergeler düzeltilmiş fiyatla hesaplanır. Bölünme olan hissede portföyde "adetini kontrol et" uyarısı gösterilir. Listeden çıkan hissede "fiyat bulunamadı" yazar, toplam bozulmaz. → Görev 1.6, 4.2, 4.3.

---

## Aşama 1 – Veri katmanı (Python toplayıcı)

> **Not (2026-12-09):** Yavuz'un isteğiyle tek hisse için veri katmanı `src/veri.py` olarak yazıldı (38 test geçiyor): `sembol_normallestir`, `yfinance_indir` (yfinance → Türkçe OHLCV kolonları), `gunluk_veri_getir` (`data/borsa.db`'ye kayıt, aynı gün tekrar istekte internete çıkmadan okuma, eksik günleri artımlı indirme) ve `GecersizSembolHatasi` / `BaglantiHatasi` / `BosVeriHatasi`. Bu iş 1.2, 1.4, 1.5 ve 1.6'nın bir kısmını karşılar ama dosya ve fonksiyon adları plandakinden farklı olduğu için o maddeler işaretlenmedi; toplu çekme (1.6–1.8) yapılırken bu modül temel alınabilir.

- [x] **1.1 Proje iskeleti ve ayarlar**
  - Dosyalar: `src/__init__.py`, `src/ayarlar.py`, `tests/conftest.py`, `pytest.ini` (`pythonpath = .`), `requirements.txt` (streamlit çıkarılır)
  - Yapılacak: `ayarlar.py` içinde `VERITABANI_YOLU`, `HISSE_LISTESI_YOLU`, `CIKTI_KLASORU = Path("web/public/veri")`, `GECMIS_YIL = 2`, `ESIK_OLUMLU = 30`, `ESIK_OLUMSUZ = -30`, `MIN_GUNLUK_HACIM_TL = 1_000_000`, `GUNCELLEME_TURLERI = ("acilis","ogle","ogleden_sonra","kapanis")` tanımlanır.
  - Test: `tests/test_ayarlar.py` `ESIK_OLUMSUZ < 0 < ESIK_OLUMLU` olduğunu ve `requirements.txt` içinde `streamlit` bulunmadığını doğrular. `pytest` geçer.

- [ ] **1.2 Hisse listesi ve sembol düzeltme**
  - Dosyalar: `src/hisse_listesi.py`, `data/bist_hisseler.ornek.csv` (THYAO, ASELS, GARAN, BIMAS, EREGL), `tests/test_hisse_listesi.py`
  - Yapılacak: `sembol_normallestir(girdi: str) -> str` ve `hisse_listesi_oku(yol: Path) -> list[tuple[str, str]]` yazılır.
  - Test: `"thyao"`, `" THYAO "`, `"THYAO.IS"` ve `"thyao.is"` girişlerinin hepsi `"THYAO.IS"` döndürür. Boş girişte `ValueError` atılır. Örnek CSV'den 5 kayıt döner.

- [ ] **1.3 Tam BIST hisse listesi**
  - Dosyalar: `src/data_kaynak/bist_hisseler.csv` (depoda tutulur, Actions okur), `README.md`
  - Yapılacak: Borsa İstanbul / KAP pay listesinden sembol ve şirket adı derlenir. Kaynak ve tarih README'ye yazılır.
  - Test: 400'den fazla kayıt vardır, tekrar eden sembol yoktur ve THYAO, ASELS, GARAN, BIMAS, EREGL listededir.

- [ ] **1.4 Veritabanı şeması**
  - Dosyalar: `src/veritabani.py`, `tests/test_veritabani.py`
  - Yapılacak: `baglan(yol) -> sqlite3.Connection` ve `sema_olustur(conn) -> None` yazılır. Tablolar: `hisseler`, `gunluk_fiyat` (PK sembol+tarih), `anlik_fiyat`, `guncelleme_kaydi`.
  - Test: `:memory:` üzerinde iki kez çağrılınca hata vermez ve 4 tablo listelenir.

- [ ] **1.5 Fiyat okuma/yazma**
  - Dosyalar: `src/veritabani.py`, `tests/test_veritabani.py`
  - Yapılacak: `gunluk_fiyat_yaz(conn, sembol, df) -> int` (upsert), `gunluk_fiyat_oku(conn, sembol) -> pd.DataFrame`, `son_tarih(conn, sembol) -> date | None`, `anlik_fiyat_yaz(conn, df) -> int`, `son_anlik_fiyatlar(conn) -> pd.DataFrame`, `guncelleme_kaydet(conn, tur, basarili, hatali, not_="")` yazılır.
  - Test: 3 günlük veri yazılıp okununca aynı değerler döner. Aynı gün tekrar yazılınca satır sayısı artmaz. Boş DataFrame yazınca 0 döner. Kaydı olmayan sembolde `son_tarih` `None` döner.

- [ ] **1.6 yfinance sarmalayıcı**
  - Dosyalar: `src/veri_kaynagi.py`, `tests/test_veri_kaynagi.py`
  - Yapılacak: `gunluk_veri_cek(semboller, baslangic) -> dict[str, pd.DataFrame]` (`auto_adjust=True`, Türkçe kolonlar, boş/NaN hisse çıkarılır), `anlik_fiyat_cek(semboller) -> pd.DataFrame`, `temel_veri_cek(sembol) -> dict` (`{"fk": float|None, "pddd": float|None}`), `son_bolunme_var_mi(sembol, gun=30) -> bool` yazılır.
  - Test: `monkeypatch` ile sahte `yf.download`; tamamen NaN olan sembol sonuçta yoktur, kolonlar Türkçedir. `info` hata verince `temel_veri_cek` `None` değerler döner.

- [ ] **1.7 Toplayıcı: geçmiş ve artımlı veri**
  - Dosyalar: `src/toplayici.py`, `tests/test_toplayici.py`
  - Yapılacak: `@dataclass GuncellemeSonucu(basarili, hatali, hatali_semboller)` ve `gunluk_veri_guncelle(conn, kaynak, semboller, bugun) -> GuncellemeSonucu` yazılır. Veritabanı boşsa (önbellek silinmişse) 2 yıl geriden başlanır, değilse `son_tarih + 1`'den başlanır. Semboller 50'lik gruplarla çekilir.
  - Test: Sahte kaynakla; boş veritabanında başlangıç 2 yıl öncesidir. 120 sembol 3 çağrıya bölünür. Veri döndürmeyen sembol `hatali_semboller` içindedir.

- [ ] **1.8 Toplayıcı: gün içi çalışma ve komut satırı**
  - Dosyalar: `src/toplayici.py`, `tests/test_toplayici.py`
  - Yapılacak: `gun_ici_guncelle(conn, kaynak, semboller) -> GuncellemeSonucu` ve `main(argv=None) -> int` (`--tur acilis|ogle|ogleden_sonra|kapanis`) yazılır. Hiç veri gelmezse "veri yok" kaydedilir ve çıkış kodu 0 olur.
  - Test: `main(["--tur","ogle"])` sahte kaynakla 0 döner ve `anlik_fiyat`'a yazar. Tüm semboller boşken not "veri yok" olur. Geçersiz `--tur` sıfır olmayan bir kod döndürür.

- [ ] **1.9 JSON dışa aktarma (puansız ilk hali)**
  - Dosyalar: `src/disa_aktar.py`, `tests/test_disa_aktar.py`
  - Yapılacak: `meta_yaz(klasor, sonuc: GuncellemeSonucu, tur: str, zaman: datetime) -> Path`, `ozet_yaz(klasor, conn, hisseler) -> Path` (sembol, ad, fiyat, degisim_yuzde, hacim_tl, dusuk_likidite) ve `hisse_dosyalari_yaz(klasor, conn, hisseler) -> int` (`hisse/<SEMBOL>.json`, son 252 gün) yazılır. Dosyalar önce geçici adla yazılıp sonra yeniden adlandırılır. Hiçbir hisse başarılı değilse `ozet.json` değiştirilmez.
  - Test: `tmp_path`'e 5 hisse yazılınca `ozet.json` 5 satır, `hisse/` 5 dosya içerir. Semboller soneksizdir (`THYAO`). JSON'da NaN yerine `null` vardır. Başarı sayısı 0 iken var olan `ozet.json`'un içeriği değişmez. Zaman Türkiye saatiyle (`+03:00`) yazılır.

- [ ] **1.10 GitHub Actions zamanlanmış çalıştırma ve yayın**
  - Dosyalar: `.github/workflows/toplayici.yml`, `README.md` (gizli anahtarların kurulumu: `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`)
  - Yapılacak: Cron satırları: hafta içi `15 7 * * 1-5` (açılış), `15 9 * * 1-5` (öğle), `15 12 * * 1-5` (öğleden sonra), `30 15 * * 1-5` (kapanış); bir de `workflow_dispatch` (elle çalıştırma). Adımlar: Python kurulumu → `data/borsa.db`'yi `actions/cache` ile geri yükleme → `python -m src.toplayici --tur <tur>` → `web` derlemesi (`npm ci && npm run build`) → `wrangler pages deploy web/dist` → önbelleği kaydetme. Tür, tetikleyen cron satırından belirlenir.
  - Test: `actionlint` hatasız geçer. GitHub'da "Run workflow" ile elle çalıştırılır, yayın adresinde `veri/meta.json` güncel zamanı gösterir. Sonuç PLAN.md'ye tarihle not edilir.

## Aşama 2 – Teknik göstergeler (Python)

> **Not (2026-12-09):** Yavuz'un isteğiyle göstergeler plandaki Series imzası yerine **DataFrame alıp kolon eklenmiş yeni DataFrame döndüren** fonksiyonlar olarak yazıldı (girdi değişmez, `kapanis` kolonu okunur): `sma(df, n)`→`sma{n}`, `ema(df, n)`→`ema{n}`, `rsi(df, 14)`→`rsi14` (Wilder, ilk ortalama basit ortalama; ilk 14 satır NaN), `macd(df, 12, 26, 9)`→`macd, macd_sinyal, macd_hist`, `bollinger(df, 20, 2)`→`bb_orta, bb_ust, bb_alt` (ddof=0). Ek olarak `rsi_sinyali(df)`→`rsi_sinyal` ("aşırı satım" <30, "aşırı alım" >70, "nötr", "yetersiz veri"; eşikler `src/ayarlar.py`). Veri periyottan kısaysa hata verilmez, kolonlar NaN olur. Dış gösterge kütüphanesi yok. `betikler/son_rsi_macd.py` gerçek veriyle son 5 günü yazdırır.

- [x] **2.1 Hareketli ortalamalar ve RSI**
  - Dosyalar: `src/gostergeler.py`, `tests/test_gostergeler.py`
  - Yapılacak: `sma(seri, n) -> pd.Series` ve `rsi(kapanis, periyot=14) -> pd.Series` (Wilder: `ewm(alpha=1/periyot, adjust=False)`) yazılır.
  - Test: `sma([1..10], 5)` son değeri 8'dir. Sürekli artan seride RSI > 95, azalanda < 5 olur. İlk 13 değer NaN'dir.

- [x] **2.2 MACD ve Bollinger**
  - Dosyalar: `src/gostergeler.py`, `tests/test_gostergeler.py`
  - Yapılacak: `macd(kapanis, 12, 26, 9) -> DataFrame[macd, sinyal, histogram]` ve `bollinger(kapanis, 20, 2) -> DataFrame[orta, ust, alt]` yazılır.
  - Test: Sabit seride MACD = 0 ve bant genişliği 0'dır. `histogram == macd - sinyal` ve `ust - orta == orta - alt` olur.

- [ ] **2.3 ATR, hacim ortalaması, 52 haftalık zirve/dip**
  - Dosyalar: `src/gostergeler.py`, `tests/test_gostergeler.py`
  - Yapılacak: `atr(df, 14) -> pd.Series`, `hacim_ortalamasi(hacim, 20) -> pd.Series` ve `zirve_dip_52h(df) -> tuple[float, float]` (son 252 gün) yazılır.
  - Test: Yüksek-düşük farkı hep 2 ve boşluksuz seride ATR 2'dir. 300 günlük seride zirve/dip yalnızca son 252 günden hesaplanır.

- [ ] **2.4 Tüm göstergeleri tek tabloda toplama**
  - Dosyalar: `src/gostergeler.py`, `tests/test_gostergeler.py`
  - Yapılacak: `tum_gostergeler(df) -> pd.DataFrame` yazılır. Eklenen kolonlar: `sma20, sma50, sma200, rsi14, macd, macd_sinyal, macd_hist, bb_orta, bb_ust, bb_alt, atr14, hacim_ort20`.
  - Test: 300 günde son satır NaN içermez. 100 günde `sma200` NaN olur ama hata verilmez. Girdi tablosu değişmez.

## Aşama 3 – Arayüz (iPhone web uygulaması)

> **Not (2026-12-09):** Yavuz Streamlit ekranı istedi, sorulunca "telefona uygun şekilde devam et" dedi; istenen özellikler PWA'da yapıldı. `src/disa_aktar.py` (`hisse_verisi_olustur`, `hisse_dosyasi_yaz`, `python -m src.disa_aktar THYAO ASELS`) mevcut `gunluk_veri_getir` ve `gostergeler` fonksiyonlarıyla `web/public/veri/hisse/<SEMBOL>.json` ve `liste.json` üretir (1.9'un bir kısmı; meta/özet dosyaları henüz yok). `web/` tek hisse ekranı: arama + öneriler, **1A/3A/1Y/5Y** (Yavuz'un isteği, 6A yerine 5Y; bu yüzden `GECMIS_YIL = 5`), özet şerit (son fiyat, günlük %, RSI + sinyal), lightweight-charts v5 ile tek grafikte üç panel: mum + SMA20/50 + Bollinger, RSI(14) 30/70 çizgili, MACD + sinyal + histogram. Koyu/açık tema telefona göre otomatik. Son hisse ve aralık `localStorage`'da. 3.4 bu ekranla büyük ölçüde karşılandı (SMA200 çizgisi ve sekme/yönlendirme yok), işaretlenmedi. Vitest: 25 test.

- [x] **3.1 Web iskeleti ve biçimlendirme**
  - Dosyalar: `web/package.json`, `web/vite.config.js`, `web/index.html`, `web/src/main.js`, `web/src/ayarlar.js`, `web/src/bicim.js`, `web/tests/bicim.test.js`
  - Yapılacak: Vite + Vitest (jsdom) kurulur. `tlBicimle(sayi) -> string` ve `yuzdeBicimle(sayi) -> string` (`Intl.NumberFormat("tr-TR")`) yazılır. `index.html` içinde `viewport-fit=cover` ve iPhone güvenli alan boşlukları (`env(safe-area-inset-*)`) tanımlanır.
  - Test: `tlBicimle(1234.5) === "1.234,50 TL"`, `yuzdeBicimle(8.94) === "+%8,9"`, `yuzdeBicimle(-3.21) === "-%3,2"` ve `tlBicimle(null) === "–"` olur. `npm test` geçer.

- [ ] **3.2 Veri yükleyici ve çevrimdışı yedek**
  - Dosyalar: `web/src/veri.js`, `web/tests/veri.test.js`
  - Yapılacak: `metaGetir()`, `ozetGetir()` ve `hisseGetir(sembol)` yazılır. Hepsi `Promise<{veri, cevrimdisi: boolean}>` döndürür. Başarılı cevap `localStorage`'a kopyalanır. Ağ hatasında son kopya `cevrimdisi: true` ile döner. Kopya da yoksa anlaşılır bir hata fırlatılır.
  - Test: `fetch` mock'lanır. Başarılı çağrıdan sonra ağ hatası verilince aynı veri `cevrimdisi: true` ile döner. Hiç kopya yokken hata mesajında "Veri alınamadı" geçer.

- [ ] **3.3 Ekran çatısı: sekmeler, başlık, uyarı, Yenile**
  - Dosyalar: `web/src/ekranlar/cati.js`, `web/src/yonlendirme.js`, `web/tests/cati.test.js`
  - Yapılacak: Altta "Portföy · Keşif" sekme çubuğu ve `#/portfoy`, `#/kesif`, `#/hisse/THYAO` adresleri kurulur. Üstte "Son güncelleme SS:DD (≈15 dk gecikmeli)" ve "⟳ Yenile" butonu yer alır. Çevrimdışıyken "Çevrimdışı – son veri: SS:DD" yazar. Her ekranın altında uyarı metni bulunur.
  - Test: jsdom'da sahte meta ile başlıkta saat görünür. `#/kesif`'e geçince Keşif sekmesi seçili olur. Her ekranda uyarı metni bulunur. Yenile butonu `metaGetir`'i tekrar çağırır.

- [ ] **3.4 Hisse detayı: grafik**
  - Dosyalar: `web/src/ekranlar/hisse.js`, `web/src/grafik.js`, `web/tests/hisse.test.js`
  - Yapılacak: `lightweight-charts` ile mum grafik ve SMA20/50/200 çizgileri çizilir. 1A/3A/6A/1Y aralık düğmeleri eklenir. Başlıkta fiyat ve değişim yer alır. Puan alanı bu görevde "hesaplanmadı" yazar. Grafik ayrı bir modülde tutulur, testte mock'lanır.
  - Test: Sahte `THYAO.json` ile başlıkta "THYAO" ve fiyat görünür. "3A" seçilince grafiğe yaklaşık 63 günlük veri verilir. Olmayan sembolde "Bu hisse için veri yok" yazar.

- [ ] **3.5 PWA: kurulabilirlik ve otomatik güncelleme**
  - Dosyalar: `web/vite.config.js` (`vite-plugin-pwa`, `registerType: "autoUpdate"`), `web/public/ikonlar/` (180×180 `apple-touch-icon` dahil), `web/src/kurulum_ipucu.js`, `web/tests/kurulum_ipucu.test.js`
  - Yapılacak: Manifest (ad "Borsa Kaplanı", `display: "standalone"`, tema rengi) ve service worker (uygulama dosyaları önbellekte, `veri/*.json` için "önce ağ") eklenir. Yeni sürüm gelince "Yeni sürüm yüklendi" bildirimi gösterilir. Safari'de ana ekrana eklenmemişse bir kez "Paylaş → Ana Ekrana Ekle" ipucu gösterilir.
  - Test: `npm run build` sonrası `dist/manifest.webmanifest` ve `dist/sw.js` vardır. `kurulumIpucuGoster({standalone: true})` false, `({standalone: false, dahaOnceGosterildi: false})` true döner.

- [ ] **3.6 İlk yayın ve iPhone'da açma**
  - Dosyalar: `README.md` (Cloudflare Pages kurulumu)
  - Yapılacak: Cloudflare Pages projesi oluşturulur, Görev 1.10'daki çalıştırma ile ilk yayın yapılır. Claude, Yavuz'a iPhone'da kurulum adımlarını yazar.
  - Test: Elle doğrulama: iPhone 15 Safari'de adres açılır, ana ekrana eklenir, ikondan tam ekran açılır ve uçak modunda son veriyle açılır. Sonuç PLAN.md'ye not edilir.

## Aşama 4 – Takip özellikleri

- [x] **4.0 İzleme listesi** (Yavuz'un isteğiyle eklendi, 2026-12-09)
  - Dosyalar: `web/src/izleme.js`, `web/src/ekranlar/izleme.js`, `web/src/yonlendirme.js`, `web/src/main.js` (alt sekmeler: İzleme listesi · Grafik), `src/disa_aktar.py` (`ozet.json`, `sembol_dosyasi_oku`), `izlenecekler.txt`
  - Yapılan: Liste **telefonda** (`localStorage`, anahtar `bk.izleme`) saklanır; Yavuz SQLite yerine bunu seçti, çünkü SQLite telefondan yazılamaz (sunucu gerekir). Ekle/çıkar, tabloda son fiyat, günlük % ve RSI sinyali (`ozet.json`'dan; verisi olmayan hisse "Veri yok"). Satıra dokununca `#/hisse/<SEMBOL>` grafik ekranı açılır. Toplayıcının veri üreteceği hisseler `izlenecekler.txt`'de; `python -m src.disa_aktar` argümansız bu dosyayı okur.
  - Test: `web/tests/izleme.test.js`, `web/tests/yonlendirme.test.js`, `tests/test_disa_aktar.py` (özet + sembol dosyası).

- [x] **4.1 Portföy deposu (telefonda)**
  - Dosyalar: `web/src/portfoy_deposu.js`, `web/tests/portfoy_deposu.test.js` (`fake-indexeddb`)
  - Yapılacak: `ekle({sembol, adet, alisFiyati, alisTarihi}, gecerliSemboller) -> Promise<id>`, `sil(id)` ve `listele() -> Promise<Kayit[]>` yazılır. Sembol büyük harfe çevrilir, `.IS` soneki atılır. `adet <= 0`, `alisFiyati <= 0` veya listede olmayan sembol için Türkçe mesajlı hata fırlatılır.
  - Test: `"thyao"` ile eklenen kayıt `THYAO` olarak saklanır. `adet: 0` ve `"XXXXX"` reddedilir. Silinen kayıt listede görünmez. Hiçbir `fetch` çağrısı yapılmaz.

- [x] **4.2 Kâr/zarar hesabı**
  - Dosyalar: `web/src/portfoy.js`, `web/tests/portfoy.test.js`
  - Yapılacak: `portfoyOzeti(kayitlar, ozet) -> Satir[]` (sembol, adet, ortMaliyet, guncel, deger, kzTl, kzYuzde, agirlik, bolunmeUyarisi) ve `toplam(satirlar) -> {deger, maliyet, kzTl, kzYuzde, fiyatsizlar}` yazılır.
  - Test: THYAO 100 × 280 ve 100 × 300 → `ortMaliyet 290`. Güncel fiyat 301,5'te `kzTl 2300` ve `kzYuzde ≈ 3,97`. Ağırlıkların toplamı 1'dir. Fiyatı olmayan hisse toplamda atlanır ve `fiyatsizlar` listesine girer.

- [x] **4.0b Alarmlar** (Yavuz'un isteğiyle eklendi, 2026-12-09)
  - Dosyalar: `web/src/alarm.js`, `web/src/alarm_bildirimi.js`, `web/src/ekranlar/alarmlar.js`, `web/tests/alarm.test.js`, `web/tests/alarm_ekrani.test.js`
  - Yapılan: "THYAO fiyatı 300 TL üstüne çıkarsa", "ASELS RSI 30 altına düşerse" gibi alarmlar (ölçü: fiyat/RSI, yön: üstüne/altına, eşik dahil değil). Telefonda (`localStorage`, `bk.alarmlar`) saklanır. Uygulama açıkken 5 dakikada bir ve uygulamaya her dönüşte `ozet.json` ile kontrol edilir; tetiklenen alarm bir kez tetiklenir, hangi sekmede olunursa olunsun üstte "Tamam" ile kapatılan uyarı olarak görünür. "Yeniden kur" ve "Sil" vardır. E-posta/Telegram/anlık bildirim yok (Yavuz: şimdilik yalnız ekranda).

> **Not (2026-12-09, 4.1–4.3):** Yavuz'un isteğiyle kayıtlar **işlem** olarak tutulur: `{tur: "alis"|"satis", sembol, adet, fiyat, tarih}` (satış eklendi). Ortalama maliyet yöntemi: satış ortalamayı değiştirmez, satılan adet ortalamadan düşülür, fark "satışlardan gerçekleşen K/Z" olur; eldekinden fazla satış ve satışı geçersiz bırakacak alış silme reddedilir. `portfoyOzeti(islemler, ozetler) -> {satirlar, toplam}` (plandaki iki fonksiyon tek çağrıda). Ekran: toplam kartı, dağılım (sıralı yatay çubuklar, tek renk), hisse tablosu (satıra dokununca grafik), işlem formu (Alış/Satış, Türkçe virgüllü fiyat), işlem geçmişi ve Sil düğmesi (sola kaydırma yerine). Alt sekmeler: Portföy (varsayılan) · İzleme · Grafik. 4.3'te eksik: kısa/uzun görünüm (Aşama 5 puanları gerekir) ve bölünme uyarısı.

- [ ] **4.3 Portföy ekranı**
  - Dosyalar: `web/src/ekranlar/portfoy.js`, `web/tests/portfoy_ekrani.test.js`
  - Yapılacak: Toplam değer ve kâr/zarar kartı, hisse listesi (fiyat, K/Z %, kısa/uzun görünüm), "+ Hisse ekle" formu (sembol, adet, alış fiyatı, tarih) ve sola kaydırınca silme eklenir. Bölünme uyarısı ve "fiyat bulunamadı" etiketi gösterilir. Satıra dokununca hisse detayı açılır.
  - Test: jsdom'da form `thyao`, 10, 280 ile gönderilince listede THYAO görünür. Adet 0 girilince hata mesajı çıkar ve kayıt eklenmez.

  - Ek (2026-12-09, Yavuz isteği): İşlem formunda hisse seçilince fiyat son kapanışla dolar (elle yazılan fiyat ezilmez, hangi günün kapanışı olduğu yazar); adet girilince tutar anında görünür, komisyon varsa alışta eklenir, satışta düşülür.
  - Ek (2026-12-09, Yavuz isteği): Hisse alanında kod ya da şirket adıyla öneri listesi (ör. "türk hava" → THYAO; Türkçe harfsiz yazım da bulur). Yalnız toplanan hisseler önerilir; adlar `web/src/hisse_adlari.js` (KAP unvanları), bist100.txt değişince test eksik adı yakalar.
- [ ] **4.4 Günün en çok yükselenleri**
  - Dosyalar: `web/src/tarama.js`, `web/tests/tarama.test.js`, `web/src/ekranlar/portfoy.js`
  - Yapılacak: `enCokYukselenler(ozet, n, semboller?) -> Satir[]` yazılır. Portföy ekranına "Portföyümde (ilk 5)" ve "Tüm BIST (ilk 10)" sekmeleri eklenir.
  - Test: 20 satırlık veride ilk 10 azalan sıradadır. `semboller` verilince yalnızca onlar döner. `n` satır sayısından büyükse olan kadar satır döner.

- [ ] **4.5 Keşif filtreleri**
  - Dosyalar: `web/src/tarama.js`, `web/tests/tarama.test.js`
  - Yapılacak: `dusukFiyatEsigi(fiyatlar, dilim = DUSUK_FIYAT_DILIMI) -> number` (doğrusal ara değerli yüzdelik) ve `kesifFiltrele(ozet, {fiyatMin, fiyatMax, sadeceDusukFiyat, minHacimTl, gorunum, arama}) -> Satir[]` yazılır. Varsayılanda fiyat sınırı yoktur ve `minHacimTl` ayardaki değerdir.
  - Test: 1–100 arası 100 fiyatta eşik 25,75'tir. Varsayılan çağrı hacim filtresi dışında hiçbir hisseyi elemez (sabit 20 TL sınırı olmadığı doğrulanır). `minHacimTl: 0` iken düşük hacimliler `dusukLikidite: true` ile görünür. `arama: "türk"` "Türk Hava Yolları"nı bulur (Türkçe büyük/küçük harf duyarsız).

- [ ] **4.6 Keşif ekranı**
  - Dosyalar: `web/src/ekranlar/kesif.js`, `web/tests/kesif_ekrani.test.js`
  - Yapılacak: Arama kutusu, filtre paneli (fiyat aralığı, "Düşük fiyatlı", minimum hacim anahtarı varsayılan açık, görünüm) ve sıralama (puan / günlük değişim) eklenir. Liste uzunsa ilk 50 satır gösterilir, "daha fazla" ile devamı gelir. "⚠ düşük likidite" etiketi gösterilir.
  - Test: jsdom'da "Düşük fiyatlı" seçilince satır sayısı azalır. Hacim anahtarı kapatılınca etiketli satırlar görünür. Satıra dokununca adres `#/hisse/<SEMBOL>` olur.

- [ ] **4.7 Portföy yedeği: dışa ve içe aktar**
  - Dosyalar: `web/src/yedek.js`, `web/tests/yedek.test.js`, `web/src/ekranlar/portfoy.js`
  - Yapılacak: `disaAktar() -> Blob` (`{surum: 1, kayitlar: [...]}`) ve `iceAktar(dosyaMetni) -> Promise<{eklenen, atlanan}>` yazılır. Bozuk veya yanlış sürümlü dosya reddedilir.
  - Test: Dışa aktarılan dosya içe aktarılınca aynı kayıtlar oluşur. Aynı dosya iki kez içe aktarılınca kayıtlar çoğalmaz. Geçersiz JSON'da "Yedek dosyası okunamadı" hatası alınır.

## Aşama 5 – Tahmin modelleri (kural tabanlı puanlama, Python)

- [x] **5.0 Walk-forward backtest ve referans model** (Yavuz'un isteğiyle eklendi, 2026-12-09)
  - Dosyalar: `src/tahmin/backtest.py`, `tests/test_backtest.py`, `betikler/backtest_referans.py`
  - Yapılan: `walk_forward(df, model, egitim_gun=250, adim=20)` (model son N günle eğitilir, sonraki günleri birer gün ileriye tahmin eder, pencere `adim` gün kayar), `ReferansModel` (yarınki kapanış = bugünkü kapanış), `metrikler()` → MAE, MAPE, yön doğruluğu. Modeller `egit(egitim)` / `tahmin_et(gecmis) -> float` arayüzüne uyar.
  - Test: 11 test; sızıntı testleri modelin tahmin gününü ve sonrasını hiç görmediğini, gelecekteki veriyi bozmanın geçmiş tahminleri değiştirmediğini ve modelin aldığı tabloyu bozmasının asıl veriyi etkilemediğini doğrular.

- [x] **5.0b ARIMA ve Prophet modelleri, referansla karşılaştırma** (Yavuz'un isteğiyle eklendi, 2026-12-09)
  - Dosyalar: `src/tahmin/modeller.py`, `src/tahmin/karsilastirma.py`, `src/tahmin/backtest.py` (arayüz `fit()` / `predict() -> Tahmin(deger, alt, ust)` oldu), `tests/test_modeller.py`, `tests/test_karsilastirma.py`, `betikler/model_karsilastir.py`, `requirements.txt` (statsmodels, prophet)
  - Yapılan: `ArimaModel(order=(1,1,1))` predict'te yeniden eğitmeden son günleri süzer; `ProphetModel` bir sonraki iş gününü tahmin eder. Her model %80 güven aralığı döndürür (referansta eğitim penceresindeki günlük değişimlerin %10–%90 dilimi). `karsilastir()` MAE farkını ve Diebold–Mariano tarzı t testini kullanır: MAE düşük ve fark anlamlıysa "Referansı geçti", değilse "geçemedi" yazar.
  - Test: 15 yeni test; ARIMA aralığı rastgele yürüyüşte ~%80 tutar, Prophet doğrusal eğilimi doğru uzatır, ortalamada azıcık iyi ama dalgalı model "geçti" sayılmaz.
  - Sonuç (THYAO, son 2 yıl): ARIMA ve Prophet referansı geçemedi → `docs/sonuclar/2026-12-09-thyao-model-karsilastirma.md`.

- [x] **5.0c LightGBM ile 5 günlük yön olasılığı** (Yavuz'un isteğiyle eklendi, 2026-12-09)
  - Dosyalar: `src/tahmin/ozellikler.py`, `src/tahmin/yon.py`, `tests/test_ozellikler.py`, `tests/test_yon.py`, `betikler/yon_tahmini.py`, `requirements.txt` (lightgbm)
  - Yapılan: Özellikler (Aşama 2 göstergeleri: RSI14, MACD/hist oranı, Bollinger konumu, SMA20/50/200 uzaklığı; 1/5/10/20 günlük getiri, 20 günlük oynaklık, hacim değişimi ve hacim/20 gün ortalaması) yalnızca geçmişten hesaplanır. Hedef: 5 iş günü sonraki kapanış > bugünkü. `walk_forward_yon` eğitimden son 5 satırı atar (etiketi henüz kesinleşmemiş satırlar). `yon_degerlendir` %50'ye karşı tek yönlü binom testi yapar; örtüşen 5 günlük pencereler için örnek sayısı 5'e bölünür. Ayrıca "hep aynı yönü söylemek" kıyası ve özellik önemleri (gain, %) verilir.
  - Test: 16 yeni test; özelliklerin geleceği görmediği (kesik veriyle aynı sonuç), eğitim etiketlerinin tahmin gününden önce kesinleştiği ve geleceği bozmanın geçmiş olasılıkları değiştirmediği doğrulanır. Rastgele yürüyüşte betik "%50'yi anlamlı şekilde GEÇEMEDİ" der.
  - Sonuç (THYAO, son 2 yıl): doğruluk %53,4, p = 0,31 → %50'yi anlamlı şekilde geçemedi → `docs/sonuclar/2026-12-09-thyao-lightgbm-yon.md`.

- [x] **5.0d Mum formasyonları ve BIST geçmiş başarısı** (Yavuz'un isteğiyle eklendi, 2026-12-09)
  - Dosyalar: `src/tahmin/mum.py`, `tests/test_mum.py`, `betikler/mum_testi.py`
  - Yapılan: Doji, çekiç, asılı adam, ters çekiç, kayan yıldız, yutan boğa/ayı tanınır (trend bağlamı: önceki kapanış 5 gün öncesine göre). `formasyon_ozeti` isabeti aynı verideki rastgele günle kıyaslar, binom testi + Bonferroni uygular.
  - Test: 12 test (her formasyon elle kurulmuş mumlarla, geleceğe bakmama, özet hesapları).
  - Sonuç (20 BIST hissesi, 5 yıl): hiçbir formasyon anlamlı değil → `docs/sonuclar/2026-12-09-mum-formasyonlari.md`. Formasyonlar puana katılmaz, yalnızca bilgi olarak gösterilir.

- [x] **5.0e Tahmin sayfası** (Yavuz'un isteğiyle eklendi, 2026-12-09)
  - Dosyalar: `src/tahmin_aktar.py`, `tests/test_tahmin_aktar.py`, `web/src/tahmin.js`, `web/src/ekranlar/tahmin.js`, `web/tests/tahmin.test.js`, `web/tests/tahmin_ekrani.test.js`, `web/src/main.js`, `web/src/veri.js`, `web/src/yonlendirme.js`, `web/src/stil.css`
  - Yapılan: 5. sekme "Tahmin". Seçilen hisse için 5/10/20 günlük tahmin, %80 güven bandı (SVG), LightGBM yön olasılığı (anlamsızsa "güvenme" uyarısıyla soluk), kısa/uzun vade puanı gerekçeleriyle, son mum formasyonları (bilgi amaçlı), backtest tablosu ve en altta "Bu bir yatırım tavsiyesi değildir". En iyi model referansı geçmediyse bu açıkça yazılır ve bant referans modelden çizilir.
  - Kısmen karşılananlar: 5.5'in sinyal kısmı `tahmin/<SYM>.json` içinde, 5.6'nın gerekçe listesi Tahmin sayfasında. `ozet.json` rozetleri ve Actions'a bağlama hâlâ açık.

- [x] **5.0f Ertesi gün kartı** (Yavuz'un isteğiyle eklendi, 2026-12-09)
  - Dosyalar: `src/tahmin/ertesi_gun.py`, `src/tahmin_aktar.py`, `src/disa_aktar.py`, `web/src/ekranlar/tahmin.js`, `web/src/ekranlar/izleme.js`, ilgili testler
  - Yapılan: Son 250 günlük getirilerin %10/%90 dilimiyle yarın için %80 aralık; walk-forward isabet (son 500 gün). 1 günlük LightGBM yön olasılığı, anlamsızsa "güvenme" uyarısı. İzleme listesinde "Yarın (%80)" sütunu.
  - Sonuç (5 hisse): aralık isabeti %75,0–%82,0 (hedef %80). 1 günlük yön hiçbir hissede %50'yi anlamlı geçmedi → `docs/sonuclar/2026-12-09-ertesi-gun-ve-birlesik-mum.md`.
- [x] **5.0g Beklenen % değişim** (Yavuz'un isteğiyle, 2026-12-09) – `src/tahmin/beklenen.py`: 14 göstergeden Ridge regresyon, 1 ve 5 iş günü sonrası beklenen % değişim, örneklem dışı hatalardan %80 aralık; walk-forward son 2 yılda yön (hep çoğunluğa karşı) ve ortalama hata ("değişmez"e karşı) Bonferroni ile test edilir, geçemezse kırmızı "Güvenilmez" etiketi. Tahmin ekranının en üstünde büyük sayı, İzleme listesinde "Beklenen" sütunu (`ozet.json` → `beklenen`). Sonuç: `docs/sonuclar/2026-12-09-beklenen-degisim.md`.

- [x] **5.0g Birleşik mum analizi** (Yavuz'un isteğiyle eklendi, 2026-12-09)
  - Dosyalar: `src/tahmin/mum_birlesik.py`, `src/tahmin/ozellikler.py` (MUM_OZELLIKLERI), `src/tahmin/yon.py` (yon_karsilastir), `betikler/mum_birlesik_testi.py`, ilgili testler
  - Yapılan: Formasyon + hacim teyidi / destek-direnç / trend / RSI / MACD kombinasyonları, iki aşamalı test (keşif Bonferroni + ayrı doğrulama dönemi). Mum özellikleri LightGBM'e eklendi ve eski modelle kıyaslandı.
  - Sonuç: 32 kombinasyonun hiçbiri iki aşamayı geçmedi. Mum özellikleri LightGBM'i hiçbir hissede anlamlı iyileştirmedi. Ücretsiz geçmiş F/K yok (yfinance ~6 çeyrek) → F/K yalnız güncel bilgi olarak gösterilebilir, testlenemez.

- [x] **5.0h Tüm mum formasyonları, mum puanı ve Analiz özeti** (Yavuz'un isteğiyle, 2026-12-10)
  - Dosyalar: `src/tahmin/mum_katalog.py` (86 formasyon: Yavuz'un listesi + TA-Lib kapsamı, açıklamalarıyla), `src/tahmin/mum_istatistik.py`, `src/tahmin/mum_istatistik.json`, `betikler/mum_tum_testi.py`, `src/tahmin/etken_puanlari.py`, `src/tahmin_aktar.py`, `web/src/mum.js`, `web/src/ekranlar/tahmin.js`, ilgili testler
  - Yapılan: Her formasyon BIST 500'ün 5 yıllık verisinde iki aşamalı test edildi (keşif %60 + doğrulama %40, Bonferroni, aynı gün tek gözlem). Mum puanı = 10 × doğrulama döneminde ölçülen yükselme oranı; yalnız iki aşamayı geçen formasyonlar puanı etkiler. Tahmin ekranında "Analiz özeti": her etken 10 üzerinden (geçmişte aynı durumdan sonra gerçekleşen yükselme oranı) + ortalama, "Neden bu şekilde?" altında ayrı "Mum grafiği yorumu" başlığı. "Tüm mum formasyonları" listesi (`mum_formasyonlari.json`).
  - Sonuç: `docs/sonuclar/2026-12-10-tum-mum-formasyonlari.md`.

> **Not (2026-12-09):** 5.1–5.4 `src/puanlama.py` içinde yazıldı. Plandan farkı: `kisa_vade_puanla(df)` ve `uzun_vade_puanla(df, temel)` gösterge tablosu yerine ham OHLCV tablosu alır, göstergeleri kendisi hesaplar. Ağırlıklar `src/ayarlar.py` → `AGIRLIKLAR`. ATR için `gostergeler.atr(df, 14)` eklendi (2.3'ün ATR kısmı). Mum formasyonları kural puanına katılmaz (5.0d sonucu); 2026-12-10 itibarıyla ayrı "mum puanı" olarak Analiz özetinde (5.0h).

- [x] **5.1 Puan veri yapıları ve görünüm eşikleri**
  - Dosyalar: `src/puanlama.py`, `src/ayarlar.py` (`AGIRLIKLAR`), `tests/test_puanlama.py`
  - Yapılacak: `@dataclass Gerekce(vade, katki: int, metin)`, `@dataclass Sinyal(sembol, kisa_puan, kisa_gorunum, uzun_puan, uzun_gorunum, gerekceler, aralik_alt, aralik_ust)` ve `gorunum(puan) -> str` yazılır. Puan −100 ile +100 arasına kırpılır.
  - Test: `gorunum(30) == "Olumlu görünüm"`, `gorunum(29) == "Nötr"`, `gorunum(-30) == "Olumsuz görünüm"`. 150 puan 100'e kırpılır.

- [x] **5.2 Kısa vade puanlaması**
  - Dosyalar: `src/puanlama.py`, `tests/test_puanlama.py`
  - Yapılacak: `kisa_vade_puanla(g) -> tuple[int, list[Gerekce]]` yazılır. Kurallar: RSI bölgesi (<30 / >70), son 3 günde MACD kesişimi, fiyatın SMA20'ye göre konumu, Bollinger bandındaki yeri, hacim / 20 günlük ortalama. NaN gösterge için "yetersiz veri" gerekçesi üretilir, katkısı 0 olur.
  - Test: "Yükseliş" fikstüründe puan ≥ 30 olur ve gerekçede "MACD" geçer. "Düşüş" fikstüründe puan ≤ −30 olur. 30 günlük veride hata verilmez. Hiçbir gerekçede "AL" veya "SAT" geçmez.

- [x] **5.3 Uzun vade puanlaması**
  - Dosyalar: `src/puanlama.py`, `tests/test_puanlama.py`
  - Yapılacak: `uzun_vade_puanla(g, temel: dict | None) -> tuple[int, list[Gerekce]]` yazılır. Kurallar: SMA50/SMA200, fiyatın SMA200'e göre konumu, 6/12 aylık getiri, 52 haftalık zirveye uzaklık, varsa F/K ve PD/DD.
  - Test: Altın kesişim fikstüründe puan > 0 olur ve "50 günlük ortalama 200 günlüğün üstünde" gerekçesi bulunur. 150 günlük veride SMA200 kuralları "yetersiz veri" olur. `temel=None` iken "temel veri yok" gerekçesi bulunur.

- [x] **5.4 Beklenen aralık ve hisse sinyali**
  - Dosyalar: `src/puanlama.py`, `tests/test_puanlama.py`
  - Yapılacak: `beklenen_aralik(g, gun=5) -> tuple[float, float]` (son kapanış ± ATR14 × √gun) ve `hisse_sinyali(sembol, df, temel) -> Sinyal` yazılır.
  - Test: Kapanış 100 ve ATR 2 iken 5 günlük aralık yaklaşık (95,53 ; 104,47) olur. `hisse_sinyali` tüm alanları dolu bir `Sinyal` döndürür.

- [ ] **5.5 Puanların JSON'a eklenmesi**
  - Dosyalar: `src/disa_aktar.py`, `src/toplayici.py`, `tests/test_disa_aktar.py`, `tests/test_toplayici.py`
  - Yapılacak: `kapanis` çalışmasında her hisse için `hisse_sinyali` hesaplanır. `ozet.json`'a `kisa_puan, kisa_gorunum, uzun_puan, uzun_gorunum`, hisse dosyasına `gerekceler`, `aralik` ve `bolunme_var` eklenir. Gün içi çalışmalar son kapanış puanlarını korur. Tek hissedeki hata yalnızca onu atlar.
  - Test: Sahte kaynakla `main(["--tur","kapanis"])` sonrası 5 hissenin hepsinde puan alanları doludur. `--tur ogle` sonrası puanlar önceki kapanıştakiyle aynıdır. Bir hissede hata fırlatılınca diğer 4'ü yine yazılır.

- [ ] **5.6 Puanların ekranda gösterilmesi**
  - Dosyalar: `web/src/ekranlar/hisse.js`, `web/src/ekranlar/portfoy.js`, `web/src/ekranlar/kesif.js`, ilgili testler
  - Yapılacak: Hisse detayında "Kısa vade: … (+42)", 5 günlük aralık ve +/− işaretli gerekçe listesi; aynı yapıda uzun vade gösterilir. Portföy ve keşif satırlarına görünüm rozetleri eklenir.
  - Test: Sahte JSON ile detay ekranında "Kısa vade" ve "Uzun vade" başlıkları ile en az bir gerekçe bulunur. Ekranın hiçbir yerinde "AL" veya "SAT" geçmez.

- [ ] **5.7 Geçmişe dönük doğruluk ölçümü**
  - Dosyalar: `src/geriye_test.py`, `tests/test_geriye_test.py`, `src/disa_aktar.py`
  - Yapılacak: `geriye_test(df, ileri_gun=5) -> dict` yazılır. Her görünüm için isabet oranı ve ortalama getiri hesaplanır, hisse JSON'una `geriye_test` alanı olarak eklenir ve detay ekranında "Geçmişte isabet: %58" şeklinde gösterilir.
  - Test: Sürekli yükselen seride "Olumlu görünüm" isabeti %90'ın üstündedir. Son günü değiştirmek önceki günlerin puanını değiştirmez (geleceğe bakma yok).

## Aşama 6 – Haber ve duygu analizi (2. sürüm kapsamı)

> **Not (2026-12-09):** Yavuz kaynak olarak KAP sitesini seçti (günde 1 kez, ≤1 istek/2 sn, kişisel kullanım). Plandan farklı yazıldı: `src/haberler.py` (KAP istemcisi + SQLite), `src/duygu.py` (onerayhan/bert_finance_BIST100_turkish), `src/haber_aktar.py` (→ `haber/<SYM>.json`), `src/tahmin/ozellikler.py` (duygu özellikleri), `web/src/haber.js` (hisse ekranında KAP kartı). Bulut testleri geçiyor. Gerçek KAP ve model denemesi Yavuz'un isteğiyle atlandı ("kullanırken ben test ederim"); duygunun tahmine katkısı backtestle henüz ölçülmedi, bu yüzden puana katılmadı. 6.1, 6.2, 6.4 kod olarak tamam; 6.3 KAP zaten hisse bazlı verdiği için gerekmedi; 6.5'in ekran kısmı tamam, puana katkı kısmı açık.

> Tasarım belgesi haberleri 2. sürüme bırakmıştı. Bu aşamaya başlamadan önce 6.1 ile tasarıma bir ek yazılır ve Yavuz'un onayı alınır. Ücretsiz olma şartı burada da geçerlidir.

- [x] **6.1 Haber kaynağı kararı ve tasarım eki**
  - Dosyalar: `docs/tasarim.md` (yeni bölüm)
  - Yapılacak: Ücretsiz kaynaklar (KAP bildirimleri, Türkçe ekonomi sitelerinin RSS akışları, Google News RSS) erişim, kullanım koşulları ve güncellik açısından karşılaştırılır. Duygu yöntemi seçilir: sözlük tabanlı (hafif) ya da hazır Türkçe BERT modeli (GitHub Actions'ta yavaş ve ağır). Karar Yavuz'a sunulur.
  - Test: Tasarım ekinde seçilen kaynak, yöntem ve gerekçe yazılıdır, Yavuz'un onayı not edilmiştir.

- [x] **6.2 Haber toplama**
  - Dosyalar: `src/haberler.py`, `requirements.txt` (`feedparser`), `tests/test_haberler.py`, `tests/veri/ornek_rss.xml`
  - Yapılacak: `@dataclass Haber(baslik, ozet, kaynak, tarih, baglanti)` ve `haber_cek(url) -> list[Haber]` yazılır. Veritabanına `haber` tablosu eklenir (bağlantıya göre tekil).
  - Test: Örnek RSS'ten beklenen sayıda haber döner. Aynı haber iki kez yazılınca tek satır kalır. Ağ çağrısı yapılmaz.

- [x] **6.3 Haberi hisseyle eşleştirme**
  - Dosyalar: `src/haberler.py`, `tests/test_haberler.py`
  - Yapılacak: `hisse_ile_eslestir(haber, hisseler) -> list[str]` yazılır. Sembol veya şirket adının kısa hali eşleşir. Türkçe İ/i ve ı/I farkı tolere edilir.
  - Test: "THY'nin yolcu sayısı arttı" → `["THYAO.IS"]`. "türk hava yolları" eşleşir. "Garanti süresi uzatıldı" GARAN ile eşleşmez.

- [x] **6.4 Duygu puanı**
  - Dosyalar: `src/duygu.py`, `src/data_kaynak/duygu_sozlugu.csv`, `tests/test_duygu.py`
  - Yapılacak: `duygu_puani(metin) -> float` (−1 ile +1 arası) yazılır. Olumsuzlama ("artmadı", "değil") ele alınır.
  - Test: "Net kâr yüzde 40 arttı" > 0, "Zarar açıkladı" < 0, "Genel kurul tarihi açıklandı" ≈ 0. "kâr artmadı" puanı "kâr arttı" puanından küçüktür.

- [ ] **6.5 Haberlerin puana ve ekrana eklenmesi**
  - Dosyalar: `src/puanlama.py`, `src/disa_aktar.py`, `web/src/ekranlar/hisse.js`, ilgili testler
  - Yapılacak: Son 7 günün haber duygusu kısa vade puanına `AGIRLIKLAR["haber"]` kadar katkı yapar ve gerekçe üretir. Hisse JSON'una son 10 haber eklenir. Detay ekranında haber listesi gösterilir.
  - Test: Haber yokken puan Aşama 5 ile aynıdır. 3 olumlu haberle puan artar ve gerekçe görünür. jsdom'da detay ekranında haber başlığı bulunur.

- [x] **6.6 Tahmin ekranında şirketin son önemli gelişmeleri** (Yavuz isteği, 2026-12-09)
  - Dosyalar: `src/gelismeler.py`, `src/toplayici.py`, `web/src/gelisme.js`, `web/src/ekranlar/tahmin.js`, `tests/test_gelismeler.py`, `web/tests/gelisme.test.js`
  - Yapılan: Bütün hisseler (izlenenler + BIST 500) için açılış ve kapanışta Google Haberler'in ücretsiz RSS arama akışı (sembol + KAP adı + bilinen kısa ad). Yalnız listedeki bilinen yayınlar (AA, Reuters, Bloomberg HT, Dünya, Ekonomim, Bigpara, KAP…) alınır; aracı kurum alım-satım ve çok hisseli liste haberleri atılır. Başlık anahtar kelimeyle olumlu/olumsuz etiketlenir, hangi kelimeden geldiği yazılır; elle etiketli 36 örnekte 25 doğru / 2 yanlış / 9 etiketsiz, gerçek başlıklarda ve fiyat etkisinde ölçülmediği için ekranda "doğrulanmadı, güvenme" yazar. KAP kullanılmadı: hisse başına sorgu istiyor, 5 hissede 429 döndü.

## Aşama 7 – Son kontrol

- [ ] **7.1 Tüm testler ve kapsam**
  - Yapılacak: `pytest --cov=src` (`pytest-cov` eklenir) ve `npm test -- --coverage` çalıştırılır. Python'da `gostergeler`, `puanlama`, `disa_aktar` için; web'de `portfoy`, `tarama`, `bicim` için kapsam %90'ın üstünde olmalıdır.
  - Test: İki test takımı da ağ kapalıyken geçer ve kapsam hedefleri sağlanır.

- [ ] **7.2 Gerçek veriyle uçtan uca çalıştırma**
  - Yapılacak: Önbellek boşken GitHub'da "Run workflow" ile `kapanis` çalıştırılır. Süre, hatalı hisse sayısı ve aylık dakika tahmini not edilir.
  - Test: Çalıştırma 15 dakikadan kısa sürer, hatalı hisse oranı %5'in altında kalır, aylık tahmin 2000 dakikanın altındadır. Bir sonraki zamanlanmış çalıştırma kendiliğinden gerçekleşir. Sonuçlar PLAN.md'ye not edilir.

- [ ] **7.3 iPhone 15'te deneme**
  - Yapılacak: Claude, Yavuz'a kurulum adımlarını yazar. Yavuz telefonda dener: ana ekrana ekleme, portföye 2 hisse ekleme, kâr/zararı görme, keşifte "Düşük fiyatlı" filtresi, hisse detayı, uçak modunda açma, yedeği dışa aktarma.
  - Test: Her adımın sonucu PLAN.md'deki kontrol listesine işlenir. Ekran taşması veya çentik/alt çubuk çakışması olmaz.

- [ ] **7.4 Tasarıma uygunluk kontrolü**
  - Yapılacak: `docs/tasarim.md` madde madde gezilir: 3 ilk sürüm özelliği, günde 4 güncelleme, sabit 20 TL sınırının olmaması, likidite uyarısı, her ekranda uyarı metni, "AL/SAT" dilinin olmaması, portföyün telefondan çıkmaması, sıfır maliyet.
  - Test: Her madde için test adı veya elle kontrol sonucu yazılmış bir kontrol listesi PLAN.md sonuna eklenir. Eksik madde kalmaz.

- [ ] **7.5 README ve teslim**
  - Dosyalar: `README.md`
  - Yapılacak: Geliştirme kurulumu (venv, `npm ci`), GitHub ve Cloudflare hesap ayarları, gizli anahtarlar, hisse listesini güncelleme ve iPhone'a kurulum adımları yazılır.
  - Test: README adımları temiz bir klasörde baştan izlenir ve uygulama yayına çıkar (elle doğrulama).

## Denetim düzeltmeleri (2026-12-09)

Yavuz'un seçimiyle yalnız önemli bulgular düzeltildi (tam liste proje hafızasında, denetim-2026-12-09).

- [x] **D1 Yarım mum** – `src/veri.py`: 18:30'dan önce bugünün mumu kaydedilmez, kapanıştan sonra gün yeniden indirilir; her indirmede son 7 gün tekrar indirilir.
- [x] **D2 Bölünme/bedelsiz** – `src/veri.py`: tekrar indirilen eski günlerin kapanışı %0,1'den fazla değiştiyse tüm geçmiş baştan indirilir. Boş hacim artık çökertmez.
- [x] **D3 Yön anlamlılığı** – `src/tahmin/yon.py`: test %50'ye değil "hep çoğunluk yönünü söyle" tabanına karşı.
- [x] **D4 Doğrulanmamış sayılar** – `src/tahmin/dogrulama.py`: 1–20 günlük bandın ve ertesi gün aralığının geçmiş kapsaması (iki yönlü binom), kısa vade görünümünün 10 günlük geçmiş başarısı; uzun vade "test edilmedi" işaretli; doğrulanmamış ATR aralığı (aralik_5g) kaldırıldı. Ekranda tutmayan her sayı "güvenme" diye soluk gösterilir.
- [x] **D5 Çoklu test** – `src/tahmin_aktar.py`: Bonferroni, eşik = 0,05 / (4 × hisse sayısı); JSON'da `coklu_test`.
- [x] **D6 Fiyat tarihleri** – Portföy ve izleme ekranı fiyatların hangi günün kapanışı olduğunu, eski kalan hisseyi ve günlerdir güncellenmeyen veriyi yazar.
- [x] **D7 "1.000" adet** – adet "1.000" → 1000; fiyatta "1.234" belirsiz sayılıp reddedilir.
- [x] **D8 Fiyat verisi yok** – Portföy 0 TL yerine "–" ve hata mesajı gösterir.
- [x] **D11 Komisyon** – İşlem formunda isteğe bağlı "Komisyon + BSMV (TL)": alışta maliyete eklenir, satışta gelirden düşülür.
- [x] **D14 Portföy kayıt hatası** – IndexedDB açılamazsa ekranda mesaj, bağlantı yeniden denenir, `navigator.storage.persist()` istenir.

### Denetim düzeltmeleri – kalanlar (2026-12-09, Yavuz: "hepsini yap")

- [x] **D9 DM testi** – `karsilastirma.py`: Newey–West (HAC) varyans + HLN küçük örnek düzeltmesi.
- [x] **D10 Mum olayları** – Aynı hissede `ufuk` gün içinde tekrar eden olay tek sayılır, aynı gün birçok hissedeki olay tek gözlem; birleşik mumda doğrulama eşiği de Bonferroni'li. Eski sonuç tablosu bilgisayarda yeniden çalıştırılmalı.
- [x] **D12 Aralık kalibrasyonu** – backtest satırlarında `aralik_guvenilir`; ertesi gün aralığı kapsama testi `ertesi_gun.py` içinde.
- [x] **D13 Hayatta kalan yanlılığı** – Test listesi `ayarlar.MUM_TEST_HISSELERI`; not hissenin o testte olup olmadığını ve yanlılık uyarısını yazar.
- [x] **D15 Toplayıcı** – `src/toplayici.py` (`--tur`, adım başına hata yalıtımı, `meta.json`) ve `.github/workflows/toplayici.yml` (4 cron, Cloudflare Pages yayını, actionlint temiz). Plan 1.7/1.8/1.10 bu yolla karşılandı; plandaki `GuncellemeSonucu`/50'lik grup tasarımı yerine mevcut `disa_aktar`/`haber_aktar`/`tahmin_aktar` adımları çağrılıyor. İlk gerçek çalıştırma repo kurulunca yapılacak.
- [x] **D16 PWA** – `web/public/manifest.webmanifest`, `sw.js` (veri için önce ağ, çevrimdışıysa önbellek + "Çevrimdışı" şeridi), ikonlar. Plan 3.5'teki kurulum ipucu ve "yeni sürüm" bildirimi yapılmadı.
- [x] **D17 Duygu etiketleri** – Model etiketleri `config.id2label`'dan okunur; belirsizse `EtiketHatasi`, gerekirse `ayarlar.DUYGU_ETIKETLERI` elle verilir.
- [x] **D19 CLI hataları** – `src/komut.py`: bir hissenin hatası diğerlerini durdurmaz.
- [x] **D20–D21** – Alarmda tarih kapanışı yazar; izleme listesinde ertesi gün aralığının geçmiş isabeti ve "güvenme" etiketi.
- [x] **D22 Tatiller** – `src/takvim.py` (`holidays.Turkey`): ertesi gün, bant günleri, Prophet ve KAP günü tatilleri atlar.
- [x] **D23–D25 Testler** – web `veri.js`/`grafik.js`/`uygulama.js`, `betikler/`, puanlama dalları, `kap_istegi`, ARIMA-geçti dalı.
- [x] **D26–D29** – Ortak `IST`/`UYARI`/eşikler `ayarlar.py`'de, yön özeti tek fonksiyon; haber veritabanı bağlantıları kapanıyor; `requirements.txt` koddaki kütüphanelerle test ediliyor; Prophet genel rastgele durumu bozmuyor; az veride anlaşılır hata; bozuk alarm/portföy kayıtları HTML'e sızmıyor; `.yedek-*/` `.gitignore`'da.
- Bilerek yapılmayan: F/K ve PD/DD puana katılmıyor (ücretsiz geçmiş veri yok, backtest edilemiyor) → ekranda "temel veri yok" kalır.


### İkinci denetim düzeltmeleri (2026-12-09, Yavuz: "en gerekliler")
- [x] **E1 Gün içi yayında tahminler kaybolmasın** – İş akışı `data/` ile birlikte `web/public/veri/`'yi de önbellekten geri yükler (`actions/cache/restore` + `save`); akşamki tahminler gün içi yayınlarda kalır, o gün alınamayan hisse eski tarihiyle kalır. Tek hisse hatası önbelleğin kaydedilmesini engellemez (`continue-on-error`), iş en sonda yine kırmızı biter.
- [x] **E2 Çöken çalışma yayınlanmasın** – `src/yayin_kontrol.py`: `meta.json` bu çalıştırmada yazılmış ve `ozet.json` dolu değilse derleme/yayın yapılmaz; `if: always()` kaldırıldı. Testler: `tests/test_yayin_kontrol.py`, `tests/test_is_akisi.py`.
- [x] **E3 Yüzde doğrulaması** – `yon.olasilik_kalibrasyonu`: Brier skoru taban orandan iyi VE kalibrasyon hatası ≤ 5 puan değilse ekranda "%62" yerine yalnız "Yön: yükseliş" ve nedeni yazılır (`olasilik_guvenilir`, `olasilik_hukmu`).
- [x] **E4 Eski veri uyarısı** – `web/src/tazelik.js` + `meta.json`: güncelleme bir iş günü kaçırılınca her ekranın üstünde "Veriler eski" şeridi.
- [x] **E10 KAP** – KAP adımı yalnız kapanış çalıştırmasında (günde 1); yayınlanan `haber/*.json` bildirim özetini içermez (yalnız konu, skor ve KAP bağlantısı).
- [x] **E13 Portföy yedeği** – Portföy ekranında "Yedeği kaydet" (iPhone paylaşım → Dosyalar) ve "Yedekten yükle" (doğrulama + onay, ya hep ya hiç).
- [x] **E14 Uygulama güncellemesi** – `sw.js` sayfayı önce ağdan alır; önbellek adı her derlemede değişir (`web/surum_eklentisi.js`), eski önbellekler silinir. Testler: `web/tests/sw.test.js`.

### BIST 100 ve Piyasa ekranı (2026-12-09, Yavuz: "yap bist 100ü", "ilk açılış ekranı piyasa")
- [x] **B1 BIST 100 evreni** – `bist100.txt` (1 Eki–31 Ara 2026 dönemi, iki kaynakla karşılaştırıldı; her çeyrek güncellenmeli). Toplayıcı fiyat ve tahmin adımlarını `izlenecekler.txt` + `bist100.txt` ile çalıştırır; KAP haberi yalnız `izlenecekler.txt` (KAP 429). Tahminlerin çoklu test düzeltmesi hisse sayısıyla sıkılaşır.
- [x] **B2 Piyasa verisi** – `src/piyasa_aktar.py` → `piyasa.json`: BIST 100 endeksi, dolar/TL, euro/TL, gram altın (ons × dolar ÷ 31,1035, açıklamasıyla) ve BIST 100 hisseleri; Yahoo'dan tek toplu istek, günde 4 kez, veritabanına yazılmaz.
- [x] **B3 Piyasa ekranı** – `web/src/ekranlar/piyasa.js`: açılış ekranı (boş adres ve manifest `start_url`), göstergeler, günün yükselen/düşen 5'i, aranabilir/sıralanabilir BIST 100 listesi, saat ve kaynak etiketi.
- [x] **B4 IZFAS ve şüpheli sıçrama** – IZFAS `izlenecekler.txt`'ye eklendi (BIST 100'de değil). `disa_aktar.supheli_sicramalar`: son ~2 yılda ±%10 BIST fiyat sınırını aşan günlük değişim (düzeltilmemiş bölünme/bedelsiz) `ozet.supheli_sicrama`'ya ve toplayıcı günlüğüne yazılır; hisse ekranı "güvenme" uyarısı gösterir.
- [x] **B5 Her açılış Piyasa** – `yonlendirme.acilisRotasi` + `main.js`: uygulama her açılışta Piyasa ile başlar (iPhone ana ekran simgesi eski `#/portfoy` başlangıç adresini sakladığı için manifestten bağımsız); sembollü hisse/tahmin bağlantıları olduğu gibi açılır.
- [x] **B6 Sıçrama öncesi atılır** (Yavuz seçti) – `disa_aktar.sicrama_sonrasi`: şüpheli sıçramalı hissede grafik, göstergeler ve tahminler yalnız son sıçrama gününden sonraki veriyle hesaplanır (`veri_baslangici`); temiz veri backtest'e yetmezse eski tahmin dosyası ve özet `beklenen` silinir, hisse "atlandı" diye geçilir (çalışma kırmızı olmaz).
- [x] **B7 BIST 500** (Yavuz: "bist 500 yap", aradığı hisse yoktu) – `bist500.txt` (501 sembol, hisse.net; BIST 100'ü kapsar). Piyasa ekranı (canlı fiyat) her çalışmada BIST 500; hisse dosyaları/göstergeler kapanışta izlenenler + BIST 500; ağır tahminler kapanışta izlenenler + BIST 100. Gün içi çalışmalarda fiyat adımı yok (yarım mum zaten kaydedilmiyor). İş akışı zaman aşımı 90 dk.
- [x] **B8 Tahmin aramasında isim önerisi** (Yavuz isteği) – Tahmin ekranındaki açılır liste yerine portföydeki gibi arama kutusu: kod ya da şirket adı yazınca (Türkçe harfsiz de) öneri çıkar, dokununca/Enter ile o hissenin tahmini açılır. `HISSE_ADLARI` BIST 500'ün tamamını kapsar (400 ad eklendi); adı sorguyla başlayanlar önce gelir. `bist500.txt`: BIEN → BIENY düzeltildi. Tahmini olmayan hissede "yalnız BIST 100 ve izlenenler" açıklaması.
- [x] **B9 Tahmin ekranı sıralı liste** (Yavuz isteği, 2026-12-10) – Tahmin sekmesi açılınca tüm tahminli hisseler küçük kartlar halinde yükselme ihtimaline göre (büyükten küçüğe) dikey listelenir; karta basınca mevcut detaylı tahmin açılır, "‹ Sıralı liste" ile dönülür. Yarın / 5 iş günü seçimi. İhtimal ham model olasılığı değil, ölçülmüş oran: `yon.benzer_gun_orani` – model geçmiş 2 yılda bugünküne en yakın olasılığı verdiği 40 günde fiyatın gerçekten yükseldiği yüzde (`yon.gerceklesen`, `ozet.json` `beklenen.ihtimal_1/ihtimal_5`). Etiket: ≥%65 "Yükselecek", %55–65 "Büyük ihtimalle yükselecek", %45–55 "Sabit kalacak", altı "Düşecek".

### Yapay zekâ asistanı (2026-12-10, Yavuz: "uygulamaya yapay zekâ aracı", "bedavadan")
- [x] **Y1 Asistan sekmesi** – `web/src/ekranlar/asistan.js` + `web/src/asistan.js`: sohbet ekranı; sorudaki hisseyi koddan ya da şirket adından bulur (devam sorusunda önceki hisse), uygulamanın kendi verisini (fiyat özeti, kısaltılmış tahmin, son önemli haberler, portföy K/Z; hisse yoksa yükselme ihtimali sıralaması) bağlam olarak gönderir. Sunucu: `web/functions/api/asistan.js` (Cloudflare Pages Function) Workers AI ücretsiz kotası (10.000 neuron/gün, ~150+ soru), model `@cf/google/gemma-4-26b-a4b-it`; anahtar ve kart yok, bağlama `web/wrangler.toml`. Talimat: yalnız verilen veriyi kullan, uydurma sayı yok, veride yoksa "yok" de. Yayın artık `web/` içinden (`pages deploy dist`).
- [x] **Y2 Ad: Borsa Canavarı** (Yavuz) – sekme "Canavar" (7 sekmeye sığsın diye kısa), ekran başlığı ve asistanın kendini tanıtması "Borsa Canavarı".
- [x] **Y3 Boş cevap düzeltmesi** (Yavuz: "boş cevap atıyor") – Gemma 4 düşünme modunda token payı düşünceye gidip cevap boş kalıyordu: düşünme kapatıldı (`chat_template_kwargs.enable_thinking=false`), pay 2000 token; cevap her biçimden okunur; yine boşsa bir kez `@cf/meta/llama-3.3-70b-instruct-fp8-fast` ile denenir, o da boşsa hata mesajı cevabın biçimini yazar.
- [x] **B9 Tahminler BIST 500** (Yavuz, 2026-12-10: "bist 100 için olan her şeyi bütün borsaya uygula") – Yön, beklenen değişim, ertesi gün kartı, model backtest'i, kısa/uzun vade ve mum analizi artık izlenenler + BIST 500'ün tamamında (`TAHMIN_EVRENI = bist500.txt`). Ücretsiz Actions süresine sığsın diye: RSI/EMA döngüleri numpy'a taşındı (sonuç eski döngüyle birebir aynı, testli) ve `src/tahmin_aktar.py` hesapları tüm çekirdeklerde paralel yapar (`--isci`, "spawn" süreçleri; veri okuma ve dosya yazma ana süreçte, sembol sırasıyla; paralel ve tek süreç çıktısı birebir aynı, testli). Tahmin günde 1 kez, kapanıştan sonra: modeller yalnız kesinleşmiş günlük kapanışları kullandığı için sabah ikinci çalıştırma aynı sayıları verirdi ve ücretsiz süreyi aşardı.
- [x] **B10 Tahmin süre sınırı** (2026-12-10) – BIST 500'ün ilk tam çalışmasında 501 hissenin 360'ı 83 dakikada bitti, iş 90 dk'da iptal oldu (2 çekirdekli ücretsiz makinede hisse başı ~14 sn). Tahmin adımı artık en çok `TAHMIN_SURE_DK = 40` dk yeni hisse başlatır: sıra izlenenler → BIST 100 → kalanlar (tahmini hiç olmayan, sonra en eski yazılan önce; `src/toplayici.py: tahmin_sirasi`). Yetişemeyen hisse eski tahminiyle kalır; Tahmin listesinde güncellerin arkasında ve tahmin tarihiyle görünür, not kaç hissenin yenilenemediğini söyler. İş akışında BLAS tek iş parçacığı.
- [x] **B11 Repo açık, 500 hissenin hepsi her akşam** (Yavuz, 2026-12-10: "aç gitsin, 500'ü de yenile her gün") – Açık repoda Actions dakikası sınırsız ve makine 4 çekirdek. `TAHMIN_SURE_DK = 90` (yalnız emniyet), iş zaman aşımı 120 dk. Öncelik sırası (izlenen → BIST 100 → en eski) yerinde kaldı.
- [x] **B12 Yeni hisseler hata sayılmaz** (2026-12-10) – İlk tam çalışmada 34 yeni halka arz (< 256 işlem günü) tahmin adımını kırmızı bitirdi. `tahmin_verisi` bunlarda `YetersizVeri` verir; hisse atlanır (eski dosya silinir), hata sayılmaz. Tahmin ekranı nedenini söyler.
- [x] **B13 Tahmin detayı derli toplu** (Yavuz, 2026-12-10: "tahmin kısmı çok dağınık… derli toplu olsun") – Karta basınca açılan detay üç katmanlı: (1) Sonuç kartı – Yarın ve 5 iş günü yan yana; listedeki ölçülmüş yükselme ihtimali + etiket, beklenen % ve %80 fiyat aralığı; (2) kısa/uzun vade satırları; (3) "Neden? Ayrıntılar" altında katlanabilir bölümler (Göstergeler, Fiyat aralığı, Tahmin modelleri, Mum grafiği, Haberler, Geçmiş başarı), kapalıyken başlıkta tek satır özet. İçerik çıkarılmadı, yalnız düzenlendi. Yeni bölüm `bolumHtml()` ile eklenir.

### Anlık fiyatlar (2026-12-10, Yavuz: "bana anlık değerleri göster")
- [x] **C1 Canlı fiyat** – `web/functions/api/canli.js` (Cloudflare Pages Function, ücretsiz) Yahoo `v8/finance/spark` uç noktasından (anahtarsız, istek başı en çok 20 sembol, Cloudflare önbelleği 60 sn) son fiyat, son işlem zamanı ve resmi günlük değişimi (`fulldayChangePercent`) verir. `chartPreviousClose` ve özet uç noktasının `regularMarketPreviousClose`'u kullanılmaz: 2026-12-10'da XU100 için iki gün öncesini gösteriyordu; `fulldayChangePercent` ise saatlik mumlarla doğrulandı ve hisselerde özet uç noktasının değişimiyle birebir aynı. Uygulama (`web/src/canli.js`) ozet.json ve piyasa.json üstüne canlı değeri yazar: Piyasa (göstergeler, gram altın, BIST 500), Portföy, İzleme ve alarmlar anlık; açık ekran dakikada bir ve uygulamaya dönünce yenilenir. Canlı veri alınamazsa toplayıcının yayınladığı veri aynen görünür. Ekranda "son işlem saati, ~15 dk gecikmeli" yazar. Service worker `/api/`'yi önbelleğe almaz.

### Büyük yatırımcıların kuralları (2026-12-10, Yavuz: "en büyük borsacıların kitaplarını oku, önerilerde etkili olsun")
- [x] **U1 Ustaların kuralları ve BIST backtest'i** – `src/tahmin/ustalar.py`: Minervini trend şablonu, O'Neil hacimli 52 haftalık zirve kırılımı ve göreli güç, Darvas kutusu, Turtle 20/55 gün kırılımı, Weinstein 2. evre, zarar kes. `betikler/ustalar_testi.py` BIST 500'ün 462 hissesinde 2014–2026 (ertesi gün açılışta giriş, piyasa ortalamasına göre fazla getiri, Bonferroni + uçlar kırpık + iki dönem). İşe yarayanlar kısa vade puanına girdi: O'Neil kırılımı (+20; 20 günde %5,9 fazla) ve Minervini şablonu (+5; 5 günde %0,22 fazla); O'Neil gerekçesinde %15 zarar kes fiyatı. Darvas, Turtle, Weinstein, göreli güç tek başına, piyasa yönü filtresi işe yaramadı; Graham/Buffett/Lynch geçmiş bilanço verisi ücretsiz olmadığı için test edilemedi. Rapor: `docs/sonuclar/2026-12-10-buyuk-yatirimcilar.md`.
- [x] **U2 İşe yaramayanlar ve temel analiz bilgi olarak** (Yavuz: "diğerlerini de es geçme") – Darvas, Turtle 20/55, Weinstein, göreli güç: kısa vade gerekçelerinde var/yok + ölçülen sonuç; Graham/Buffett/Lynch: uzun vade gerekçelerinde Yahoo'dan bugünkü F/K, PD/DD, özsermaye kârlılığı (`src/yahoo_ozet.py: temel_ozetleri`, 100'erli tek istek). Hepsi puana katılmaz; F/K ve PD/DD puan katkısı kaldırıldı. Bilançosu USD/EUR olan şirkette oranlar yanlış olduğu için gösterilmez.

### E-posta koduyla giriş (2026-12-09, Yavuz isteği)
- [x] **G1 Uygulama tarafı** – Veri ve canlı fiyat istekleri `X-Requested-With` başlığıyla; oturum bitince (401) sayfa bir kez yenilenir, giriş ekranı gelir (`web/src/giris.js`, `veri.js`, `canli.js`). Manifest giriş çereziyle istenir.
- [x] **G2 Kodlu giriş (2026-12-11)** – Cloudflare Access ücretsiz planı da kart istedi → Yavuz reddetti, kendi sistemimiz: `web/functions/_middleware.js` (Pages Function) 8 haneli kodu Resend ücretsiz planıyla (kartsız) yalnız `GIRIS_EPOSTA`'ya yollar; oturum imzalı çerezle 1 yıl. Sunucuda veri saklanmaz. `RESEND_API_KEY` yoksa giriş kapalı. Ayrıntı `docs/giris.md`. Testler: `web/tests/giris_api.test.js`.

### Haberler ekranı (2026-12-10, Yavuz: "haberler kısmı, patlama ihtimali olanlar, her gün araştırsın"; "batma olanları da koy iki ayrı başlık altında")
- [x] **H1 Patlama / sert düşüş adayları** – `src/radar.py` → `radar.json`, toplayıcıda açılış + kapanış (gelişmelerden sonra; internete çıkmaz, veritabanından okur). Sinyaller (yalnız o güne kadarki veriyle): olağandışı hacimle yükseliş/düşüş (20 gün ortalamasının 2 katı), 1 yıllık zirve/dip kırılımı, hacimli zirve/dip, hacimli sert (%5+) yükseliş/düşüş. Ölçüm: BIST 500'ün ~5 yıllık bütün günlerinde sinyalden sonraki 20 iş gününde kapanışın en az bir kez ±%10 gittiği oran, sıradan günle karşılaştırma. Geçerlilik: oran sıradan günden yüksek + aynı gün bütün hisselere göre fazla getiri yönünde ve gün kümeli t ≥ 1,96 + dönemin iki yarısında da aynı yönde (oynaklık yön sayılmaz, testli). Yalnız geçerli sinyali olan hisseler listelenir, ölçülmüş orana göre sıralı. Sonuç: `docs/sonuclar/2026-12-10-haber-radari.md`.
- [x] **H2 Haberler sekmesi** – `web/src/ekranlar/haberler.js`: "Patlama ihtimali olanlar", "Sert düşüş riski olanlar" (kartta ölçülmüş oran, olay sayısı, sıradan gün, ters yön oranı, piyasaya göre fazla getiri, sinyaller, hissenin son 3 gündeki önemli haberleri; karta basınca Tahmin detayı), "Günün önemli haberleri" (son 48 saat, BIST 500, gelisme dosyalarından) ve sinyallerin ölçüm tablosu. Haberler geçmişte ölçülemediği için sıraya girmez. Sekme Tahmin ile Canavar arasında (8 sekme).

### Telefona anlık bildirim (2026-12-10, Yavuz: "Olur mükemmeli")
- [x] **B1 Web Push** – iPhone'da ana ekrana eklenen uygulamaya (iOS 16.4+) bildirim, tamamen ücretsiz. `web/bildirim/webpush.js` RFC 8291 (aes128gcm) şifrelemesi ve RFC 8292 VAPID imzasını yalnız WebCrypto ile yapar (paket yok); şifreleme bağımsız `http_ece` kütüphanesiyle çözülerek doğrulandı. VAPID anahtarı ilk istekte üretilip KV'de saklanır, elle gizli anahtar girilmez.
- [x] **B2 Bildirim servisi** – Ayrı Worker `borsa-kaplani-bildirim` (`web/bildirim/worker.js`, internete açık adresi yok, yalnız giriş yapılmış Pages Function `functions/api/bildirim/[[yol]].js` servis bağlamasıyla ulaşır) + Workers KV. Hafta içi 5 dakikada bir: borsa açıkken (10:00–18:30) fiyat alarmları Yahoo'dan (~15 dk gecikmeli), RSI alarmları toplayıcının yüklediği günlük RSI ile kontrol edilir; tetiklenen alarm bir kez bildirilir. Kapanış çalışmasının akşam özeti (patlama / sert düşüş adayları + BIST 100) aynı gün bir kez gönderilir, Alarmlar ekranından kapatılabilir. KV yalnız değişince yazılır (ücretsiz kota: günde 1.000 yazma).
- [x] **B3 Uygulama** – Alarmlar ekranında "Telefona bildirim" kartı: izin ver, deneme bildirimi, kapat, akşam özeti. Bildirimler açıksa alarmlar sunucuyla eşitlenir; uygulama kapalıyken tetiklenen alarm açılışta üstte görünür. "Yeniden kur" alarma yeni kimlik verir. Bildirime dokununca ilgili ekran açılır. Portföy telefonda kalır.
- [x] **B4 Yayın** – İş akışı KV ad alanını (yoksa) açar, Worker'ı kurar ve `python -m src.bildirim_verisi` çıktısını KV'ye yükler; Worker kurulamazsa Pages bağlaması çıkarılıp site bildirimsiz yayınlanır ve iş kırmızı biter.
- [x] **B5 KAP duyuru bildirimi** (Yavuz, 2026-12-11) – Portföy + izleme listesindeki hisselerin yeni KAP duyuruları 5 dakikada bir tek istekle (`web/bildirim/kap.js`, `disclosure/members/byCriteria`, şirket kimlikleri `src/kap_sirketler.py`) bulunur; önemliler telefona bildirilir, son 30 gün Haberler ekranının başında listelenir, Alarmlar'da "Önemliler / Hepsi / Bildirme" ayarı. Biçim 2026-12-11'de Actions'ta gerçek KAP cevabıyla doğrulandı (6 şirket, 7 gün: 0,2 sn; bütün gün tüm şirketler: 496 duyuru, 263 KB).
- [x] **B6 Kullanıcı başına bildirim** (Yavuz, 2026-12-11: "Düzelt") – Her girişli kullanıcının kendi push aboneliği, alarmları, ayarları ve KAP hisseleri (KV'de "k:<kimlik>:" öneki; sahip önekisiz, eski kayıtlar yerinde). Kimlik middleware → Pages köprüsü → "x-bk-kullanici" başlığı; istemcinin yolladığı başlık silinir. Zamanlayıcı her kullanıcıyı ayrı işler.


### Performans karnesi (2026-12-10, Yavuz: "performans kısmı olsun, ana sekmede de bulunsun, kendini her gün tahminleriyle değerlendirsin, haftalık ve aylık gelişimine bakalım")
- [x] **K1 Tahmin arşivi** – `src/karne.py`: her kapanışta o günün verisiyle yapılan tahminler (ölçülmüş yükselme ihtimali ve beklenen %, yarın + 5 iş günü) `arsiv/tahminler/<tarih>.json` dosyasına değişmez biçimde yazılır (ikinci çalışma ezmez; süre sınırında yenilenemeyen eski tahmin girmez). Arşiv Actions önbelleğinde değil, repodaki `karne` dalında (iş akışı "Tahmin arşivini al / kaydet").
- [x] **K2 Puanlama** – vadesi gelen tahminler veritabanındaki gerçek kapanışla: yön isabeti (yalnız ≥%55 / ≤%45 kararlı tahminler; yazı-tura %50 ve "hep yükselecek" referansı), Brier (yazı-tura 0,25), beklenen % hatası ("değişmez" = %0'a karşı), listenin ilk 10 / son 10'unun getirisi tüm hisselere karşı, etiketlere göre gerçekleşen. Günlük, haftalık, aylık → `karne.json`. Arşivde olmayan gün uydurulmaz.
- [x] **K3 Arayüz** – Piyasa ekranında kısa karne kartı (yarın tahminleri: son gün / son hafta / tümü yön isabeti; veri birikene kadar ilk sonuç tarihi), `#/performans` ayrıntı ekranı (Yarın / 5 iş günü; Günlük / Haftalık / Aylık grafik ve tablo; etiket tablosu).
- [x] **A1 Açılış efekti** (Yavuz, 2026-12-10: "açılışa kısa ve güzel bir efekt") – `web/index.html` içinde satır içi (JS beklemeden ilk karede): kaplan başı büyüyerek belirir, alnındaki grafik çizgisi çizilir, üstünden ışık geçer, "Borsa Kaplanı" yazısı yerine oturur; ~1,4 sn sonra yumuşakça kaybolur. Uygulama altta aynı anda kurulur (veri beklenmez). Dokununca atlanır, aynı oturumda (ör. giriş sonrası yenileme) tekrar oynamaz, hareket azaltma açıksa kısa ve hareketsiz. Zemin giriş ekranıyla aynı; iPhone 15 / Pro Max açılış görüntüleri (`public/acilis-*.png`, girişsiz açılır) aynı zemin, beyaz flaş olmaz. `web/src/acilis.js`, test `web/tests/acilis.test.js`.

### Portföy risk araçları (2026-12-10, Yavuz: "Ekle önerdiklerini" – risk araçları)
- [x] **R1 Risk ölçümü** – `betikler/risk_olcumu.py` (Actions'ta): hisse sektörleri, her hissenin kötü dönem düşüşü (60 iş günü, en kötü %5), aynı/farklı sektör sepetleri → `web/src/risk_verisi.js`. Sonuç: `docs/sonuclar/2026-12-10-portfoy-risk.md` (tek hisse −%29,8, 5 farklı hisse −%19,5; sektör farkı ~1 puan → sektör uyarısı yok).
- [x] **R2 Portföy ekranında risk** – `web/src/risk.js`: zarar-kes (ortalama maliyetin %15 altı, backtest'e dayalı; satırda fiyat ve uzaklık, altına inince "Risk uyarıları"), "Ne kadar almalıyım?" (sermaye × risk% / (fiyat × zarar-kes%) → adet), tek hisse sınırı (%25) aşılınca ölçülmüş portföy etkisiyle uyarı. Ayarlar telefonda (`bk.risk`). "Zarar-kes alarmlarını kur" düğmesi her hisseye Alarmlar'da "fiyat X altına düşerse" kurar (bildirimler açıksa uygulama kapalıyken de push, PR 38).

### Portföy karnesi (2026-12-10, Yavuz: "ekle önerdiklerini" — portföyü BIST 100, dolar, altın ve enflasyonla kıyasla)
- [x] **4.8 Kıyas verisi** — `src/kiyas_aktar.py` → `veri/kiyas.json` (her toplayıcı çalışmasında): BIST 100, dolar/TL, gram altın (ons × dolar ÷ 31,1035) son 10 yıl günlük (Yahoo); TÜFE aylık değişimleri TCMB sayfasından (TÜİK, 2005'ten beri, anahtarsız) zincirlenip ay sonlarına yazılır. Bir kaynak düşerse önceki dosyadaki seri korunur. Test: `tests/test_kiyas_aktar.py`.
- [x] **4.9 Karne hesabı ve bölümü** — `web/src/portfoy_karnesi.js`, `web/src/ekranlar/portfoy_karnesi.js`: her alışta ödenen para (komisyon dahil) aynı gün kıyasa yatırılmış, her satışta alınan para aynı gün çekilmiş sayılır; bugünkü değer, kazanç, fark ve dönem içi para ağırlıklı getiri (Modified Dietz, yıllık değil). TÜFE ay içinde günlere bileşik dağıtılır, açıklanmamış ay eklenmez. Zaman grafiği (SVG) açılınca işlem yapılan hisselerin geçmişi indirilir. Test: `web/tests/portfoy_karnesi.test.js`, `web/tests/portfoy_karnesi_ekrani.test.js`.
### Sanal portföy (2026-12-10, Yavuz: "Ekle önerdiklerini" – gerçek para koymadan uygulamanın önerileriyle deneme)
- [x] Model portföy (`src/sanal_portfoy.py`): kapanışta, tahminlerden sonra; 100.000 TL, 5 iş günlük ölçülmüş yükselme ihtimali ≥ %55 olan en çok 5 hisse, ertesi gün açılıştan alım, en az 5 işlem günü tutma, %15 zarar kes, binde 2 komisyon, BIST 100 ile karşılaştırma. Geçmişe dönük doldurma yok, ilk çalışmada başlar.
- [x] Kalıcı arşiv: performans karnesinin `karne` dalında (`arsiv/sanal_portfoy.json`); Actions önbelleği silinse de geçmiş kalır.
- [x] Portföy sekmesinde Benim · Deneme · Model seçimi; Deneme = elle işlem girilen, gerçek portföyden ayrı kayıt (IndexedDB `borsa-kaplani-deneme`); Model ekranı değer, BIST 100 farkı, grafik, hisseler, sonraki açılıştaki emirler, işlemler ve kurallar.

### Bilanço ve temel analiz (2026-12-11, Yavuz: "bilanço ve temel analiz", "ilerleyen ayların da ilerlemesini referansına kat")
- [x] **T1 Bilanço toplayıcı** – `src/bilanco.py`: İş Yatırım'ın ücretsiz mali tabloları (2009'dan bugüne, sanayi XI_29 + banka UFRS, TL) ve günlük piyasa değeri (düzeltilmemiş kapanış × sermaye). `.github/workflows/bilanco.yml` her gece 22:30'da eksik geçmişi ve yeni açıklanan çeyrekleri repodaki `bilanco` dalına yazar (önbellek silinse de kalır). İlk toplama: 491 / 501 hisse.
- [x] **T2 Oranlar ve kurallar** – `src/temel.py`: F/K, PD/DD, reel özsermaye kârlılığı, net borç/FAVÖK, marjlar, reel satış ve kâr büyümesi, cari oran, Piotroski F (8 ölçüt), Greenblatt; kurallar Graham, Graham savunmacı, Buffett, Lynch (PEG), Piotroski, Greenblatt, ucuz F/K / PD/DD, düşük borç, kâr büyümesi, zarar. Backtest'te çeyrek yalnız yasal son açıklama gününden sonra bilinir (ileriye bakma yok); enflasyon muhasebesi (TMS 29) öncesi ROE reele çevrilir.
- [x] **T3 BIST backtest'i** – `betikler/temel_testi.py`: 477 hisse, 2010–2026, her ay sonu, 3/6/12 ay sonraki getiri tüm hisselerin ortalamasına göre; Newey-West t, Bonferroni (33 test), uçlar kırpık, iki yarı. Hiçbir kural tutmadı → puana girmez, bilgi. Rapor: `docs/sonuclar/2026-12-11-temel-analiz.md`.
- [x] **T4 Ekran** – Uzun vade gerekçelerinde oranlar + kural durumu (`src/puanlama.py`), hisse detayında "Bilanço ve temel analiz" bölümü (`web/src/temel.js`): oranlar, son 8 çeyrek, kurallar ve BIST'teki ölçülen sonuçları. Yahoo'nun yanlış (USD raporlayan şirketlerde) F/K'sı yerine İş Yatırım TL verisi.
- [x] **T5 Canlı karne** – `src/temel_karne.py`: her kapanışta kuralları sağlayan hisseler `karne` dalına (`arsiv/temel/`) yazılır; her ayın ilk kaydı bir kohort, bugüne kadarki getirisi tüm hisselere göre Performans ekranında ("Temel analiz kuralları (canlı)").

### Gün içi grafik (2026-12-11, Yavuz: "Gün içi grafiği yapalım")
- [x] **GI1 Gün içi veri** – `web/functions/api/gunici.js` (Pages Function, ücretsiz, anahtarsız): Yahoo `v8/finance/chart` 1G = 5 dk (1 / 15 dk seçilebilir), 5G = 15 dk (5 dk / 1 sa seçilebilir), ~15 dk gecikmeli; boş mum atlanır, uydurulmaz; 60 sn Cloudflare önbelleği. Test: `web/tests/gunici_api.test.js`.
- [x] **GI2 Hisse ekranında gün içi grafik** – aralık satırına 1G ve 5G eklendi (günlüklerden önce); mum + yöne göre renkli hacim, eksende İstanbul saati, altta kaynak / mum süresi / son mum saati. Uygulama açıkken dakikada bir yenilenir. `web/src/gunici.js`, `web/src/gunici_grafik.js`.
- [x] **GI3 Çizim araçları** – yatay çizgi (fiyat; tüm aralıklarda görünür) ve trend çizgisi (iki dokunuş; gün içi ve günlük ayrı), geri al, temizle. Telefonda hisse başına saklanır (`bk.cizim.<SYM>`). `web/src/cizim.js`, `web/src/cizim_katmani.js`. Testler: `web/tests/cizim*.test.js`, `web/tests/ekran_gunici.test.js`.

### Hatalardan öğrenme ve Performans sekmesi (2026-12-11, Yavuz: "farklı sekme aç, yaptığın her hatadan kendi öğrenimini geliştir", "yanlışlarından ders çıkar, makine öğrenimi", "hem eski bilgisi hem yeni öğrendiği birlikte çalışsın")
- [x] **Ö1 Geçmiş tahminler** – `src/tahmin_aktar.py` her hisse için ana modelin (LightGBM yön) son 2 yıldaki walk-forward tahminlerini, o gün gösterilecek ölçülmüş ihtimali (yalnız o gün sonucu belli olan günlerden, `src/ogrenme.gecmis_ihtimaller`), gerçek sonucu ve o günkü koşulları (RSI, 50 günlük ortalamaya uzaklık, oynaklık, 5/20 gün getirisi) `data/ogrenme/<SYM>.csv`'ye yazar (Actions önbelleği; silinirse sonraki kapanışta yeniden oluşur).
- [x] **Ö2 Düzeltme modeli** – `src/ogrenme.py` (kapanışta, tahminden sonra, karneden önce): küçük LightGBM, girdisi ana modelin ihtimali + koşullar + sektör + piyasa (o gün tüm hisselerin 20 günlük getirisi, ortalamasının üstündeki hisse payı); her akşam bütün geçmişle (atmadan) yeniden eğitilir. Son ihtimal = ağırlık × yeni + (1 − ağırlık) × eski; ağırlık geçmişte en isabetli karışım (yalnız o gün bilinen sonuçlardan). Walk-forward aylık; devreye girme: Brier iyileşmesi Newey-West tek yönlü p < %2,5 (iki ufuk, Bonferroni), test döneminin iki yarısında da iyileşme, en az 60 test günü. Canlıda (karne) anlamlı kötüleşirse kendini kapatır. Devredeyken `ozet.json` ve `tahmin/<SYM>.json` ihtimalleri düzeltilir (ham `_ham` alanında). Karar günlüğü `arsiv/ogrenme/gunluk.json` (karne dalı) → `ogrenme.json`.
- [x] **Ö3 Karne** – arşive ham ihtimal ve koşullar da girer; karne düzeltilmiş ile ham ihtimali canlıda kıyaslar ve kararlı tahminlerin koşula göre isabetini (hata analizi, günler üzerinden test, Bonferroni) çıkarır.
- [x] **Ö4 Performans sekmesi** – alt sekmelere "Performans" (Haberler'den sonra): karnenin yanında "Hatalardan öğrenme" kartı (devrede mi, neden, eski/yeni karışım oranı, görmediği günlerdeki test, öğrendiği geçmiş, canlı kıyas, neye bakarak düzelttiği), "Nerede yanıldı?" (Geçmiş test / Canlı karne; sektör, piyasa, RSI, trend, söylediğimiz) ve "Ayar günlüğü". Tahmin ekranında düzeltilen ihtimalin altına "ana model %X dedi, %Y olarak düzeltildi" notu.
- [x] **Ö5 Güven eşiğine göre isabet (2026-12-13, Yavuz: "Olur ayarla")** – `src/karne.py` `guven_tablosu`: ihtimal ≥55/60/65/70/75/80 ("yükselecek") ve ≤45/40/35/30/25/20 ("düşecek") dilimlerinde tahmin sayısı, gün sayısı, isabet ve gün kümeli %95 aralık; isabet en az 30 tahmin ve 10 farklı günle gösterilir; %65 ve %70 isabete ulaşılan en düşük eşik. Canlı karne `ufuklar[u].guven`, geçmiş test (data/ogrenme walk-forward geçmişi) ayrı `guven_gecmis`. Performans ekranında "Ne kadar emin olunca ne kadar tuttu?" (Canlı karne / Geçmiş test). Gerçek veri sonucu: `docs/sonuclar/2026-12-13-guven-esikleri.md`.
- [x] **Ö6 Kalibrasyon (2026-12-15, Yavuz: "programın kendini geliştirmesi şart")** – `src/ogrenme.py`: düzeltme modelinin yanında ikinci yol olarak izotonik kalibrasyon (ana modelin ihtimali → geçmişte gerçekleşen oran), aynı walk-forward ve devreye girme kuralı (Bonferroni 2 ufuk × 2 yol); geçen yollardan Brier'i düşük olan seçilir (`yontem`, `adaylar`). Gerçek veride 1 gün Brier 0,2537 → 0,2487, 5 gün 0,2614 → 0,2510 (p < 0,0001, iki yarıda da); ama hep aynı oranı söylemekle (0,248 / 0,249) neredeyse aynı: tek tek hisselerin yönü tahmin edilemiyor. Ayrıntı `docs/sonuclar/2026-12-15-kendini-gelistirme.md`.
- [x] **Ö7 Piyasadan iyi gidecekler** – `src/goreli.py` (ogrenme içinden): hisseleri birbirine göre sıralayan LightGBM; hedef ertesi açılışta alıp ufuk sonunda kapanışta satınca günün medyanını geçmek; fiyat özellikleri veritabanından (1 yıllık zirve/dip, oynaklık, son gün getirisi, hacim, açılış boşluğu, tavan/taban, gün içi sıralar). Walk-forward aylık; devreye girme: her gün ilk 10'un günün ortalamasına göre fazla getirisi > 0, NW p < %2,5, iki yarıda da, ≥60 gün. Canlı karne `ufuklar[u].goreli` (ilk 10 açılıştan alınınca), anlamlı kötüyse kapanır. `ozet.json` → `goreli_u`, `goreli_sira_u`; Tahmin listesinde "Piyasadan iyi gidecekler" sıralaması, detayda sıra, Performans'ta kart.
- [x] **G3 İkinci kullanıcı ve Pro (2026-12-11, Yavuz)** – `GIRIS_EPOSTA` virgüllü liste (ilk = sahip); diğerlerinin kodu sahibe gider, o iletir. Sahip dışındakiler misafir: yalnız Piyasa (sunucu `misafireAcik` ile denetler, gerisi 403). Kişiye özel Pro anahtarı (HMAC'tan türer) girilince 1 yıl tam erişim; sahip anahtarları Piyasa altında görür; iptal `PRO_IPTAL`. Testler: `giris_api.test.js`, `uygulama.test.js`, `giris.test.js`.
- [x] **G4 Brevo (2026-12-11, Yavuz)** – `BREVO_API_KEY` varsa kod herkesin kendi mailine Brevo ile gider (ücretsiz, kartsız); yoksa eskisi gibi Resend ile sahibe.
- [x] **G5 İkinci adres (2026-12-11)** – pages.dev Türkiye'de bazı ağlarda engelli (arkadaşta ERR_CONNECTION_TIMED_OUT). `web/vekil` Worker'ı `kaplan.<hesap>.workers.dev`'den pages.dev'e iletir; arayuz_yayini.yml kurar. Testler: `web/tests/vekil.test.js`.
- [x] **B13 Yedek zamanlayıcı** (2026-12-11) – GitHub'ın `schedule` tetikleyicisi repoda hiç çalışmadı (10–11 Aralık, Disable/Enable ve Yavuz'un kendi commit'i sonrası da). `web/zamanlayici`: Cloudflare Cron (ücretsiz, 2 zamanlayıcı) aynı saatlerde `workflow_dispatch` yapar; GitHub'ın kendi zamanlaması son 30 dk'da çalıştıysa atlar. Repo sırrı `GH_TETIK_TOKEN` (yalnız bu repo, Actions: Read and write) gerekir; toplayıcıdaki "Yedek zamanlayıcıyı kur" adımı Worker'ı kurar ve sırrı yükler.
- [x] **B14 Seans içi tahmin, 16.30'a hazır** (2026-12-15, Yavuz: "tahminleri bir sonraki gün için en geç 16.30'da hazırlamış olsun ki yarın için satın alım yapabileyim") – Toplayıcının 15.15 "ogleden_sonra" çalışması yerine 15.30'da "seans_ici": tahmin + düzeltme modeli o günün seans içi son fiyatıyla (`src/seans_ici.py`: Yahoo fiyat özetinden geçici gün mumu, veritabanına yazılmaz), tahmin adımı 16.10'da yeni hisse başlatmaz (önce izlenenler + BIST 100), yayın ~16.05–16.20. Kapanıştan sonra / hafta sonu gelen seans içi çalışma tahmin yapmaz. Akşam 18.45 kapanış çalışması kesin kapanışla üstüne yazar; karne/arşiv yalnız akşam. Tahmin ekranında "seans bitmeden, saat 15.30 fiyatıyla" notu. Yedek zamanlayıcıda gün hatası düzeltildi: Cloudflare'de 1 = pazar, "1-5" cumayı atlıyordu → `MON-FRI`.
