// Anlık fiyatlar: uygulama açıkken /api/canli (Cloudflare Pages Function, Yahoo ~15 dk
// gecikmeli) okunur ve toplayıcının yayınladığı ozet.json / piyasa.json üstüne yazılır.
// Canlı veri alınamazsa hiçbir şey bozulmaz: yayınlanan veri olduğu gibi gösterilir.

export const CANLI_ADRES = "./api/canli";
export const SAKLAMA_MS = 60_000;
export const CANLI_KAYNAK = "Yahoo Finance, ~15 dk gecikmeli";
const ONS_GRAM = 31.1035;
const IST_FARK = 3 * 3600; // Türkiye yaz saati uygulamıyor: her zaman UTC+3

const istanbul = (sn) => new Date((sn + IST_FARK) * 1000).toISOString();
export const istanbulGunu = (sn) => istanbul(sn).slice(0, 10);
export const istanbulSaati = (sn) => istanbul(sn).slice(11, 16);

/** Sembol başına kısa süreli (SAKLAMA_MS) bellek: ekranlar arası geçişte aynı fiyat
 *  tekrar sorulmaz; yalnız eksik ya da eskimiş semboller tek istekte sorulur. */
export function canliKaynagi({ getir = (u) => fetch(u, { cache: "no-store", headers: { "X-Requested-With": "XMLHttpRequest" } }), simdi = () => Date.now(), adres = CANLI_ADRES } = {}) {
  const bellek = new Map(); // sembol -> { veri, alindi }
  return {
    async getir(semboller) {
      const t = simdi();
      const eksik = [...new Set(semboller)].filter((s) => !(t - (bellek.get(s)?.alindi ?? -Infinity) < SAKLAMA_MS));
      if (eksik.length) {
        let fiyatlar = {};
        try {
          const c = await getir(`${adres}?s=${encodeURIComponent(eksik.join(","))}`);
          // E-posta girişinin oturumu bittiyse (Cloudflare Access 401) yeniden giriş başlar.
          if (c.status === 401) globalThis.dispatchEvent?.(new CustomEvent("bk-oturum-bitti"));
          if (c.ok) fiyatlar = (await c.json())?.fiyatlar ?? {};
        } catch {
          fiyatlar = {};
        }
        for (const s of eksik) bellek.set(s, { veri: fiyatlar[s] ?? null, alindi: t });
      }
      const sonuc = {};
      for (const s of semboller) {
        const v = bellek.get(s)?.veri;
        if (v) sonuc[s] = v;
      }
      return sonuc;
    },
  };
}

const yeniMi = (c, tarih) => Boolean(c) && (!tarih || istanbulGunu(c.zaman) >= tarih);

/** ozet.json ({THYAO: {tarih, fiyat, degisim_yuzde, ...}}) + canlı → yeni özet.
 *  Canlı fiyatı olan hissede fiyat, değişim, tarih güncellenir ve canli_zaman eklenir. */
export function ozeteUygula(ozet, canli) {
  const yeni = {};
  for (const [sembol, o] of Object.entries(ozet ?? {})) {
    const c = canli?.[`${sembol}.IS`];
    yeni[sembol] = yeniMi(c, o?.tarih)
      ? { ...o, fiyat: c.fiyat, degisim_yuzde: c.degisim_yuzde, tarih: istanbulGunu(c.zaman), canli_zaman: c.zaman }
      : o;
  }
  return yeni;
}

export const GOSTERGE_SEMBOLLERI = { XU100: "XU100.IS", USDTRY: "USDTRY=X", EURTRY: "EURTRY=X" };
export const ONS_ALTIN = "GC=F";

export function piyasaSembolleri(piyasa) {
  return [
    ...Object.values(GOSTERGE_SEMBOLLERI), ONS_ALTIN,
    ...(piyasa?.hisseler ?? []).map((h) => `${h.sembol}.IS`),
  ];
}

/** piyasa.json + canlı → yeni piyasa. Gram altın = ons × dolar/TL ÷ 31,1035 (toplayıcıyla aynı);
 *  değişimi iki değişimin bileşimi. canli_zaman: kullanılan en yeni canlı fiyatın zamanı. */
export function piyasayaUygula(piyasa, canli) {
  if (!piyasa) return piyasa;
  let enYeni = null;
  const kullan = (c) => { enYeni = Math.max(enYeni ?? 0, c.zaman); return c; };

  const gostergeler = (piyasa.gostergeler ?? []).map((g) => {
    if (g.kod === "GRAM_ALTIN") {
      const ons = canli?.[ONS_ALTIN];
      const dolar = canli?.[GOSTERGE_SEMBOLLERI.USDTRY];
      if (!yeniMi(ons, g.tarih) || !yeniMi(dolar, g.tarih)) return g;
      kullan(ons); kullan(dolar);
      return {
        ...g, deger: (ons.fiyat * dolar.fiyat) / ONS_GRAM,
        degisim_yuzde: ((1 + ons.degisim_yuzde / 100) * (1 + dolar.degisim_yuzde / 100) - 1) * 100,
        tarih: istanbulGunu(Math.max(ons.zaman, dolar.zaman)),
      };
    }
    const c = canli?.[GOSTERGE_SEMBOLLERI[g.kod]];
    if (!yeniMi(c, g.tarih)) return g;
    kullan(c);
    return { ...g, deger: c.fiyat, degisim_yuzde: c.degisim_yuzde, tarih: istanbulGunu(c.zaman) };
  });

  const hisseler = (piyasa.hisseler ?? []).map((h) => {
    const c = canli?.[`${h.sembol}.IS`];
    if (!yeniMi(c, h.tarih)) return h;
    kullan(c);
    return { ...h, fiyat: c.fiyat, degisim_yuzde: c.degisim_yuzde, tarih: istanbulGunu(c.zaman), canli_zaman: c.zaman };
  });

  if (enYeni === null) return piyasa;
  return { ...piyasa, gostergeler, hisseler, canli_zaman: enYeni };
}

/** Veri katmanını sarar: ozetGetir ve piyasaGetir canlı fiyatla zenginleşmiş döner. */
export function canliVeri(v, kaynak = canliKaynagi()) {
  return {
    ...v,
    async ozetGetir() {
      const ozet = await v.ozetGetir();
      const canli = await kaynak.getir(Object.keys(ozet ?? {}).map((s) => `${s}.IS`));
      return ozeteUygula(ozet, canli);
    },
    async piyasaGetir() {
      const piyasa = await v.piyasaGetir();
      if (!piyasa) return piyasa;
      return piyasayaUygula(piyasa, await kaynak.getir(piyasaSembolleri(piyasa)));
    },
  };
}

const AYLAR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"];

/** epoch sn → "10 Ara 2026, 14:46" (İstanbul). */
export function sonIslemBicimle(sn) {
  const [y, a, g] = istanbulGunu(sn).split("-").map(Number);
  return `${g} ${AYLAR[a - 1]} ${y}, ${istanbulSaati(sn)}`;
}

/** Değerlerdeki en yeni canli_zaman (yoksa null). */
export function enYeniCanli(degerler) {
  const z = degerler.map((o) => o?.canli_zaman).filter((x) => typeof x === "number");
  return z.length ? Math.max(...z) : null;
}
