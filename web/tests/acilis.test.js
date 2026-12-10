// Açılış efekti: kaplan + "Borsa Kaplanı" yazısı, ~1,4 sn, dokununca atlanır,
// aynı oturumda tekrar oynamaz, hareket azaltma ayarına uyar, veri yüklemesini bekletmez.
import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it, vi } from "vitest";
import { ACILIS_MS, acilisKur } from "../src/acilis.js";

const html = readFileSync(resolve(__dirname, "../index.html"), "utf8");

function kur({ goruldu = false, azalt = false } = {}) {
  document.body.innerHTML = `<div id="acilis" class="acilis"></div><div id="uygulama"></div>`;
  const depo = new Map(goruldu ? [["bk.acilisGoruldu", "1"]] : []);
  const zamanlar = [];
  const s = acilisKur(document, {
    depo: { getItem: (k) => depo.get(k) ?? null, setItem: (k, v) => depo.set(k, String(v)) },
    hareketAzalt: azalt,
    zamanla: (f, ms) => zamanlar.push({ f, ms }),
  });
  const el = () => document.getElementById("acilis");
  const calistir = () => { while (zamanlar.length) zamanlar.shift().f(); };
  return { s, depo, zamanlar, el, calistir };
}

describe("açılış efekti", () => {
  it("sayfa HTML'inde hazır gelir (JS beklenmeden, beyaz flaş olmadan)", () => {
    expect(html).toMatch(/<div id="acilis" class="acilis"/);
    expect(html).toMatch(/Borsa Kaplanı<\/span>/);
    // Kritik stil satır içinde: stil.css yüklenmeden de koyu zemin görünür.
    expect(html).toMatch(/<style>[\s\S]*\.acilis\s*{[\s\S]*position:\s*fixed/);
    expect(html).toMatch(/prefers-reduced-motion:\s*reduce/);
  });

  it("iPhone açılış görüntüleri tanımlı ve dosyaları var", () => {
    const linkler = [...html.matchAll(/rel="apple-touch-startup-image"[^>]*href="\.\/([^"]+)"/g)].map((m) => m[1]);
    expect(linkler.length).toBeGreaterThanOrEqual(2);
    expect(html).toMatch(/device-width: 393px\) and \(device-height: 852px\)/); // iPhone 15
    for (const ad of linkler) expect(existsSync(resolve(__dirname, "../public", ad))).toBe(true);
  });

  it("kısa sürer ve bitince kaldırılır, oturuma not düşer", () => {
    expect(ACILIS_MS).toBeLessThanOrEqual(1600);
    const k = kur();
    expect(k.el()).not.toBeNull();
    expect(k.depo.get("bk.acilisGoruldu")).toBe("1");
    expect(k.zamanlar[0].ms).toBe(ACILIS_MS);
    k.calistir();
    expect(k.el()).toBeNull();
  });

  it("dokununca hemen kapanır", () => {
    const k = kur();
    k.el().dispatchEvent(new Event("pointerdown"));
    expect(k.el().classList.contains("bitiyor")).toBe(true);
    k.calistir();
    expect(k.el()).toBeNull();
  });

  it("aynı oturumda (ör. yenileme) tekrar oynamaz", () => {
    const k = kur({ goruldu: true });
    expect(k.el()).toBeNull();
  });

  it("hareket azaltma açıksa kısa kalır", () => {
    const k = kur({ azalt: true });
    expect(k.zamanlar[0].ms).toBeLessThan(ACILIS_MS);
  });

  it("depolama kapalıysa da çalışır", () => {
    document.body.innerHTML = `<div id="acilis"></div>`;
    const zamanla = vi.fn();
    acilisKur(document, { depo: null, zamanla, hareketAzalt: false });
    expect(zamanla).toHaveBeenCalled();
  });

  it("main.js açılışı uygulama kurulumuyla aynı anda başlatır (veri beklemez)", () => {
    const main = readFileSync(resolve(__dirname, "../src/main.js"), "utf8");
    expect(main.indexOf("acilisKur(")).toBeGreaterThan(-1);
    expect(main.indexOf("acilisKur(")).toBeLessThan(main.indexOf("uygulamaKur("));
  });
});
