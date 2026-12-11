import { describe, expect, it, vi } from "vitest";
import { CEVRIMDISI_METNI, tarayiciDeposu, uygulamaKur } from "../src/uygulama.js";

function sahteKurucular() {
  const k = {};
  for (const e of ["piyasa", "portfoy", "deneme", "model", "izleme", "alarmlar", "hisse", "tahmin", "haberler", "asistan", "performans"]) {
    const ekran = { yenile: vi.fn(), ac: vi.fn(), ciz: vi.fn() };
    k[e] = vi.fn(async (kok) => { kok.textContent = `${e} ekranı`; return ekran; });
    k[e].ekran = ekran;
  }
  return k;
}

function kur(hash = "", ek = {}) {
  document.body.innerHTML = '<div id="u"></div>';
  const kok = document.getElementById("u");
  const konum = { hash };
  const pencere = new EventTarget();
  const kurucular = sahteKurucular();
  const v = { ozetGetir: vi.fn(async () => ({})), piyasaGetir: vi.fn(async () => null), listeGetir: vi.fn(async () => []),
    hisseGetir: vi.fn(), haberGetir: vi.fn(), tahminGetir: vi.fn(), radarGetir: vi.fn(async () => null), karneGetir: vi.fn(async () => null),
    metaGetir: vi.fn(async () => ({ zaman: "2026-12-09T12:16:00+03:00" })) };
  const u = uygulamaKur(kok, {
    depo: { oku: () => null, yaz: () => {} }, kurucular, v, konum, pencere,
    portfoyDeposuOlustur: () => ({}), simdi: () => new Date("2026-12-09T13:00:00+03:00"), ...ek,
  });
  return { kok, konum, pencere, kurucular, u, v };
}

const gorunen = (kok) => [...kok.querySelectorAll("section[id$=-ekrani]")].filter((s) => !s.hidden).map((s) => s.id);

describe("uygulama iskeleti (denetim #23)", () => {
  it("#/performans karne ekranını kurar; Piyasa da karneyi alır", async () => {
    const { kok, kurucular, u, v } = kur("#/performans");
    await u.goster();
    expect(gorunen(kok)).toEqual(["performans-ekrani"]);
    expect(kurucular.performans.mock.calls[0][1].karneGetir).toBe(v.karneGetir);
    const k2 = kur("");
    await k2.u.goster();
    expect(k2.kurucular.piyasa.mock.calls[0][1].karneGetir).toBe(k2.v.karneGetir);
  });

  it("boş adreste Piyasa ekranını kurar ve sekmesini işaretler", async () => {
    const { kok, kurucular, u, v } = kur("");
    await u.goster();
    expect(gorunen(kok)).toEqual(["piyasa-ekrani"]);
    expect(kurucular.piyasa).toHaveBeenCalledTimes(1);
    expect(kurucular.piyasa.mock.calls[0][1].piyasaGetir).toBe(v.piyasaGetir);
    expect(kok.querySelector('[data-sekme="piyasa"]').getAttribute("aria-current")).toBe("page");
    const sekmeler = [...kok.querySelectorAll("[data-sekme]")].map((a) => a.dataset.sekme);
    expect(sekmeler[0]).toBe("piyasa");
  });

  it("her alt sekmede okunaklı ad ve büyük, ekran okuyucudan gizli bir simge vardır", () => {
    const { kok } = kur("");
    const sekmeler = [...kok.querySelectorAll(".sekmeler a")];
    expect(sekmeler.length).toBe(9);
    for (const a of sekmeler) {
      const simge = a.querySelector("svg.sekme-simge");
      expect(simge).not.toBeNull();
      expect(simge.getAttribute("aria-hidden")).toBe("true");
      expect(a.querySelector(".sekme-adi").textContent).toBe(a.textContent);
      expect(a.textContent.length).toBeGreaterThan(0);
    }
  });

  it("sekme çubuğu yana kaydırılır: açılan ekranın sekmesi görünür alana getirilir", async () => {
    const kaydir = vi.fn();
    const eski = HTMLElement.prototype.scrollIntoView;
    HTMLElement.prototype.scrollIntoView = function (s) { kaydir(this.dataset.sekme, s); };
    try {
      const { u } = kur("#/haberler");
      await u.goster();
      expect(kaydir).toHaveBeenCalledWith("haberler", expect.objectContaining({ inline: "center" }));
    } finally {
      HTMLElement.prototype.scrollIntoView = eski;
    }
  });

  it("Haberler sekmesi radar verisini okur ve Tahmin ile Canavar arasındadır", async () => {
    const { kok, kurucular, u, v } = kur("#/haberler");
    await u.goster();
    expect(gorunen(kok)).toEqual(["haberler-ekrani"]);
    expect(kurucular.haberler.mock.calls[0][1].radarGetir).toBe(v.radarGetir);
    const sekmeler = [...kok.querySelectorAll("[data-sekme]")].map((a) => a.dataset.sekme);
    expect(sekmeler.slice(-4)).toEqual(["tahmin", "haberler", "performans", "asistan"]);
    expect(kok.querySelector('[data-sekme="haberler"]').textContent).toBe("Haberler");
  });

  it("Asistan sekmesi soru gönderme ve bağlam hazırlama işlevini verir", async () => {
    const { kok, kurucular, u } = kur("#/asistan");
    await u.goster();
    expect(gorunen(kok)).toEqual(["asistan-ekrani"]);
    expect(kok.querySelector('[data-sekme="asistan"]').textContent).toBe("Canavar");
    const ayar = kurucular.asistan.mock.calls[0][1];
    expect(typeof ayar.sor).toBe("function");
    expect(typeof ayar.baglamHazirla).toBe("function");
  });

  it("Deneme portföyü gerçek portföyden ayrı kayıtla açılır, Portföy sekmesi işaretli kalır", async () => {
    const olustur = vi.fn((ayar) => ({ ad: ayar?.ad ?? "borsa-kaplani" }));
    const { kok, kurucular, u } = kur("#/deneme", { portfoyDeposuOlustur: olustur });
    await u.goster();
    const ayar = kurucular.deneme.mock.calls[0][1];
    expect(ayar.depo.ad).toBe("borsa-kaplani-deneme");
    expect(ayar.tur).toBe("deneme");
    expect(kok.querySelector('[data-sekme="portfoy"]').getAttribute("aria-current")).toBe("page");
  });

  it("Model portföy ekranı sanal portföy verisini okur", async () => {
    const { kok, kurucular, u, v } = kur("#/model");
    v.sanalPortfoyGetir = vi.fn();
    await u.goster();
    expect(kurucular.model).toHaveBeenCalledTimes(1);
    expect(kurucular.model.mock.calls[0][1].sanalPortfoyGetir).toBe(v.sanalPortfoyGetir);
    expect(kok.querySelector('[data-sekme="portfoy"]').getAttribute("aria-current")).toBe("page");
  });

  it("ekrana ikinci gelişte yeniden kurmaz, yeniler", async () => {
    const { konum, kurucular, u } = kur("#/izleme");
    await u.goster();
    konum.hash = "#/portfoy";
    await u.goster();
    konum.hash = "#/izleme";
    await u.goster();
    expect(kurucular.izleme).toHaveBeenCalledTimes(1);
    expect(kurucular.izleme.ekran.yenile).toHaveBeenCalledTimes(1);
  });

  it("art arda iki rota değişiminde ekran iki kez kurulmaz", async () => {
    const { kurucular, u } = kur("#/tahmin/THYAO");
    await Promise.all([u.goster(), u.goster()]);
    expect(kurucular.tahmin).toHaveBeenCalledTimes(1);
  });

  it("tahmin sekmesine sembolsüz dönünce sıralı listeyi gösterir", async () => {
    const { konum, kurucular, u } = kur("#/tahmin/THYAO");
    kurucular.tahmin.ekran.listeGoster = vi.fn();
    await u.goster();
    konum.hash = "#/tahmin";
    await u.goster();
    expect(kurucular.tahmin.ekran.listeGoster).toHaveBeenCalledTimes(1);
    const ayar = kurucular.tahmin.mock.calls[0][1];
    ayar.adresGit("#/tahmin/ASELS");
    expect(konum.hash).toBe("#/tahmin/ASELS");
    expect(typeof ayar.ozetGetir).toBe("function");
  });

  it("hisse ekranında sembol değişince o hisseyi açar", async () => {
    const { konum, kurucular, u } = kur("#/hisse/THYAO");
    await u.goster();
    konum.hash = "#/hisse/ASELS";
    await u.goster();
    expect(kurucular.hisse.ekran.ac).toHaveBeenCalledWith("ASELS");
  });

  it("ekran kurulamazsa hata mesajı gösterir, sonra yeniden dener", async () => {
    const { kok, kurucular, u } = kur("#/izleme");
    kurucular.izleme.mockRejectedValueOnce(new Error("bozuk"));
    await u.goster();
    expect(kok.querySelector('[data-alan="uygulama-hatasi"]').textContent).toContain("bozuk");
    await u.goster();
    expect(kurucular.izleme).toHaveBeenCalledTimes(2);
    expect(kok.querySelector('[data-alan="uygulama-hatasi"]').hidden).toBe(true);
  });

  it("çevrimdışı olayında uyarı gösterir, çevrimiçinde gizler (#16)", () => {
    const { kok, pencere } = kur();
    const alan = kok.querySelector('[data-alan="cevrimdisi"]');
    expect(alan.hidden).toBe(true);
    pencere.dispatchEvent(new CustomEvent("bk-cevrimdisi", { detail: true }));
    expect(alan.hidden).toBe(false);
    expect(alan.textContent).toBe(CEVRIMDISI_METNI);
    pencere.dispatchEvent(new CustomEvent("bk-cevrimdisi", { detail: false }));
    expect(alan.hidden).toBe(true);
  });

  it("hashchange olayında ekran değişir", async () => {
    const { kok, konum, pencere } = kur("");
    konum.hash = "#/alarmlar";
    pencere.dispatchEvent(new Event("hashchange"));
    await vi.waitFor(() => expect(gorunen(kok)).toEqual(["alarmlar-ekrani"]));
  });
});

describe("tarayıcı deposu", () => {
  it("bk. önekiyle yazar ve okur; depolama hata verirse sessiz kalır", () => {
    const m = new Map();
    const d = tarayiciDeposu({ getItem: (k) => m.get(k) ?? null, setItem: (k, v) => m.set(k, v) });
    d.yaz("a", "1");
    expect(m.get("bk.a")).toBe("1");
    expect(d.oku("a")).toBe("1");
    const bozuk = tarayiciDeposu({ getItem: () => { throw new Error("x"); }, setItem: () => { throw new Error("x"); } });
    expect(bozuk.oku("a")).toBeNull();
    expect(() => bozuk.yaz("a", "1")).not.toThrow();
  });
});

describe("PWA dosyaları (denetim #16)", () => {
  it("manifest, ikonlar ve service worker yayın klasöründe, index.html bağlıyor", async () => {
    const { readFileSync, existsSync } = await import("node:fs");
    const { resolve } = await import("node:path");
    const yol = (p) => resolve(process.cwd(), p);
    const html = readFileSync(yol("index.html"), "utf8");
    expect(html).toContain('rel="manifest"');
    expect(html).toContain('rel="apple-touch-icon"');
    const manifest = JSON.parse(readFileSync(yol("public/manifest.webmanifest"), "utf8"));
    expect(manifest.display).toBe("standalone");
    for (const i of manifest.icons) expect(existsSync(yol(`public/${i.src}`))).toBe(true);
    expect(existsSync(yol("public/apple-touch-icon.png"))).toBe(true);
    expect(readFileSync(yol("public/sw.js"), "utf8")).toContain("x-bk-onbellek");
  });
});

describe("eski veri uyarısı (denetim 2 #4)", () => {
  const uyari = (kok) => kok.querySelector('[data-alan="eski-veri"]');

  it("veri güncelse uyarı gizli", async () => {
    const { kok, u } = kur("#/izleme");
    await u.goster();
    expect(uyari(kok).hidden).toBe(true);
  });

  it("güncelleme durduysa her ekranda üstte uyarı görünür", async () => {
    const { kok, konum, u, v } = kur("#/tahmin/THYAO");
    v.metaGetir.mockResolvedValue({ zaman: "2026-12-04T18:47:00+03:00" });
    await u.goster();
    expect(uyari(kok).hidden).toBe(false);
    expect(uyari(kok).textContent).toContain("eski");
    konum.hash = "#/alarmlar";
    await u.goster();
    expect(uyari(kok).hidden).toBe(false);
  });

  it("portföy ekranı risk ayarlarını telefon deposundan alır", async () => {
    const depo = { oku: () => null, yaz: () => {} };
    const { kurucular, u } = kur("#/portfoy", { depo });
    await u.goster();
    expect(kurucular.portfoy.mock.calls[0][1].ayarDepo).toBe(depo);
    expect(typeof kurucular.portfoy.mock.calls[0][1].alarmlar.ekle).toBe("function");
  });

  it("güncelleme bilgisi alınamazsa ekran yine açılır, uyarı bilinmediğini söyler", async () => {
    const { kok, kurucular, u, v } = kur("#/portfoy");
    v.metaGetir.mockRejectedValue(new Error("ağ yok"));
    await u.goster();
    expect(kurucular.portfoy).toHaveBeenCalledTimes(1);
    expect(uyari(kok).textContent).toContain("bilinmiyor");
  });
});

describe("anlık fiyat", () => {
  const T = 1796903160;
  const kaynak = () => ({ getir: vi.fn(async () => ({ "THYAO.IS": { fiyat: 315.5, degisim_yuzde: 1.9, zaman: T } })) });

  it("ekranlara verilen özet canlı fiyatla güncellenmiş gelir", async () => {
    const canliKaynak = kaynak();
    const { kurucular, u, v } = kur("#/izleme", { canliKaynak, zamanlayici: vi.fn() });
    v.ozetGetir.mockResolvedValue({ THYAO: { tarih: "2026-12-09", fiyat: 300, degisim_yuzde: 0 } });
    await u.goster();
    const ozet = await kurucular.izleme.mock.calls[0][1].ozetGetir();
    expect(ozet.THYAO).toMatchObject({ fiyat: 315.5, degisim_yuzde: 1.9, tarih: "2026-12-10", canli_zaman: T });
    expect(canliKaynak.getir).toHaveBeenCalledWith(["THYAO.IS"]);
  });

  it("açık canlı ekran dakikada bir yenilenir; arka plandayken ya da başka ekranda yenilenmez", async () => {
    let tik;
    const zamanlayici = vi.fn((f, ms) => { tik = f; expect(ms).toBe(60_000); });
    const belge = Object.assign(new EventTarget(), { visibilityState: "visible" });
    const { konum, kurucular, u } = kur("#/portfoy", { canliKaynak: kaynak(), zamanlayici, belge });
    await u.goster();
    await tik();
    expect(kurucular.portfoy.ekran.yenile).toHaveBeenCalledTimes(1);
    belge.visibilityState = "hidden";
    await tik();
    expect(kurucular.portfoy.ekran.yenile).toHaveBeenCalledTimes(1);
    belge.visibilityState = "visible";
    belge.dispatchEvent(new Event("visibilitychange"));
    await vi.waitFor(() => expect(kurucular.portfoy.ekran.yenile).toHaveBeenCalledTimes(2));
    konum.hash = "#/tahmin";
    await tik();
    expect(kurucular.portfoy.ekran.yenile).toHaveBeenCalledTimes(2);
  });

  it("test veri katmanında canlı kaynak verilmezse zamanlayıcı kurulmaz", () => {
    const zamanlayici = vi.fn();
    kur("", { zamanlayici });
    expect(zamanlayici).not.toHaveBeenCalled();
  });
});

describe("telefona bildirim bağlantısı", () => {
  it("alarm değişince bildirim servisiyle eşitler; yeni tetiklenen alarm üstte görünür", async () => {
    let birlestirildi = false;
    const istemci = {
      esitle: vi.fn(async () => {
        if (birlestirildi) return 0;
        birlestirildi = true;
        const [a] = alarmlarRef.oku();
        alarmlarRef.sunucuyuBirlestir([{ ...a, tetiklenme: { deger: 305, veriTarihi: "2026-12-10" } }]);
        return 1;
      }),
    };
    let alarmlarRef;
    const { kok, u } = kur("#/alarmlar", {
      bildirimIstemcisiOlustur: ({ alarmlar }) => { alarmlarRef = alarmlar; return istemci; },
      esitlemeGecikmesiMs: 0,
      depo: (() => { const m = new Map(); return { oku: (k) => m.get(k) ?? null, yaz: (k, v) => m.set(k, v) }; })(),
    });
    await u.goster();
    alarmlarRef.ekle({ sembol: "THYAO", olcu: "fiyat", yon: "ustune", esik: "300" });
    await new Promise((r) => setTimeout(r, 5));
    expect(istemci.esitle).toHaveBeenCalled();
    await vi.waitFor(() => expect(kok.querySelector("#alarm-bildirimi").hidden).toBe(false));
    expect(kok.querySelector("#alarm-bildirimi").textContent).toMatch(/THYAO/);
  });

  it("alarm ekranına bildirim istemcisi verilir", async () => {
    const istemci = { esitle: vi.fn(async () => 0) };
    const { kurucular, u } = kur("#/alarmlar", { bildirimIstemcisiOlustur: () => istemci });
    await u.goster();
    expect(kurucular.alarmlar.mock.calls[0][1].bildirimler).toBe(istemci);
  });
});

describe("Pro erişimi (Yavuz dışındaki kullanıcı önce yalnız Piyasa)", () => {
  const sekmeler = (kok) => [...kok.querySelectorAll("[data-sekme]")].map((a) => a.dataset.sekme);

  it("misafir yalnız Piyasa sekmesini görür; başka adrese gitse de Piyasa açılır", async () => {
    const { kok, kurucular, u } = kur("#/tahmin/THYAO", { erisim: { pro: false, sahip: false } });
    await u.goster();
    expect(sekmeler(kok)).toEqual(["piyasa"]);
    expect(gorunen(kok)).toEqual(["piyasa-ekrani"]);
    expect(kurucular.tahmin).not.toHaveBeenCalled();
    expect(kok.querySelector('[data-alan="pro"]').hidden).toBe(false);
    expect(kok.querySelector('[data-alan="pro"]').textContent).toMatch(/Pro/);
  });

  it("misafir hisseye dokununca grafik yerine Pro uyarısı", async () => {
    const { kok, kurucular, konum, u } = kur("", { erisim: { pro: false, sahip: false } });
    await u.goster();
    kurucular.piyasa.mock.calls[0][1].hisseAc("THYAO");
    expect(konum.hash).toBe("");
    expect(kok.querySelector('[data-alan="pro-mesaj"]').textContent).toMatch(/Pro anahtar/);
  });

  it("doğru anahtar girilince sayfa yenilenir; yanlışsa hata yazar", async () => {
    const yenile = vi.fn();
    const proGonder = vi.fn(async (a) => { if (a !== "AAAA-BBBB-CCCC") throw new Error("Pro anahtarı geçersiz."); });
    const { kok, u } = kur("", { erisim: { pro: false, sahip: false }, proGonder, yenile });
    await u.goster();
    const form = kok.querySelector('[data-alan="pro"] form');
    const girdi = form.querySelector("input");
    girdi.value = "yanlis";
    form.dispatchEvent(new Event("submit", { cancelable: true }));
    await vi.waitFor(() => expect(kok.querySelector('[data-alan="pro-mesaj"]').textContent).toMatch(/geçersiz/));
    expect(yenile).not.toHaveBeenCalled();
    girdi.value = "AAAA-BBBB-CCCC";
    form.dispatchEvent(new Event("submit", { cancelable: true }));
    await vi.waitFor(() => expect(yenile).toHaveBeenCalled());
  });

  it("tam erişimde tüm sekmeler var, Pro kutusu yok", async () => {
    const { kok, u } = kur("", { erisim: { pro: true, sahip: false } });
    await u.goster();
    expect(sekmeler(kok).length).toBeGreaterThan(5);
    expect(kok.querySelector('[data-alan="pro"]')).toBeNull();
    expect(kok.querySelector('[data-alan="anahtarlar"]')).toBeNull();
  });

  it("sahip Piyasa'da kullanıcıların Pro anahtarlarını görür", async () => {
    const anahtarlariGetir = vi.fn(async () => ({ kullanicilar: [{ eposta: "o@x.com", anahtar: "AAAA-BBBB-CCCC", iptal: false }] }));
    const { kok, u } = kur("", { erisim: { pro: true, sahip: true }, anahtarlariGetir });
    await u.goster();
    const kutu = kok.querySelector('[data-alan="anahtarlar"]');
    expect(kutu).not.toBeNull();
    kutu.open = true;
    kutu.dispatchEvent(new Event("toggle"));
    await vi.waitFor(() => expect(kutu.textContent).toContain("AAAA-BBBB-CCCC"));
    expect(kutu.textContent).toContain("o@x.com");
  });
});
