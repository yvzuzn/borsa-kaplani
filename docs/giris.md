# E-posta koduyla giriş

Site (`borsa-kaplani.pages.dev`) açılınca önce giriş ekranı gelir: e-posta yazılır, o adrese
8 haneli kod gider, kod yazılınca uygulama açılır. Telefon/tarayıcı oturumu **1 yıl** hatırlar.
Yalnız `web/wrangler.toml` içindeki `GIRIS_EPOSTA` adresi girebilir.

Tamamen ücretsiz, kart yok:
- Kodlu giriş Cloudflare Pages Function'ı: `web/functions/_middleware.js` (ücretsiz kota içinde).
- Mail: Resend ücretsiz planı (ayda 3.000, günde 100 mail). Deneme göndericisi
  `onboarding@resend.dev` yalnız Resend hesabının kendi e-postasına mail atabilir; bu yüzden
  `GIRIS_EPOSTA` = Resend hesabının e-postası.
- Cloudflare Access (Zero Trust) denendi; ücretsiz planı bile kart istediği için bırakıldı.

## Ayarlar

- `RESEND_API_KEY`: Cloudflare → Workers & Pages → borsa-kaplani → Settings →
  Variables and secrets → Add → Type **Secret**. Anahtar resend.com → API Keys'ten alınır.
- `GIRIS_EPOSTA`: `web/wrangler.toml` `[vars]`.
- İkisinden biri yoksa giriş kapalıdır, site herkese açılır (yanlış ayar kimseyi kilitlemez).

## Nasıl çalışır

- Sunucuda hiçbir şey saklanmaz. Kod ve oturum, `RESEND_API_KEY`'den türetilen anahtarla
  imzalanmış `HttpOnly; Secure` çerezlerde durur (`bk_kod` 10 dk, `bk_oturum` 1 yıl).
  Anahtar değiştirilirse (ör. Resend'de yenilenirse) herkes yeniden kod ister.
- Girişsiz istek: sayfa isteğine giriş ekranı (401, service worker önbelleğe almaz), veri ve
  API isteklerine 401 JSON. Uygulama 401 görünce sayfayı bir kez yeniler (`web/src/giris.js`).
- Manifest ve simgeler girişsiz açılır: ana ekran simgesi ve adı bozulmaz.
- Yanlış kodda 1 sn beklenir; kod 8 hane, 10 dk geçerli.
- Çıkış: `/api/giris/cikis`.

## iPhone

Ana ekrandaki simgeyi **silme** (portföy de silinir). Uygulamayı aç → e-postanı yaz → "Kod
gönder" → Mail'deki kodu yaz (iOS çoğu zaman klavyenin üstünde önerir) → açılır. Safari'de
ayrıca açarsan orada da bir kez kod girersin.

## Geri almak

Cloudflare panelinde `RESEND_API_KEY` gizli değişkenini sil: site hemen herkese açılır.
