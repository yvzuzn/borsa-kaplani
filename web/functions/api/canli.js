// Cloudflare Pages Function: GET /api/canli?s=THYAO.IS,XU100.IS,...
// Uygulama açıkken anlık (Yahoo, ~15 dk gecikmeli) fiyatlar. Tarayıcı Yahoo'yu doğrudan
// okuyamaz (CORS), bu yüzden istek buradan geçer. Ücretsiz: anahtar yok; Yahoo'nun "spark"
// uç noktası tek istekte en çok PARCA sembol alır. Cloudflare ücretsiz planda bir istek en çok
// 50 alt istek yapabildiği için sembol sayısı EN_COK ile sınırlı (BIST 500 + göstergeler sığar).
//
// Değişim Yahoo'nun fulldayChangePercent alanından alınır: resmi önceki kapanışa göredir.
// chartPreviousClose KULLANILMAZ: Yahoo bir günün günlük mumunu vermediğinde iki gün öncesini
// gösteriyor (2026-12-10'da XU100 için yanlıştı).

export const PARCA = 20;
export const EN_COK = 600;
const ONBELLEK_SN = 60;
const ADRES = "https://query1.finance.yahoo.com/v8/finance/spark";
const GECERLI = /^[A-Z0-9^][A-Z0-9.=^-]{0,19}$/;

const json = (veri, status = 200) => new Response(JSON.stringify(veri), {
  status,
  headers: { "content-type": "application/json; charset=utf-8", "cache-control": `public, max-age=${ONBELLEK_SN / 2}` },
});

const sayi = (x) => (typeof x === "number" && Number.isFinite(x) ? x : null);

export function satirAyikla(s) {
  const fiyat = sayi(s?.close?.at?.(-1));
  const zaman = sayi(s?.timestamp?.at?.(-1));
  const degisim = sayi(s?.fulldayChangePercent);
  if (fiyat === null || zaman === null || degisim === null || fiyat <= 0) return null;
  return { fiyat, degisim_yuzde: degisim, zaman };
}

// Cloudflare'ın kendi önbelleği (ücretsiz): aynı parça 60 sn içinde Yahoo'ya tekrar gitmez.
const varsayilanGetir = (url) => fetch(url, {
  headers: { "user-agent": "Mozilla/5.0" },
  cf: { cacheTtl: ONBELLEK_SN, cacheEverything: true },
});

async function parcaGetir(semboller, getir) {
  const url = `${ADRES}?symbols=${semboller.map(encodeURIComponent).join(",")}&range=1d&interval=1d`;
  try {
    const c = await getir(url);
    if (!c.ok) return {};
    return (await c.json()) ?? {};
  } catch {
    return {};
  }
}

export async function onRequestGet({ request }, { getir = varsayilanGetir } = {}) {
  const ham = new URL(request.url).searchParams.get("s") ?? "";
  const semboller = [...new Set(ham.toUpperCase().split(",").map((x) => x.trim()).filter((x) => GECERLI.test(x)))]
    .slice(0, EN_COK);
  if (!semboller.length) return json({ hata: "Sembol yok." }, 400);

  const parcalar = [];
  for (let i = 0; i < semboller.length; i += PARCA) parcalar.push(semboller.slice(i, i + PARCA));
  const cevaplar = await Promise.all(parcalar.map((p) => parcaGetir(p, getir)));

  const istenen = new Set(semboller);
  const fiyatlar = {};
  for (const cevap of cevaplar) {
    for (const [sembol, satir] of Object.entries(cevap)) {
      const s = istenen.has(sembol) ? satirAyikla(satir) : null;
      if (s) fiyatlar[sembol] = s;
    }
  }
  return json({ kaynak: "Yahoo Finance, ~15 dk gecikmeli", fiyatlar });
}
