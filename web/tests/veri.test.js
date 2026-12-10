import { afterEach, describe, expect, it, vi } from "vitest";
import {
  BaglantiHatasi, haberGetir, hisseGetir, listeGetir, ozetGetir, tahminGetir, VeriYokHatasi,
  cevrimdisiMi, OzetOkunamadiHatasi, OturumBittiHatasi,
} from "../src/veri.js";

function cevap(govde, { status = 200, basliklar = {} } = {}) {
  return {
    ok: status >= 200 && status < 300, status,
    headers: new Headers(basliklar),
    json: async () => (typeof govde === "string" ? JSON.parse(govde) : govde),
  };
}

afterEach(() => vi.restoreAllMocks());

describe("veri okuma (denetim #23)", () => {
  it("liste.json'u okur, yoksa boş liste", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(cevap(["THYAO"]));
    expect(await listeGetir()).toEqual(["THYAO"]);
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(cevap(null, { status: 404 }));
    expect(await listeGetir()).toEqual([]);
  });

  it("hisse ve tahmin dosyası yoksa VeriYokHatasi", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(cevap(null, { status: 404 }));
    await expect(hisseGetir("THYAO")).rejects.toBeInstanceOf(VeriYokHatasi);
    await expect(tahminGetir("THYAO")).rejects.toBeInstanceOf(VeriYokHatasi);
    expect(await haberGetir("THYAO")).toBeNull();
  });

  it("ağ yoksa BaglantiHatasi", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));
    await expect(hisseGetir("THYAO")).rejects.toBeInstanceOf(BaglantiHatasi);
  });

  it("sunucu hatasında durum koduyla BaglantiHatasi", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(cevap(null, { status: 500 }));
    await expect(hisseGetir("THYAO")).rejects.toThrow("hata 500");
  });

  it("JSON olmayan cevap 'veri yok' sayılır", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true, status: 200, headers: new Headers(), json: async () => { throw new SyntaxError("<html>"); },
    });
    await expect(hisseGetir("THYAO")).rejects.toBeInstanceOf(VeriYokHatasi);
  });

  it("ozet.json yoksa ya da bozuksa boş özet yerine hata verir (#8)", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(cevap(null, { status: 404 }));
    await expect(ozetGetir()).rejects.toBeInstanceOf(OzetOkunamadiHatasi);
  });

  it("service worker önbellekten verdiyse çevrimdışı olduğunu bildirir (#16)", async () => {
    const dinleyici = vi.fn();
    addEventListener("bk-cevrimdisi", dinleyici);
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(cevap({ A: {} }, { basliklar: { "x-bk-onbellek": "1" } }));
    await ozetGetir();
    expect(cevrimdisiMi()).toBe(true);
    expect(dinleyici).toHaveBeenCalled();
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(cevap({ A: {} }));
    await ozetGetir();
    expect(cevrimdisiMi()).toBe(false);
    removeEventListener("bk-cevrimdisi", dinleyici);
  });

  it("e-posta girişi (Cloudflare Access) için veri isteği X-Requested-With başlığı taşır", async () => {
    const sahte = vi.spyOn(globalThis, "fetch").mockResolvedValue(cevap(["THYAO"]));
    await listeGetir();
    expect(sahte.mock.calls[0][1].headers["X-Requested-With"]).toBe("XMLHttpRequest");
  });

  it("oturum süresi bittiyse (401) OturumBittiHatasi verir ve bk-oturum-bitti olayı yayar", async () => {
    const dinleyici = vi.fn();
    addEventListener("bk-oturum-bitti", dinleyici);
    vi.spyOn(globalThis, "fetch").mockResolvedValue(cevap(null, { status: 401 }));
    await expect(hisseGetir("THYAO")).rejects.toBeInstanceOf(OturumBittiHatasi);
    expect(dinleyici).toHaveBeenCalled();
    removeEventListener("bk-oturum-bitti", dinleyici);
  });
});
