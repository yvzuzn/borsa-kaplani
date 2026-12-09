// Arka plan katmanları: saf CSS, pil ve erişilebilirlik kuralları.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(resolve(__dirname, "../src/stil.css"), "utf8");
const blok = (secici) => {
  const i = css.lastIndexOf(`\n${secici}`);
  return i < 0 ? "" : css.slice(i, css.indexOf("}", i) + 1);
};

describe("arka plan", () => {
  it("body saydam, ışıltı ve kaplan çizgileri sabit katmanlarda", () => {
    expect(css).toMatch(/\nbody {[^}]*background:\s*transparent/);
    expect(blok("body::before {")).toMatch(/animation:\s*isilti/);
    expect(blok("body::after {")).toMatch(/mask:\s*url\(/);
    expect(blok("body::after {")).toMatch(/animation:\s*serit/);
    expect(css).toMatch(/body::before,\s*body::after\s*{[^}]*position:\s*fixed[^}]*z-index:\s*-1[^}]*pointer-events:\s*none/);
  });

  it.each(["isilti", "serit"])("%s yalnız transform ile hareket eder (pil dostu)", (ad) => {
    const anim = css.slice(css.indexOf(`@keyframes ${ad}`));
    const govde = anim.slice(0, anim.indexOf("}\n}") + 3);
    const ozellikler = [...govde.matchAll(/{\s*([a-z-]+):/g)].map((m) => m[1]);
    expect(ozellikler.length).toBeGreaterThan(0);
    expect(new Set(ozellikler)).toEqual(new Set(["transform"]));
  });

  it("hareket azaltılmışsa ışıltı durur", () => {
    const i = css.lastIndexOf("@media (prefers-reduced-motion: reduce)");
    const medya = css.slice(i, css.indexOf("\n}", i));
    expect(medya).toMatch(/body::before, body::after\s*{\s*animation:\s*none/);
  });

  it("açılır öneri listesi saydam değil", () => {
    expect(blok(".oneriler {")).toMatch(/background:\s*var\(--yuzey-dolu\)/);
  });
});
