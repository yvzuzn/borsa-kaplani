# E-posta koduyla giriş

Site (`borsa-kaplani.pages.dev`) açılınca önce giriş ekranı gelir: e-posta yazılır, o adrese
8 haneli kod gider, kod yazılınca uygulama açılır. Telefon/tarayıcı oturumu **1 yıl** hatırlar.
Yalnız `web/wrangler.toml` içindeki `GIRIS_EPOSTA` listesindeki adresler girebilir (virgülle).
Listenin **ilk** adresi uygulama sahibidir (Yavuz, Resend hesabı).

## Diğer kullanıcılar ve Pro (2026-12-11)

- **Brevo** (`BREVO_API_KEY` gizli değişkeni varsa): kod herkesin kendi mailine gider. Brevo
  ücretsiz (günde 300 mail, kartsız); gönderen sahibin Brevo'da doğrulanmış Gmail adresidir,
  Brevo bunu kendi alan adıyla yeniden yazar, ilk mail Spam'e düşebilir.
- Brevo yoksa: listedeki diğer kişinin kodu da sahibin mailine gider ("X için giriş kodu"); sahip kodu ona
  iletir. Resend'in deneme göndericisi yalnız hesap sahibine mail atabildiği için böyle; aynı
  zamanda her yeni giriş sahibin onayından geçer.
- Giren kişi önce **misafir**dir: yalnız Piyasa sekmesi açılır. Sunucu da yalnız
  `piyasa.json`, `ozet.json`, `karne.json`, `meta.json` ve `/api/canli` verir, gerisi 403.
- Sahip, Piyasa ekranının altındaki "Kullanıcılar ve Pro anahtarları" bölümünde her kişinin
  anahtarını (XXXX-XXXX-XXXX) görür. Anahtar o kişinin e-postasına bağlıdır, saklanmaz; gizli
  anahtardan türetilir. Kişi anahtarı girince 1 yıl tam erişim alır.
- İptal: `PRO_IPTAL` (wrangler.toml) listesine adres eklenir → Pro hemen düşer, Piyasa kalır.
  Kişiyi tamamen çıkarmak için `GIRIS_EPOSTA`'dan silinir → oturumu düşer.
- Portföy, izleme ve alarmlar her kişinin kendi telefonunda durur; kimse başkasınınkini görmez.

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

## İkinci adres (pages.dev engeli)

pages.dev, Kasım 2025'te Türkiye'de erişime kapatıldı (TFF kararı, kaçak maç yayınları); bazı
ağlarda hâlâ açılmıyor (ERR_CONNECTION_TIMED_OUT). Aynı site `kaplan.<hesap>.workers.dev`
adresinden de açılır: `web/vekil/worker.js` her isteği pages.dev'e iletir. Giriş, Pro, API ve
bildirimler aynen çalışır; çerezler adrese özel olduğu için bu adreste bir kez daha giriş yapılır.
Tam adres "Arayüz yayını" iş akışının özetinde yazar.
