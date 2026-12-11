// Hisse ekranının gün içi grafiği: /api/gunici (Cloudflare Pages Function, Yahoo ~15 dk gecikmeli).

export const GUN_ICI_ADRES = "./api/gunici";
// Türkiye yaz saati uygulamıyor: her zaman UTC+3. Grafik ekseni zamanı UTC yazdığı için
// mumlar 3 saat kaydırılır; eksende İstanbul saati görünür.
export const IST_FARK_SN = 3 * 3600;

// API'deki ARALIK_AYARI ile aynı (test bunu denetler). İlk mum varsayılandır.
export const GUN_ICI_ARALIKLARI = [
  { kod: "1G", ad: "1 gün (gün içi)", mumlar: [5, 1, 15] },
  { kod: "5G", ad: "5 gün (gün içi)", mumlar: [15, 5, 60] },
];
export const gunIciMi = (kod) => GUN_ICI_ARALIKLARI.some((a) => a.kod === kod);
export const mumAdi = (dk) => (dk === 60 ? "1 sa" : `${dk} dk`);

export function gunIciKaynagi({ getir = (u) => fetch(u, { headers: { "X-Requested-With": "XMLHttpRequest" } }), adres = GUN_ICI_ADRES } = {}) {
  return {
    async getir(sembol, aralik, mum) {
      let c;
      try {
        c = await getir(`${adres}?s=${encodeURIComponent(sembol)}&aralik=${aralik}&mum=${mum}`);
      } catch {
        throw new Error("Gün içi veri alınamadı. İnternet bağlantını kontrol et.");
      }
      if (c.status === 401) globalThis.dispatchEvent?.(new CustomEvent("bk-oturum-bitti"));
      let govde = null;
      try { govde = await c.json(); } catch { /* boş gövde */ }
      if (!c.ok) throw new Error(govde?.hata ?? `Gün içi veri alınamadı (${c.status}).`);
      return govde;
    },
  };
}

export function gunIciSeriye(mumlar) {
  return {
    mumlar: mumlar.map((m) => ({ time: m.t + IST_FARK_SN, open: m.a, high: m.y, low: m.d, close: m.k })),
    hacim: mumlar.map((m) =>
      m.h === null || m.h === undefined
        ? { time: m.t + IST_FARK_SN }
        : { time: m.t + IST_FARK_SN, value: m.h, yon: m.k >= m.a ? 1 : -1 }),
  };
}
