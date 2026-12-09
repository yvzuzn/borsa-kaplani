import { describe, expect, it } from "vitest";
import { eksikIsGunu, tazelikMetni } from "../src/tazelik.js";

// Denetim 2 #4: güncelleme durursa her ekranda "veri eski" uyarısı.
const ist = (s) => new Date(`${s}+03:00`); // İstanbul saatiyle an

describe("eksikIsGunu", () => {
  it("aynı gün güncellendiyse 0", () => {
    expect(eksikIsGunu("2026-12-09T12:16:00+03:00", ist("2026-12-09T16:00:00"))).toBe(0);
  });
  it("sabah ilk çalıştırmadan önce dünkü kapanış yeterli", () => {
    expect(eksikIsGunu("2026-12-08T18:47:00+03:00", ist("2026-12-09T09:30:00"))).toBe(0);
  });
  it("öğlene kadar bugün hiç güncellenmediyse 1 iş günü eksik", () => {
    expect(eksikIsGunu("2026-12-08T18:47:00+03:00", ist("2026-12-09T12:30:00"))).toBe(1);
  });
  it("hafta sonu iş günü sayılmaz", () => {
    // Cuma kapanış → Pazartesi sabah 09:00: eksik yok
    expect(eksikIsGunu("2026-12-11T18:47:00+03:00", ist("2026-12-14T09:00:00"))).toBe(0);
    // Cuma kapanış → Salı öğleden sonra: Pazartesi ve Salı eksik
    expect(eksikIsGunu("2026-12-11T18:47:00+03:00", ist("2026-12-15T15:00:00"))).toBe(2);
  });
});

describe("tazelikMetni", () => {
  it("güncelse uyarı yok", () => {
    expect(tazelikMetni({ zaman: "2026-12-09T12:16:00+03:00" }, ist("2026-12-09T13:00:00"))).toBeNull();
  });
  it("eskiyse son güncelleme zamanını ve eski olduğunu söyler", () => {
    const m = tazelikMetni({ zaman: "2026-12-07T18:47:00+03:00" }, ist("2026-12-09T13:00:00"));
    expect(m).toContain("7 Ara 2026 18:47");
    expect(m).toContain("2 iş günü");
    expect(m).toContain("eski");
  });
  it("güncelleme bilgisi yoksa ya da bozuksa bilinmediğini söyler", () => {
    expect(tazelikMetni(null, ist("2026-12-09T13:00:00"))).toContain("bilinmiyor");
    expect(tazelikMetni({ zaman: "saçma" }, ist("2026-12-09T13:00:00"))).toContain("bilinmiyor");
  });
});
