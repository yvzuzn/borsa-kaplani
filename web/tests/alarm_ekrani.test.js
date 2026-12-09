import { describe, expect, it, vi } from "vitest";
import { alarmDeposu } from "../src/alarm.js";
import { alarmEkraniKur } from "../src/ekranlar/alarmlar.js";
import { alarmBildirimiKur } from "../src/alarm_bildirimi.js";

function bellekDepo() {
  const m = new Map();
  return { oku: (k) => m.get(k) ?? null, yaz: (k, v) => m.set(k, v) };
}
const ozet = (fiyat, rsi = 50) => ({ tarih: "2026-12-09", fiyat, degisim_yuzde: 0, rsi, rsi_sinyal: "nötr" });

async function kur(ozetler = { THYAO: ozet(280), ASELS: ozet(70, 25) }) {
  document.body.innerHTML = '<div id="bildirim"></div><div id="k"></div>';
  const alarmlar = alarmDeposu(bellekDepo(), { simdi: () => "2026-12-09T15:20:00+03:00" });
  const kontrol = vi.fn();
  const ekran = await alarmEkraniKur(document.getElementById("k"), {
    alarmlar, ozetGetir: async () => ozetler, kontrolEt: kontrol,
  });
  return { kok: document.getElementById("k"), alarmlar, ekran, kontrol };
}

function alarmGir(kok, { sembol, olcu = "fiyat", yon = "ustune", esik }) {
  kok.querySelector("[name=sembol]").value = sembol;
  kok.querySelector("[name=olcu]").value = olcu;
  kok.querySelector("[name=yon]").value = yon;
  kok.querySelector("[name=esik]").value = esik;
  kok.querySelector("form").dispatchEvent(new Event("submit", { cancelable: true }));
}

const satirlar = (kok) => [...kok.querySelectorAll("[data-alan=liste] li")];

describe("alarmlar ekranı", () => {
  it("boşken ne yapılacağını söyler", async () => {
    const { kok } = await kur();
    expect(kok.textContent).toContain("Henüz alarm yok");
  });

  it("alarm tanımlanınca listede cümle olarak ve şimdiki değeriyle görünür, kontrol tetiklenir", async () => {
    const { kok, kontrol } = await kur();
    alarmGir(kok, { sembol: "thyao", esik: "300" });
    const [satir] = satirlar(kok);
    expect(satir.textContent).toContain("THYAO fiyatı 300,00 TL üstüne çıkarsa");
    expect(satir.textContent).toContain("Şu an 280,00 TL");
    expect(satir.dataset.durum).toBe("bekliyor");
    expect(kontrol).toHaveBeenCalled();
  });

  it("RSI alarmı tanımlanır", async () => {
    const { kok } = await kur();
    alarmGir(kok, { sembol: "ASELS", olcu: "rsi", yon: "altina", esik: "30" });
    expect(satirlar(kok)[0].textContent).toContain("ASELS RSI 30 altına düşerse");
    expect(satirlar(kok)[0].textContent).toContain("Şu an RSI 25");
  });

  it("geçersiz girişte mesaj verir, alarm eklenmez", async () => {
    const { kok, alarmlar } = await kur();
    alarmGir(kok, { sembol: "THYAO", olcu: "rsi", esik: "150" });
    expect(kok.querySelector("[data-alan=mesaj]").textContent).toBe("RSI eşiği 0 ile 100 arasında olmalı.");
    expect(alarmlar.oku()).toEqual([]);
  });

  it("tetiklenen alarm işaretli görünür, yeniden kurulabilir ve silinebilir", async () => {
    const { kok, alarmlar, ekran } = await kur({ THYAO: ozet(310) });
    alarmGir(kok, { sembol: "THYAO", esik: "300" });
    const { alarmKontrol } = await import("../src/alarm.js");
    alarmKontrol(alarmlar, { THYAO: ozet(310) });
    ekran.ciz();
    expect(satirlar(kok)[0].dataset.durum).toBe("tetiklendi");
    expect(satirlar(kok)[0].textContent).toContain("Tetiklendi: 310,00 TL");

    kok.querySelector("[data-yeniden]").click();
    expect(alarmlar.oku()[0].tetiklenme).toBeNull();
    kok.querySelector("[data-sil]").click();
    expect(alarmlar.oku()).toEqual([]);
    expect(satirlar(kok)).toHaveLength(0);
  });
});

describe("alarm bildirimi (uygulama açıkken)", () => {
  it("kontrolde tetiklenen alarmı ekranın üstünde gösterir, Tamam ile kapanır", async () => {
    document.body.innerHTML = '<div id="bildirim"></div>';
    const kok = document.getElementById("bildirim");
    const alarmlar = alarmDeposu(bellekDepo(), { simdi: () => "2026-12-09T15:20:00+03:00" });
    alarmlar.ekle({ sembol: "THYAO", olcu: "fiyat", yon: "ustune", esik: "300" });
    alarmlar.ekle({ sembol: "ASELS", olcu: "rsi", yon: "altina", esik: "30" });
    let ozetler = { THYAO: ozet(290), ASELS: ozet(70, 40) };
    const degisti = vi.fn();
    const bildirim = alarmBildirimiKur(kok, { alarmlar, ozetGetir: async () => ozetler, degisti });

    await bildirim.kontrolEt();
    expect(kok.hidden).toBe(true);

    ozetler = { THYAO: ozet(305), ASELS: ozet(70, 28) };
    await bildirim.kontrolEt();
    expect(kok.hidden).toBe(false);
    expect(kok.getAttribute("role")).toBe("alert");
    const maddeler = [...kok.querySelectorAll("li")].map((li) => li.textContent);
    expect(maddeler[0]).toContain("THYAO fiyatı 300,00 TL üstüne çıktı: 305,00 TL");
    expect(maddeler[1]).toContain("ASELS RSI 30 altına düştü: 28");
    expect(degisti).toHaveBeenCalled();

    kok.querySelector("[data-tamam]").click();
    expect(kok.hidden).toBe(true);
    expect(alarmlar.gorulmemisler()).toEqual([]);
  });

  it("belirli aralıklarla kendiliğinden kontrol eder", async () => {
    vi.useFakeTimers();
    document.body.innerHTML = '<div id="bildirim"></div>';
    const ozetGetir = vi.fn(async () => ({}));
    const bildirim = alarmBildirimiKur(document.getElementById("bildirim"), {
      alarmlar: alarmDeposu(bellekDepo()), ozetGetir, aralikMs: 60_000,
    });
    bildirim.baslat();
    await vi.advanceTimersByTimeAsync(0);
    expect(ozetGetir).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(60_000);
    expect(ozetGetir).toHaveBeenCalledTimes(2);
    bildirim.durdur();
    await vi.advanceTimersByTimeAsync(120_000);
    expect(ozetGetir).toHaveBeenCalledTimes(2);
    vi.useRealTimers();
  });
});
