// Yedek zamanlayıcı Worker'ı (web/zamanlayici): GitHub'ın kendi zamanlaması tetiklenmediği için
// (2026-12-10/11, hiç "schedule" çalışması yok) toplayıcıyı Cloudflare Cron ile başlatır.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it, vi } from "vitest";
import worker, { turBul, tetikle } from "../zamanlayici/worker.js";

const t = (iso) => new Date(iso).getTime();

describe("tür", () => {
  it("UTC saatinden toplayıcı türü", () => {
    expect(turBul(t("2026-12-11T07:15:00Z"))).toBe("acilis");
    expect(turBul(t("2026-12-11T09:15:00Z"))).toBe("ogle");
    expect(turBul(t("2026-12-11T12:30:00Z"))).toBe("seans_ici");
    expect(turBul(t("2026-12-11T15:45:00Z"))).toBe("kapanis");
    expect(turBul(t("2026-12-11T03:00:00Z"))).toBeNull();
  });
});

function sahteFetch(sonCalismalar = []) {
  return vi.fn(async (url, secenek = {}) => {
    if (String(url).includes("/runs?")) {
      return new Response(JSON.stringify({ workflow_runs: sonCalismalar }), { status: 200 });
    }
    return new Response(null, { status: 204 });
  });
}

describe("tetikle", () => {
  const env = { GH_TETIK_TOKEN: "gizli" };
  const zaman = t("2026-12-11T15:45:00Z");

  it("toplayıcıyı main üzerinde doğru türle başlatır", async () => {
    const f = sahteFetch();
    const sonuc = await tetikle(zaman, env, f);
    expect(sonuc).toBe("baslatildi:kapanis");
    const [url, s] = f.mock.calls.at(-1);
    expect(url).toBe("https://api.github.com/repos/yvzuzn/borsa-kaplani/actions/workflows/toplayici.yml/dispatches");
    expect(s.method).toBe("POST");
    expect(JSON.parse(s.body)).toEqual({ ref: "main", inputs: { tur: "kapanis" } });
    expect(s.headers.Authorization).toBe("Bearer gizli");
    expect(s.headers["User-Agent"]).toBeTruthy();
  });

  it("GitHub'ın kendi zamanlaması son 30 dk'da çalıştırdıysa ikinci kez başlatmaz", async () => {
    const f = sahteFetch([{ event: "schedule", created_at: "2026-12-11T15:47:00Z" }]);
    expect(await tetikle(zaman, env, f)).toBe("atlandi:github-zamanlamasi-calisti");
    expect(f.mock.calls.some(([u]) => String(u).endsWith("/dispatches"))).toBe(false);
  });

  it("seans içi tahmin (16.30'a hazır olmalı) GitHub zamanlaması çalışmış olsa da başlatılır", async () => {
    // Gecikmiş başka bir "schedule" çalışması yüzünden atlanmasın (Yavuz 2026-12-15).
    const f = sahteFetch([{ event: "schedule", created_at: "2026-12-15T12:20:00Z" }]);
    expect(await tetikle(t("2026-12-15T12:30:00Z"), env, f)).toBe("baslatildi:seans_ici");
    const [, s] = f.mock.calls.at(-1);
    expect(JSON.parse(s.body)).toEqual({ ref: "main", inputs: { tur: "seans_ici" } });
  });

  it("anahtar yoksa hiçbir şey yapmaz", async () => {
    const f = sahteFetch();
    expect(await tetikle(zaman, {}, f)).toBe("atlandi:anahtar-yok");
    expect(f).not.toHaveBeenCalled();
  });

  it("GitHub reddederse hata verir (Cloudflare günlüğünde görünsün)", async () => {
    const f = vi.fn(async (url) => String(url).includes("/runs?")
      ? new Response(JSON.stringify({ workflow_runs: [] }), { status: 200 })
      : new Response("Bad credentials", { status: 401 }));
    await expect(tetikle(zaman, env, f)).rejects.toThrow(/401/);
  });

  it("scheduled olayı tetikle'yi çağırır", async () => {
    const bekle = [];
    const f = sahteFetch();
    vi.stubGlobal("fetch", f);
    await worker.scheduled({ scheduledTime: zaman }, env, { waitUntil: (p) => bekle.push(p) });
    await Promise.all(bekle);
    expect(f.mock.calls.some(([u]) => String(u).endsWith("/dispatches"))).toBe(true);
    vi.unstubAllGlobals();
  });
});

describe("wrangler.toml", () => {
  it("hafta içi gün adlarıyla: Cloudflare'de 1 = pazar, \"1-5\" cumayı atlıyordu", async () => {
    const toml = readFileSync(resolve(__dirname, "../zamanlayici/wrangler.toml"), "utf8");
    const crons = JSON.parse(toml.match(/crons\s*=\s*(\[.*\])/)[1]);
    expect(crons).toEqual(["15 7,9 * * MON-FRI", "30 12 * * MON-FRI", "45 15 * * MON-FRI"]);
  });
});
