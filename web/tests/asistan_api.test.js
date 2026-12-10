import { describe, expect, it, vi } from "vitest";
import { onRequestPost, MODEL, YEDEK_MODEL, cevabiAyikla } from "../functions/api/asistan.js";

const istek = (govde) => new Request("https://x/api/asistan", {
  method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(govde),
});
const ai = (cevap) => ({ run: vi.fn(async () => cevap) });

describe("asistan API (Cloudflare Pages Function)", () => {
  it("asistan kendini Borsa Canavarı olarak tanıtır", async () => {
    const AI = ai({ response: "x" });
    await onRequestPost({ request: istek({ soru: "sen kimsin" }), env: { AI } });
    expect(AI.run.mock.calls[0][1].messages[0].content).toContain("Borsa Canavarı");
  });

  it("soruyu uygulama verisiyle birlikte ücretsiz Workers AI modeline gönderir", async () => {
    const AI = ai({ choices: [{ message: { content: "THYAO kısa vadede olumlu." } }] });
    const yanit = await onRequestPost({ request: istek({ soru: "THYAO neden?", baglam: { THYAO: { fiyat: 300 } } }), env: { AI } });
    expect(yanit.status).toBe(200);
    expect(await yanit.json()).toEqual({ cevap: "THYAO kısa vadede olumlu." });
    const [model, girdi] = AI.run.mock.calls[0];
    expect(model).toBe(MODEL);
    expect(girdi.messages[0].role).toBe("system");
    expect(girdi.messages[0].content).toMatch(/uydurma/i);
    const son = girdi.messages.at(-1);
    expect(son.role).toBe("user");
    expect(son.content).toContain("THYAO neden?");
    expect(son.content).toContain('"fiyat":300');
  });

  it("önceki konuşmayı (en çok 6 mesaj) ekler", async () => {
    const AI = ai({ response: "tamam" });
    const gecmis = Array.from({ length: 10 }, (_, i) => ({ rol: i % 2 ? "asistan" : "kullanici", metin: `m${i}` }));
    await onRequestPost({ request: istek({ soru: "peki?", baglam: {}, gecmis }), env: { AI } });
    const m = AI.run.mock.calls[0][1].messages;
    expect(m.length).toBe(1 + 6 + 1);
    expect(m[1]).toEqual({ role: "user", content: "m4" });
    expect(m[2]).toEqual({ role: "assistant", content: "m5" });
  });

  it("boş ya da çok uzun soruyu reddeder", async () => {
    const AI = ai({ response: "x" });
    expect((await onRequestPost({ request: istek({ soru: "  " }), env: { AI } })).status).toBe(400);
    expect((await onRequestPost({ request: istek({ soru: "a".repeat(1001) }), env: { AI } })).status).toBe(400);
    expect(AI.run).not.toHaveBeenCalled();
  });

  it("AI bağlaması yoksa anlaşılır hata verir", async () => {
    const yanit = await onRequestPost({ request: istek({ soru: "selam" }), env: {} });
    expect(yanit.status).toBe(503);
    expect((await yanit.json()).hata).toMatch(/asistan/i);
  });

  it("günlük ücretsiz kota dolunca bunu söyler", async () => {
    const AI = { run: vi.fn(async () => { throw new Error("4006: you have used up your daily free allocation of 10,000 neurons"); }) };
    const yanit = await onRequestPost({ request: istek({ soru: "selam" }), env: { AI } });
    expect(yanit.status).toBe(429);
    expect((await yanit.json()).hata).toMatch(/günlük ücretsiz/i);
  });
});

describe("cevabiAyikla", () => {
  it("eski ve OpenAI biçimini okur, düşünce bölümünü atar", () => {
    expect(cevabiAyikla({ response: " a " })).toBe("a");
    expect(cevabiAyikla({ choices: [{ message: { content: "<think>x</think>\nb" } }] })).toBe("b");
    expect(cevabiAyikla({})).toBe("");
  });
});

describe("boş cevap (Gemma düşünme modu)", () => {
  it("düşünmeyi kapatır ve yeterli token verir", async () => {
    const AI = ai({ response: "x" });
    await onRequestPost({ request: istek({ soru: "selam" }), env: { AI } });
    const girdi = AI.run.mock.calls[0][1];
    expect(girdi.chat_template_kwargs).toEqual({ enable_thinking: false });
    expect(girdi.max_completion_tokens).toBeGreaterThanOrEqual(1500);
  });

  it("ilk model boş dönerse yedek modelle tekrar dener", async () => {
    const AI = { run: vi.fn()
      .mockResolvedValueOnce({ choices: [{ message: { content: null, reasoning_content: "..." }, finish_reason: "length" }] })
      .mockResolvedValueOnce({ response: "Yedek cevap" }) };
    const yanit = await onRequestPost({ request: istek({ soru: "selam" }), env: { AI } });
    expect(await yanit.json()).toEqual({ cevap: "Yedek cevap" });
    expect(AI.run.mock.calls[1][0]).toBe(YEDEK_MODEL);
  });

  it("ikisi de boşsa cevabın biçimini hata mesajına yazar", async () => {
    const AI = ai({ choices: [{ message: { content: "" }, finish_reason: "length" }] });
    const yanit = await onRequestPost({ request: istek({ soru: "selam" }), env: { AI } });
    expect(yanit.status).toBe(502);
    expect((await yanit.json()).hata).toContain("finish_reason: length");
  });
});

describe("cevabiAyikla farklı biçimler", () => {
  it("boş response varsa choices'a bakar", () => {
    expect(cevabiAyikla({ response: "", choices: [{ message: { content: "c" } }] })).toBe("c");
  });
  it("parça dizisi, text ve iç içe response", () => {
    expect(cevabiAyikla({ choices: [{ message: { content: [{ type: "text", text: "a" }, { type: "text", text: "b" }] } }] })).toBe("ab");
    expect(cevabiAyikla({ choices: [{ text: "t" }] })).toBe("t");
    expect(cevabiAyikla({ response: { response: "r" } })).toBe("r");
    expect(cevabiAyikla("düz")).toBe("düz");
  });
  it("Gemma düşünce kanalını atar", () => {
    expect(cevabiAyikla({ response: "<|channel>thought\nbiraz düşünce<channel|>Cevap" })).toBe("Cevap");
  });
});
