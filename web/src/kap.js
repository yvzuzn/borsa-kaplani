// KAP duyuruları: telefonun izlediği hisseler (portföyde elde kalanlar + izleme listesi) bildirim
// servisine gönderilir; servis 5 dakikada bir KAP'a bakar, yeni duyuruyu telefona bildirir ve
// son 30 günü saklar. Haberler ekranı listeyi buradan çizer.
import { htmlKac as kac, tarihBicimle } from "./bicim.js";
import { pozisyonlar } from "./portfoy.js";

export function kapSembolleri({ izleme = [], islemler = [] }) {
  let eldeki = [];
  try {
    eldeki = [...pozisyonlar(islemler).values()].filter((p) => p.adet > 0).map((p) => p.sembol);
  } catch { /* bozuk işlem listesi: yalnız izleme listesi */ }
  return [...new Set([...eldeki, ...izleme])].sort();
}

/** Liste değiştikçe sunucuya gönderen fonksiyon döndürür (ağ yoksa sonra yeniden dener). */
export function kapEsitleyici({ gonder, izlemeOku, islemleriOku }) {
  let son = null;
  return async function esitle() {
    let islemler = [];
    try { islemler = (await islemleriOku?.()) ?? []; } catch { islemler = []; }
    const liste = kapSembolleri({ izleme: izlemeOku?.() ?? [], islemler });
    const imza = liste.join(",");
    if (imza === son) return false;
    try {
      await gonder(liste);
      son = imza;
      return true;
    } catch {
      return false;
    }
  };
}

const kapBag = (url) => (/^https:\/\/www\.kap\.org\.tr\/tr\/Bildirim\/\d+$/.test(url ?? "") ? url : null);
const saatYaz = (iso) => {
  const t = Date.parse(iso ?? "");
  return Number.isFinite(t) ? new Date(t + 3 * 3600000).toISOString().slice(11, 16) : null;
};

function satirHtml(k) {
  const bag = kapBag(k.adres);
  const baslik = kac(k.ozet || k.konu);
  const zaman = k.zaman ? `${tarihBicimle(k.zaman.slice(0, 10))} ${k.zaman.slice(11, 16)}` : "";
  return `<li data-onemli="${k.onemli ? "evet" : "hayir"}">
    <span class="rozet" data-ton="${k.onemli ? "yukselis" : "notr"}">${kac(k.kategori)}</span>
    <span class="gelisme-govde"><strong class="haber-sembol">${(k.semboller ?? []).map(kac).join(", ")}</strong>
      ${bag ? `<a href="${kac(bag)}" target="_blank" rel="noopener noreferrer">${baslik}</a>` : `<span>${baslik}</span>`}
      <span class="soluk">${zaman}${k.ozet && k.konu && k.ozet !== k.konu ? ` · ${kac(k.konu)}` : ""}</span></span>
  </li>`;
}

export function kapListesiHtml(v) {
  if (!v?.semboller?.length) {
    return `<p class="not">Portföyüne ya da izleme listene hisse ekle; o hisselerin KAP duyuruları burada listelenir ve bildirim olarak gelir.</p>`;
  }
  const saat = saatYaz(v.durum?.zaman);
  const durum = v.durum?.ok === false
    ? `<p class="not" data-ton="dusus">Son KAP kontrolü başarısız${saat ? ` (${saat})` : ""}: ${kac(v.durum.hata)}</p>`
    : saat ? `<p class="not">${v.semboller.length} hisse izleniyor · Son kontrol ${saat}</p>` : "";
  const liste = v.liste ?? [];
  if (!liste.length) return `${durum}<p class="not">Son 30 günde KAP duyurusu yok.</p>`;
  const onemli = liste.filter((k) => k.onemli);
  const rutin = liste.filter((k) => !k.onemli);
  return `${durum}
    ${onemli.length ? `<ul class="gelismeler kap-liste">${onemli.map(satirHtml).join("")}</ul>` : `<p class="not">Son 30 günde önemli KAP duyurusu yok.</p>`}
    ${rutin.length ? `<details><summary>Rutin bildirimler (${rutin.length})</summary>
      <ul class="gelismeler kap-liste">${rutin.map(satirHtml).join("")}</ul></details>` : ""}`;
}
