// @vitest-environment node
// E-posta koduyla giriş: functions/_middleware.js (Cloudflare Pages Function, ücretsiz).
// Kod Resend ile maile gider; oturum imzalı çerezle 1 yıl hatırlanır. Ağ yok: gönderici sahte.
import { describe, expect, it, vi } from "vitest";
import { brevoGonder, girisIsle, KOD_HANE, OTURUM_SN, misafireAcik } from "../functions/_middleware.js";

const EPOSTA = "yavuz@ornek.com";
const env = { RESEND_API_KEY: "re_test", GIRIS_EPOSTA: EPOSTA };
const SAYFA = new Response("uygulama", { status: 200 });

function kur({ ortam = env, simdi = 1_800_000_000 } = {}) {
  const gonder = vi.fn(async () => ({ ok: true }));
  const brevo = vi.fn(async () => ({ ok: true }));
  const next = vi.fn(async () => SAYFA.clone());
  let saat = simdi;
  const data = {};
  const yardim = { gonder, brevo, simdi: () => saat, bekle: async () => {} };
  const iste = (yol, { method = "GET", govde, cerez = "", accept = "text/html" } = {}) =>
    girisIsle({
      request: new Request(`https://bk.test${yol}`, {
        method,
        headers: { cookie: cerez, accept, ...(govde ? { "content-type": "application/json" } : {}) },
        body: govde ? JSON.stringify(govde) : undefined,
      }),
      env: ortam, next, data,
    }, yardim);
  return { iste, gonder, brevo, next, data, ileri: (sn) => { saat += sn; } };
}

const cerezAl = (yanit, ad) => {
  const s = (yanit.headers.getSetCookie?.() ?? [yanit.headers.get("set-cookie")]).find((c) => c?.startsWith(`${ad}=`));
  return s ? s.split(";")[0] : null;
};

async function girisYap(k) {
  await k.iste("/api/giris/kod", { method: "POST", govde: { eposta: EPOSTA } });
  const kod = k.gonder.mock.calls.at(-1)[0].kod;
  const y1 = await k.iste("/api/giris/kod", { method: "POST", govde: { eposta: EPOSTA } });
  const kodCerezi = cerezAl(y1, "bk_kod");
  const kod2 = k.gonder.mock.calls.at(-1)[0].kod;
  const y2 = await k.iste("/api/giris/dogrula", { method: "POST", govde: { kod: kod2 }, cerez: kodCerezi });
  return { y2, oturum: cerezAl(y2, "bk_oturum"), kod };
}

describe("e-posta koduyla giriş", () => {
  it("anahtar ya da e-posta ayarlı değilse site eskisi gibi açık (kilitlenme olmasın)", async () => {
    const k = kur({ ortam: {} });
    expect(await (await k.iste("/")).text()).toBe("uygulama");
  });

  it("oturum yoksa sayfa yerine giriş ekranı gelir (401, önbelleğe alınmaz)", async () => {
    const k = kur();
    const y = await k.iste("/");
    expect(y.status).toBe(401);
    expect(y.headers.get("cache-control")).toContain("no-store");
    const html = await y.text();
    expect(html).toContain("E-posta");
    expect(html).toContain('autocomplete="one-time-code"');
    expect(k.next).not.toHaveBeenCalled();
  });

  it("oturum yoksa veri isteği 401 JSON alır (uygulama yeniden girişe yönlendirir)", async () => {
    const k = kur();
    const y = await k.iste("/veri/ozet.json", { accept: "*/*" });
    expect(y.status).toBe(401);
    expect(y.headers.get("content-type")).toContain("json");
  });

  it("ana ekran simgesi ve manifest girişsiz de açılır", async () => {
    const k = kur();
    for (const yol of ["/manifest.webmanifest", "/apple-touch-icon.png", "/ikon-192.png", "/acilis-1179x2556.png"]) {
      expect((await k.iste(yol, { accept: "*/*" })).status).toBe(200);
    }
  });

  it(`izinli adrese ${KOD_HANE} haneli kod gönderir, başka adrese göndermez`, async () => {
    const k = kur();
    const y = await k.iste("/api/giris/kod", { method: "POST", govde: { eposta: " Yavuz@Ornek.com " } });
    expect(y.status).toBe(200);
    expect(k.gonder).toHaveBeenCalledTimes(1);
    const { eposta, kod } = k.gonder.mock.calls[0][0];
    expect(eposta).toBe(EPOSTA);
    expect(kod).toMatch(new RegExp(`^\\d{${KOD_HANE}}$`));
    expect(cerezAl(y, "bk_kod")).toBeTruthy();

    const y2 = await k.iste("/api/giris/kod", { method: "POST", govde: { eposta: "baska@ornek.com" } });
    expect(y2.status).toBe(403);
    expect(k.gonder).toHaveBeenCalledTimes(1);
  });

  it("mail gönderilemezse anlaşılır hata", async () => {
    const k = kur();
    k.gonder.mockResolvedValueOnce({ ok: false });
    const y = await k.iste("/api/giris/kod", { method: "POST", govde: { eposta: EPOSTA } });
    expect(y.status).toBe(502);
    expect((await y.json()).hata).toMatch(/gönderilemedi/);
  });

  it("doğru kodla oturum açılır ve 1 yıl hatırlanır", async () => {
    const k = kur();
    const { y2, oturum } = await girisYap(k);
    expect(y2.status).toBe(200);
    expect(oturum).toBeTruthy();
    const setCookie = (y2.headers.getSetCookie?.() ?? [y2.headers.get("set-cookie")]).join(" ");
    expect(setCookie).toContain(`Max-Age=${OTURUM_SN}`);
    expect(setCookie).toContain("HttpOnly");
    expect(setCookie).toContain("Secure");
    expect(await (await k.iste("/", { cerez: oturum })).text()).toBe("uygulama");
    k.ileri(OTURUM_SN - 60);
    expect((await k.iste("/", { cerez: oturum })).status).toBe(200);
    k.ileri(120);
    expect((await k.iste("/", { cerez: oturum })).status).toBe(401);
  });

  it("yanlış kod, eski kod ve süresi geçmiş kod reddedilir", async () => {
    const k = kur();
    const { kod: eskiKod } = await girisYap(k);
    const y = await k.iste("/api/giris/kod", { method: "POST", govde: { eposta: EPOSTA } });
    const kodCerezi = cerezAl(y, "bk_kod");
    const kod = k.gonder.mock.calls.at(-1)[0].kod;
    const yanlis = kod === "0".repeat(KOD_HANE) ? "1".repeat(KOD_HANE) : "0".repeat(KOD_HANE);
    for (const deneme of [yanlis, eskiKod === kod ? yanlis : eskiKod]) {
      const r = await k.iste("/api/giris/dogrula", { method: "POST", govde: { kod: deneme }, cerez: kodCerezi });
      expect(r.status).toBe(400);
      expect(cerezAl(r, "bk_oturum")).toBeNull();
    }
    k.ileri(11 * 60);
    const r = await k.iste("/api/giris/dogrula", { method: "POST", govde: { kod }, cerez: kodCerezi });
    expect(r.status).toBe(400);
  });

  it("sahte ya da başka anahtarla imzalanmış oturum çerezi geçmez", async () => {
    const k = kur();
    const { oturum } = await girisYap(k);
    const [ad, deger] = oturum.split("=");
    const [bitis, imza] = deger.split(".");
    const sahte = `${ad}=${Number(bitis) + 999999}.${imza}`;
    expect((await k.iste("/", { cerez: sahte })).status).toBe(401);
    const k2 = kur({ ortam: { ...env, RESEND_API_KEY: "re_baska" } });
    expect((await k2.iste("/", { cerez: oturum })).status).toBe(401);
  });

  it("çıkış oturum çerezini siler", async () => {
    const k = kur();
    const y = await k.iste("/api/giris/cikis");
    expect(y.status).toBe(302);
    expect((y.headers.getSetCookie?.() ?? [y.headers.get("set-cookie")]).join(" ")).toMatch(/bk_oturum=;.*Max-Age=0/);
  });

  describe("ikinci kişi (izin listesinde, Resend hesabı sahibi değil)", () => {
    const IKINCI = "ozgun@ornek.com";
    const ortam = { ...env, GIRIS_EPOSTA: `${EPOSTA}, ${IKINCI}` };

    it("kod hesap sahibine gider, kimin için olduğu yazar; ikinci kişi o kodla girer", async () => {
      const k = kur({ ortam });
      const y = await k.iste("/api/giris/kod", { method: "POST", govde: { eposta: "Ozgun@Ornek.com" } });
      expect(y.status).toBe(200);
      expect((await y.json()).yoneticiye).toBe(true);
      const { eposta, kod, icin } = k.gonder.mock.calls[0][0];
      expect(eposta).toBe(EPOSTA); // Resend deneme göndericisi yalnız hesap sahibine yollayabilir
      expect(icin).toBe(IKINCI);
      const r = await k.iste("/api/giris/dogrula", { method: "POST", govde: { kod }, cerez: cerezAl(y, "bk_kod") });
      expect(r.status).toBe(200);
      const oturum = cerezAl(r, "bk_oturum");
      expect((await k.iste("/", { cerez: oturum })).status).toBe(200);

      // Listeden çıkarılınca oturumu düşer.
      const k2 = kur({ ortam: env });
      expect((await k2.iste("/", { cerez: oturum })).status).toBe(401);
    });

    it("hesap sahibinin kodu kendine gider, yoneticiye bayrağı yok", async () => {
      const k = kur({ ortam });
      const y = await k.iste("/api/giris/kod", { method: "POST", govde: { eposta: EPOSTA } });
      expect((await y.json()).yoneticiye).toBeFalsy();
      expect(k.gonder.mock.calls[0][0]).toMatchObject({ eposta: EPOSTA, icin: EPOSTA });
    });

    it("listede olmayan adres yine reddedilir", async () => {
      const k = kur({ ortam });
      const y = await k.iste("/api/giris/kod", { method: "POST", govde: { eposta: "yabanci@ornek.com" } });
      expect(y.status).toBe(403);
      expect(k.gonder).not.toHaveBeenCalled();
    });
  });

  describe("Pro erişim (Yavuz dışındakiler önce yalnız Piyasa)", () => {
    const IKINCI = "ozgun@ornek.com";
    const ortam = { ...env, GIRIS_EPOSTA: `${EPOSTA}, ${IKINCI}` };

    async function girenOl(k, eposta) {
      const y = await k.iste("/api/giris/kod", { method: "POST", govde: { eposta } });
      const kod = k.gonder.mock.calls.at(-1)[0].kod;
      const r = await k.iste("/api/giris/dogrula", { method: "POST", govde: { kod }, cerez: cerezAl(y, "bk_kod") });
      return cerezAl(r, "bk_oturum");
    }
    const json = async (y) => y.json();

    it("misafire yalnız Piyasa verisi ve canlı fiyat açık", () => {
      for (const yol of ["/", "/index.html", "/assets/index-x.js", "/veri/piyasa.json", "/veri/ozet.json",
        "/veri/karne.json", "/veri/meta.json", "/api/canli", "/api/giris/ben"]) expect(misafireAcik(yol), yol).toBe(true);
      for (const yol of ["/veri/tahmin/THYAO.json", "/veri/hisse/THYAO.json", "/veri/liste.json", "/veri/radar.json",
        "/api/asistan", "/api/gunici", "/api/bildirim/kayit"]) expect(misafireAcik(yol), yol).toBe(false);
    });

    it("ikinci kişi girince misafir: Piyasa açılır, tahmin ve asistan 403", async () => {
      const k = kur({ ortam });
      const oturum = await girenOl(k, IKINCI);
      expect(await json(await k.iste("/api/giris/ben", { cerez: oturum, accept: "*/*" })))
        .toEqual({ eposta: IKINCI, pro: false, sahip: false });
      expect((await k.iste("/veri/piyasa.json", { cerez: oturum, accept: "*/*" })).status).toBe(200);
      const y = await k.iste("/veri/tahmin/THYAO.json", { cerez: oturum, accept: "*/*" });
      expect(y.status).toBe(403);
      expect((await json(y)).pro).toBe(false);
      expect((await k.iste("/api/asistan", { method: "POST", cerez: oturum, accept: "*/*" })).status).toBe(403);
    });

    it("sahip her zaman tam erişimli ve kullanıcıların Pro anahtarlarını görür", async () => {
      const k = kur({ ortam });
      const oturum = await girenOl(k, EPOSTA);
      expect(await json(await k.iste("/api/giris/ben", { cerez: oturum, accept: "*/*" })))
        .toEqual({ eposta: EPOSTA, pro: true, sahip: true });
      expect((await k.iste("/veri/tahmin/THYAO.json", { cerez: oturum, accept: "*/*" })).status).toBe(200);
      const liste = (await json(await k.iste("/api/giris/anahtarlar", { cerez: oturum, accept: "*/*" }))).kullanicilar;
      expect(liste).toHaveLength(1);
      expect(liste[0].eposta).toBe(IKINCI);
      expect(liste[0].anahtar).toMatch(/^[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}$/);
    });

    it("misafir anahtarları göremez", async () => {
      const k = kur({ ortam });
      const oturum = await girenOl(k, IKINCI);
      expect((await k.iste("/api/giris/anahtarlar", { cerez: oturum, accept: "*/*" })).status).toBe(403);
    });

    it("doğru Pro anahtarıyla tam erişim açılır; yanlış anahtar ve başkasının anahtarı geçmez", async () => {
      const k = kur({ ortam: { ...ortam, GIRIS_EPOSTA: `${EPOSTA}, ${IKINCI}, ucuncu@ornek.com` } });
      const sahipOturum = await girenOl(k, EPOSTA);
      const liste = (await json(await k.iste("/api/giris/anahtarlar", { cerez: sahipOturum, accept: "*/*" }))).kullanicilar;
      const anahtar = liste.find((x) => x.eposta === IKINCI).anahtar;
      const baskasininki = liste.find((x) => x.eposta === "ucuncu@ornek.com").anahtar;
      const oturum = await girenOl(k, IKINCI);

      for (const yanlis of ["0000-0000-0000", baskasininki]) {
        const r = await k.iste("/api/giris/pro", { method: "POST", govde: { anahtar: yanlis }, cerez: oturum, accept: "*/*" });
        expect(r.status).toBe(400);
        expect(cerezAl(r, "bk_pro")).toBeNull();
      }
      const r = await k.iste("/api/giris/pro", {
        method: "POST", govde: { anahtar: ` ${anahtar.toLowerCase().replaceAll("-", "")} ` }, cerez: oturum, accept: "*/*",
      });
      expect(r.status).toBe(200);
      const pro = cerezAl(r, "bk_pro");
      const ikisi = `${oturum}; ${pro}`;
      expect((await json(await k.iste("/api/giris/ben", { cerez: ikisi, accept: "*/*" }))).pro).toBe(true);
      expect((await k.iste("/veri/tahmin/THYAO.json", { cerez: ikisi, accept: "*/*" })).status).toBe(200);
    });

    it("PRO_IPTAL listesine eklenen kişinin Pro erişimi düşer, Piyasa kalır", async () => {
      const k = kur({ ortam });
      const sahipOturum = await girenOl(k, EPOSTA);
      const anahtar = (await json(await k.iste("/api/giris/anahtarlar", { cerez: sahipOturum, accept: "*/*" }))).kullanicilar[0].anahtar;
      const oturum = await girenOl(k, IKINCI);
      const r = await k.iste("/api/giris/pro", { method: "POST", govde: { anahtar }, cerez: oturum, accept: "*/*" });
      const ikisi = `${oturum}; ${cerezAl(r, "bk_pro")}`;

      const k2 = kur({ ortam: { ...ortam, PRO_IPTAL: IKINCI } });
      expect((await k2.iste("/veri/tahmin/THYAO.json", { cerez: ikisi, accept: "*/*" })).status).toBe(403);
      expect((await k2.iste("/veri/piyasa.json", { cerez: ikisi, accept: "*/*" })).status).toBe(200);
      const r2 = await k2.iste("/api/giris/pro", { method: "POST", govde: { anahtar }, cerez: oturum, accept: "*/*" });
      expect(r2.status).toBe(400);
    });
  });

  describe("Brevo ayarlıysa kod kişinin kendi mailine gider", () => {
    const IKINCI = "ozgun@ornek.com";
    const ortam = { ...env, GIRIS_EPOSTA: `${EPOSTA}, ${IKINCI}`, BREVO_API_KEY: "xkeysib-test" };

    it("ikinci kişinin kodu kendisine gider, yoneticiye bayrağı yok", async () => {
      const k = kur({ ortam });
      const y = await k.iste("/api/giris/kod", { method: "POST", govde: { eposta: IKINCI } });
      expect((await y.json()).yoneticiye).toBe(false);
      expect(k.brevo.mock.calls[0][0]).toMatchObject({ eposta: IKINCI, icin: IKINCI, gonderen: EPOSTA });
      expect(k.gonder).not.toHaveBeenCalled();
    });

    it("Brevo hata verirse kod sahibe gider (o iletir) ve Brevo'nun hatası bildirilir", async () => {
      const k = kur({ ortam });
      k.brevo.mockResolvedValueOnce({ ok: false, hata: "Sender not valid" });
      const y = await k.iste("/api/giris/kod", { method: "POST", govde: { eposta: IKINCI } });
      expect(y.status).toBe(200);
      const j = await y.json();
      expect(j.yoneticiye).toBe(true);
      expect(j.brevo_hata).toBe("Sender not valid");
      expect(k.gonder.mock.calls[0][0]).toMatchObject({ eposta: EPOSTA, icin: IKINCI });
      // Yedek yolla gelen kod da geçerli.
      const kod = k.gonder.mock.calls[0][0].kod;
      const r = await k.iste("/api/giris/dogrula", { method: "POST", govde: { kod }, cerez: cerezAl(y, "bk_kod") });
      expect(r.status).toBe(200);
    });

    it("sahibin kodu Brevo varken de Resend ile gider", async () => {
      const k = kur({ ortam });
      await k.iste("/api/giris/kod", { method: "POST", govde: { eposta: EPOSTA } });
      expect(k.brevo).not.toHaveBeenCalled();
      expect(k.gonder.mock.calls[0][0]).toMatchObject({ eposta: EPOSTA });
    });

    it("Brevo isteği: gönderen sahip, alıcı kişi, anahtar başlıkta", async () => {
      const sahte = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("{}", { status: 201 }));
      const r = await brevoGonder({ eposta: IKINCI, kod: "12345678", icin: IKINCI, gonderen: EPOSTA }, ortam);
      expect(r.ok).toBe(true);
      const [url, secenek] = sahte.mock.calls[0];
      expect(url).toBe("https://api.brevo.com/v3/smtp/email");
      expect(secenek.headers["api-key"]).toBe("xkeysib-test");
      const govde = JSON.parse(secenek.body);
      expect(govde.sender.email).toBe(EPOSTA);
      expect(govde.to).toEqual([{ email: IKINCI }]);
      expect(govde.subject).toContain("12345678");
      sahte.mockRestore();
    });

    it("Brevo hata verirse mesajını döndürür", async () => {
      const sahte = vi.spyOn(globalThis, "fetch").mockResolvedValue(
        new Response(JSON.stringify({ code: "unauthorized", message: "Key not found" }), { status: 401 }));
      const r = await brevoGonder({ eposta: IKINCI, kod: "1", icin: IKINCI, gonderen: EPOSTA }, ortam);
      expect(r.ok).toBe(false);
      expect(r.hata).toBe("401 unauthorized: Key not found");
      sahte.mockRestore();
    });
  });
});

describe("bildirim servisi için kimlik", () => {
  it("girişli isteğe kim olduğu ve sahip olup olmadığı eklenir (bildirimler kullanıcı başına)", async () => {
    const k = kur();
    const { oturum } = await girisYap(k);
    await k.iste("/api/bildirim/alarmlar", { cerez: oturum, accept: "application/json" });
    expect(k.next).toHaveBeenCalled();
    expect(k.data.kullanici).toEqual({ eposta: EPOSTA, sahip: true });
  });
});
