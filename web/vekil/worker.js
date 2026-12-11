// İkinci adres (Türkiye'deki pages.dev erişim engeline karşı): kaplan.<hesap>.workers.dev.
// Her isteği olduğu gibi borsa-kaplani.pages.dev'e iletir; giriş, veri, API ve bildirimler
// orada çalışır. Çerezler bu adrese ait olur (Domain yok), giriş ayrıca bir kez yapılır.
// Ücretsiz plan: istek başına bir Worker çağrısı (günde 100.000'e kadar).
export const HEDEF = "borsa-kaplani.pages.dev";

export async function ilet(istek, { getir = fetch } = {}) {
  const url = new URL(istek.url);
  url.hostname = HEDEF;
  url.protocol = "https:";
  url.port = "";
  const yeni = new Request(url, istek);
  const cevap = await getir(yeni, { redirect: "manual" });
  // Yönlendirme mutlak adresle gelirse kullanıcı bu adreste kalsın.
  const yer = cevap.headers.get("location");
  if (yer) {
    const y = new URL(yer, url);
    if (y.hostname === HEDEF) {
      const h = new Headers(cevap.headers);
      y.hostname = new URL(istek.url).hostname;
      h.set("location", y.toString());
      return new Response(cevap.body, { status: cevap.status, headers: h });
    }
  }
  return cevap;
}

export default { fetch: (istek) => ilet(istek) };
