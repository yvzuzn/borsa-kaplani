# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Proje

Borsa takip, teknik analiz ve fiyat tahmini uygulaması. Odak piyasa BIST; sonuçlar kısa vadeli ve uzun vadeli olarak iki ayrı başlıkta sunulur. Kullanıcıyla iletişim ve arayüz metinleri Türkçe.

## Teknoloji

- Python 3.11+
- Arayüz: iPhone için web uygulaması (PWA) – `web/` altında Vite + saf JavaScript, test Vitest. Yayın Cloudflare Pages (ücretsiz).
- Toplayıcı: Python, GitHub Actions'ta günde 4 kez çalışır, sonuçları JSON olarak yayınlar. Ücretli hizmet kullanılmaz.
- Veritabanı: SQLite (dosya `data/` altında, standart `sqlite3` modülü)
- Veri kaynağı: yfinance. BIST hisseleri `.IS` sonekiyle yazılır (ör. `THYAO.IS`, `ASELS.IS`). Sembolü kullanıcıdan alırken soneki eksikse ekle.
- Test: pytest

## Klasör yapısı

- `src/` uygulama kodu
- `tests/` pytest testleri
- `data/` SQLite veritabanı ve yerel veri (git'e girmez)
- `web/` PWA arayüzü, `web/tests/` Vitest testleri
- Tasarım: `docs/tasarim.md`, plan: `PLAN.md`

## Komutlar

```bash
# Sanal ortam (her zaman venv içinde çalış)
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Testler
pytest                             # tümü
pytest tests/test_dosya.py         # tek dosya
pytest tests/test_dosya.py::test_adi   # tek test
pytest -k "anahtar_kelime"         # isimle filtre

# Toplayıcıyı elle çalıştır
python -m src.toplayici --tur kapanis

# Hisse ekranı için JSON üret (internet gerekir) → web/public/veri/
python -m src.disa_aktar THYAO ASELS GARAN
python -m src.disa_aktar           # semboller izlenecekler.txt'den
# Toplayıcı: Piyasa (bist500.txt) her çalışmada; fiyat (izlenecekler + bist500.txt) ve tahmin (izlenecekler + bist500.txt, paralel) kapanışta; KAP yalnız izlenecekler.txt
python -m src.toplayici --tur seans_ici  # 15.30: ertesi gün tahmini seans içi fiyatla (src/seans_ici.py), 16.30'a hazır; akşam kesinle yenilenir
python -m src.gelismeler THYAO      # Tahmin ekranı haberleri: gelisme/<SYM>.json (açılış + kapanış, BIST 500)
python -m src.kiyas_aktar          # Portföy karnesi: kiyas.json (BIST 100, dolar, gram altın, TÜFE; her çalışmada)
python -m src.piyasa_aktar         # Piyasa ekranı: piyasa.json (endeks, döviz, altın, BIST 500)
python -m src.radar --dosya bist500.txt  # Haberler ekranı: radar.json (patlama / sert düşüş adayları; veritabanından, açılış + kapanış)
python -m src.bildirim_verisi --tur kapanis  # Bildirim servisine RSI + akşam özeti (bildirim.json → Workers KV; iş akışı yükler)
python -m src.kap_sirketler          # KAP şirket kimlikleri: kap_sirketler.json (açılış + kapanış; KAP duyuru bildirimi bununla sorar)
# Telefona bildirim servisi: web/bildirim/ (ayrı Worker + KV, iş akışı kurar), ayrıntı docs/bildirim.md
python -m src.bilanco --dosya bist500.txt  # Bilanço: İş Yatırım mali tabloları → bilanco/<SYM>.json (gece iş akışı bilanco.yml, Actions'ta "bilanco" dalında)
python betikler/temel_testi.py --klasor bilanco  # Graham/Buffett/Lynch vb. BIST backtest'i (TÜFE için internet)
python -m src.ogrenme               # Hatalardan öğrenme: düzeltme modeli (data/ogrenme/*.csv → ogrenme.json; kapanışta, tahminden sonra, karneden önce; günlük karne dalında arsiv/ogrenme/)
python -m src.karne                 # Performans ekranı: karne.json (tahmin arşivi arsiv/ + gerçek kapanışla puan; yalnız kapanışta, tahminden sonra; Actions'ta arşiv repodaki "karne" dalında)

# Web arayüzü
cd web && npm ci && npm run dev    # npm test ile Vitest
```

## Çalışma kuralları

- **Önce test:** Her yeni özellikte önce `tests/` altına başarısız olan testi yaz, sonra kodu yaz ve testi geçir.
- **Bağımlılıklar:** Yeni paket eklendiğinde `requirements.txt` dosyasını güncelle. Global kurulum yapma, venv kullan.
- **Gizli bilgiler:** API anahtarları yalnızca `.env` dosyasında (yerelde) ve GitHub Actions gizli değişkenlerinde durur. Python kodu şu an hiçbir anahtar okumuyor; `python-dotenv` gerekince eklenir. `.env` git'e girmez; gerekirse anahtar adlarını (değersiz) `.env.example` içinde belgele.
- **Testlerde ağ yok:** yfinance çağrılarını testlerde mock'la; testler internet bağlantısına bağlı olmamalı.
- **PLAN.md:** Her aşama bitince `PLAN.md` içindeki ilgili maddeyi `- [x]` olarak işaretle.
