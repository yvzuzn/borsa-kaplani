import { describe, expect, it } from "vitest";
import { buyukTl, temelKartiHtml, temelOzeti } from "../src/temel.js";

const temel = {
  donem: "2026/9", pd_tarih: "2026-12-10", grup: "XI_29", test_donemi: "2010–2026", ufuk_ay: 12,
  oranlar: {
    fk: 2.96, pddd: 0.38, roe_reel: 0.131, nb_favok: 3.09, net_marj: 0.1, brut_marj: 0.19,
    satis_buyume: 0.05, kar_buyume: null, cari_oran: 0.97, piotroski: 3, piotroski_olcut: 8,
    piyasa_degeri: 433.32e9, enflasyon_muhasebesi: true, zarar: false,
  },
  kurallar: { graham: true, buffett: false, lynch: null },
  basliklar: { graham: "Graham: F/K ≤ 15", buffett: "Buffett: <ROE>", lynch: "Lynch: PEG < 1" },
  olcum: {
    graham: { fazla: 0.16, kirpik: -1.33, isabet: 38.7, p: 0.949, ay: 189, sonuc: "anlamsız" },
    buffett: { fazla: 6.22, kirpik: 4.33, isabet: 41.0, p: 0.278, ay: 148, sonuc: "anlamsız" },
    lynch: { fazla: -3.43, kirpik: -5.49, isabet: 34.0, p: 0.117, ay: 177, sonuc: "anlamsız" },
  },
  ceyrekler: [
    { donem: "2026/6", satis: 2.5e11, net_kar: 4.1e10, ozkaynak: 1e12 },
    { donem: "2026/9", satis: 3.1e11, net_kar: -5e8, ozkaynak: 1.1e12 },
  ],
};

function kap(html) {
  const d = document.createElement("div");
  d.innerHTML = html;
  return d;
}

describe("Bilanço ve temel analiz", () => {
  it("büyük TL tutarlarını milyar / milyon yazar", () => {
    expect(buyukTl(433.32e9)).toBe("433,3 milyar TL");
    expect(buyukTl(-5e8)).toBe("-500,0 milyon TL");
    expect(buyukTl(null)).toBe("–");
  });

  it("özet satırı F/K ve PD/DD", () => {
    expect(temelOzeti(temel)).toBe("F/K 3,0 · PD/DD 0,38");
    expect(temelOzeti({ oranlar: { fk: null, zarar: true, pddd: 1.2 } })).toBe("Zararda · PD/DD 1,20");
  });

  it("oranları, son çeyrekleri ve kuralları ölçülen sonuçlarıyla gösterir", () => {
    const d = kap(temelKartiHtml(temel));
    const t = d.textContent;
    expect(t).toContain("2026/9");
    expect(t).toContain("2,96");
    expect(t).toContain("%13,1");
    expect(t).toContain("3 / 8");
    expect(t).toContain("433,3 milyar TL");
    const satirlar = d.querySelectorAll("[data-ceyrek]");
    expect(satirlar).toHaveLength(2);
    expect(satirlar[0].getAttribute("data-ceyrek")).toBe("2026/9"); // en yeni üstte
    const kurallar = d.querySelectorAll("[data-kural]");
    expect(kurallar).toHaveLength(3);
    expect(kurallar[0].textContent).toContain("Sağlıyor");
    expect(kurallar[1].textContent).toContain("Sağlamıyor");
    expect(kurallar[2].textContent).toContain("Hesaplanamadı");
    expect(kurallar[0].textContent).toContain("+%0,2");
    expect(t).toContain("puana katılmaz");
    expect(d.innerHTML).toContain("&lt;ROE&gt;");
    expect(t).toContain("enflasyon muhasebesi");
  });

  it("veri yoksa boş döner", () => {
    expect(temelKartiHtml(null)).toBe("");
  });
});
