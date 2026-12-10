// E-posta koduyla giriş sunucuda (functions/_middleware.js) yapılır; uygulama tarafında
// giriş çerezinin gerekli isteklere gittiğini ve oturum bitince yeniden girişe
// yönlendirildiğini doğrular.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it, vi } from "vitest";
import { oturumBittiDinleyicisi } from "../src/giris.js";

describe("e-posta girişi", () => {
  it("manifest giriş çereziyle istenir (yoksa ana ekran simgesi/adı yüklenemez)", () => {
    const html = readFileSync(join(process.cwd(), "index.html"), "utf8");
    expect(html).toMatch(/<link rel="manifest"[^>]*crossorigin="use-credentials"/);
  });

  it("oturum bitince sayfayı bir kez yeniler (giriş ekranı gelir)", () => {
    const depo = new Map();
    const yenile = vi.fn();
    const dinle = oturumBittiDinleyicisi({
      yenile, simdi: () => 1_000_000,
      depo: { getItem: (k) => depo.get(k) ?? null, setItem: (k, v) => depo.set(k, String(v)) },
    });
    dinle();
    expect(yenile).toHaveBeenCalledTimes(1);
  });

  it("60 sn içinde ikinci kez yenilemez (döngü olmasın)", () => {
    const depo = new Map();
    const yenile = vi.fn();
    let zaman = 1_000_000;
    const dinle = oturumBittiDinleyicisi({
      yenile, simdi: () => zaman,
      depo: { getItem: (k) => depo.get(k) ?? null, setItem: (k, v) => depo.set(k, String(v)) },
    });
    dinle();
    zaman += 30_000;
    dinle();
    expect(yenile).toHaveBeenCalledTimes(1);
    zaman += 61_000;
    dinle();
    expect(yenile).toHaveBeenCalledTimes(2);
  });
});
