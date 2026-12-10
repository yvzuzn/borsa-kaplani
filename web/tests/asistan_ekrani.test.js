import { describe, expect, it, vi } from "vitest";
import { asistanEkraniKur } from "../src/ekranlar/asistan.js";

async function kur(ek = {}) {
  const kok = document.createElement("section");
  const sor = vi.fn(async () => "THYAO için **kısa vade** olumlu.\n- RSI nötr");
  const baglamHazirla = vi.fn(async () => ({ hisseler: {} }));
  const ekran = await asistanEkraniKur(kok, {
    listeGetir: async () => ["THYAO", "ASELS"], sor, baglamHazirla, ...ek,
  });
  return { kok, ekran, sor, baglamHazirla };
}
const gonder = async (kok, metin) => {
  kok.querySelector("textarea").value = metin;
  kok.querySelector("form").dispatchEvent(new Event("submit", { cancelable: true }));
  await new Promise((r) => setTimeout(r, 0));
  await new Promise((r) => setTimeout(r, 0));
};

describe("Asistan ekranı", () => {
  it("soruyu ve cevabı konuşmaya ekler, cevaptaki HTML'i işlemez", async () => {
    const { kok, sor, baglamHazirla } = await kur();
    await gonder(kok, "THYAO'yu neden öneriyorsun?");
    expect(baglamHazirla.mock.calls[0][0].sembolleri).toEqual(["THYAO"]);
    expect(sor.mock.calls[0][0].soru).toBe("THYAO'yu neden öneriyorsun?");
    const balonlar = [...kok.querySelectorAll("[data-rol]")];
    expect(balonlar.map((b) => b.dataset.rol)).toEqual(["kullanici", "asistan"]);
    expect(balonlar[1].querySelector("strong").textContent).toBe("kısa vade");
  });

  it("devam sorusunda önceki hisseyi ve konuşmayı kullanır", async () => {
    const { kok, sor, baglamHazirla } = await kur();
    await gonder(kok, "THYAO nasıl?");
    await gonder(kok, "peki uzun vadede?");
    expect(baglamHazirla.mock.calls[1][0].sembolleri).toEqual(["THYAO"]);
    expect(sor.mock.calls[1][0].gecmis.map((m) => m.rol)).toEqual(["kullanici", "asistan"]);
  });

  it("hata olursa mesajı gösterir", async () => {
    const { kok } = await kur({ sor: async () => { throw new Error("Bugünkü günlük ücretsiz soru hakkı doldu."); } });
    await gonder(kok, "selam");
    expect(kok.querySelector('[data-rol="hata"]').textContent).toContain("günlük ücretsiz");
  });

  it("öneri düğmesi soruyu gönderir", async () => {
    const { kok, sor } = await kur();
    kok.querySelector("[data-oneri]").click();
    await new Promise((r) => setTimeout(r, 0));
    await new Promise((r) => setTimeout(r, 0));
    expect(sor).toHaveBeenCalledTimes(1);
  });

  it("<script> içeren cevabı metin olarak gösterir", async () => {
    const { kok } = await kur({ sor: async () => "<img src=x onerror=alert(1)>" });
    await gonder(kok, "selam");
    expect(kok.querySelector('[data-rol="asistan"] img')).toBeNull();
  });
});

describe("Asistanın adı (Yavuz: Borsa Canavarı)", () => {
  it("ekran başlığı Borsa Canavarı", async () => {
    const { kok } = await kur();
    expect(kok.querySelector("h1").textContent).toBe("Borsa Canavarı");
  });
});
