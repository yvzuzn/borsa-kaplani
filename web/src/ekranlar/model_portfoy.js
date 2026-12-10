// Model portföy ekranı: uygulamanın önerileriyle, önceden yazılmış kurallarla kâğıt üstünde
// işlem yapan portföy (python -m src.sanal_portfoy → sanal_portfoy.json). Geçmişe dönük
// doldurma yok: ilk kapanış çalışmasında başlar, her akşam bir gün ilerler.
import { htmlKac as kac, sayiBicimle, tarihBicimle, tlBicimle, tonu, yuzdeBicimle } from "../bicim.js";
import { HISSE_ADLARI } from "../hisse_adlari.js";
import { portfoySeciciHtml } from "../portfoy_secici.js";
import { tahminAdresi } from "../yonlendirme.js";
import { UYARI_METNI } from "../ayarlar.js";

const BASLAMADI = "Model portföy ilk kapanış çalışmasında başlar (iş günleri 18:45). " +
  "100.000 TL sanal nakitle başlar, ilk alışları ertesi gün açılışta yapar.";
const sayiMi = (x) => typeof x === "number" && Number.isFinite(x);

const SABLON = `
  <header class="ust ust-duz">
    <p class="marka">Borsa Kaplanı</p>
    <h1 class="ekran-adi">Model portföy</h1>
    ${portfoySeciciHtml("model")}
  </header>
  <main class="icerik model-portfoy">
    <p class="not deneme-notu">Gerçek para yok. Uygulama kendi önerileriyle, aşağıdaki sabit kurallara
      göre kendi kendine alıp satar; sonuç BIST 100 ile karşılaştırılır.</p>
    <p class="mesaj" data-alan="mesaj" role="status" hidden></p>
    <div data-alan="govde" hidden>
      <section class="toplam" aria-label="Model portföy toplamı">
        <p class="toplam-etiket">Güncel değer</p>
        <p class="toplam-deger" data-alan="deger">–</p>
        <dl class="toplam-alt">
          <div><dt>Model getirisi</dt><dd data-alan="getiri">–</dd></div>
          <div><dt>BIST 100</dt><dd data-alan="endeks">–</dd></div>
        </dl>
        <p class="not" data-alan="fark"></p>
        <p class="not" data-alan="donem"></p>
      </section>

      <section class="kart" data-alan="grafik" hidden>
        <h2>Model ve BIST 100</h2>
        <div class="model-grafik" data-alan="grafik-svg"></div>
        <p class="not"><span class="cizgi-anahtar portfoy"></span> Model
          <span class="cizgi-anahtar endeks"></span> BIST 100 (başlangıç = 100)</p>
      </section>

      <section>
        <h2>Hisseler</h2>
        <p class="bos" data-alan="hisseler-bos" hidden>Henüz hisse yok.</p>
        <table class="izleme portfoy" data-alan="hisseler">
          <thead><tr><th scope="col">Hisse</th><th scope="col">Değer</th><th scope="col">K/Z</th></tr></thead>
          <tbody></tbody>
        </table>
        <p class="not" data-alan="nakit"></p>
      </section>

      <section data-alan="emirler-bolum">
        <h2>Sonraki açılışta</h2>
        <ul class="islemler" data-alan="emirler"></ul>
      </section>

      <section data-alan="islemler-bolum">
        <h2>İşlemler</h2>
        <ul class="islemler" data-alan="islemler"></ul>
      </section>

      <details class="kart bolum">
        <summary><span class="bolum-baslik">Kurallar</span></summary>
        <ol class="bolum-govde kurallar" data-alan="kurallar"></ol>
      </details>
    </div>
    <p class="uyari">${UYARI_METNI}</p>
  </main>
`;

const G = 360;
const Y = 160;
const PAY = 8;

/** Model değeri ve BIST 100, ilk gün = 100 olacak biçimde iki çizgi. */
export function karsilastirmaSvg(gunluk) {
  const ilkDeger = gunluk.find((g) => sayiMi(g.deger))?.deger;
  const ilkEndeks = gunluk.find((g) => sayiMi(g.endeks))?.endeks;
  const model = gunluk.map((g, i) => [i, sayiMi(g.deger) && ilkDeger ? (g.deger / ilkDeger) * 100 : null]);
  const endeks = gunluk.map((g, i) => [i, sayiMi(g.endeks) && ilkEndeks ? (g.endeks / ilkEndeks) * 100 : null]);
  const hepsi = [...model, ...endeks].map(([, v]) => v).filter(sayiMi);
  const enAz = Math.min(...hepsi, 100);
  const enCok = Math.max(...hepsi, 100);
  const aralik = enCok - enAz || 1;
  const x = (i) => PAY + (gunluk.length > 1 ? i / (gunluk.length - 1) : 0) * (G - 2 * PAY);
  const y = (v) => PAY + (1 - (v - enAz) / aralik) * (Y - 2 * PAY);
  const cizgi = (noktalar, ad) => {
    const n = noktalar.filter(([, v]) => sayiMi(v));
    if (n.length < 2) return "";
    return `<polyline class="${ad}" data-cizim="${ad}" points="${n.map(([i, v]) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ")}" />`;
  };
  return `<svg viewBox="0 0 ${G} ${Y}" role="img" aria-label="Model portföy ile BIST 100'ün başlangıçtan bu yana seyri" preserveAspectRatio="none">
  <line class="taban" x1="0" x2="${G}" y1="${y(100).toFixed(1)}" y2="${y(100).toFixed(1)}" />
  ${cizgi(endeks, "endeks")}
  ${cizgi(model, "portfoy")}
</svg>`;
}

function farkMetni(o) {
  if (!sayiMi(o.fark_puan)) return "BIST 100 karşılaştırması ilk endeks kaydından sonra görünür.";
  const p = sayiBicimle(Math.abs(o.fark_puan), 1);
  if (o.fark_puan > 0) return `BIST 100'ü ${p} puan geçti.`;
  if (o.fark_puan < 0) return `BIST 100'ün ${p} puan gerisinde.`;
  return "BIST 100 ile aynı.";
}

const hisseLinki = (s) => `<a href="${kac(tahminAdresi(s))}">${kac(s)}</a>`;

export async function modelPortfoyEkraniKur(kok, { sanalPortfoyGetir }) {
  kok.innerHTML = SABLON;
  const $ = (alan) => kok.querySelector(`[data-alan="${alan}"]`);

  function mesaj(metin) {
    $("mesaj").textContent = metin;
    $("mesaj").hidden = false;
    $("govde").hidden = true;
  }

  function ciz(veri) {
    const { durum, ozet: o, kurallar = [] } = veri;
    $("mesaj").hidden = true;
    $("govde").hidden = false;

    $("deger").textContent = tlBicimle(o.deger);
    $("getiri").textContent = yuzdeBicimle(o.getiri_yuzde);
    $("getiri").dataset.ton = tonu(o.getiri_yuzde);
    $("endeks").textContent = yuzdeBicimle(o.endeks_yuzde);
    $("endeks").dataset.ton = tonu(o.endeks_yuzde);
    $("fark").textContent = farkMetni(o);
    $("fark").dataset.ton = tonu(o.fark_puan);
    const satis = o.satis_sayisi ? ` ${o.satis_sayisi} satıştan ${o.kazanan} kârlı.` : "";
    $("donem").textContent = `${tarihBicimle(o.baslangic)} başlangıç, son güncelleme ${tarihBicimle(o.son_gun)} kapanışı.${satis}`;

    const gunluk = durum.gunluk ?? [];
    $("grafik").hidden = gunluk.length < 2;
    $("grafik-svg").innerHTML = gunluk.length < 2 ? "" : karsilastirmaSvg(gunluk);

    const pozisyonlar = durum.pozisyonlar ?? [];
    $("hisseler-bos").hidden = pozisyonlar.length > 0;
    $("hisseler").hidden = pozisyonlar.length === 0;
    $("hisseler").querySelector("tbody").innerHTML = pozisyonlar.map((p) => {
      const fiyat = sayiMi(p.son_fiyat) ? p.son_fiyat : p.alis_fiyati;
      const deger = p.adet * fiyat;
      const kz = deger - p.maliyet;
      const kzYuzde = p.maliyet ? (kz / p.maliyet) * 100 : null;
      return `<tr data-sembol="${kac(p.sembol)}">
        <td class="sembol">${hisseLinki(p.sembol)}<small>${p.adet} adet, alış ${sayiBicimle(p.alis_fiyati, 2)} (${tarihBicimle(p.alis_tarihi)})</small></td>
        <td class="sayi">${sayiBicimle(deger, 2)}</td>
        <td class="sayi" data-ton="${tonu(kz)}">${kz > 0 ? "+" : ""}${sayiBicimle(kz, 2)}<small>${yuzdeBicimle(kzYuzde)}</small></td>
      </tr>`;
    }).join("");
    $("nakit").textContent = `Nakit: ${tlBicimle(durum.nakit)}`;

    const emirler = durum.emirler ?? [];
    $("emirler").innerHTML = emirler.length
      ? emirler.map((e) => `<li data-ton="${e.tur === "alis" ? "yukselis" : "dusus"}">
          <strong>${e.tur === "alis" ? "Al" : "Sat"} ${hisseLinki(e.sembol)}</strong>
          ${HISSE_ADLARI[e.sembol] ? `<small>${kac(HISSE_ADLARI[e.sembol])}</small>` : ""}
          <small>${kac(e.neden)}</small></li>`).join("")
      : '<li class="soluk">Değişiklik yok, hisseler tutuluyor.</li>';

    const islemler = [...(durum.islemler ?? [])].reverse();
    $("islemler-bolum").hidden = islemler.length === 0;
    $("islemler").innerHTML = islemler.map((i) => `<li>
        <strong>${tarihBicimle(i.tarih)} · ${i.tur === "alis" ? "Alış" : "Satış"} ${hisseLinki(i.sembol)}</strong>
        <small>${i.adet} adet × ${sayiBicimle(i.fiyat, 2)} = ${tlBicimle(i.tutar)}${
          sayiMi(i.kz) ? ` · <span data-ton="${tonu(i.kz)}">${i.kz > 0 ? "+" : ""}${tlBicimle(i.kz)}</span>` : ""}</small>
        <small>${kac(i.neden ?? "")}</small></li>`).join("");

    $("kurallar").innerHTML = kurallar.map((k) => `<li>${kac(k)}</li>`).join("");
  }

  async function yenile() {
    let veri;
    try {
      veri = await sanalPortfoyGetir();
    } catch (hata) {
      mesaj(hata?.message ?? String(hata));
      return;
    }
    if (!veri) mesaj(BASLAMADI);
    else ciz(veri);
  }

  await yenile();
  return { yenile };
}
