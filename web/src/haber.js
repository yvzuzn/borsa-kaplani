// KAP bildirimlerinin duygu kartı (hisse ekranı). Bildirim metni HTML olarak işlenmez.
import { htmlKac as kac, tarihBicimle } from "./bicim.js";

export const DUYGU_ESIGI = 0.2;


const skorYaz = (s) => (s == null ? "–" : `${s > 0 ? "+" : s < 0 ? "−" : ""}${Math.abs(s).toFixed(2).replace(".", ",")}`);

export function duyguEtiketi(skor) {
  if (skor == null) return { metin: "Bildirim yok", ton: "notr" };
  if (skor >= DUYGU_ESIGI) return { metin: "Olumlu eğilim", ton: "yukselis" };
  if (skor <= -DUYGU_ESIGI) return { metin: "Olumsuz eğilim", ton: "dusus" };
  return { metin: "Nötr", ton: "notr" };
}

const guvenliBag = (url) => (/^https:\/\/(www\.)?kap\.org\.tr\//.test(url ?? "") ? url : null);

export function haberKartiHtml(veri) {
  const o = veri.son_7_gun ?? { ortalama: null, adet: 0 };
  const e = duyguEtiketi(o.ortalama);
  const satirlar = (veri.bildirimler ?? []).map((b) => {
    const t = duyguEtiketi(b.skor);
    const bag = guvenliBag(b.baglanti);
    const konu = bag
      ? `<a href="${kac(bag)}" target="_blank" rel="noopener noreferrer">${kac(b.konu)}</a>`
      : kac(b.konu);
    return `<li data-ton="${t.ton}">
      <span class="katki">${skorYaz(b.skor)}</span>
      <span><span class="soluk">${tarihBicimle(b.zaman?.slice(0, 10))} ${kac(b.zaman?.slice(11, 16))}</span>
      ${konu}${b.ozet ? `<br>${kac(b.ozet)}` : ""}</span></li>`;
  }).join("");
  return `<h3>KAP bildirimlerinin duygusu</h3>
    <p class="haber-ozet">Son 7 gün${veri.tarih ? ` (${tarihBicimle(veri.tarih)} itibarıyla)` : ""}: <strong>${skorYaz(o.ortalama)}</strong>
      <span class="rozet" data-ton="${e.ton}">${e.metin}</span>
      <span class="soluk">${o.adet} bildirim</span></p>
    ${satirlar ? `<ul class="gerekceler haberler">${satirlar}</ul>` : `<p>Son dönemde bildirim yok.</p>`}
    <p class="not">Kaynak: ${kac(veri.kaynak)}. ${kac(veri.not)}</p>`;
}
