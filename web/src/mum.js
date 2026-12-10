// Analiz özeti (10 üzerinden etken puanları, "Neden bu şekilde?") ve mum formasyonu kartları.
// Sayılar Python tarafında gerçek veriden hesaplanır (src/tahmin/etken_puanlari.py,
// src/tahmin/mum_istatistik.py); burada yalnız gösterilir.
import { htmlKac as kac, sayiBicimle } from "./bicim.js";

const bos = (x) => x === null || x === undefined || Number.isNaN(x);
const puanMetni = (p) => (bos(p) ? "–" : `${sayiBicimle(p, 1)} / 10`);
const yuzde = (x) => (bos(x) ? "–" : `%${sayiBicimle(x, 1)}`);
const YON_TONU = { 1: "yukselis", "-1": "dusus", 0: "notr" };

/** 5 = yazı tura. Etiket eşikleri sıralı listedeki ihtimal etiketleriyle aynı (55 / 45). */
export const puanTonu = (p) => (bos(p) ? "notr" : p >= 5.5 ? "yukselis" : p <= 4.5 ? "dusus" : "notr");

export function analizKartiHtml(a) {
  if (!a) return "";
  const etkenler = (a.etkenler ?? []).map((e) => `<li data-etken>
      <div class="etken-satir"><span class="etken-ad">${kac(e.ad)}</span>
        <strong class="etken-puan" data-ton="${puanTonu(e.puan)}">${puanMetni(e.puan)}</strong></div>
      <div class="puan-cubuk" aria-hidden="true"><i style="width:${bos(e.puan) ? 0 : Math.max(0, Math.min(10, e.puan)) * 10}%"></i></div>
      <p class="not">${kac(e.dayanak)}</p>
    </li>`).join("");
  const nedenler = (a.nedenler ?? []).map((n) => `<h4>${kac(n.baslik)}</h4><p>${kac(n.metin)}</p>`).join("");
  return `<h3>Analiz özeti</h3>
    <p class="analiz-ortalama" data-alan="analiz-ortalama">Ortalama puan:
      <strong data-ton="${puanTonu(a.ortalama)}">${puanMetni(a.ortalama)}</strong></p>
    <ul class="etkenler">${etkenler || "<li>Puanlanacak etken yok.</li>"}</ul>
    <p class="not">${kac(a.ortalama_not)}</p>
    <div class="nedenler"><h3 class="neden-baslik">Neden bu şekilde?</h3>${nedenler}</div>`;
}

function gecmisMetni(f, ufuk = 5) {
  if (bos(f.olay) && !f.sonuc) return "";
  if (!f.olay) return `BIST geçmişinde görülmedi · ${kac(f.sonuc ?? "Test edilmedi")}`;
  return `BIST geçmişinde ${f.olay} kez görüldü, ${ufuk} iş günü sonra ${yuzde(f.yukselis)} oranında yükseldi · ${kac(f.sonuc)}`;
}

export function mumKartiHtml(m) {
  if (!m) return "";
  let govde;
  if (Array.isArray(m.detay)) {
    govde = m.detay.length === 0 ? "<p>Son mumda tanımlı formasyon yok.</p>"
      : m.detay.map((f) => `<article class="mum-formasyon">
          <h4>${kac(f.ad)} <span class="rozet" data-ton="${YON_TONU[f.yon] ?? "notr"}">${kac(f.sinyal)}</span></h4>
          <p>${kac(f.yapi)}</p>
          <p>${kac(f.yorum)}</p>
          <p class="not">${gecmisMetni(f)}</p>
        </article>`).join("");
  } else {
    const f = m.formasyonlar ?? [];
    govde = `<p>${f.length ? `Görülen formasyon: <strong>${f.map(kac).join(", ")}</strong>` : "Son mumda tanımlı formasyon yok."}</p>`;
  }
  const puan = m.puan ? `<p class="mum-puan">Mum puanı: <strong data-ton="${puanTonu(m.puan.puan)}">${
    puanMetni(m.puan.puan)}</strong></p><p class="not">${kac(m.puan.dayanak)}</p>` : "";
  return `<h3>Mum grafiği</h3>${govde}${puan}<p class="not">${kac(m.not)}</p>`;
}

export function mumKataloguHtml(k) {
  if (!k?.formasyonlar?.length) return "<p class=\"not\">Mum formasyonu listesi henüz üretilmedi.</p>";
  const ust = k.hisse_sayisi
    ? `<p class="not">${kac(k.aciklama)} ${k.hisse_sayisi} hisse${k.donem ? `, ${kac(k.donem[0])} – ${kac(k.donem[1])}` : ""}. Tüm günlerde fiyat ${k.ufuk ?? 5} iş günü sonra ${yuzde(k.baz_yukselis)} oranında yükseldi; bir formasyon ancak bundan anlamlı biçimde iyiyse "İşe yarıyor" sayılır.</p>`
    : `<p class="not">${kac(k.aciklama)} Geçmiş sonuçları henüz ölçülmedi.</p>`;
  const gruplar = Object.entries(k.gruplar ?? {}).map(([kod, baslik]) => {
    const satirlar = k.formasyonlar.filter((f) => f.grup === kod).map((f) => `<details class="katalog-satir" data-kod="${kac(f.kod)}">
        <summary><span>${kac(f.ad)}</span> <span class="rozet" data-ton="${YON_TONU[f.yon] ?? "notr"}">${kac(f.sinyal)}</span></summary>
        <p><strong>Yapı:</strong> ${kac(f.yapi)}</p>
        <p><strong>Yorum:</strong> ${kac(f.yorum)}</p>
        <p class="not">${gecmisMetni(f, k.ufuk ?? 5)}</p>
      </details>`).join("");
    return satirlar ? `<h4>${kac(baslik)}</h4>${satirlar}` : "";
  }).join("");
  return ust + gruplar;
}
