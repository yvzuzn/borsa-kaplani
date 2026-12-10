import "fake-indexeddb/auto";
import { describe, expect, it, vi } from "vitest";
import { portfoyEkraniKur } from "../src/ekranlar/portfoy.js";
import { portfoyDeposu } from "../src/portfoy_deposu.js";
import { alarmDeposu } from "../src/alarm.js";

const OZETLER = {
  THYAO: { tarih: "2026-12-09", fiyat: 301.5, degisim_yuzde: 1, rsi: 50, rsi_sinyal: "nötr" },
  ASELS: { tarih: "2026-12-09", fiyat: 70, degisim_yuzde: 1, rsi: 50, rsi_sinyal: "nötr" },
};
let n = 0;

const OLCUM = {
  ozet: { tek_hisse_medyan: -29.8, bes_hisse_ayni_sektor: -20.4, bes_hisse_farkli_sektor: -19.5, piyasa_sepeti: -12.5 },
  donem: ["2014-01-01", "2026-12-10"],
  hisseler: { THYAO: { sektor: "Sanayi", kotu60: -28.4 }, ASELS: { sektor: "Sanayi", kotu60: -24.1 } },
  sektorler: { Sanayi: { adet: 80, kotu60: -21.5 } },
};
const bellekDepo = () => {
  const m = new Map();
  return { oku: (k) => m.get(k) ?? null, yaz: (k, v) => m.set(k, v) };
};

async function kur({ ozetler = OZETLER, depo: verilenDepo, bugun = "2026-12-09", ayarDepo = bellekDepo(),
  alarmlar = alarmDeposu(bellekDepo()), tur } = {}) {
  document.body.innerHTML = '<div id="k"></div>';
  const kok = document.getElementById("k");
  const depo = verilenDepo ?? portfoyDeposu({ ad: `ekran-${++n}`, bugun: () => bugun });
  const hisseAc = vi.fn();
  const ekran = await portfoyEkraniKur(kok, {
    depo, ozetGetir: async () => ozetler, listeGetir: async () => ["ASELS", "THYAO"], hisseAc, bugun: () => bugun,
    ayarDepo, olcum: OLCUM, alarmlar, tur,
  });
  return { kok, depo, hisseAc, ekran, ayarDepo, alarmlar };
}

async function islemGir(kok, { tur = "alis", sembol, adet, fiyat, tarih = "2026-11-01", komisyon = "" }) {
  kok.querySelector("[name=komisyon]").value = komisyon;
  kok.querySelector(`input[name=tur][value=${tur}]`).checked = true;
  kok.querySelector("[name=sembol]").value = sembol;
  kok.querySelector("[name=adet]").value = adet;
  kok.querySelector("[name=fiyat]").value = fiyat;
  kok.querySelector("[name=tarih]").value = tarih;
  kok.querySelector("form").dispatchEvent(new Event("submit", { cancelable: true }));
  await vi.waitFor(() => expect(kok.querySelector("[data-alan=form-mesaj]").textContent).not.toBe(""));
}

const metin = (kok, alan) => kok.querySelector(`[data-alan="${alan}"]`).textContent.trim();
const hisseSatirlari = (kok) => [...kok.querySelectorAll("[data-alan=hisseler] tbody tr")];

describe("portföy ekranı", () => {
  it("boşken ne yapılacağını söyler, tarih bugünle dolu gelir", async () => {
    const { kok } = await kur();
    expect(kok.textContent).toContain("Portföyün boş");
    expect(kok.querySelector("[name=tarih]").value).toBe("2026-12-09");
  });

  it("alış girilince hisse listede, toplam ve K/Z görünür", async () => {
    const { kok } = await kur();
    await islemGir(kok, { sembol: "thyao", adet: "10", fiyat: "280" });
    expect(metin(kok, "form-mesaj")).toBe("Alış kaydedildi.");
    const [satir] = hisseSatirlari(kok);
    expect(satir.dataset.sembol).toBe("THYAO");
    expect(satir.textContent).toContain("10 adet");
    expect(satir.textContent).toContain("ort. 280,00");
    expect(metin(kok, "toplam-deger")).toBe("3.015,00 TL");
    expect(metin(kok, "toplam-kz")).toBe("+215,00 TL (+%7,7)");
    expect(kok.querySelector("[data-alan=toplam-kz]").dataset.ton).toBe("yukselis");
  });

  it("adet 0 girilince hata verir, kayıt eklenmez", async () => {
    const { kok, depo } = await kur();
    await islemGir(kok, { sembol: "thyao", adet: "0", fiyat: "280" });
    expect(metin(kok, "form-mesaj")).toBe("Adet 0'dan büyük tam sayı olmalı.");
    expect(await depo.listele()).toEqual([]);
  });

  it("farklı fiyattan alım ve kısmi satış ortalama maliyetle hesaplanır", async () => {
    const { kok } = await kur();
    await islemGir(kok, { sembol: "THYAO", adet: "100", fiyat: "280" });
    await islemGir(kok, { sembol: "THYAO", adet: "100", fiyat: "300" });
    await islemGir(kok, { tur: "satis", sembol: "THYAO", adet: "50", fiyat: "310", tarih: "2026-11-20" });
    expect(metin(kok, "form-mesaj")).toBe("Satış kaydedildi.");
    const [satir] = hisseSatirlari(kok);
    expect(satir.textContent).toContain("150 adet");
    expect(satir.textContent).toContain("ort. 290,00");
    expect(satir.textContent).toContain("+1.725,00");
    expect(metin(kok, "gerceklesen")).toBe("+1.000,00 TL");
  });

  it("eldekinden fazla satışta mesaj verir", async () => {
    const { kok } = await kur();
    await islemGir(kok, { sembol: "THYAO", adet: "10", fiyat: "280" });
    await islemGir(kok, { tur: "satis", sembol: "THYAO", adet: "20", fiyat: "300" });
    expect(metin(kok, "form-mesaj")).toContain("elde 10 adet var");
  });

  it("dağılım grafiği hisseleri büyükten küçüğe yüzdeleriyle gösterir", async () => {
    const { kok } = await kur();
    await islemGir(kok, { sembol: "ASELS", adet: "10", fiyat: "60" });   // 700 TL
    await islemGir(kok, { sembol: "THYAO", adet: "10", fiyat: "280" });  // 3015 TL
    const cubuklar = [...kok.querySelectorAll("[data-alan=dagilim] li")];
    expect(cubuklar.map((li) => li.dataset.sembol)).toEqual(["THYAO", "ASELS"]);
    expect(cubuklar[0].textContent).toContain("%81,2");
    expect(cubuklar[1].textContent).toContain("%18,8");
    expect(cubuklar[0].querySelector(".cubuk span").style.width).toBe("100%");
  });

  it("hisse satırına dokununca grafik açılır", async () => {
    const { kok, hisseAc } = await kur();
    await islemGir(kok, { sembol: "THYAO", adet: "10", fiyat: "280" });
    hisseSatirlari(kok)[0].querySelector("td").click();
    expect(hisseAc).toHaveBeenCalledWith("THYAO");
  });

  it("işlem geçmişinden kayıt silinir", async () => {
    const { kok, depo } = await kur();
    await islemGir(kok, { sembol: "THYAO", adet: "10", fiyat: "280" });
    kok.querySelector("[data-sil]").click();
    await vi.waitFor(async () => expect(await depo.listele()).toEqual([]));
    await vi.waitFor(() => expect(hisseSatirlari(kok)).toHaveLength(0));
  });
});


describe("portföy ekranı: denetim düzeltmeleri", () => {
  it("fiyat tarihini toplamın altında gösterir (#6)", async () => {
    const { kok } = await kur();
    await islemGir(kok, { sembol: "thyao", adet: "10", fiyat: "280" });
    expect(metin(kok, "fiyat-tarihi")).toContain("9 Ara 2026 kapanış fiyatlarıyla");
  });

  it("bir hissenin fiyatı eskiyse satırda ve toplamda uyarır (#6)", async () => {
    const { kok } = await kur({ ozetler: { ...OZETLER, ASELS: { ...OZETLER.ASELS, tarih: "2026-12-04" } } });
    await islemGir(kok, { sembol: "thyao", adet: "10", fiyat: "280" });
    await islemGir(kok, { sembol: "asels", adet: "10", fiyat: "60" });
    const satir = hisseSatirlari(kok).find((s) => s.dataset.sembol === "ASELS");
    expect(satir.textContent).toContain("4 Ara 2026 fiyatı");
    expect(metin(kok, "fiyat-tarihi")).toContain("ASELS");
  });

  it("veriler günlerdir güncellenmediyse uyarır (#6)", async () => {
    const { kok } = await kur({ bugun: "2026-12-20" });
    await islemGir(kok, { sembol: "thyao", adet: "10", fiyat: "280", tarih: "2026-12-01" });
    expect(metin(kok, "fiyat-tarihi")).toContain("11 gündür güncellenmedi");
  });

  it("fiyat verisi hiç yoksa 0 TL yerine hata gösterir (#8)", async () => {
    const { kok } = await kur({ ozetler: {} });
    await islemGir(kok, { sembol: "thyao", adet: "10", fiyat: "280" });
    expect(metin(kok, "toplam-deger")).toBe("–");
    expect(metin(kok, "fiyatsiz")).toContain("Fiyat verisi alınamadı");
  });

  it("komisyon girilirse K/Z'ye yansır (#11)", async () => {
    const { kok } = await kur();
    await islemGir(kok, { sembol: "thyao", adet: "10", fiyat: "280", komisyon: "15" });
    expect(metin(kok, "toplam-kz")).toBe("+200,00 TL (+%7,1)");
  });

  it("kayıtlar okunamazsa ekranda söyler (#14)", async () => {
    const bozuk = { listele: async () => { throw new Error("Portföy kayıtları okunamıyor."); },
      ekle: async () => {}, sil: async () => {} };
    const { kok } = await kur({ depo: bozuk });
    expect(metin(kok, "form-mesaj")).toContain("Portföy kayıtları okunamıyor");
  });

  it("verilerin yalnız bu telefonda durduğunu ve silinebileceğini söyler (#14)", async () => {
    const { kok } = await kur();
    expect(kok.textContent).toContain("Ana Ekran");
  });
});

describe("kaçış (denetim 28)", () => {
  it("bozuk kayıttaki ve listedeki sembol HTML olarak çalışmaz", async () => {
    const kotu = '<img src=x onerror="alert(1)">';
    const depo = {
      listele: async () => [{ id: 1, tur: "alis", sembol: kotu, adet: 1, fiyat: 10, komisyon: 0, tarih: "2026-11-01" }],
      ekle: async () => {}, sil: async () => {},
    };
    document.body.innerHTML = '<div id="k"></div>';
    const kok = document.getElementById("k");
    await portfoyEkraniKur(kok, {
      depo, ozetGetir: async () => ({}), listeGetir: async () => [kotu], hisseAc: vi.fn(), bugun: () => "2026-12-09",
    });
    await vi.waitFor(() => expect(kok.textContent).toContain("<img"));
    expect(kok.querySelector("img")).toBeNull();
  });
});

describe("portföy yedeği (denetim 2 #13)", () => {
  it("yedek dosyası paylaşılır (iPhone: Dosyalar'a kaydet)", async () => {
    const { kok } = await kur();
    await islemGir(kok, { sembol: "thyao", adet: "10", fiyat: "280" });
    const paylas = vi.fn(async () => {});
    globalThis.navigator.canShare = () => true;
    globalThis.navigator.share = paylas;
    kok.querySelector("[data-alan=yedek-indir]").click();
    await vi.waitFor(() => expect(paylas).toHaveBeenCalled());
    const [dosya] = paylas.mock.calls[0][0].files;
    expect(dosya.name).toBe("borsa-kaplani-portfoy-2026-12-09.json");
    expect(JSON.parse(await dosya.text()).islemler).toHaveLength(1);
    delete globalThis.navigator.canShare;
    delete globalThis.navigator.share;
  });

  it("yedek seçilince önce onay ister, onaydan sonra yükler", async () => {
    const kaynak = await kur();
    await islemGir(kaynak.kok, { sembol: "thyao", adet: "10", fiyat: "280" });
    const yedek = await kaynak.depo.disaAktar();

    const { kok, depo } = await kur();
    await islemGir(kok, { sembol: "asels", adet: "3", fiyat: "70" });
    const girdi = kok.querySelector("[data-alan=yedek-dosya]");
    Object.defineProperty(girdi, "files", { value: [new File([yedek], "y.json")] });
    girdi.dispatchEvent(new Event("change"));
    await vi.waitFor(() => expect(kok.querySelector("[data-alan=yedek-onay]").hidden).toBe(false));
    expect(metin(kok, "yedek-mesaj")).toContain("1 işlem");
    expect(metin(kok, "yedek-mesaj")).toContain("mevcut 1 işlem silinir");
    expect((await depo.listele())[0].sembol).toBe("ASELS"); // onaysız değişmez

    kok.querySelector("[data-alan=yedek-onay]").click();
    await vi.waitFor(() => expect(metin(kok, "yedek-mesaj")).toContain("yüklendi"));
    expect((await depo.listele()).map((k) => k.sembol)).toEqual(["THYAO"]);
    expect(hisseSatirlari(kok).map((s) => s.dataset.sembol)).toEqual(["THYAO"]);
  });

  it("bozuk yedekte hatayı gösterir, onay düğmesi çıkmaz", async () => {
    const { kok } = await kur();
    const girdi = kok.querySelector("[data-alan=yedek-dosya]");
    Object.defineProperty(girdi, "files", { value: [new File(["{bozuk"], "y.json")] });
    girdi.dispatchEvent(new Event("change"));
    await vi.waitFor(() => expect(metin(kok, "yedek-mesaj")).toContain("okunamadı"));
    expect(kok.querySelector("[data-alan=yedek-onay]").hidden).toBe(true);
  });
});

describe("fiyatı otomatik doldurma ve anlık tutar", () => {
  const yaz = (kok, ad, deger) => {
    const g = kok.querySelector(`[name=${ad}]`);
    g.value = deger;
    g.dispatchEvent(new Event("input", { bubbles: true }));
  };

  it("hisse seçilince fiyat son kapanışla dolar ve hangi günün fiyatı olduğu yazar", async () => {
    const { kok } = await kur();
    yaz(kok, "sembol", "thyao");
    expect(kok.querySelector("[name=fiyat]").value).toBe("301,50");
    expect(metin(kok, "fiyat-notu")).toBe("9 Ara 2026 kapanışı dolduruldu; alış fiyatın farklıysa değiştir.");
  });

  it(".IS sonekli yazımda da fiyatı bulur", async () => {
    const { kok } = await kur();
    yaz(kok, "sembol", "ASELS.IS");
    expect(kok.querySelector("[name=fiyat]").value).toBe("70,00");
  });

  it("adet girilince tutar anında hesaplanır, komisyon alışta eklenir", async () => {
    const { kok } = await kur();
    yaz(kok, "sembol", "THYAO");
    yaz(kok, "adet", "10");
    expect(metin(kok, "tutar")).toBe("Tutar: 3.015,00 TL");
    yaz(kok, "komisyon", "12,40");
    expect(metin(kok, "tutar")).toBe("Tutar: 3.015,00 TL · komisyonla 3.027,40 TL");
  });

  it("satışta komisyon eline geçenden düşülür", async () => {
    const { kok } = await kur();
    kok.querySelector("input[name=tur][value=satis]").checked = true;
    kok.querySelector("input[name=tur][value=satis]").dispatchEvent(new Event("change", { bubbles: true }));
    yaz(kok, "sembol", "THYAO");
    yaz(kok, "adet", "10");
    yaz(kok, "komisyon", "15");
    expect(metin(kok, "tutar")).toBe("Tutar: 3.015,00 TL · komisyon sonrası 3.000,00 TL");
  });

  it("elle yazılan fiyat sembol değişince ezilmez, tutar elle fiyatla hesaplanır", async () => {
    const { kok } = await kur();
    yaz(kok, "fiyat", "280");
    yaz(kok, "sembol", "THYAO");
    expect(kok.querySelector("[name=fiyat]").value).toBe("280");
    yaz(kok, "adet", "1.000");
    expect(metin(kok, "tutar")).toBe("Tutar: 280.000,00 TL");
  });

  it("otomatik dolan fiyat başka hisse seçilince o hissenin fiyatıyla değişir", async () => {
    const { kok } = await kur();
    yaz(kok, "sembol", "THYAO");
    yaz(kok, "sembol", "ASELS");
    expect(kok.querySelector("[name=fiyat]").value).toBe("70,00");
  });

  it("fiyatı bilinmeyen hissede alan boş kalır, eksik bilgide tutar gösterilmez", async () => {
    const { kok } = await kur();
    yaz(kok, "sembol", "XYZ");
    expect(kok.querySelector("[name=fiyat]").value).toBe("");
    expect(metin(kok, "fiyat-notu")).toBe("");
    yaz(kok, "adet", "10");
    expect(metin(kok, "tutar")).toBe("");
  });

  it("kayıttan sonra tutar ve not temizlenir, kaydedilen fiyat doldurulan fiyattır", async () => {
    const { kok, depo } = await kur();
    yaz(kok, "sembol", "THYAO");
    yaz(kok, "adet", "10");
    kok.querySelector("form").dispatchEvent(new Event("submit", { cancelable: true }));
    await vi.waitFor(() => expect(metin(kok, "form-mesaj")).toBe("Alış kaydedildi."));
    expect((await depo.listele())[0].fiyat).toBe(301.5);
    expect(metin(kok, "tutar")).toBe("");
    expect(metin(kok, "fiyat-notu")).toBe("");
  });
});

describe("hisse alanında isimle öneri", () => {
  const yaz = (kok, ad, deger) => {
    const g = kok.querySelector(`[name=${ad}]`);
    g.value = deger;
    g.dispatchEvent(new Event("input", { bubbles: true }));
  };
  const oneriler = (kok) => [...kok.querySelectorAll("[data-alan=sembol-oneriler] [data-oneri]")];

  it("şirket adı yazınca kod ve adıyla öneri çıkar", async () => {
    const { kok } = await kur();
    expect(kok.querySelector("[data-alan=sembol-oneriler]").hidden).toBe(true);
    yaz(kok, "sembol", "türk hava");
    const [oneri] = oneriler(kok);
    expect(oneriler(kok)).toHaveLength(1);
    expect(oneri.dataset.oneri).toBe("THYAO");
    expect(oneri.textContent).toContain("Türk Hava Yolları");
    expect(kok.querySelector("[data-alan=sembol-oneriler]").hidden).toBe(false);
  });

  it("öneriye dokununca kod yazılır, liste kapanır, fiyat dolar", async () => {
    const { kok } = await kur();
    yaz(kok, "sembol", "aselsan");
    oneriler(kok)[0].click();
    expect(kok.querySelector("[name=sembol]").value).toBe("ASELS");
    expect(kok.querySelector("[data-alan=sembol-oneriler]").hidden).toBe(true);
    expect(kok.querySelector("[name=fiyat]").value).toBe("70,00");
  });

  it("toplanan hisselerin dışını önermez, eşleşme yoksa liste gizli", async () => {
    const { kok } = await kur();
    yaz(kok, "sembol", "akbank");
    expect(oneriler(kok)).toHaveLength(0);
    expect(kok.querySelector("[data-alan=sembol-oneriler]").hidden).toBe(true);
  });

  it("tam kod yazılınca liste kapanır", async () => {
    const { kok } = await kur();
    yaz(kok, "sembol", "THYAO");
    expect(kok.querySelector("[data-alan=sembol-oneriler]").hidden).toBe(true);
  });
});

describe("portföy ekranı: anlık fiyat", () => {
  const CANLI = {
    THYAO: { ...OZETLER.THYAO, tarih: "2026-12-10", fiyat: 315.5, canli_zaman: 1796903160 },
    ASELS: { ...OZETLER.ASELS, tarih: "2026-12-10", canli_zaman: 1796903160 - 60 },
  };

  it("değer anlık fiyatla hesaplanır ve son işlem saati yazılır", async () => {
    const { kok } = await kur({ ozetler: CANLI, bugun: "2026-12-10" });
    await islemGir(kok, { sembol: "thyao", adet: "10", fiyat: "280" });
    expect(metin(kok, "fiyat-tarihi")).toContain("Anlık fiyatlarla, son işlem 10 Ara 2026, 14:46 (~15 dk gecikmeli).");
    expect(metin(kok, "fiyat-tarihi")).not.toContain("kapanış");
  });

  it("formda anlık fiyat dolduruldu der", async () => {
    const { kok } = await kur({ ozetler: CANLI, bugun: "2026-12-10" });
    const g = kok.querySelector("[name=sembol]");
    g.value = "thyao";
    g.dispatchEvent(new Event("input", { bubbles: true }));
    expect(kok.querySelector("[name=fiyat]").value).toBe("315,50");
    expect(metin(kok, "fiyat-notu")).toBe("Anlık fiyat (14:46) dolduruldu; alış fiyatın farklıysa değiştir.");
  });

  it("üstte Benim / Deneme / Model seçimi var, gerçek portföy işaretli", async () => {
    const { kok } = await kur();
    expect(kok.querySelector(".portfoy-secici [aria-current=page]").textContent).toBe("Benim");
    expect(kok.querySelector(".ekran-adi").textContent).toBe("Portföy");
  });

  it("deneme portföyü: başlık ve açıklama farklı, yedek adı ayrı", async () => {
    const { kok } = await kur({ tur: "deneme" });
    expect(kok.querySelector(".portfoy-secici [aria-current=page]").textContent).toBe("Deneme");
    expect(kok.querySelector(".ekran-adi").textContent).toBe("Deneme portföyü");
    expect(kok.textContent).toContain("Gerçek para yok");
    expect(kok.textContent).toContain("Deneme portföyün boş");
  });
});

describe("portföy karnesi", () => {
  it("kıyas verisi varsa işlemlerden sonra karne bölümü BIST 100 ile kıyaslar", async () => {
    document.body.innerHTML = '<div id="k"></div>';
    const kok = document.getElementById("k");
    const depo = portfoyDeposu({ ad: `karne-${++n}`, bugun: () => "2026-12-09" });
    await depo.ekle({ tur: "alis", sembol: "THYAO", adet: "10", fiyat: "300", tarih: "2026-11-02" });
    const kiyas = { zaman: "2026-12-09T18:45:00+03:00", seriler: {
      XU100: { ad: "BIST 100", aylik: false, noktalar: [["2026-11-02", 10000], ["2026-12-09", 11000]] } } };
    await portfoyEkraniKur(kok, {
      depo, ozetGetir: async () => OZETLER, listeGetir: async () => ["THYAO"], hisseAc: vi.fn(),
      bugun: () => "2026-12-09", kiyasGetir: async () => kiyas, hisseGetir: vi.fn(),
    });
    const bolum = kok.querySelector('[data-alan="karne-bolum"]');
    await vi.waitFor(() => expect(bolum.hidden).toBe(false));
    // 3.000 TL → BIST 100'de 3.300 TL; portföy 10 × 301,5 = 3.015 TL
    expect(bolum.querySelector('tr[data-kod="XU100"]').textContent).toContain("3.300,00");
    expect(bolum.querySelector('tr[data-kod="XU100"]').textContent).toContain("285,00 TL geride");
  });

  it("kıyas fonksiyonu verilmezse karne gizli kalır", async () => {
    const { kok } = await kur();
    expect(kok.querySelector('[data-alan="karne-bolum"]').hidden).toBe(true);
  });
});

describe("portföy ekranı: risk araçları", () => {
  const yazAlan = (kok, ad, deger) => {
    const g = kok.querySelector(`[name=${ad}]`);
    g.value = deger;
    g.dispatchEvent(new Event("input", { bubbles: true }));
  };

  it("her hissede zarar-kes fiyatını ve uzaklığını gösterir", async () => {
    const { kok } = await kur();
    await islemGir(kok, { sembol: "thyao", adet: "10", fiyat: "300" });
    const [satir] = hisseSatirlari(kok);
    // 300 × 0,85 = 255; güncel 301,5 → %15,4 uzakta
    expect(satir.textContent).toContain("Zarar-kes 255,00");
    expect(satir.textContent).toContain("%15,4 uzakta");
    expect(satir.dataset.zararKes).toBeUndefined();
    expect(kok.querySelector('[data-tur="zarar-kes"]')).toBeNull();
  });

  it("fiyat zarar-kes seviyesine inince üstte uyarır", async () => {
    const { kok } = await kur();
    await islemGir(kok, { sembol: "thyao", adet: "10", fiyat: "360" });
    expect(kok.querySelector("[data-alan=risk-uyari-bolum]").hidden).toBe(false);
    const u = metin(kok, "risk-uyarilari");
    expect(u).toContain("THYAO zarar-kes seviyesinin altında");
    expect(u).toContain("301,50");
    expect(u).toContain("306,00");
    expect(hisseSatirlari(kok)[0].dataset.zararKes).toBe("tetiklendi");
  });

  it("tek hisseye fazla yüklenmeyi ölçülen kötü dönem düşüşüyle anlatır", async () => {
    const { kok } = await kur();
    await islemGir(kok, { sembol: "thyao", adet: "10", fiyat: "280" });
    const u = metin(kok, "risk-uyarilari");
    expect(u).toContain("THYAO portföyün %100,0'ı");
    expect(u).toContain("-%28,4");
    expect(u).toContain("portföy -%28,4");
  });

  it("sınır altındaki hisseler için uyarmaz", async () => {
    const { kok } = await kur();
    await islemGir(kok, { sembol: "thyao", adet: "10", fiyat: "280" });
    await islemGir(kok, { sembol: "asels", adet: "43", fiyat: "70" });
    yazAlan(kok, "ayar-hisseSiniri", "60");
    kok.querySelector("[name=ayar-hisseSiniri]").dispatchEvent(new Event("change", { bubbles: true }));
    await vi.waitFor(() => expect(kok.querySelector("[data-alan=risk-uyari-bolum]").hidden).toBe(true));
  });

  it("ne kadar almalıyım: sermaye, risk ve zarar-kesle adet hesaplar", async () => {
    const { kok } = await kur();
    yazAlan(kok, "risk-sembol", "asels");
    expect(kok.querySelector("[name=risk-fiyat]").value).toBe("70,00");
    yazAlan(kok, "risk-sermaye", "100.000");
    // 1.000 TL risk / (70 × 0,15 = 10,5) = 95 adet
    const s = metin(kok, "pozisyon-sonuc");
    expect(s).toContain("95 adet");
    expect(s).toContain("6.650,00 TL");
    expect(s).toContain("59,50 TL");
    expect(s).toContain("997,50 TL");
    expect(s).toContain("-%24,1");
  });

  it("sermaye boşken portföy değerini kullanır", async () => {
    const { kok } = await kur();
    await islemGir(kok, { sembol: "thyao", adet: "100", fiyat: "280" });
    expect(kok.querySelector("[name=risk-sermaye]").placeholder).toContain("30.150");
  });

  it("ayar değişince hesap ve uyarılar yenilenir, ayar telefonda kalır", async () => {
    const { kok, ayarDepo } = await kur();
    await islemGir(kok, { sembol: "thyao", adet: "10", fiyat: "300" });
    yazAlan(kok, "ayar-zararKesYuzde", "10");
    kok.querySelector("[name=ayar-zararKesYuzde]").dispatchEvent(new Event("change", { bubbles: true }));
    await vi.waitFor(() => expect(hisseSatirlari(kok)[0].textContent).toContain("Zarar-kes 270,00"));
    expect(JSON.parse(ayarDepo.oku("risk")).zararKesYuzde).toBe(10);
  });

  it("tek dokunuşla eldeki hisselere zarar-kes fiyat alarmı kurar, ikinci kez kurmaz", async () => {
    const { kok, alarmlar } = await kur();
    await islemGir(kok, { sembol: "thyao", adet: "10", fiyat: "300" });
    await islemGir(kok, { sembol: "asels", adet: "10", fiyat: "80" });
    const dugme = kok.querySelector("[data-alan=zarar-kes-alarm]");
    expect(dugme.hidden).toBe(false);
    dugme.click();
    const kurulan = alarmlar.oku().map(({ sembol, olcu, yon, esik }) => ({ sembol, olcu, yon, esik }));
    expect(kurulan).toEqual([
      { sembol: "THYAO", olcu: "fiyat", yon: "altina", esik: 255 },
      { sembol: "ASELS", olcu: "fiyat", yon: "altina", esik: 68 },
    ]);
    expect(metin(kok, "zarar-kes-alarm-mesaj")).toContain("2 hisseye zarar-kes alarmı kuruldu");
    dugme.click();
    expect(alarmlar.oku()).toHaveLength(2);
    expect(metin(kok, "zarar-kes-alarm-mesaj")).toContain("Hepsinde zarar-kes alarmı zaten var");
  });

  it("geçersiz ayar yazılınca eski değer kalır ve neden söylenir", async () => {
    const { kok, ayarDepo } = await kur();
    yazAlan(kok, "ayar-riskYuzde", "50");
    kok.querySelector("[name=ayar-riskYuzde]").dispatchEvent(new Event("change", { bubbles: true }));
    expect(metin(kok, "ayar-mesaj")).toContain("0,1 ile 10");
    expect(ayarDepo.oku("risk")).toBeNull();
  });
});
