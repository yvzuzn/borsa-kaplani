// Hisse detayındaki "Bilanço ve temel analiz" bölümü (veri: tahmin/<SYM>.json → temel).
// Oranlar İş Yatırım'ın ücretsiz mali tablolarından (src/temel.py); kurallar BIST 500'ün
// 2010–2026 geçmişinde ölçüldü (betikler/temel_testi.py). Tutmayan kural puana girmez.
import { htmlKac as kac, sayiBicimle, tarihBicimle, tonu, yuzdeBicimle } from "./bicim.js";

const bos = (x) => x === null || x === undefined || Number.isNaN(x);
const yuzde = (x) => (bos(x) ? "–" : `%${sayiBicimle(x * 100, 1)}`);
const reelYuzde = (x) => (bos(x) ? "–" : yuzdeBicimle(x * 100));
const kat = (x, b = 2) => (bos(x) ? "–" : sayiBicimle(x, b));

export function buyukTl(x) {
  if (bos(x)) return "–";
  return Math.abs(x) >= 1e9 ? `${sayiBicimle(x / 1e9, 1)} milyar TL` : `${sayiBicimle(x / 1e6, 1)} milyon TL`;
}

export function temelOzeti(t) {
  const o = t?.oranlar ?? {};
  const fk = !bos(o.fk) ? `F/K ${sayiBicimle(o.fk, 1)}` : o.zarar ? "Zararda" : "F/K –";
  return `${fk} · PD/DD ${kat(o.pddd)}`;
}

const DURUM = { true: "Sağlıyor", false: "Sağlamıyor" };
const SONUC = {
  "işe yarıyor": "Puana girdi (+)",
  "olumsuz işaret": "Puana girdi (−)",
  "anlamsız": "Şans düzeyinde, puana katılmaz",
  "yetersiz veri": "Yetersiz veri, puana katılmaz",
};

export function temelKartiHtml(t) {
  if (!t?.oranlar) return "";
  const o = t.oranlar;
  const satirlar = [
    ["F/K", kat(o.fk), o.zarar ? "Şirket son 12 ayda zararda" : "Piyasa değeri ÷ son 12 ay net kâr"],
    ["PD/DD", kat(o.pddd), "Piyasa değeri ÷ özkaynak"],
    ["Reel özsermaye kârlılığı", yuzde(o.roe_reel), "Son 12 ay net kâr ÷ özkaynak, enflasyondan arındırılmış"],
    ["Net borç / FAVÖK", kat(o.nb_favok), "1'in altı düşük borç; negatifse net nakit"],
    ["Net kâr marjı", yuzde(o.net_marj), ""],
    ["Brüt kâr marjı", yuzde(o.brut_marj), ""],
    ["Reel satış büyümesi", reelYuzde(o.satis_buyume), "Geçen yılın son 12 ayına göre, TÜFE düşülmüş"],
    ["Reel kâr büyümesi", reelYuzde(o.kar_buyume), "Geçen yıl zarar varsa hesaplanmaz"],
    ["Cari oran", kat(o.cari_oran), "Dönen varlık ÷ kısa vadeli borç"],
    ["Piotroski F-skoru", bos(o.piotroski) ? "–" : `${o.piotroski} / ${o.piotroski_olcut}`, "Kârlılık, borç ve verimlilik iyileşmesi"],
    ["Piyasa değeri", buyukTl(o.piyasa_degeri), t.pd_tarih ? `${tarihBicimle(t.pd_tarih)} kapanışı` : ""],
  ];
  const ceyrekler = [...(t.ceyrekler ?? [])].reverse();
  const kurallar = Object.keys(t.kurallar ?? {});
  const ufuk = t.ufuk_ay ?? 12;
  return `<div class="temel">
    <p class="not">Son bilanço: <strong>${kac(t.donem)}</strong>. Kaynak: İş Yatırım mali tabloları (ücretsiz).</p>
    <dl class="temel-oranlar">${satirlar.map(([ad, d, a]) => `<div>
      <dt>${kac(ad)}</dt><dd class="sayi">${kac(d)}</dd>${a ? `<dd class="soluk">${kac(a)}</dd>` : ""}</div>`).join("")}
    </dl>
    ${ceyrekler.length ? `<h4>Son çeyrekler</h4>
    <div class="tablo-kap"><table class="temel-ceyrek">
      <thead><tr><th scope="col">Dönem</th><th scope="col">Satış</th><th scope="col">Net kâr</th></tr></thead>
      <tbody>${ceyrekler.map((c) => `<tr data-ceyrek="${kac(c.donem)}"><th scope="row">${kac(c.donem)}</th>
        <td class="sayi">${buyukTl(c.satis)}</td>
        <td class="sayi" data-ton="${tonu(c.net_kar ?? 0)}">${buyukTl(c.net_kar)}</td></tr>`).join("")}</tbody>
    </table></div>
    <p class="not">Çeyreklik değerler yıl başından birikimli tablolardan hesaplandı.${o.enflasyon_muhasebesi
      ? " Şirket enflasyon muhasebesi uyguluyor: her bilançoda geçmiş tutarlar yeniden düzeltilir, çeyrekler arası kıyas yaklaşıktır." : ""}</p>` : ""}
    ${kurallar.length ? `<h4>Büyük yatırımcıların kuralları</h4>
    <ul class="temel-kurallar">${kurallar.map((ad) => {
      const d = t.kurallar[ad];
      const m = t.olcum?.[ad];
      return `<li data-kural="${kac(ad)}" data-ton="${d === true ? "yukselis" : d === false ? "notr" : "notr"}">
        <p><strong>${kac(t.basliklar?.[ad] ?? ad)}</strong>: ${ad === "zararda" ? ({ true: "Evet", false: "Hayır" }[d] ?? "Hesaplanamadı") : (DURUM[d] ?? "Hesaplanamadı")}</p>
        ${m ? `<p class="not">BIST 500'de (${kac(t.test_donemi ?? "")}, ${m.ay} ay) kuralı sağlayan hisseler sonraki ${ufuk} ayda
          ortalamaya göre ${yuzdeBicimle(m.fazla)} (aşırı uçlar kırpılınca ${yuzdeBicimle(m.kirpik)}); ortalamayı geçenlerin
          oranı %${sayiBicimle(m.isabet, 0)}. ${kac(SONUC[m.sonuc] ?? m.sonuc)}.</p>` : ""}
      </li>`;
    }).join("")}</ul>
    <p class="not">Test: her ay sonu o gün bilinen son bilanço (yasal son açıklama gününe göre, geleceği bilmeden) ve
      gerçek piyasa değeriyle kural uygulandı; getiri aynı ay tüm hisselerin ortalamasıyla kıyaslandı, şans eşiği
      yapılan test sayısına göre düzeltildi. ${Object.values(t.olcum ?? {}).some((m) => m.sonuc === "işe yarıyor" || m.sonuc === "olumsuz işaret")
        ? "Yalnız bu eşiği geçen kurallar uzun vade puanına girer; diğerleri bilgi olarak durur."
        : "Hiçbir kural bu eşiği geçmediği için değer kuralları uzun vade puanına katılmaz, burada bilgi olarak durur."}
      Yalnız bugün BIST 500'de olan şirketler test edildi.</p>` : ""}
  </div>`;
}
