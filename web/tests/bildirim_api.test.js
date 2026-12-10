// @vitest-environment node
// /api/bildirim/* Pages Function: istek bildirim servisine (servis bağlaması) aynen geçer.
import { describe, expect, it } from "vitest";
import { onRequest } from "../functions/api/bildirim/[[yol]].js";

describe("bildirim API köprüsü", () => {
  it("isteği servise iletir", async () => {
    const istek = new Request("https://bk.test/api/bildirim/anahtar");
    let giden;
    const env = { BILDIRIM: { fetch: async (i) => { giden = i; return new Response('{"acik":"x"}'); } } };
    const c = await onRequest({ request: istek, env });
    expect(giden).toBe(istek);
    expect(await c.json()).toEqual({ acik: "x" });
  });

  it("servis kurulmadıysa anlaşılır 503", async () => {
    const c = await onRequest({ request: new Request("https://bk.test/api/bildirim/anahtar"), env: {} });
    expect(c.status).toBe(503);
    expect((await c.json()).hata).toMatch(/henüz kurulmadı/);
  });
});
