// @vitest-environment node
// İkinci adres (workers.dev) her isteği pages.dev'e olduğu gibi iletir.
import { describe, expect, it, vi } from "vitest";
import { HEDEF, ilet } from "../vekil/worker.js";

describe("ikinci adres vekili", () => {
  it("yolu, sorguyu, yöntemi, çerezi ve gövdeyi pages.dev'e iletir", async () => {
    const getir = vi.fn(async () => new Response("ok", { status: 200, headers: { "set-cookie": "bk_oturum=x; Path=/" } }));
    const istek = new Request("https://kaplan.ornek.workers.dev/api/giris/kod?a=1", {
      method: "POST", headers: { cookie: "bk_kod=y", "content-type": "application/json" }, body: '{"eposta":"a@b.c"}',
    });
    const cevap = await ilet(istek, { getir });
    const giden = getir.mock.calls[0][0];
    expect(giden.url).toBe(`https://${HEDEF}/api/giris/kod?a=1`);
    expect(giden.method).toBe("POST");
    expect(giden.headers.get("cookie")).toBe("bk_kod=y");
    expect(await giden.text()).toBe('{"eposta":"a@b.c"}');
    expect(getir.mock.calls[0][1]).toEqual({ redirect: "manual" });
    expect(cevap.headers.get("set-cookie")).toContain("bk_oturum=x");
  });

  it("pages.dev'e giden mutlak yönlendirmeyi bu adrese çevirir", async () => {
    const getir = vi.fn(async () => new Response(null, { status: 302, headers: { location: `https://${HEDEF}/` } }));
    const cevap = await ilet(new Request("https://kaplan.ornek.workers.dev/api/giris/cikis"), { getir });
    expect(cevap.status).toBe(302);
    expect(cevap.headers.get("location")).toBe("https://kaplan.ornek.workers.dev/");
  });

  it("göreli yönlendirme olduğu gibi kalır", async () => {
    const getir = vi.fn(async () => new Response(null, { status: 302, headers: { location: "/" } }));
    const cevap = await ilet(new Request("https://kaplan.ornek.workers.dev/x"), { getir });
    expect(cevap.headers.get("location")).toBe("https://kaplan.ornek.workers.dev/");
  });
});
