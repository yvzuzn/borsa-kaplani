import { describe, expect, it } from "vitest";
import { HISSE_ADLARI, hisseAra, sadelestir } from "../src/hisse_adlari.js";

const LISTE = ["ASELS", "GARAN", "THYAO", "TUPRS", "TTKOM", "TCELL", "IZFAS", "YENI"];

describe("hisse adları", () => {
  it("toplanan her BIST 500 hissesinin ve izlenenlerin adı var", async () => {
    const fs = await import("node:fs");
    const path = await import("node:path");
    // Testler web/ klasöründen çalışır; liste dosyaları bir üstte.
    const oku = (d) => fs.readFileSync(path.resolve(process.cwd(), "..", d), "utf8")
      .split("\n").map((s) => s.trim()).filter((s) => s && !s.startsWith("#"));
    const eksik = [...oku("bist500.txt"), ...oku("bist100.txt"), ...oku("izlenecekler.txt")].filter((s) => !HISSE_ADLARI[s]);
    expect(eksik).toEqual([]);
  });

  it("Türkçe harfleri ve büyük/küçük harfi sadeleştirir", () => {
    expect(sadelestir("Türk Hava Yolları")).toBe("turk hava yollari");
    expect(sadelestir("ŞİŞECAM Çğö")).toBe("sisecam cgo");
  });
});

describe("hisseAra", () => {
  const kodlar = (x) => x.map((h) => h.sembol);

  it("koda göre önce başı eşleşenleri verir, adı da döner", () => {
    const sonuc = hisseAra(LISTE, "t");
    expect(kodlar(sonuc).slice(0, 4)).toEqual(["THYAO", "TUPRS", "TTKOM", "TCELL"]);
    expect(sonuc[0]).toEqual({ sembol: "THYAO", ad: "Türk Hava Yolları" });
  });

  it("şirket adıyla bulur, Türkçe harf yazmadan da", () => {
    expect(kodlar(hisseAra(LISTE, "türk hava"))).toEqual(["THYAO"]);
    expect(kodlar(hisseAra(LISTE, "turk hava"))).toEqual(["THYAO"]);
    expect(kodlar(hisseAra(LISTE, "fırça"))).toEqual(["IZFAS"]);
    expect(kodlar(hisseAra(LISTE, "garanti"))).toEqual(["GARAN"]);
  });

  it("adı sorguyla başlayanlar, adının ortasında geçenlerden önce gelir", () => {
    const adlar = { ALBRK: "Albaraka Türk", HALKB: "Halkbank (Türkiye Halk Bankası)", THYAO: "Türk Hava Yolları" };
    expect(kodlar(hisseAra(["ALBRK", "HALKB", "THYAO"], "turk", 6, adlar))).toEqual(["THYAO", "ALBRK", "HALKB"]);
  });

  it("adın herhangi bir kelimesinin başından bulur", () => {
    expect(kodlar(hisseAra(LISTE, "telekom"))).toEqual(["TTKOM"]);
  });

  it("kod eşleşmesi ad eşleşmesinden önce gelir", () => {
    // "tu": TUPRS kodu ile başlar; Türk Hava Yolları ve Türk Telekom adla eşleşir.
    expect(kodlar(hisseAra(LISTE, "tu"))[0]).toBe("TUPRS");
    expect(kodlar(hisseAra(LISTE, "tu"))).toContain("THYAO");
  });

  it("adı bilinmeyen hisse kodla bulunur, ad boş gelir", () => {
    expect(hisseAra(LISTE, "yen")).toEqual([{ sembol: "YENI", ad: "" }]);
  });

  it("sınırı uygular, boş sorguda boş döner, .IS sonekini yok sayar", () => {
    expect(hisseAra(LISTE, "t", 2)).toHaveLength(2);
    expect(hisseAra(LISTE, "  ")).toEqual([]);
    expect(kodlar(hisseAra(LISTE, "thyao.is"))).toEqual(["THYAO"]);
  });
});
