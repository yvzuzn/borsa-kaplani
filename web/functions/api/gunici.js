// Cloudflare Pages Function: GET /api/gunici?s=THYAO&aralik=1G&mum=5
// Hisse ekranının gün içi grafiği için dakikalık mumlar (Yahoo, ~15 dk gecikmeli, ücretsiz,
// anahtarsız). Tarayıcı Yahoo'yu doğrudan okuyamaz (CORS), istek buradan geçer.
// Yahoo'nun boş (null) döndürdüğü mum atlanır: grafikte uydurma mum olmaz.

const ADRES = "https://query1.finance.yahoo.com/v8/finance/chart";
const ONBELLEK_SN = 60;
const GECERLI = /^[A-Z0-9]{2,12}$/;

// Aralık -> Yahoo "range" ve seçilebilen mum süreleri (dakika; ilki varsayılan).
export const ARALIK_AYARI = {
  "1G": { range: "1d", mumlar: [5, 1, 15] },
  "5G": { range: "5d", mumlar: [15, 5, 60] },
};

const json = (veri, status = 200) => new Response(JSON.stringify(veri), {
  status,
  headers: {
    "content-type": "application/json; charset=utf-8",
    "cache-control": status === 200 ? `public, max-age=${ONBELLEK_SN / 2}` : "no-store",
  },
});

const sayi = (x) => (typeof x === "number" && Number.isFinite(x) ? x : null);
const yahooMumu = (dk) => (dk === 60 ? "60m" : `${dk}m`);

export function mumlariAyikla(r) {
  const ts = r?.timestamp ?? [];
  const q = r?.indicators?.quote?.[0] ?? {};
  const mumlar = [];
  for (let i = 0; i < ts.length; i++) {
    const t = sayi(ts[i]);
    const [a, y, d, k] = [q.open?.[i], q.high?.[i], q.low?.[i], q.close?.[i]].map(sayi);
    if (t === null || [a, y, d, k].some((v) => v === null || v <= 0)) continue;
    mumlar.push({ t, a, y, d, k, h: sayi(q.volume?.[i]) });
  }
  return mumlar;
}

const varsayilanGetir = (url) => fetch(url, {
  headers: { "user-agent": "Mozilla/5.0" },
  cf: { cacheTtl: ONBELLEK_SN, cacheEverything: true },
});

export async function onRequestGet({ request }, { getir = varsayilanGetir } = {}) {
  const p = new URL(request.url).searchParams;
  const sembol = (p.get("s") ?? "").trim().toUpperCase().replace(/\.IS$/, "");
  const ayar = ARALIK_AYARI[p.get("aralik") ?? ""];
  if (!GECERLI.test(sembol) || !ayar) return json({ hata: "Geçersiz sembol ya da aralık." }, 400);
  const istenen = Number(p.get("mum"));
  const dk = ayar.mumlar.includes(istenen) ? istenen : ayar.mumlar[0];

  const url = `${ADRES}/${sembol}.IS?range=${ayar.range}&interval=${yahooMumu(dk)}&includePrePost=false`;
  let sonuc;
  try {
    const c = await getir(url);
    if (!c.ok) return json({ hata: `Yahoo gün içi veriyi vermedi (${c.status}).` }, 502);
    sonuc = (await c.json())?.chart?.result?.[0];
  } catch {
    return json({ hata: "Yahoo'ya ulaşılamadı." }, 502);
  }
  if (!sonuc) return json({ hata: "Yahoo bu hisse için gün içi veri vermedi." }, 502);
  return json({
    sembol,
    aralik: p.get("aralik"),
    mum_dk: dk,
    mumlar: mumlariAyikla(sonuc),
    kaynak: "Yahoo Finance, ~15 dk gecikmeli",
  });
}
