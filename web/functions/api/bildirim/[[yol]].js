// Cloudflare Pages Function: /api/bildirim/* → bildirim servisi (ayrı Worker, servis bağlaması).
// Giriş kontrolü functions/_middleware.js'te yapılır: buraya yalnız oturumu açık istekler gelir.
// Bildirimler kullanıcı başına ayrıdır: middleware'in bulduğu kullanıcı sahip değilse, e-postasından
// türeyen sabit kimlik "x-bk-kullanici" başlığıyla servise gider. İstemcinin yolladığı aynı adlı
// başlık her zaman silinir (taklit edilemesin). Sahip ve giriş kapalıyken başlık yok: eski kayıtlar.
// Servis henüz kurulmadıysa (ilk yayın) anlaşılır bir hata döner.
export const KIMLIK_BASLIGI = "x-bk-kullanici";

export async function kullaniciKimligi(eposta) {
  const ozet = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`bk-bildirim|${eposta}`));
  return [...new Uint8Array(ozet)].map((b) => b.toString(16).padStart(2, "0")).join("").slice(0, 24);
}

export async function onRequest({ request, env, data }) {
  if (!env.BILDIRIM?.fetch) {
    return new Response(JSON.stringify({ hata: "Bildirim servisi henüz kurulmadı. Toplayıcı bir kez çalışınca açılır." }), {
      status: 503, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
    });
  }
  const kullanici = data?.kullanici;
  if (!request.headers.has(KIMLIK_BASLIGI) && !(kullanici && !kullanici.sahip)) return env.BILDIRIM.fetch(request);
  const istek = new Request(request);
  istek.headers.delete(KIMLIK_BASLIGI);
  if (kullanici?.eposta && !kullanici.sahip) istek.headers.set(KIMLIK_BASLIGI, await kullaniciKimligi(kullanici.eposta));
  return env.BILDIRIM.fetch(istek);
}
