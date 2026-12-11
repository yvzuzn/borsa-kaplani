// Haberler ekranı: "Patlama ihtimali olanlar", "Sert düşüş riski olanlar" ve günün önemli
// haberleri (python -m src.radar → radar.json). Sıra, sinyallerin geçmişte ölçülmüş
// oranıdır; haberler ölçülemediği için sıraya girmez, yalnız gösterilir.
import { htmlKac as kac, sayiBicimle, tarihBicimle, tonu, yuzdeBicimle } from "../bicim.js";
import { haberHtml } from "../gelisme.js";
import { HISSE_ADLARI } from "../hisse_adlari.js";
import { tahminAdresi } from "../yonlendirme.js";
import { UYARI_METNI } from "../ayarlar.js";
import { kapListesiHtml } from "../kap.js";

const VERI_YOK = "Haber taraması henüz yok. Toplayıcı bir sonraki çalışmasında getirecek.";
const yuzde = (n) => (n === null || n === undefined ? "–" : `%${sayiBicimle(n, 1)}`);
const oranYuzde = (x) => (x === null || x === undefined ? null : x * 100);

const YON = {
  yukari: { baslik: "Patlama ihtimali olanlar", fiil: "yükselen", ton: "yukselis" },
  asagi: { baslik: "Sert düşüş riski olanlar", fiil: "düşen", ton: "dusus" },
};

const SABLON = `
  <header class="ust">
    <p class="marka">Borsa Kaplanı</p>
    <h1 class="ekran-adi">Haberler</h1>
    <p class="piyasa-zaman" data-alan="zaman"></p>
  </header>
  <main class="icerik radar">
    <section class="radar-bolum" data-alan="kap-bolum" hidden>
      <h2 class="bolum-adi">Hisselerinin KAP duyuruları</h2>
      <div data-alan="kap"><p class="not">Yükleniyor…</p></div>
    </section>
    <p class="mesaj" data-alan="mesaj" role="status" hidden></p>
    <div data-alan="govde" hidden>
      ${Object.entries(YON).map(([yon, y]) => `
      <section class="radar-bolum" data-yon="${yon}">
        <h2 class="bolum-adi">${y.baslik}</h2>
        <p class="not" data-alan="${yon}-aciklama"></p>
        <ol class="radar-liste" data-alan="${yon}"></ol>
        <p class="not" data-alan="${yon}-bos" hidden></p>
      </section>`).join("")}
      <section class="radar-bolum">
        <h2 class="bolum-adi">Günün önemli haberleri</h2>
        <p class="not" data-alan="haber-aciklama"></p>
        <ul class="gelismeler" data-alan="haberler"></ul>
      </section>
      <details class="kart radar-olcum" data-alan="olcum">
        <summary>Sinyallerin geçmişteki isabeti</summary>
        <div class="tablo-kap"><table class="backtest">
          <thead><tr><th scope="col">Sinyal</th><th scope="col" class="sayi">Olay</th>
            <th scope="col" class="sayi">%10+ yükselen</th><th scope="col" class="sayi">%10+ düşen</th>
            <th scope="col" class="sayi">Piyasaya göre</th><th scope="col">Sıraya</th></tr></thead>
          <tbody></tbody>
        </table></div>
        <p class="not" data-alan="not"></p>
      </details>
      <p class="uyari">${UYARI_METNI}</p>
    </div>
  </main>
`;

function adayHtml(a, yon, olcum) {
  const y = YON[yon];
  const sin = olcum?.sinyaller ?? {};
  const gun = olcum?.ufuk_gun ?? 20;
  const ad = HISSE_ADLARI[a.sembol];
  const ters = yon === "yukari" ? "düşen" : "yükselen";
  const sinyaller = (a.sinyaller ?? []).map((k) =>
    `<span class="rozet" data-ton="${k === a.olcum_sinyali ? y.ton : "notr"}">${kac(sin[k]?.ad ?? k)}</span>`).join("");
  const haberler = (a.haberler ?? []).length
    ? `<ul class="gelismeler">${a.haberler.map((h) => haberHtml(h)).join("")}</ul>` : "";
  return `<li><a class="radar-kart" href="${tahminAdresi(encodeURIComponent(a.sembol))}" data-sembol="${kac(a.sembol)}">
    <span class="radar-ust">
      <span class="sira-hisse"><strong>${kac(a.sembol)}</strong>${ad ? `<small>${kac(ad)}</small>` : ""}</span>
      <span class="radar-oran" data-ton="${y.ton}"><strong>${yuzde(a.oran)}</strong></span>
    </span>
    <span class="radar-alt">
      <span>${sayiBicimle(a.fiyat, 2)} TL</span> ·
      <span data-ton="${tonu(a.degisim_yuzde)}">${yuzdeBicimle(a.degisim_yuzde)}</span> ·
      <span>hacim ${a.hacim_kat == null ? "–" : `${sayiBicimle(a.hacim_kat, 1)} kat`}</span>
    </span>
    <span class="radar-sinyaller">${sinyaller}</span>
    <span class="radar-olcum-metni">Geçmişte bu sinyalden sonra ${gun} iş gününde %10+ ${y.fiil}ler
      <b>${yuzde(a.oran)}</b> (${sayiBicimle(a.n, 0)} olay; sıradan günde ${yuzde(a.taban)}).
      Aynı sinyalden sonra %10+ ${ters}ler ${yuzde(a.ters_oran)}${a.ters_taban == null ? "" : ` (sıradan günde ${yuzde(a.ters_taban)})`}.
      ${a.ort_fazla == null ? "" : `${gun} günde aynı gün bütün hisselere göre ortalama ${yuzdeBicimle(a.ort_fazla)}.`}</span>
  </a>${haberler}</li>`;
}

function olcumSatiri(ad, s, gecerli) {
  return `<tr data-gecerli="${gecerli}">
    <td>${kac(ad)}</td><td class="sayi">${sayiBicimle(s.n, 0)}</td>
    <td class="sayi">${yuzde(oranYuzde(s.yukari_oran))}</td><td class="sayi">${yuzde(oranYuzde(s.asagi_oran))}</td>
    <td class="sayi">${gecerli === "taban" ? "–" : yuzdeBicimle(oranYuzde(s.ort_fazla))}</td>
    <td>${gecerli === "taban" ? "–" : gecerli ? "Evet" : "Hayır"}</td></tr>`;
}

export async function haberlerEkraniKur(kok, { radarGetir, kapGetir = null }) {
  kok.innerHTML = SABLON;
  const $ = (alan) => kok.querySelector(`[data-alan="${alan}"]`);

  function ciz(v) {
    const olcum = v.olcum ?? {};
    const gun = olcum.ufuk_gun ?? 20;
    $("zaman").textContent = `${tarihBicimle(v.tarih)} kapanışına göre · güncelleme ${
      (v.zaman ?? "").slice(11, 16)}`;
    for (const yon of Object.keys(YON)) {
      const liste = v[yon] ?? [];
      $(yon).innerHTML = liste.map((a) => adayHtml(a, yon, olcum)).join("");
      $(`${yon}-aciklama`).textContent =
        `Büyük yazan sayı: geçmişte aynı sinyalden sonra ${gun} iş günü içinde en az bir kez %10+ ${YON[yon].fiil} hisselerin oranı. Yüksekten düşüğe sıralı.`;
      const herhangi = Object.values(olcum.sinyaller ?? {}).some((s) => s.yon === yon && s.gecerli);
      const bos = $(`${yon}-bos`);
      bos.hidden = liste.length > 0;
      bos.textContent = herhangi
        ? "Bugün bu yönde ölçülmüş sinyal veren hisse yok."
        : "Geçmiş veride bu yönde sıradan günden anlamlı farklı sonuç veren sinyal çıkmadı; bu yüzden liste boş.";
    }
    const haberler = v.haberler ?? [];
    $("haber-aciklama").textContent = haberler.length
      ? "Son 2 gün, BIST 500 şirketleri. Olumlu/olumsuz etiketi başlıktaki anahtar kelimeden; haberler sıralamaya etki etmez."
      : "Son 2 günde bilinen yayınlarda şirketlere özgü olumlu ya da olumsuz haber yok.";
    $("haberler").innerHTML = haberler.map((h) => haberHtml(h,
      `<a class="haber-sembol" href="${tahminAdresi(encodeURIComponent(h.sembol))}">${kac(h.sembol)}</a> `)).join("");
    const taban = olcum.taban ?? {};
    $("olcum").querySelector("tbody").innerHTML = [
      olcumSatiri("Sıradan gün (tüm günler)", taban, "taban"),
      ...Object.values(olcum.sinyaller ?? {}).map((s) => olcumSatiri(s.ad, s, s.gecerli)),
    ].join("");
    const donem = olcum.donem ? `${tarihBicimle(olcum.donem.bas)} – ${tarihBicimle(olcum.donem.son)}, ` : "";
    $("not").textContent = `${donem}${sayiBicimle(olcum.hisse, 0)} hisse. ${v.not ?? ""}`;
  }

  // KAP listesi bildirim servisinden gelir; radar verisini beklemez, hatası ekranı durdurmaz.
  async function kapYenile() {
    if (!kapGetir) return;
    $("kap-bolum").hidden = false;
    try {
      $("kap").innerHTML = kapListesiHtml(await kapGetir());
    } catch (h) {
      $("kap").innerHTML = `<p class="not">${kac(h?.message ?? "KAP duyuruları alınamadı.")}</p>`;
    }
  }

  async function yenile() {
    const kap = kapYenile();
    let v = null;
    let hata = null;
    try { v = await radarGetir(); } catch (e) { hata = e; }
    const mesaj = $("mesaj");
    if (!v) {
      mesaj.textContent = hata?.message ?? VERI_YOK;
      mesaj.hidden = false;
      $("govde").hidden = true;
      await kap;
      return;
    }
    mesaj.hidden = true;
    ciz(v);
    $("govde").hidden = false;
    await kap;
  }

  await yenile();
  return { yenile };
}
