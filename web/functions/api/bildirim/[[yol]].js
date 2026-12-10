// Cloudflare Pages Function: /api/bildirim/* → bildirim servisi (ayrı Worker, servis bağlaması).
// Giriş kontrolü functions/_middleware.js'te yapılır: buraya yalnız oturumu açık istekler gelir.
// Servis henüz kurulmadıysa (ilk yayın) anlaşılır bir hata döner.
export async function onRequest({ request, env }) {
  if (!env.BILDIRIM?.fetch) {
    return new Response(JSON.stringify({ hata: "Bildirim servisi henüz kurulmadı. Toplayıcı bir kez çalışınca açılır." }), {
      status: 503, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
    });
  }
  return env.BILDIRIM.fetch(request);
}
