// KAP duyuruları (src/kap.js): izlenen hisseler, Haberler ekranındaki liste, sunucuya gönderim.
import { describe, expect, it, vi } from "vitest";
import { kapEsitleyici, kapListesiHtml, kapSembolleri } from "../src/kap.js";

const ISLEMLER = [
  { id: 1, tur: "alis", sembol: "THYAO", adet: 10, fiyat: 300, tarih: "2026-12-01" },
  { id: 2, tur: "alis", sembol: "SASA", adet: 5, fiyat: 3, tarih: "2026-12-01" },
  { id: 3, tur: "satis", sembol: "SASA", adet: 5, fiyat: 4, tarih: "2026-12-05" },
];

describe("kapSembolleri", () => {
  it("elde kalan portföy hisseleri + izleme listesi, tekrarsız ve sıralı", () => {
    expect(kapSembolleri({ izleme: ["ASELS", "THYAO"], islemler: ISLEMLER })).toEqual(["ASELS", "THYAO"]);
  });
  it("bozuk portföyde izleme listesiyle yetinir", () => {
    const bozuk = [{ id: 1, tur: "satis", sembol: "X", adet: 5, fiyat: 1, tarih: "2026-12-01" }];
    expect(kapSembolleri({ izleme: ["GARAN"], islemler: bozuk })).toEqual(["GARAN"]);
  });
});

describe("kapEsitleyici", () => {
  it("liste değişmedikçe sunucuya ikinci kez göndermez", async () => {
    const gonder = vi.fn(async () => ({}));
    let izleme = ["THYAO"];
    const esitle = kapEsitleyici({ gonder, izlemeOku: () => izleme, islemleriOku: async () => [] });
    await esitle();
    await esitle();
    expect(gonder).toHaveBeenCalledTimes(1);
    izleme = ["THYAO", "ASELS"];
    await esitle();
    expect(gonder).toHaveBeenLastCalledWith(["ASELS", "THYAO"]);
  });
  it("gönderim başarısızsa bir sonraki çağrıda yeniden dener", async () => {
    const gonder = vi.fn().mockRejectedValueOnce(new Error("ağ yok")).mockResolvedValue({});
    const esitle = kapEsitleyici({ gonder, izlemeOku: () => ["THYAO"], islemleriOku: async () => [] });
    await esitle();
    await esitle();
    expect(gonder).toHaveBeenCalledTimes(2);
  });
});

describe("kapListesiHtml", () => {
  const VERI = {
    semboller: ["THYAO"],
    durum: { ok: true, zaman: "2026-12-11T08:05:00.000Z" },
    liste: [
      { no: 501, semboller: ["THYAO"], sirket: "TÜRK HAVA YOLLARI A.O.", konu: "Yeni İş İlişkisi",
        ozet: "Airbus <b>sözleşmesi</b>", kategori: "Yeni iş / ihale", onemli: true,
        zaman: "2026-12-11T10:15:00+03:00", adres: "https://www.kap.org.tr/tr/Bildirim/501" },
      { no: 500, semboller: ["THYAO"], sirket: "TÜRK HAVA YOLLARI A.O.", konu: "Şirket Genel Bilgi Formu",
        ozet: "", kategori: "Diğer", onemli: false, zaman: "2026-12-10T18:15:00+03:00",
        adres: "https://evil.example/x" },
    ],
  };

  it("önemli duyurular üstte, rutinler katlanmış; metin kaçışlı, yalnız KAP bağlantısı", () => {
    document.body.innerHTML = `<div>${kapListesiHtml(VERI)}</div>`;
    const ilk = document.querySelector(".kap-liste li");
    expect(ilk.textContent).toMatch(/THYAO/);
    expect(ilk.textContent).toMatch(/Yeni iş \/ ihale/);
    expect(ilk.textContent).toMatch(/Airbus <b>sözleşmesi<\/b>/);
    expect(ilk.querySelector("a").getAttribute("href")).toBe("https://www.kap.org.tr/tr/Bildirim/501");
    expect(document.querySelector("details summary").textContent).toMatch(/Rutin bildirimler \(1\)/);
    expect(document.body.innerHTML).not.toMatch(/evil\.example/);
    expect(document.body.textContent).toMatch(/Son kontrol 11:05/);
  });

  it("izlenen hisse yoksa ne yapılacağını söyler", () => {
    document.body.innerHTML = kapListesiHtml({ semboller: [], liste: [] });
    expect(document.body.textContent).toMatch(/Portföyüne ya da izleme listene hisse ekle/);
  });

  it("KAP hatasını ve boş listeyi açıkça yazar", () => {
    document.body.innerHTML = kapListesiHtml({ semboller: ["THYAO"], liste: [], durum: { ok: false, hata: "KAP 429 döndü.", zaman: "2026-12-11T08:05:00.000Z" } });
    expect(document.body.textContent).toMatch(/KAP 429 döndü/);
    expect(document.body.textContent).toMatch(/Son 30 günde KAP duyurusu yok/);
  });
});
