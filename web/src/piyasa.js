// Piyasa ekranının hesapları: günün yükselen/düşenleri, arama ve sıralama.

const degisimVar = (h) => h.degisim_yuzde !== null && h.degisim_yuzde !== undefined && !Number.isNaN(h.degisim_yuzde);

/** Son işlem gününde fiyatı olan hisselerden en çok yükselen ve düşen `n` tanesi.
 *  Eski tarihli (o gün fiyatı gelmemiş) hisseler sıralamaya girmez. */
export function enCokDegisenler(hisseler, n = 5) {
  const enYeni = hisseler.map((h) => h.tarih).filter(Boolean).sort().at(-1);
  const guncel = hisseler.filter((h) => h.tarih === enYeni && degisimVar(h));
  return {
    yukselenler: guncel.filter((h) => h.degisim_yuzde > 0)
      .sort((a, b) => b.degisim_yuzde - a.degisim_yuzde).slice(0, n),
    dusenler: guncel.filter((h) => h.degisim_yuzde < 0)
      .sort((a, b) => a.degisim_yuzde - b.degisim_yuzde).slice(0, n),
  };
}

const buyut = (s) => String(s ?? "").toLocaleUpperCase("tr-TR");

/** Aramaya göre süzer; "beklenen" (yarın için beklenen %, çoktan aza), "degisim" (çoktan aza, değişimi olmayan sonda) ya da "ad" ile sıralar. */
export function hisseleriSuz(hisseler, arama = "", siralama = "degisim") {
  const a = buyut(arama).trim();
  const suzulen = hisseler.filter((h) => buyut(h.sembol).includes(a));
  if (siralama === "ad") return suzulen.sort((x, y) => x.sembol.localeCompare(y.sembol, "tr"));
  if (siralama === "beklenen") {
    const b = (h) => h.beklenen?.yuzde;
    const var_ = (h) => b(h) !== null && b(h) !== undefined && !Number.isNaN(b(h));
    return suzulen.sort((x, y) => (var_(x) && var_(y) ? b(y) - b(x) : var_(x) ? -1 : var_(y) ? 1 : 0));
  }
  return suzulen.sort((x, y) => {
    if (!degisimVar(x) || !degisimVar(y)) return degisimVar(x) ? -1 : degisimVar(y) ? 1 : 0;
    return y.degisim_yuzde - x.degisim_yuzde;
  });
}

const AYLAR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"];

/** "2026-12-09T12:15:30+03:00" → "9 Ara 2026, 12:15" (dosyadaki İstanbul saatiyle). */
export function saatBicimle(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(iso ?? "");
  if (!m) return "–";
  return `${Number(m[3])} ${AYLAR[Number(m[2]) - 1]} ${m[1]}, ${m[4]}:${m[5]}`;
}
