// Piyasa ekranı (uygulamanın açılış ekranı): endeks, döviz, gram altın,
// BIST 500'ün günün yükselen/düşenleri ve aranabilir tüm liste. Veri: piyasa.json.
import { htmlKac, sayiBicimle, tarihBicimle, tonu, yuzdeBicimle } from "../bicim.js";
import { enCokDegisenler, hisseleriSuz, saatBicimle } from "../piyasa.js";
import { beklenenHucresi } from "../tahmin.js";
import { hisseAdresi } from "../yonlendirme.js";
import { UYARI_METNI } from "../ayarlar.js";
import { CANLI_KAYNAK, sonIslemBicimle } from "../canli.js";
import { karneDurumu } from "../karne.js";

const ILK_N = 5;
const VERI_YOK = "Piyasa verisi henüz yok. Toplayıcı bir sonraki çalışmasında getirecek.";

const SABLON = `
  <header class="ust">
    <p class="marka">Borsa Kaplanı</p>
    <h1 class="ekran-adi">Piyasa</h1>
    <p class="piyasa-zaman" data-alan="zaman"></p>
  </header>
  <main class="icerik piyasa">
    <p class="mesaj" data-alan="mesaj" role="status" hidden></p>
    <div class="gostergeler" data-alan="gostergeler"></div>
    <p class="dipnot" data-alan="gosterge-notu" hidden></p>
    <a class="kart karne-kart" href="#/performans" data-alan="karne" hidden></a>
    <div class="hareketliler">
      <section class="kart"><h2>Günün yükselenleri</h2><ol data-alan="yukselenler"></ol></section>
      <section class="kart"><h2>Günün düşenleri</h2><ol data-alan="dusenler"></ol></section>
    </div>
    <h2 class="bolum-adi">BIST 500</h2>
    <div class="piyasa-arac">
      <label class="gizli" for="piyasa-ara">Hisse ara</label>
      <input id="piyasa-ara" type="search" placeholder="Ara, ör. THYAO" autocapitalize="characters"
        autocorrect="off" spellcheck="false" enterkeyhint="search" />
      <label class="gizli" for="piyasa-sirala">Sıralama</label>
      <select id="piyasa-sirala">
        <option value="degisim">Değişime göre</option>
        <option value="ad">Ada göre</option>
        <option value="beklenen">Beklenene göre</option>
      </select>
    </div>
    <table class="izleme piyasa-liste">
      <thead><tr><th scope="col">Hisse</th><th scope="col">Fiyat</th><th scope="col">Günlük</th><th scope="col" title="Yarın için beklenen % değişim">Beklenen</th></tr></thead>
      <tbody data-alan="liste"></tbody>
    </table>
    <p class="dipnot" data-alan="dipnot"></p>
    <p class="uyari">${UYARI_METNI}</p>
  </main>
`;

const oran = (x) => (x === null || x === undefined ? "–" : `%${Math.round(x)}`);

/** Ana ekrandaki kısa karne: yarın tahminlerinin yön isabeti (son gün, son hafta, tümü). */
function karneKartiHtml(karne) {
  const d = karneDurumu(karne, 1);
  const baslik = '<span class="karne-kart-baslik">Performans karnesi <span aria-hidden="true">›</span></span>';
  if (d.durum !== "var") return `${baslik}<span class="not">${htmlKac(d.metin)}</span>`;
  const hucre = (ad, x) => `<span class="karne-hucre"><small>${ad}</small><strong>${oran(x?.yon_isabet)}</strong></span>`;
  return `${baslik}
    <span class="karne-hucreler">${hucre("Son gün", d.son_gun)}${hucre("Son hafta", d.son_hafta)}${hucre("Tümü", d.toplam)}</span>
    <span class="not">Yarın tahminlerinin yön isabeti · yazı-tura %50 · hep "yükselecek" deseydik ${oran(d.toplam.hep_yukari)}</span>`;
}

function gostergeHtml(g) {
  const not = g.aciklama ? "<sup>*</sup>" : "";
  return `<div class="gosterge" data-gosterge="${htmlKac(g.kod)}">
    <span class="gosterge-ad">${htmlKac(g.ad)}${not}</span>
    <strong class="gosterge-deger">${sayiBicimle(g.deger, g.deger >= 1000 ? 0 : 2)}</strong>
    <span class="gosterge-degisim" data-ton="${tonu(g.degisim_yuzde)}">${yuzdeBicimle(g.degisim_yuzde)}</span>
  </div>`;
}

const hareketliHtml = (h) => `<li data-sembol="${htmlKac(h.sembol)}">
  <a href="${hisseAdresi(encodeURIComponent(h.sembol))}">${htmlKac(h.sembol)}</a>
  <span class="sayi">${sayiBicimle(h.fiyat, 2)}</span>
  <span class="sayi" data-ton="${tonu(h.degisim_yuzde)}">${yuzdeBicimle(h.degisim_yuzde)}</span></li>`;

function satirHtml(h, enYeni) {
  const eski = h.tarih && enYeni && h.tarih < enYeni
    ? `<small class="eski-fiyat">${tarihBicimle(h.tarih)} fiyatı</small>` : "";
  return `<tr data-sembol="${htmlKac(h.sembol)}">
    <td class="sembol"><a href="${hisseAdresi(encodeURIComponent(h.sembol))}">${htmlKac(h.sembol)}</a>${eski}</td>
    <td class="sayi">${sayiBicimle(h.fiyat, 2)}</td>
    <td class="sayi" data-ton="${tonu(h.degisim_yuzde)}">${yuzdeBicimle(h.degisim_yuzde)}</td>
    <td class="sayi beklenen">${beklenenHucresi(h.beklenen)}</td></tr>`;
}

export async function piyasaEkraniKur(kok, { piyasaGetir, ozetGetir = null, karneGetir = null, hisseAc }) {
  kok.innerHTML = SABLON;
  const $ = (alan) => kok.querySelector(`[data-alan="${alan}"]`);
  const kutu = kok.querySelector("#piyasa-ara");
  const sirala = kok.querySelector("#piyasa-sirala");
  let veri = null;
  let ozet = {};
  let karneZamani = -Infinity;

  function mesajGoster(metin) {
    $("mesaj").textContent = metin ?? "";
    $("mesaj").hidden = !metin;
  }

  function listeyiCiz() {
    const hisseler = (veri?.hisseler ?? []).map((h) => ({ ...h, beklenen: ozet[h.sembol]?.beklenen ?? null }));
    const enYeni = hisseler.map((h) => h.tarih).filter(Boolean).sort().at(-1);
    const suzulen = hisseleriSuz([...hisseler], kutu.value, sirala.value);
    $("liste").innerHTML = suzulen.map((h) => satirHtml(h, enYeni)).join("")
      || (hisseler.length ? `<tr><td colspan="4" class="veri-yok">Eşleşen hisse yok.</td></tr>` : "");
  }

  function ciz() {
    const gostergeler = veri?.gostergeler ?? [];
    const hisseler = veri?.hisseler ?? [];
    $("zaman").textContent = !veri ? ""
      : veri.canli_zaman ? `Anlık · son işlem ${sonIslemBicimle(veri.canli_zaman)} · ${CANLI_KAYNAK}`
        : `${saatBicimle(veri.zaman)} itibarıyla · ${veri.kaynak ?? ""}`;
    $("gostergeler").innerHTML = gostergeler.map(gostergeHtml).join("");
    const notlu = gostergeler.filter((g) => g.aciklama);
    $("gosterge-notu").textContent = notlu.map((g) => `* ${g.ad}: ${g.aciklama}`).join(" ");
    $("gosterge-notu").hidden = notlu.length === 0;

    const { yukselenler, dusenler } = enCokDegisenler(hisseler, ILK_N);
    const bos = '<li class="soluk">Yok</li>';
    $("yukselenler").innerHTML = yukselenler.map(hareketliHtml).join("") || (veri ? bos : "");
    $("dusenler").innerHTML = dusenler.map(hareketliHtml).join("") || (veri ? bos : "");
    listeyiCiz();

    const enYeni = hisseler.map((h) => h.tarih).filter(Boolean).sort().at(-1);
    $("dipnot").textContent = veri
      ? `Değişim, bir önceki işlem gününün kapanışına göredir. Son işlem günü: ${tarihBicimle(enYeni)}.` +
        (veri.eksik?.length ? ` Fiyatı alınamayan: ${veri.eksik.join(", ")}.` : "")
      : "";
  }

  kutu.addEventListener("input", listeyiCiz);
  sirala.addEventListener("change", listeyiCiz);
  async function karneCiz() {
    if (!karneGetir) return;
    let karne = null;
    try { karne = await karneGetir(); } catch { return; } // kart yalnız gizli kalır
    $("karne").innerHTML = karneKartiHtml(karne);
    $("karne").hidden = false;
  }

  kok.addEventListener("click", (e) => {
    const yer = e.target.closest("tr[data-sembol], li[data-sembol]");
    if (!yer) return;
    e.preventDefault();
    hisseAc(yer.dataset.sembol);
  });

  async function yenile() {
    // Beklenen değişim ozet.json'da (tahmin adımı yazar); alınamazsa sütun tire kalır.
    try { ozet = (ozetGetir && (await ozetGetir())) || {}; } catch { ozet = {}; }
    try {
      veri = await piyasaGetir();
      mesajGoster(veri ? null : VERI_YOK);
    } catch (hata) {
      mesajGoster(hata?.message ?? String(hata));
    }
    ciz();
    // Karne günde bir (kapanışta) değişir: dakikalık anlık yenilemelerde saatte bir istenir.
    if (Date.now() - karneZamani > 3_600_000) { karneZamani = Date.now(); await karneCiz(); }
  }

  await yenile();
  return { yenile };
}
