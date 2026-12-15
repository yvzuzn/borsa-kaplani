// Performans ekranı: uygulamanın kendi tahminlerinin canlı karnesi (karne.json).
// Her akşam yayınlanan tahminler arşivlenir, vadesi gelince gerçek kapanışla puanlanır.
// Günlük / haftalık / aylık gelişim; yazı-tura ve "hep yükselecek" referanslarıyla.
import { htmlKac as kac, sayiBicimle, tarihBicimle, tonu, yuzdeBicimle } from "../bicim.js";
import { donemAdi, guvenTablosuHtml, karneDurumu, karneGrafigiSvg, temelKarnesiHtml, ufukAdi } from "../karne.js";
import { goreliKartiHtml, gunlukHtml, hatalarHtml, ogrenmeKartiHtml } from "../ogrenme.js";
import { UYARI_METNI } from "../ayarlar.js";

const UFUKLAR = [1, 5];
const DONEMLER = { gunluk: "Günlük", haftalik: "Haftalık", aylik: "Aylık" };
const oran = (x) => (x === null || x === undefined ? "–" : `%${Math.round(x)}`);
const oran1 = (x) => (x === null || x === undefined ? "–" : `%${sayiBicimle(x, 1)}`);
const getiri = (x) => `<span data-ton="${tonu(x)}">${yuzdeBicimle(x)}</span>`;

const SABLON = `
  <header class="ust">
    <p class="marka">Borsa Kaplanı</p>
    <h1 class="ekran-adi">Performans</h1>
    <p class="piyasa-zaman" data-alan="zaman"></p>
  </header>
  <main class="icerik performans">
    <div class="araliklar ufuk-sec" role="group" aria-label="Hangi tahminler">
      ${UFUKLAR.map((u) => `<button type="button" data-ufuk="${u}" aria-pressed="false">${ufukAdi(u)} tahminleri</button>`).join("")}
    </div>
    <p class="mesaj" data-alan="durum" role="status" hidden></p>
    <div data-alan="sonuclar" hidden>
      <section class="kart karne-toplam" data-alan="toplam"></section>
      <h2 class="bolum-adi">Gelişim</h2>
      <div class="araliklar donem-sec" role="group" aria-label="Dönem">
        ${Object.entries(DONEMLER).map(([k, ad]) => `<button type="button" data-donem="${k}" aria-pressed="false">${ad}</button>`).join("")}
      </div>
      <div class="karne-grafik-kap" data-alan="grafik"></div>
      <p class="karne-lejant"><span class="lejant model"></span> Yön isabeti
        <span class="lejant referans"></span> Hep "yükselecek" deseydik
        <span class="lejant yari"></span> Yazı-tura</p>
      <div class="tablo-kap"><table class="backtest">
        <thead><tr><th scope="col">Dönem</th><th scope="col" class="sayi">Tahmin</th>
          <th scope="col" class="sayi">Yön isabeti</th><th scope="col" class="sayi">Hep yük.</th>
          <th scope="col" class="sayi">İlk 10 / tümü</th></tr></thead>
        <tbody data-alan="donemler"></tbody>
      </table></div>
      <h2 class="bolum-adi">Etikete göre ne oldu?</h2>
      <div class="tablo-kap"><table class="backtest">
        <thead><tr><th scope="col">Dediğimiz</th><th scope="col" class="sayi">Tahmin</th>
          <th scope="col" class="sayi">Yükselen</th><th scope="col" class="sayi">Ort. değişim</th></tr></thead>
        <tbody data-alan="etiketler"></tbody>
      </table></div>
    </div>
    <section data-alan="guven-kap">
      <h2 class="bolum-adi">Ne kadar emin olunca ne kadar tuttu?</h2>
      <div class="araliklar guven-sec" role="group" aria-label="Hangi sonuçlar">
        <button type="button" data-guven="canli" aria-pressed="false">Canlı karne</button>
        <button type="button" data-guven="gecmis" aria-pressed="false">Geçmiş test</button>
      </div>
      <div data-alan="guven"></div>
    </section>
    <section data-alan="ogrenme-kap" hidden>
      <h2 class="bolum-adi">Hatalardan öğrenme</h2>
      <div class="kart ogrenme-kart" data-alan="ogrenme"></div>
      <div data-alan="goreli-kap" hidden>
        <h2 class="bolum-adi">Piyasadan iyi gidecekler</h2>
        <div class="kart ogrenme-kart" data-alan="goreli"></div>
      </div>
      <h2 class="bolum-adi">Nerede yanıldı?</h2>
      <div class="araliklar hata-sec" role="group" aria-label="Hangi sonuçlar">
        <button type="button" data-hata="gecmis" aria-pressed="false">Geçmiş test</button>
        <button type="button" data-hata="canli" aria-pressed="false">Canlı karne</button>
      </div>
      <div data-alan="hatalar"></div>
      <h2 class="bolum-adi">Ayar günlüğü</h2>
      <ol class="ogrenme-gunluk" data-alan="gunluk"></ol>
    </section>
    <section data-alan="temel-karne-kap" hidden>
      <h2 class="bolum-adi">Temel analiz kuralları (canlı)</h2>
      <div data-alan="temel-karne"></div>
    </section>
    <p class="dipnot" data-alan="not"></p>
    <p class="uyari">${UYARI_METNI}</p>
  </main>
`;

function toplamHtml(t, ufuk) {
  const ad = ufukAdi(ufuk).toLocaleLowerCase("tr-TR");
  const mae = t.mae === null || t.mae === undefined ? "" : `
    <div class="karne-satir"><span>Beklenen % hatası (ort.)</span><strong>${sayiBicimle(t.mae, 2)} puan</strong>
      <small>"Değişmez" deseydik ${sayiBicimle(t.mae_ref, 2)} puan · küçük olan iyi</small></div>`;
  const brier = t.brier === null || t.brier === undefined ? "" : `
    <div class="karne-satir"><span>İhtimal skoru (Brier)</span><strong>${sayiBicimle(t.brier, 3)}</strong>
      <small>Yazı-tura ${sayiBicimle(t.brier_ref, 3)} · küçük olan iyi</small></div>`;
  return `
    <p class="karne-baslik">Tüm ${ad} tahminleri · ${t.n.toLocaleString("tr-TR")} tahmin</p>
    <div class="karne-satir buyuk"><span>Yön isabeti</span><strong>${oran(t.yon_isabet)}</strong>
      <small>${t.yon_n.toLocaleString("tr-TR")} kararlı tahmin · yazı-tura %50 · hep "yükselecek" deseydik ${oran(t.hep_yukari)}</small></div>
    <div class="karne-satir"><span>Listenin ilk 10'u (ort.)</span><strong>${getiri(t.ilk10_getiri)}</strong>
      <small>Tüm hisseler ${getiri(t.tum_getiri)} · son 10 ${getiri(t.son10_getiri)}</small></div>
    ${mae}${brier}`;
}

const donemSatiri = (d, tur) => `<tr>
  <td>${kac(donemAdi(d.donem, tur))}</td><td class="sayi">${sayiBicimle(d.n, 0)}</td>
  <td class="sayi"><strong>${oran(d.yon_isabet)}</strong></td><td class="sayi">${oran(d.hep_yukari)}</td>
  <td class="sayi">${getiri(d.ilk10_getiri)} / ${getiri(d.tum_getiri)}</td></tr>`;

const etiketSatiri = (e) => `<tr><td>${kac(e.etiket)}</td><td class="sayi">${sayiBicimle(e.n, 0)}</td>
  <td class="sayi">${oran1(e.yukselen)}</td><td class="sayi">${e.n ? getiri(e.ort_getiri) : "–"}</td></tr>`;

export async function performansEkraniKur(kok, { karneGetir, ogrenmeGetir = async () => null }) {
  kok.innerHTML = SABLON;
  const $ = (alan) => kok.querySelector(`[data-alan="${alan}"]`);
  let karne = null;
  let ogrenme = null;
  let hataKaynak = "gecmis";
  let guvenKaynak = "canli";
  let ufuk = 1;
  let donem = "gunluk";
  let hata = null;

  function basili(sec, deger, ad) {
    kok.querySelectorAll(`${sec} button`).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset[ad] === String(deger))));
  }

  function ogrenmeCiz() {
    basili(".hata-sec", hataKaynak, "hata");
    const u = ogrenme?.ufuklar?.[ufuk];
    $("ogrenme-kap").hidden = !u;
    if (!u) return;
    const canli = karne?.ufuklar?.[ufuk];
    $("ogrenme").innerHTML = ogrenmeKartiHtml(u, canli?.ogrenme, ufuk);
    const gor = goreliKartiHtml(u.goreli, canli?.goreli, ufuk);
    $("goreli-kap").hidden = !gor;
    $("goreli").innerHTML = gor;
    $("hatalar").innerHTML = hatalarHtml(hataKaynak === "canli" ? canli?.hatalar : u.hatalar, hataKaynak);
    $("gunluk").innerHTML = gunlukHtml(ogrenme.gunluk, ufuk);
  }

  function guvenCiz() {
    basili(".guven-sec", guvenKaynak, "guven");
    const g = karne?.guven_gecmis;
    if (guvenKaynak === "gecmis") {
      const bas = g ? `<p class="dipnot">Geçmiş test: ${g.hisse.toLocaleString("tr-TR")} hisse, ${tarihBicimle(g.bas)} – ${tarihBicimle(g.son)}.
        Her günün ihtimali yalnız o gün sonucu belli olan önceki tahminlerden hesaplandı (walk-forward); canlı karneye karışmaz.</p>` : "";
      $("guven").innerHTML = bas + guvenTablosuHtml(g?.ufuklar?.[ufuk], "gecmis");
    } else {
      $("guven").innerHTML = guvenTablosuHtml(karne?.ufuklar?.[ufuk]?.guven, "canli");
    }
  }

  function ciz() {
    basili(".ufuk-sec", ufuk, "ufuk");
    guvenCiz();
    basili(".donem-sec", donem, "donem");
    ogrenmeCiz();
    $("zaman").textContent = karne?.zaman
      ? `${tarihBicimle(karne.zaman.slice(0, 10))} ${karne.zaman.slice(11, 16)} güncellemesi` : "";
    $("not").textContent = karne?.not ?? "";
    const tk = temelKarnesiHtml(karne?.temel);
    $("temel-karne").innerHTML = tk;
    $("temel-karne-kap").hidden = !tk;
    const d = hata ? { durum: "yok", metin: hata.message ?? String(hata) } : karneDurumu(karne, ufuk);
    $("durum").textContent = d.metin ?? "";
    $("durum").hidden = d.durum === "var";
    $("sonuclar").hidden = d.durum !== "var";
    if (d.durum !== "var") return;
    const u = karne.ufuklar[ufuk];
    $("toplam").innerHTML = toplamHtml(u.toplam, ufuk);
    const liste = u[donem] ?? [];
    $("grafik").innerHTML = karneGrafigiSvg(liste)
      || '<p class="dipnot">Bu dönemde yön isabeti ölçülecek kararlı tahmin yok.</p>';
    $("donemler").innerHTML = [...liste].reverse().map((x) => donemSatiri(x, donem)).join("");
    $("etiketler").innerHTML = (u.etiketler ?? []).map(etiketSatiri).join("");
  }

  kok.addEventListener("click", (e) => {
    const b = e.target.closest("button[data-ufuk], button[data-donem], button[data-hata], button[data-guven]");
    if (!b) return;
    if (b.dataset.ufuk) ufuk = Number(b.dataset.ufuk);
    if (b.dataset.donem) donem = b.dataset.donem;
    if (b.dataset.hata) hataKaynak = b.dataset.hata;
    if (b.dataset.guven) guvenKaynak = b.dataset.guven;
    ciz();
  });

  async function yenile() {
    hata = null;
    const [k, o] = await Promise.allSettled([karneGetir(), ogrenmeGetir()]);
    if (k.status === "fulfilled") karne = k.value; else { hata = k.reason; karne = null; }
    ogrenme = o.status === "fulfilled" ? o.value : null;
    ciz();
  }

  await yenile();
  return { yenile };
}
