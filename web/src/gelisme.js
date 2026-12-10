// Tahmin ekranındaki "Son önemli gelişmeler" kartı (python -m src.gelismeler üretir).
// Başlıklar HTML olarak işlenmez; yalnız Google Haberler / KAP bağlantıları açılır.
import { htmlKac as kac, tarihBicimle } from "./bicim.js";

const TON = {
  olumlu: { ad: "Olumlu", ton: "yukselis" },
  olumsuz: { ad: "Olumsuz", ton: "dusus" },
  karisik: { ad: "Karışık", ton: "notr" },
  notr: { ad: "Etiketsiz", ton: "notr" },
};

const guvenliBag = (url) =>
  (/^https:\/\/(news\.google\.com|(www\.)?kap\.org\.tr)\//.test(url ?? "") ? url : null);

export function haberHtml(h, onEk = "") {
  const t = TON[h.ton] ?? TON.notr;
  const bag = guvenliBag(h.baglanti);
  const baslik = bag
    ? `<a href="${kac(bag)}" target="_blank" rel="noopener noreferrer">${kac(h.baslik)}</a>`
    : `<span>${kac(h.baslik)}</span>`;
  const neden = h.neden?.length ? ` · başlıkta “${h.neden.map(kac).join("”, “")}” geçiyor` : "";
  return `<li data-ton="${t.ton}">
    <span class="rozet" data-ton="${t.ton}">${t.ad}</span>
    <span class="gelisme-govde">${onEk}${baslik}
      <span class="soluk">${tarihBicimle(h.zaman?.slice(0, 10))} · ${kac(h.kaynak)}${neden}</span></span>
  </li>`;
}

export function gelismeKartiHtml(veri) {
  const onemli = veri.onemli ?? [];
  const diger = veri.diger ?? [];
  const d = veri.dogrulama ?? {};
  // Yavuz (2026-12-09): "güvenilmez/güvenme" uyarısı yok; ölçüm sade notta kalır.
  const guvenNotu = `Olumlu/olumsuz etiketi başlıktaki anahtar kelimeden otomatik verilir. ${kac(d.neden ?? "")}`;
  const liste = onemli.length
    ? `<ul class="gelismeler onemli">${onemli.map((h) => haberHtml(h)).join("")}</ul>`
    : `<p>Son ${veri.gun ?? 30} günde bilinen yayınlarda bu şirkete özgü olumlu ya da olumsuz haber bulunamadı.</p>`;
  const digerHtml = diger.length
    ? `<details><summary>Diğer haberler (${diger.length}, etiketsiz)</summary>
        <ul class="gelismeler">${diger.map((h) => haberHtml(h)).join("")}</ul></details>`
    : "";
  return `<h3>Son önemli gelişmeler</h3>
    <p class="soluk">Son ${veri.gun ?? 30} gün${veri.tarih ? `, ${tarihBicimle(veri.tarih)} itibarıyla` : ""}</p>
    ${liste}
    ${digerHtml}
    <p class="not">${guvenNotu}</p>
    <p class="not">Kaynak: ${kac(veri.kaynak ?? "")}. ${kac(veri.not ?? "")}</p>`;
}
