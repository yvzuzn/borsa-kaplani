# E-posta koduyla giriş (Cloudflare Access)

Site (`borsa-kaplani.pages.dev`) Cloudflare Access ile korunur. Siteyi açan herkes önce
e-posta adresini yazar; Cloudflare o adrese 6 haneli bir kod gönderir. Yalnız izin verilen
adres girebilir. Kod bir kez girilince oturum **1 ay** hatırlanır; bu sürede uygulama
doğrudan açılır.

- **Ücret:** Cloudflare Zero Trust **Free** planı (50 kullanıcıya kadar ücretsiz). Kurulumda
  Cloudflare ödeme bilgisi (kart veya PayPal) isteyebilir; Free planda ücret alınmaz.
  Ekranda aylık ücret (ör. "$7/user") görürsen **dur**: yanlış plan seçilmiştir.
- **Portföy güvende:** Giriş sitenin önüne konur; adres değişmez, telefondaki portföy
  (IndexedDB) silinmez. Ana ekrandaki simgeyi **silme**: silinirse portföy de silinir.
  Önlem olarak önce Portföy ekranından "Yedeği kaydet".

## Kurulum (bilgisayarda, bir kez)

1. <https://dash.cloudflare.com> → giriş yap.
2. Sol menü **Workers & Pages** (Compute) → **borsa-kaplani** projesi → **Settings** sekmesi.
3. **General** bölümünde **Access policy** satırındaki **Enable access policy**'ye bas.
   - İlk kez Zero Trust açılıyorsa Cloudflare bir **takım adı** (team name) ister: ör.
     `borsakaplani` yaz. Sonra plan seçimi gelir: **Free** seç, ödeme bilgisi isterse gir
     (ücret: $0). Bitince yine Pages ayarlarına dön ve 3. adımı tekrarla.
4. Aynı satırda çıkan **Manage** bağlantısına bas. Zero Trust'ta **Applications** listesi açılır.
5. Listede `borsa-kaplani` uygulamasının yanında **Configure** (veya üç nokta → Edit).
   - **Overview / Basic information** bölümünde alan adı satırı
     `*` . `borsa-kaplani.pages.dev` görünür. **Subdomain** kutusundaki `*` işaretini sil
     (boş kalsın). Böylece asıl site de korunur. Hata verirse **Application name**'i
     `Borsa Kaplanı` yap.
   - **Session Duration**: **1 month** seç.
   - **Policies** sekmesi: politikayı aç. **Action: Allow**. **Include** satırında
     **Selector: Emails**, **Value: kendi e-posta adresin**. Başka satır olmasın
     (ör. "Everyone" varsa sil). Kaydet.
   - **Authentication / Login methods** bölümünde **One-time PIN** işaretli olsun.
   - **Save application**.
6. Pages ayarlarına dön (**Workers & Pages → borsa-kaplani → Settings**) ve **Enable access
   policy**'ye **bir kez daha** bas: bu, önizleme adreslerini (`xxxx.borsa-kaplani.pages.dev`)
   de korur. Zero Trust → Access → Applications'ta artık 2 uygulama görünmeli.
7. Zero Trust → **Settings → Authentication**: **Global session timeout** = **1 month**.
   **Login methods** altında **One-time PIN** varsa tamam; yoksa **Add new → One-time PIN**.

## Deneme

1. Bilgisayarda gizli pencere aç → <https://borsa-kaplani.pages.dev>.
2. Cloudflare sayfası gelir: e-postanı yaz → **Send me a code**.
3. Mailine gelen kodu yaz → uygulama açılır. (Kod gelmezse Spam/Promosyonlar'a bak.)
4. Başka bir adresle dene: kod gelmez, giremez (doğrusu bu).

## iPhone'da

1. Ana ekrandaki **Borsa Kaplanı** simgesine bas (silme, yeniden ekleme).
2. Uygulamanın içinde Cloudflare giriş sayfası açılır: e-postanı yaz → **Send me a code**.
3. Mail uygulamasından kodu kopyala, geri dön, yapıştır. (iOS çoğu zaman klavyenin üstünde
   kodu kendisi önerir.)
4. Uygulama açılır. Bir ay boyunca tekrar kod istenmez; ay dolunca bir kez daha kod istenir.

Not: Safari'de ayrıca açarsan orada da bir kez kod girersin; ana ekran uygulaması ile Safari
oturumu ayrı tutar.

## Uygulama tarafı (kodda yapılanlar)

- `web/src/veri.js`: veri istekleri `X-Requested-With: XMLHttpRequest` başlığı taşır; oturum
  bitince Access 401 döner, uygulama `OturumBittiHatasi` verir ve `bk-oturum-bitti` olayı yayar.
- `web/src/giris.js` + `main.js`: bu olayda sayfa bir kez yenilenir (60 sn içinde ikinci kez
  değil), giriş ekranı gelir. Böylece süre dolunca eski veri "çevrimdışı" diye gösterilmez.
- `web/index.html`: manifest `crossorigin="use-credentials"` ile istenir; yoksa giriş arkasında
  ana ekran adı/simgesi yüklenemez.
- `web/public/sw.js`: değişmedi. Sayfa önce ağdan istenir; giriş yönlendirmesi ve 401 önbelleğe
  girmez (testi `web/tests/sw.test.js`). Giriş sayfası başka adreste olduğu için service worker
  ona hiç dokunmaz.

## Geri almak

Zero Trust → Access → Applications → `borsa-kaplani` uygulamalarını sil (ya da Pages ayarında
**Disable access policy**). Site hemen yine herkese açılır.
