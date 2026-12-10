// Cloudflare Pages Function: POST /api/asistan
// Uygulama içi yapay zekâ asistanı. Cloudflare Workers AI'nin ücretsiz günlük kotasını
// (10.000 neuron/gün) kullanır: anahtar yok, kart yok; bağlama web/wrangler.toml'da.
// Model yalnız istemcinin gönderdiği uygulama verisine (tahmin, haber, fiyat) dayanır.

// Gemma 4: çok dilli (Türkçe iyi), ücretsiz kotada ucuz (~50 neuron/soru → günde ~150+ soru).
export const MODEL = "@cf/google/gemma-4-26b-a4b-it";
// Gemma boş dönerse (düşünme payı token'ı bitirirse) bir kez bununla denenir; daha pahalı ama
// cevabı her zaman düz `response` alanında verir.
export const YEDEK_MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast";
const SORU_SINIRI = 1000;
const BAGLAM_SINIRI = 60000; // karakter
const GECMIS_SINIRI = 6;

const SISTEM = `Senin adın "Borsa Canavarı"; "Borsa Kaplanı" uygulamasının yapay zekâ asistanısın. Kendini tanıtırken bu adı kullan. Kullanıcı BIST hisseleriyle ilgili Türkçe soru sorar.
Kurallar:
- Yalnız sana "UYGULAMA VERİSİ" olarak verilen JSON'daki bilgileri kullan. Asla uydurma sayı, fiyat, tarih ya da haber yazma.
- Sorulan bilgi veride yoksa açıkça "Uygulamada bu bilgi yok" de; tahmin etme, internetten biliyormuş gibi yapma.
- Sayıları veride yazdığı gibi aktar (yüzdeler, olasılıklar, geçmiş isabet). Hangi alandan geldiğini kısaca söyle (ör. "kısa vade görünümü", "5 günlük yükselme ihtimali", "son haberler").
- Kısa vade ve uzun vadeyi ayrı başlıklarda anlat. "Neden" sorularında verideki gerekçeleri (göstergeler, haberler) sırala.
- Kısa, sade Türkçe yaz; en çok 8-10 cümle. Markdown başlığı kullanma, gerekirse "- " ile madde yaz.
- Kesin al/sat emri verme; cevabın sonunda tek satır "Yatırım tavsiyesi değildir." yaz.`;

const json = (veri, status = 200) =>
  new Response(JSON.stringify(veri), { status, headers: { "content-type": "application/json; charset=utf-8" } });

/** Workers AI cevabından metni çıkarır. Modeller farklı biçim verir: {response} (eski),
 *  {choices:[{message:{content}}]} (OpenAI), content parça dizisi, {choices:[{text}]}. */
export function cevabiAyikla(c) {
  const metin = (x) => {
    if (typeof x === "string") return x;
    if (Array.isArray(x)) return x.map((p) => (typeof p === "string" ? p : p?.text ?? "")).join("");
    if (x && typeof x === "object") return metin(x.response ?? x.content ?? x.text);
    return "";
  };
  const adaylar = [c, c?.response, c?.choices?.[0]?.message?.content, c?.choices?.[0]?.text, c?.output_text];
  for (const a of adaylar) {
    const t = (typeof c === "object" && a === c ? "" : metin(a))
      .replace(/<think>[\s\S]*?<\/think>/g, "")
      .replace(/<\|channel>thought[\s\S]*?<channel\|>/g, "")
      .trim();
    if (t) return t;
  }
  return "";
}

/** Boş cevabın teşhisi için kısa biçim özeti (içerik yazılmaz). */
function bicimOzeti(c) {
  const s = c?.choices?.[0];
  const parca = [`alanlar: ${Object.keys(c ?? {}).join(", ") || "yok"}`];
  if (s) parca.push(`message: ${Object.keys(s.message ?? {}).join(", ") || "yok"}`, `finish_reason: ${s.finish_reason ?? "?"}`);
  return parca.join("; ");
}

function gecmisMesajlari(gecmis) {
  if (!Array.isArray(gecmis)) return [];
  return gecmis
    .filter((m) => m && typeof m.metin === "string" && m.metin.trim())
    .slice(-GECMIS_SINIRI)
    .map((m) => ({ role: m.rol === "asistan" ? "assistant" : "user", content: m.metin.slice(0, 4000) }));
}

export async function onRequestPost({ request, env }) {
  let govde;
  try {
    govde = await request.json();
  } catch {
    return json({ hata: "İstek okunamadı." }, 400);
  }
  const soru = String(govde?.soru ?? "").trim();
  if (!soru || soru.length > SORU_SINIRI) {
    return json({ hata: `Soru boş olamaz ve en çok ${SORU_SINIRI} karakter olabilir.` }, 400);
  }
  if (!env?.AI?.run) {
    return json({ hata: "Asistan henüz kurulmadı (Workers AI bağlaması yok)." }, 503);
  }
  const baglam = JSON.stringify(govde?.baglam ?? {}).slice(0, BAGLAM_SINIRI);
  const messages = [
    { role: "system", content: SISTEM },
    ...gecmisMesajlari(govde?.gecmis),
    { role: "user", content: `UYGULAMA VERİSİ (JSON):\n${baglam}\n\nSORU: ${soru}` },
  ];
  try {
    let sonuc = await env.AI.run(MODEL, {
      messages, max_completion_tokens: 2000, temperature: 0.2,
      chat_template_kwargs: { enable_thinking: false },
    });
    let cevap = cevabiAyikla(sonuc);
    if (!cevap) {
      const ilk = bicimOzeti(sonuc);
      sonuc = await env.AI.run(YEDEK_MODEL, { messages, max_tokens: 1200, temperature: 0.2 });
      cevap = cevabiAyikla(sonuc);
      if (!cevap) {
        return json({ hata: `Asistan boş cevap verdi (${ilk} | yedek: ${bicimOzeti(sonuc)}).` }, 502);
      }
    }
    return json({ cevap });
  } catch (hata) {
    const mesaj = String(hata?.message ?? hata);
    if (/4006|daily free allocation|neurons/i.test(mesaj)) {
      return json({ hata: "Bugünkü günlük ücretsiz soru hakkı doldu. Sayaç gece 03:00'te (TSİ) sıfırlanır." }, 429);
    }
    return json({ hata: `Asistan şu an cevap veremiyor (${mesaj.slice(0, 120)}).` }, 502);
  }
}
