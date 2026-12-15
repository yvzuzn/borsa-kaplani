// Yedek zamanlayıcı (ayrı Worker, ücretsiz plan): toplayıcıyı GitHub Actions'ta başlatır.
// Neden: 2026-12-10/11'de GitHub'ın kendi "schedule" tetikleyicisi hiç çalışmadı (Disable/Enable
// ve sahibin kendi commit'i de çözmedi). Cloudflare Cron aynı saatlerde workflow_dispatch yapar.
// GitHub'ın zamanlaması son 30 dakikada çalıştıysa ikinci kez başlatmaz.
// Anahtar: GH_TETIK_TOKEN (yalnız bu repoda "Actions: Read and write" izinli ince ayarlı token),
// Worker gizli değişkeni; iş akışındaki "Yedek zamanlayıcıyı kur" adımı repo sırrından yükler.

const REPO = "yvzuzn/borsa-kaplani";
const AKIS = "toplayici.yml";
const API = `https://api.github.com/repos/${REPO}/actions/workflows/${AKIS}`;

/** UTC saatine göre tür (toplayici.yml'deki cron satırlarıyla aynı). */
export function turBul(zaman) {
  const d = new Date(zaman);
  const s = d.getUTCHours();
  const dk = d.getUTCMinutes();
  if (s === 7 && dk < 45) return "acilis";
  if (s === 9 && dk < 45) return "ogle";
  if (s === 12 && dk >= 15) return "seans_ici";
  if (s === 15 && dk >= 30) return "kapanis";
  return null;
}

function basliklar(env) {
  return {
    Authorization: `Bearer ${env.GH_TETIK_TOKEN}`,
    Accept: "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "borsa-kaplani-zamanlayici",
  };
}

export async function tetikle(zaman, env, f = fetch) {
  if (!env?.GH_TETIK_TOKEN) return "atlandi:anahtar-yok";
  const tur = turBul(zaman);
  if (!tur) return "atlandi:saat-disi";

  // Seans içi tahmin 16.30'a yetişmeli (Yavuz 2026-12-15): saatlerce gecikmiş başka bir "schedule"
  // çalışması yüzünden atlanmasın; GitHub'ın kendi seans içi çalışması zaten gelmiyor/gecikiyor.
  const once = new Date(zaman - 30 * 60 * 1000).toISOString();
  const r = tur === "seans_ici" ? null
    : await f(`${API}/runs?event=schedule&created=>=${once}&per_page=5`, { headers: basliklar(env) });
  if (r?.ok) {
    const { workflow_runs: calismalar = [] } = await r.json();
    if (calismalar.some((c) => c.event === "schedule")) return "atlandi:github-zamanlamasi-calisti";
  }

  const cevap = await f(`${API}/dispatches`, {
    method: "POST",
    headers: { ...basliklar(env), "content-type": "application/json" },
    body: JSON.stringify({ ref: "main", inputs: { tur } }),
  });
  if (!cevap.ok) throw new Error(`GitHub ${cevap.status}: ${await cevap.text()}`);
  return `baslatildi:${tur}`;
}

export default {
  async scheduled(olay, env, ctx) {
    ctx.waitUntil(tetikle(olay.scheduledTime, env).then((s) => console.log(s)));
  },
};
