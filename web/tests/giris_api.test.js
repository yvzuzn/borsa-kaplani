// @vitest-environment node
// E-posta koduyla giriş: functions/_middleware.js (Cloudflare Pages Function, ücretsiz).
// Kod Resend ile maile gider; oturum imzalı çerezle 1 yıl hatırlanır. Ağ yok: gönderici sahte.
import { describe, expect, it, vi } from "vitest";
import { girisIsle, KOD_HANE, OTURUM_SN } from "../functions/_middleware.js";

const EPOSTA = "yavuz@ornek.com";
const env = { RESEND_API_KEY: "re_test", GIRIS_EPOSTA: EPOSTA };
const SAYFA = new Response("uygulama", { status: 200 });

function kur({ ortam = env, simdi = 1_800_000_000 } = {}) {
  const gonder = vi.fn(async () => ({ ok: true }));
  const next = vi.fn(async () => SAYFA.clone());
  let saat = simdi;
  const yardim = { gonder, simdi: () => saat, bekle: async () => {} };
  const iste = (yol, { method = "GET", govde, cerez = "", accept = "text/html" } = {}) =>
    girisIsle({
      request: new Request(`https://bk.test${yol}`, {
        method,
        headers: { cookie: cerez, accept, ...(govde ? { "content-type": "application/json" } : {}) },
        body: govde ? JSON.stringify(govde) : undefined,
      }),
      env: ortam, next,
    }, yardim);
  return { iste, gonder, next, ileri: (sn) => { saat += sn; } };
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
});
