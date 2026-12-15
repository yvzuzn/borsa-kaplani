import { describe, expect, it, vi } from "vitest";
import { tahminEkraniKur } from "../src/ekranlar/tahmin.js";
import { VeriYokHatasi } from "../src/veri.js";

function bellekDepo() {
  const m = new Map();
  return { oku: (k) => m.get(k) ?? null, yaz: (k, v) => m.set(k, v) };
}

function ornek({ anlamli = false, gecen = false, yuzdeGuvenilir = true } = {}) {
  return {
    sembol: "THYAO", tarih: "2026-12-09", son_kapanis: 300,
    model: gecen
      ? { ad: "ARIMA(1,1,1)", referansi_gecen_var: true, not: "ARIMA geçmişte iyi çıktı." }
      : { ad: "Referans (yarın = bugün)", referansi_gecen_var: false,
          not: "Hiçbir model 'yarın = bugün' tahminini geçemedi." },
    bant: Array.from({ length: 20 }, (_, i) => ({
      gun: i + 1, tarih: `2026-12-${10 + i}`, orta: 300, alt: 300 - 2 * (i + 1), ust: 300 + 2 * (i + 1),
    })),
    gecmis: Array.from({ length: 60 }, (_, i) => ({ tarih: `t${i}`, kapanis: 280 + i / 3 })),
    yon: {
      ufuk: 5, olasilik: 0.58, anlamli, olasilik_guvenilir: yuzdeGuvenilir,
      olasilik_hukmu: yuzdeGuvenilir ? "Söylediği yüzdeler geçmişte gerçekleşenle uyuştu."
        : "Yüzde gösterilmiyor: geçmişte söylediği yüzdeler gerçekleşenden ortalama 12,0 puan saptı.",
      dogruluk: 53.4, p_degeri: 0.31, hep_cogunluk_dogrulugu: 50.2,
      hukum: anlamli ? "%50'yi anlamlı şekilde GEÇTİ" : "%50'yi anlamlı şekilde GEÇEMEDİ (p = 0,31).",
      onemli_ozellikler: [{ ad: "sma200_uzaklik", pay: 13.9 }, { ad: "macd_oran", pay: 11.9 }],
    },
    backtest: {
      donem: ["2024-12-10", "2026-12-09"], gun_sayisi: 502,
      satirlar: [
        { model: "Referans (yarın = bugün)", mae: 4.37, mape: 1.47, yon_dogrulugu: null,
          aralik_isabeti: 78.7, mae_farki: 0, sonuc: "Kıyas çizgisi" },
        { model: "ARIMA(1,1,1)", mae: 4.38, mape: 1.47, yon_dogrulugu: 51, aralik_isabeti: 84.7,
          mae_farki: 0.02, sonuc: "Referansı geçemedi" },
      ],
    },
    sinyal: {
      kisa_puan: 42, kisa_gorunum: "Olumlu görünüm", uzun_puan: -60, uzun_gorunum: "Olumsuz görünüm",
      aralik_5g: [290, 310],
      gerekceler: [
        { vade: "kisa", katki: 25, metin: "MACD son 3 günde sinyal çizgisini yukarı kesti." },
        { vade: "kisa", katki: 0, metin: "RSI 46: nötr bölgede." },
        { vade: "uzun", katki: -25, metin: "50 günlük ortalama 200 günlüğün altında (düşüş eğilimi)." },
      ],
    },
    mum: { formasyonlar: ["Çekiç"], not: "Mum formasyonları ... puana katılmaz." },
    uyari: "Bu bir yatırım tavsiyesi değildir.",
  };
}

async function kur(veri = ornek(), ekstra = {}) {
  const kok = document.createElement("section");
  const tahminGetir = vi.fn(async () => veri);
  const ekran = await tahminEkraniKur(kok, {
    listeGetir: async () => ["ASELS", "THYAO"], tahminGetir, depo: bellekDepo(), sembol: "THYAO", ...ekstra,
  });
  return { kok, ekran, tahminGetir };
}

const metin = (kok, alan) => kok.querySelector(`[data-alan="${alan}"]`)?.textContent ?? "";

describe("Tahmin ekranı", () => {
  it("seans içi tahminde fiyatın saatini ve seans bitmeden alınan veriye dayandığını söyler", async () => {
    const { kok } = await kur({ ...ornek(), tarih: "2026-12-15", seans_ici: { zaman: "2026-12-15T15:30:12+03:00" } });
    expect(kok.querySelector('[data-alan="tarih"]').textContent).toBe("15 Ara 2026 saat 15.30 fiyatı: 300,00 TL");
    const not = kok.querySelector('[data-alan="seans-ici-notu"]');
    expect(not.hidden).toBe(false);
    expect(not.textContent).toContain("seans bitmeden");
    expect(not.textContent).toContain("Akşam");
  });

  it("akşam (kesin kapanış) tahmininde seans içi notu gizli", async () => {
    const { kok } = await kur();
    expect(kok.querySelector('[data-alan="tarih"]').textContent).toContain("kapanışı");
    expect(kok.querySelector('[data-alan="seans-ici-notu"]').hidden).toBe(true);
  });

  it("yön olasılığını yazar", async () => {
    const { kok } = await kur();
    expect(metin(kok, "yon")).toContain("%58 yükseliş olasılığı");
  });

  it("yüzde doğrulanmadıysa yüzdeyi göstermez, nedenini yazar", async () => {
    const { kok } = await kur(ornek({ yuzdeGuvenilir: false }));
    expect(metin(kok, "yon")).not.toContain("%58");
    expect(metin(kok, "yon")).toContain("Yön: yükseliş");
    expect(metin(kok, "yon-guven")).toContain("Yüzde gösterilmiyor");
  });

  it("model geçmişte anlamlı değilse sonucu yazar, güvenme uyarısı vermez", async () => {
    const { kok } = await kur(ornek({ anlamli: false }));
    expect(metin(kok, "yon-guven")).not.toMatch(/güvenme/i);
    expect(metin(kok, "yon-guven")).toContain("GEÇEMEDİ");
    expect(kok.querySelector('[data-alan="yon"]').dataset.guven).toBe("dusuk");
  });

  it("hiçbir model referansı geçemediyse en iyi modelin referans olduğunu söyler", async () => {
    const { kok } = await kur();
    expect(metin(kok, "model")).toContain("Referans (yarın = bugün)");
    expect(metin(kok, "model-not")).toContain("geçemedi");
  });

  it("bant grafiği ve seçilen günün aralığı; gün seçimi değiştirir", async () => {
    const { kok } = await kur();
    expect(kok.querySelector('[data-alan="grafik"] svg')).not.toBeNull();
    expect(metin(kok, "aralik")).toMatch(/10 iş günü sonra/); // varsayılan 10
    kok.querySelector('[data-gun="20"]').click();
    expect(metin(kok, "aralik")).toMatch(/20 iş günü sonra/);
    expect(metin(kok, "aralik")).toContain("260,00");
    expect(metin(kok, "aralik")).toContain("340,00");
    expect(kok.querySelector('[data-gun="20"]').getAttribute("aria-pressed")).toBe("true");
  });

  it("backtest tablosu her model için bir satır", async () => {
    const { kok } = await kur();
    const satirlar = kok.querySelectorAll('[data-alan="backtest"] tbody tr');
    expect(satirlar).toHaveLength(2);
    expect(satirlar[1].textContent).toContain("Referansı geçemedi");
    expect(metin(kok, "backtest-donem")).toContain("502");
  });

  it("kısa ve uzun vade görünümü ile gerekçeler", async () => {
    const { kok } = await kur();
    expect(metin(kok, "kisa")).toContain("Olumlu görünüm");
    expect(metin(kok, "kisa")).toContain("+42");
    expect(metin(kok, "uzun")).toContain("Olumsuz görünüm");
    expect(kok.querySelectorAll('[data-alan="kisa-gerekceler"] li')).toHaveLength(2);
    expect(metin(kok, "kisa-gerekceler")).toContain("MACD");
  });

  it("analiz özeti: etken puanları, ortalama ve mum grafiği yorumu başlığı", async () => {
    const v = ornek();
    v.analiz = {
      etkenler: [{ ad: "Mum grafiği (5 iş günü)", puan: 5.2, oran: 52, ornek: 900, dayanak: "tüm günler" }],
      ortalama: 5.2, ortalama_not: "basit ortalama",
      nedenler: [{ baslik: "Mum grafiği yorumu", metin: "Son mumda Çekiç oluştu." }],
    };
    const { kok } = await kur(v);
    expect(kok.querySelector('[data-alan="analiz"]').hidden).toBe(false);
    expect(metin(kok, "analiz")).toContain("5,2 / 10");
    expect(metin(kok, "analiz")).toContain("Mum grafiği yorumu");
  });

  it("bilanço ve temel analiz bölümü: özet F/K, kurallar ve ölçülen sonuç", async () => {
    const v = ornek();
    v.temel = {
      donem: "2026/9", oranlar: { fk: 5.2, pddd: 0.9 }, kurallar: { graham: true },
      basliklar: { graham: "Graham" }, olcum: { graham: { fazla: 0.2, kirpik: -1.3, isabet: 39, ay: 189, sonuc: "anlamsız" } },
      ceyrekler: [], test_donemi: "2010–2026", ufuk_ay: 12,
    };
    const { kok } = await kur(v);
    const bolum = kok.querySelector('[data-bolum="temel"]');
    expect(bolum.hidden).toBe(false);
    expect(bolum.querySelector("[data-ozet]").textContent).toBe("F/K 5,2 · PD/DD 0,90");
    expect(bolum.textContent).toContain("Sağlıyor");
    expect(bolum.textContent).toContain("puana katılmaz");
  });

  it("bilanço verisi yoksa temel analiz bölümü gizli", async () => {
    const { kok } = await kur();
    expect(kok.querySelector('[data-bolum="temel"]').hidden).toBe(true);
  });

  it("analiz yoksa (eski dosya) kart gizli", async () => {
    const { kok } = await kur();
    expect(kok.querySelector('[data-alan="analiz"]').hidden).toBe(true);
  });

  it("tüm mum formasyonları listesi açılınca bir kez yüklenir", async () => {
    const mumKataloguGetir = vi.fn(async () => ({
      aciklama: "a", gruplar: { tekli: "Tekli" },
      formasyonlar: [{ kod: "cekic", ad: "Çekiç (Hammer)", grup: "tekli", yon: 1, sinyal: "Yükseliş dönüşü",
        yapi: "y", yorum: "z", olay: 5, yukselis: 60, sonuc: "Yetersiz örnek" }],
    }));
    const { kok } = await kur(ornek(), { mumKataloguGetir });
    const d = kok.querySelector('[data-alan="mum-katalog"]');
    expect(mumKataloguGetir).not.toHaveBeenCalled();
    d.open = true;
    d.dispatchEvent(new Event("toggle"));
    await vi.waitFor(() => expect(metin(kok, "mum-katalog")).toContain("Çekiç (Hammer)"));
    d.dispatchEvent(new Event("toggle"));
    expect(mumKataloguGetir).toHaveBeenCalledTimes(1);
  });

  it("mum formasyonunu bilgi olarak gösterir", async () => {
    const { kok } = await kur();
    expect(metin(kok, "mum")).toContain("Çekiç");
    expect(metin(kok, "mum")).toContain("puana katılmaz");
  });

  it("sayfanın en altında yatırım tavsiyesi uyarısı", async () => {
    const { kok } = await kur();
    const son = kok.querySelector("main").lastElementChild;
    expect(son.textContent).toContain("Bu bir yatırım tavsiyesi değildir");
  });

  it("hiçbir yerde AL / SAT dili yok", async () => {
    const { kok } = await kur();
    expect(kok.textContent).not.toMatch(/\b(AL|SAT)\b/);
  });

  it("veri yoksa açıklayıcı mesaj", async () => {
    const { kok } = await kur(null, {
      tahminGetir: async (s) => { throw new VeriYokHatasi(s); },
    });
    expect(metin(kok, "mesaj")).toContain("tahmin verisi yok");
    expect(metin(kok, "mesaj")).toContain("1 yıldan kısa");
  });

  it("arama kutusunda açık hissenin kodu yazar", async () => {
    const { kok } = await kur();
    expect(kok.querySelector("#tahmin-hisse").value).toBe("THYAO");
  });

  it("kod ya da şirket adı yazınca öneri çıkar, dokununca o hisseyi açar", async () => {
    const { kok, tahminGetir } = await kur(ornek(), {
      listeGetir: async () => ["ASELS", "THYAO", "TTKOM", "IZFAS"],
    });
    const giris = kok.querySelector("#tahmin-hisse");
    const kutu = kok.querySelector('[data-alan="tahmin-oneriler"]');
    giris.value = "fırça";
    giris.dispatchEvent(new Event("input"));
    expect(kutu.hidden).toBe(false);
    expect(kutu.textContent).toContain("IZFAS");
    expect(kutu.textContent).toContain("İzmir Fırça");

    giris.value = "turk tel";
    giris.dispatchEvent(new Event("input"));
    const dugmeler = [...kutu.querySelectorAll("[data-oneri]")].map((d) => d.dataset.oneri);
    expect(dugmeler).toEqual(["TTKOM"]);

    kutu.querySelector('[data-oneri="TTKOM"]').click();
    await Promise.resolve(); await Promise.resolve();
    expect(tahminGetir).toHaveBeenLastCalledWith("TTKOM");
    expect(kutu.hidden).toBe(true);
    expect(giris.value).toBe("TTKOM");
  });

  it("Enter'a basınca ilk öneriyi açar", async () => {
    const { kok, tahminGetir } = await kur();
    const giris = kok.querySelector("#tahmin-hisse");
    giris.value = "asel";
    giris.dispatchEvent(new Event("input"));
    giris.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter" }));
    await Promise.resolve(); await Promise.resolve();
    expect(tahminGetir).toHaveBeenLastCalledWith("ASELS");
  });

  it("eşleşme yoksa öneri kutusu kapalı kalır", async () => {
    const { kok } = await kur();
    const giris = kok.querySelector("#tahmin-hisse");
    giris.value = "zzzz";
    giris.dispatchEvent(new Event("input"));
    expect(kok.querySelector('[data-alan="tahmin-oneriler"]').hidden).toBe(true);
  });

  it("tahmini olmayan hissede tahminin hangi hisselerde üretildiğini söyler", async () => {
    const { kok } = await kur(null, {
      tahminGetir: async (s) => { throw new VeriYokHatasi(s); },
    });
    expect(metin(kok, "mesaj")).toContain("BIST 500");
  });
});

describe("Tahmin ekranı: ertesi gün kartı", () => {
  const ertesi = (anlamli = false) => ({
    tarih: "2026-12-10", alt_yuzde: -2.13, ust_yuzde: 2.31, alt: 293.61, ust: 306.93,
    isabet: 78.6, gun_sayisi: 500,
    yon: { ufuk: 1, olasilik: 0.54, anlamli, dogruluk: 51.2, p_degeri: 0.4,
           hep_cogunluk_dogrulugu: 51.0, hukum: "%50'yi anlamlı şekilde GEÇEMEDİ (p = 0,40)." },
  });

  it("yüzde aralığını, TL karşılığını ve geçmiş isabetini gösterir", async () => {
    const { kok } = await kur({ ...ornek(), ertesi_gun: ertesi() });
    const m = metin(kok, "ertesi");
    expect(m).toContain("-%2,1");
    expect(m).toContain("+%2,3");
    expect(m).toContain("293,61");
    expect(m).toContain("%79");
    expect(m).toContain("500");
  });

  it("anlamsız 1 günlük yön olasılığında yüzde yazmaz, güvenme uyarısı da vermez", async () => {
    const { kok } = await kur({ ...ornek(), ertesi_gun: ertesi(false) });
    const kart = kok.querySelector('[data-alan="ertesi"]');
    expect(kart.dataset.guven).toBe("dusuk");
    expect(kart.textContent).toContain("Yön: yükseliş (1 iş günü sonra)");
    expect(kart.textContent).not.toContain("%54");
    expect(kart.textContent).not.toMatch(/güvenme/i);
  });

  it("ertesi gün verisi yoksa kart gizlenir", async () => {
    const { kok } = await kur(ornek());
    expect(kok.querySelector('[data-alan="ertesi"]').hidden).toBe(true);
  });

  it("AL/SAT dili kullanmaz", async () => {
    const { kok } = await kur({ ...ornek(), ertesi_gun: ertesi() });
    expect(metin(kok, "ertesi")).not.toMatch(/\b(AL|SAT)\b/);
  });
});


describe("Tahmin ekranı: doğrulanmamış sayılar işaretlenir (denetim #3–#5)", () => {
  const bantli = (guvenilir, neden = "") => ({
    ...ornek(),
    bant: ornek().bant.map((b) => ({ ...b, isabet: guvenilir ? 79.5 : 70.0, ornek: 100, guvenilir, neden })),
  });

  it("bant geçmişte tuttuysa isabeti yazar", async () => {
    const { kok } = await kur(bantli(true));
    expect(metin(kok, "aralik-guven")).toContain("100 örnekte %80 tuttu");
    expect(kok.querySelector('[data-alan="bant-kart"]').dataset.guven).toBe("yuksek");
  });

  it("bant tutmadıysa da yalnız isabeti yazar, güvenme demez", async () => {
    const { kok } = await kur(bantli(false, "aralık olması gerekenden dar"));
    expect(metin(kok, "aralik-guven")).toContain("100 örnekte %70 tuttu");
    expect(metin(kok, "aralik-guven")).not.toMatch(/güvenme/i);
    expect(kok.querySelector('[data-alan="bant-kart"]').dataset.guven).toBe("dusuk");
  });

  it("eski dosyada doğrulama yoksa not boş kalır", async () => {
    const { kok } = await kur(ornek());
    expect(metin(kok, "aralik-guven")).toBe("");
  });

  it("ertesi gün aralığı tutmadıysa da isabeti yazar, güvenme demez", async () => {
    const e = { tarih: "2026-12-10", alt_yuzde: -2, ust_yuzde: 2, alt: 294, ust: 306,
      isabet: 75, gun_sayisi: 500, guvenilir: false, neden: "aralık olması gerekenden dar" };
    const { kok } = await kur({ ...ornek(), ertesi_gun: e });
    expect(metin(kok, "ertesi-isabet")).toContain("%75 oranında tuttu");
    expect(metin(kok, "ertesi-isabet")).not.toMatch(/güvenme/i);
  });

  const dogrulamali = (guvenilir) => {
    const v = ornek();
    v.sinyal.kisa_dogrulama = {
      ufuk: 10, toplam_ornek: 110,
      "Olumlu görünüm": { ornek: 30, isabet: 53.3, taban: 52.0, guvenilir, p_degeri: 0.5 },
      "Olumsuz görünüm": { ornek: 25, isabet: 50.0, taban: 48.0, guvenilir: false, p_degeri: 0.5 },
    };
    v.sinyal.uzun_dogrulama = { guvenilir: false, neden: "Uzun vade geçmişte test edilmedi." };
    return v;
  };

  it("kısa vade görünümünün geçmiş başarısını yazar, güvenme demez", async () => {
    const { kok } = await kur(dogrulamali(false));
    const m = metin(kok, "kisa-dogrulama");
    expect(m).toContain("30 kez");
    expect(m).toContain("%53");
    expect(m).toContain("%52");
    expect(m).not.toMatch(/güvenme/i);
  });

  it("kısa vade görünümü geçmişte tuttuysa güvenilir yazar", async () => {
    const { kok } = await kur(dogrulamali(true));
    expect(metin(kok, "kisa-dogrulama")).not.toContain("güvenme");
    expect(kok.querySelector('[data-alan="kisa"]').dataset.guven).toBe("yuksek");
  });

  it("uzun vade test edilmediğini söyler", async () => {
    const { kok } = await kur(dogrulamali(false));
    expect(metin(kok, "uzun-dogrulama")).toContain("test edilmedi");
    expect(kok.querySelector('[data-alan="uzun"]').dataset.guven).toBe("dusuk");
  });

  it("çoklu test düzeltmesini açıklar", async () => {
    const v = { ...ornek(), coklu_test: { test_sayisi: 20, esik: 0.0025, not: "20 anlamlılık testi yapıldı" } };
    const { kok } = await kur(v);
    expect(metin(kok, "coklu-test")).toContain("20 anlamlılık testi");
  });
});

describe("Tahmin ekranı: eski biçimli dosya (denetim #28)", () => {
  it("alan eksikse İngilizce hata yerine Türkçe açıklama", async () => {
    const { kok } = await kur({ sembol: "THYAO", tarih: "2026-12-09" });
    expect(metin(kok, "mesaj")).toContain("eski ya da eksik");
  });

  it("seçilen gün bantta yoksa bunu söyler", async () => {
    const v = ornek();
    v.bant = v.bant.slice(0, 5);
    const { kok } = await kur(v);
    expect(metin(kok, "aralik")).toContain("10 gün için aralık yok");
  });
});

describe("Tahmin ekranı: beklenen değişim", () => {
  const gun = (ufuk, yuzde, guvenilir) => ({
    ufuk, tarih: ufuk === 1 ? "2026-12-10" : "2026-12-16", yuzde, alt_yuzde: yuzde - 3, ust_yuzde: yuzde + 3,
    alt: 290, ust: 310, yon_dogrulugu: 50.4, taban: 51, mae: 1.4, mae_referans: 1.4, ornek: 480,
    aralik_isabeti: 80, aralik_ornek: 480, aralik_guvenilir: true, guvenilir,
    etiket: guvenilir ? "Geçmişte tuttu" : "Güvenilmez — yazı-turadan iyi değil", neden: "Son 2 yılda (480 gün) yönü ...",
  });
  const beklenen = (g1 = false) => ({
    model: "Ridge regresyon (14 teknik gösterge)", aciklama: "Beklenen değişim ...",
    gunler: [gun(1, 0.83, g1), gun(5, -1.2, false)],
  });

  it("beklenen % en üstteki sonuç kartında, ayrıntısı Tahmin modelleri bölümünde; güvenilmez etiketi yok", async () => {
    const { kok } = await kur({ ...ornek(), beklenen: beklenen() });
    const kart = kok.querySelector('[data-alan="beklenen"]');
    expect(kart.hidden).toBe(false);
    const satirlar = kart.querySelectorAll(".beklenen-satir");
    expect(satirlar).toHaveLength(2);
    expect(satirlar[0].querySelector(".beklenen-sayi").textContent).toContain("+%0,8");
    expect(satirlar[0].querySelector(".beklenen-sayi").textContent).toContain("bekleniyor");
    expect(satirlar[0].querySelector(".etiket")).toBeNull();
    expect(kart.textContent).not.toMatch(/güvenilmez/i);
    expect(satirlar[1].querySelector(".beklenen-sayi").textContent).toContain("-%1,2");
    expect(satirlar[1].querySelector(".beklenen-sayi").dataset.ton).toBe("dusus");
    // Sayı başlıktan hemen sonraki sonuç kartında da yazar
    const sonuc = kok.querySelector(".baslik").nextElementSibling;
    expect(sonuc.dataset.alan).toBe("sonuc");
    expect(sonuc.textContent).toContain("+%0,8");
    expect(kart.closest('[data-bolum="modeller"]')).not.toBeNull();
  });

  it("eski dosyada beklenen yoksa kartı gizler", async () => {
    const { kok } = await kur();
    expect(kok.querySelector('[data-alan="beklenen"]').hidden).toBe(true);
  });
});

// --- Sıralı liste (Yavuz, 2026-12-10): açılışta tüm hisseler, yükselme ihtimaline göre ---
describe("Tahmin ekranı sıralı liste", () => {
  const ozet = {
    THYAO: { fiyat: 300, degisim_yuzde: 1.2, beklenen: { yuzde: 0.3, yuzde_5: 1.1, ihtimal_1: 51, ihtimal_1_ornek: 40, ihtimal_5: 57, ihtimal_5_ornek: 40 } },
    ASELS: { fiyat: 150, degisim_yuzde: -0.5, beklenen: { yuzde: 0.6, yuzde_5: 2.4, ihtimal_1: 68, ihtimal_1_ornek: 40, ihtimal_5: 66, ihtimal_5_ornek: 40 } },
    GARAN: { fiyat: 120, degisim_yuzde: 0, beklenen: { yuzde: -0.2, yuzde_5: -1.0, ihtimal_1: 40, ihtimal_1_ornek: 40, ihtimal_5: 38, ihtimal_5_ornek: 40 } },
  };

  async function listeKur(ekstra = {}) {
    const kok = document.createElement("section");
    const tahminGetir = vi.fn(async () => ornek());
    const ekran = await tahminEkraniKur(kok, {
      listeGetir: async () => ["ASELS", "GARAN", "THYAO"], tahminGetir, ozetGetir: async () => ozet,
      depo: bellekDepo(), ...ekstra,
    });
    return { kok, ekran, tahminGetir };
  }
  const kartlar = (kok) => [...kok.querySelectorAll(".sira-kart")];

  it("sembol verilmezse detay yerine sıralı kart listesi açılır", async () => {
    const { kok, tahminGetir } = await listeKur();
    expect(kok.querySelector('[data-alan="siralama"]').hidden).toBe(false);
    expect(kok.querySelector('[data-alan="govde"]').hidden).toBe(true);
    expect(tahminGetir).not.toHaveBeenCalled();
    expect(kartlar(kok).map((k) => k.dataset.sembol)).toEqual(["ASELS", "THYAO", "GARAN"]);
  });

  it("süre sınırında yenilenemeyen hisse sonda, tahmin tarihiyle; not sayıyı söyler", async () => {
    const kok = document.createElement("section");
    const o = {
      THYAO: { fiyat: 300, beklenen: { yuzde_5: 1, ihtimal_5: 50, ihtimal_5_ornek: 40, tarih: "2026-12-10" } },
      KUYAS: { fiyat: 10, beklenen: { yuzde_5: 1, ihtimal_5: 70, ihtimal_5_ornek: 40, tarih: "2026-12-08" } },
    };
    await tahminEkraniKur(kok, { listeGetir: async () => [], tahminGetir: vi.fn(), ozetGetir: async () => o,
      depo: bellekDepo() });
    const k = kartlar(kok);
    expect(k.map((x) => x.dataset.sembol)).toEqual(["THYAO", "KUYAS"]);
    expect(k[0].querySelector('[data-alan="sira-eski"]')).toBeNull();
    expect(k[1].querySelector('[data-alan="sira-eski"]').textContent).toContain("tahmini");
    expect(kok.querySelector('[data-alan="sira-not"]').textContent).toContain("1 hissenin tahmini");
  });

  it("seans içi tahminler listede seans bitmeden alınan veriyle diye belirtilir", async () => {
    const kok = document.createElement("section");
    const o = {
      THYAO: { fiyat: 300, beklenen: { yuzde_5: 1, ihtimal_5: 60, ihtimal_5_ornek: 40, tarih: "2026-12-15",
        seans_ici: "2026-12-15T15:30:05+03:00" } },
    };
    await tahminEkraniKur(kok, { listeGetir: async () => [], tahminGetir: vi.fn(), ozetGetir: async () => o,
      depo: bellekDepo() });
    const not = kok.querySelector('[data-alan="sira-seans-ici"]');
    expect(not.hidden).toBe(false);
    expect(not.textContent).toContain("15.30");
    expect(not.textContent).toContain("seans bitmeden");
  });

  it("kartta yükselme ihtimali yüzdesi ve etiketi yazar", async () => {
    const { kok } = await listeKur();
    const [ilk, , son] = kartlar(kok);
    expect(ilk.textContent).toContain("%66");
    expect(ilk.textContent).toContain("Yükselecek");
    expect(ilk.textContent).toContain("Aselsan");
    expect(kartlar(kok)[1].textContent).toContain("Büyük ihtimalle yükselecek");
    expect(son.textContent).toContain("Düşecek");
    expect(ilk.getAttribute("href")).toBe("#/tahmin/ASELS");
    expect(kok.textContent).not.toMatch(/güvenilmez|güvenme/i);
  });

  it("Yarın seçilince 1 günlük ihtimale göre yeniden sıralar ve seçimi hatırlar", async () => {
    const depo = bellekDepo();
    const { kok } = await listeKur({ depo });
    kok.querySelector('[data-sira-ufuk="1"]').click();
    expect(kartlar(kok)[0].dataset.sembol).toBe("ASELS");
    expect(kartlar(kok)[0].textContent).toContain("%68");
    expect(depo.oku("tahmin-sira-ufku")).toBe("1");
    const ikinci = await listeKur({ depo });
    expect(ikinci.kok.querySelector('[data-sira-ufuk="1"]').getAttribute("aria-pressed")).toBe("true");
  });

  it("piyasadan iyi gidecekler seçilince ona göre sıralar; yoksa seçenek gizli", async () => {
    const yok = await listeKur();
    expect(yok.kok.querySelector('[data-alan="sira-olcut"]').hidden).toBe(true);
    const o = {
      THYAO: { fiyat: 300, beklenen: { ihtimal_1: 51, ihtimal_5: 57, goreli_5: 54.2, goreli_sira_5: 2 } },
      ASELS: { fiyat: 150, beklenen: { ihtimal_1: 68, ihtimal_5: 66, goreli_5: 49.0, goreli_sira_5: 3 } },
      GARAN: { fiyat: 120, beklenen: { ihtimal_1: 40, ihtimal_5: 38, goreli_5: 61.7, goreli_sira_5: 1 } },
    };
    const depo = bellekDepo();
    const { kok } = await listeKur({ ozetGetir: async () => o, depo });
    expect(kok.querySelector('[data-alan="sira-olcut"]').hidden).toBe(false);
    kok.querySelector('[data-sira-olcut="goreli"]').click();
    expect(kartlar(kok).map((k) => k.dataset.sembol)).toEqual(["GARAN", "THYAO", "ASELS"]);
    expect(kartlar(kok)[0].textContent).toContain("%62");
    expect(kartlar(kok)[0].textContent).toContain("Piyasadan iyi gidebilir");
    expect(kok.querySelector('[data-alan="sira-not"]').textContent).toContain("açılışta");
    expect(depo.oku("tahmin-sira-olcut")).toBe("goreli");
    expect(kok.textContent).not.toMatch(/\bAL\b|\bSAT\b/);
  });

  it("karta basınca (adres yönlendirmesi yoksa) detaylı tahmini açar", async () => {
    const { kok, tahminGetir } = await listeKur();
    kartlar(kok)[0].click();
    await vi.waitFor(() => expect(tahminGetir).toHaveBeenCalledWith("ASELS"));
    await vi.waitFor(() => expect(kok.querySelector('[data-alan="govde"]').hidden).toBe(false));
    expect(kok.querySelector('[data-alan="siralama"]').hidden).toBe(true);
    expect(kok.querySelector('a.geri').getAttribute("href")).toBe("#/tahmin");
  });

  it("detayın sonuç kartında piyasadan iyi gitme ihtimali ve sırası", async () => {
    const o = { THYAO: { fiyat: 300, beklenen: { ihtimal_5: 57, goreli_5: 61.4, goreli_sira_5: 3 } } };
    const { kok } = await listeKur({ ozetGetir: async () => o });
    kartlar(kok)[0].click();
    await vi.waitFor(() => expect(kok.querySelector('[data-alan="govde"]').hidden).toBe(false));
    const sonuc = kok.querySelector('[data-alan="sonuc-ufuklar"]').textContent;
    expect(sonuc).toContain("Piyasadan iyi gitme %61");
    expect(sonuc).toContain("3. sırada");
  });

  it("adres yönlendirmesi varsa aramadan seçilen hisse adrese gider", async () => {
    const adresGit = vi.fn();
    const { kok } = await listeKur({ adresGit });
    const kutu = kok.querySelector("#tahmin-hisse");
    kutu.value = "GARAN";
    kutu.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter" }));
    expect(adresGit).toHaveBeenCalledWith("#/tahmin/GARAN");
  });

  it("detaydan listeye dönülebilir", async () => {
    const { kok, ekran } = await listeKur({ sembol: "THYAO" });
    expect(kok.querySelector('[data-alan="siralama"]').hidden).toBe(true);
    await ekran.listeGoster();
    expect(kok.querySelector('[data-alan="siralama"]').hidden).toBe(false);
    expect(kok.querySelector('[data-alan="govde"]').hidden).toBe(true);
  });

  it("ihtimal hesaplanmamışsa bunu söyler", async () => {
    const { kok } = await listeKur({ ozetGetir: async () => ({ THYAO: { fiyat: 1 } }) });
    expect(kok.querySelector('[data-alan="sira-mesaj"]').textContent).toContain("henüz");
    expect(kartlar(kok)).toHaveLength(0);
  });
});

describe("Tahmin detayı: derli toplu düzen", () => {
  const beklenen = () => ({
    model: "Ridge", aciklama: "açıklama",
    gunler: [1, 5].map((ufuk) => ({
      ufuk, tarih: "2026-12-10", yuzde: ufuk === 1 ? 0.8 : -1.2, alt_yuzde: -2, ust_yuzde: 3,
      alt: 294, ust: 309, aralik_isabeti: 81, aralik_ornek: 250, yon_dogrulugu: 52, mae: 1.4, neden: "n",
    })),
  });
  const tam = () => {
    const v = ornek();
    v.yon.gerceklesen = 66.5;
    v.yon.gerceklesen_ornek = 40;
    v.ertesi_gun = {
      tarih: "2026-12-10", alt_yuzde: -2, ust_yuzde: 2, alt: 294, ust: 306, isabet: 80, gun_sayisi: 250,
      yon: { ufuk: 1, olasilik: 0.48, anlamli: false, olasilik_guvenilir: false, hukum: "GEÇEMEDİ",
        gerceklesen: 47.5, gerceklesen_ornek: 40 },
    };
    v.beklenen = beklenen();
    return v;
  };

  it("en üstte tek bakışta sonuç: Yarın ve 5 iş günü için ihtimal, etiket ve beklenen %", async () => {
    const { kok } = await kur(tam());
    const sonuc = kok.querySelector('[data-alan="sonuc"]');
    expect(sonuc.hidden).toBe(false);
    const govde = kok.querySelector('[data-alan="govde"]');
    const kartlar = [...govde.querySelectorAll(".kart")];
    expect(kartlar[0]).toBe(sonuc);
    const sutunlar = sonuc.querySelectorAll(".sonuc-ufuk");
    expect(sutunlar).toHaveLength(2);
    expect(sutunlar[0].textContent).toContain("Yarın");
    expect(sutunlar[0].textContent).toContain("%48");
    expect(sutunlar[0].textContent).toContain("Sabit kalacak");
    expect(sutunlar[0].textContent).toContain("+%0,8");
    expect(sutunlar[1].textContent).toContain("5 iş günü");
    expect(sutunlar[1].textContent).toContain("%67");
    expect(sutunlar[1].textContent).toContain("Yükselecek");
    expect(sutunlar[1].querySelector(".sonuc-etiket").dataset.ton).toBe("yukselis");
    expect(sutunlar[1].textContent).toContain("-%1,2");
  });

  it("ihtimal ve beklenen yoksa sonuç kartı gizlenir", async () => {
    const { kok } = await kur(ornek());
    expect(kok.querySelector('[data-alan="sonuc"]').hidden).toBe(true);
  });

  it("kısa ve uzun vade sonucun hemen altında, gerekçeler katlanmış bölümde", async () => {
    const { kok } = await kur(tam());
    const vadeler = kok.querySelector('[data-alan="vadeler"]');
    expect(vadeler.textContent).toContain("Kısa vade");
    expect(vadeler.textContent).toContain("Olumlu görünüm");
    expect(vadeler.textContent).toContain("Uzun vade");
    const gosterge = kok.querySelector('[data-bolum="gostergeler"]');
    expect(gosterge.tagName).toBe("DETAILS");
    expect(gosterge.open).toBe(false);
    expect(gosterge.querySelector('[data-alan="kisa-gerekceler"]')).not.toBeNull();
    expect(gosterge.querySelector("summary").textContent).toContain("+42");
  });

  it("gerekçeler bölüm bölüm katlanabilir, her başlıkta kısa özet var", async () => {
    const { kok } = await kur(tam());
    const bolumler = [...kok.querySelectorAll('[data-alan="bolumler"] > details.bolum')]
      .map((d) => d.dataset.bolum);
    expect(bolumler).toEqual(
      ["analiz", "gostergeler", "temel", "fiyat-araligi", "modeller", "mum", "haberler", "gecmis-basari"]);
    for (const d of kok.querySelectorAll("details.bolum")) {
      expect(d.querySelector("summary .bolum-ozet")).not.toBeNull();
    }
    expect(kok.querySelector('[data-bolum="mum"] summary').textContent).toContain("Çekiç");
    expect(kok.querySelector('[data-bolum="fiyat-araligi"] summary').textContent).toContain("10 iş günü");
    expect(kok.querySelector('[data-bolum="gecmis-basari"] summary').textContent).toContain("2 model");
  });

  it("fiyat aralığında gün seçilince başlıktaki özet de değişir", async () => {
    const { kok } = await kur(tam());
    kok.querySelector('[data-gun="20"]').click();
    expect(kok.querySelector('[data-bolum="fiyat-araligi"] summary').textContent).toContain("20 iş günü");
  });

  it("haber yoksa haber bölümü gizli; gelince başlıkta sayısı yazar", async () => {
    const { kok } = await kur(tam());
    expect(kok.querySelector('[data-bolum="haberler"]').hidden).toBe(true);
    const ile = await kur(tam(), {
      gelismeGetir: async () => ({ gun: 30, onemli: [{ baslik: "Yeni sözleşme", ton: "olumlu", zaman: "2026-12-09" }],
        diger: [], dogrulama: {}, kaynak: "Google Haberler" }),
    });
    await vi.waitFor(() => expect(ile.kok.querySelector('[data-bolum="haberler"]').hidden).toBe(false));
    expect(ile.kok.querySelector('[data-bolum="haberler"] summary').textContent).toContain("1 önemli haber");
  });
});
