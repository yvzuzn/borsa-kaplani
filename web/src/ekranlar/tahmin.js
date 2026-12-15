// Tahmin ekranı: en iyi modelin 5–20 günlük bandı, yön olasılığı, kısa/uzun vade
// görünümü, mum formasyonu ve modellerin geçmiş başarısı. Sonuç süslenmez:
// model geçmişte işe yaramadıysa bu açıkça yazılır.
import { TAHMIN_UYARISI, VARSAYILAN_TAHMIN_GUNU } from "../ayarlar.js";
import { htmlKac as kac, sayiBicimle, tarihBicimle, tlBicimle, tonu, yuzdeBicimle } from "../bicim.js";
import { bantGunu, beklenenMetni, ozellikAdi, tahminGrafigiSvg, UFUK_SECENEKLERI, yonMetni } from "../tahmin.js";
import { hisseAra } from "../hisse_adlari.js";
import { VeriYokHatasi } from "../veri.js";
import { gelismeKartiHtml } from "../gelisme.js";
import { analizKartiHtml, mumKartiHtml, mumKataloguHtml } from "../mum.js";
import {
  goreliEtiketi, ihtimalEtiketi, SIRA_OLCUTLERI, SIRA_UFUKLARI, tahminSiralamasi, VARSAYILAN_SIRA_UFKU,
} from "../siralama.js";
import { tahminAdresi } from "../yonlendirme.js";
import { temelKartiHtml, temelOzeti } from "../temel.js";

const isaretli = (n) => (n > 0 ? `+${n}` : `${n}`);
const ton = (g) => (g === "Olumlu görünüm" ? "yukselis" : g === "Olumsuz görünüm" ? "dusus" : "notr");
const yuzde = (n, b = 1) => (n === null || n === undefined ? "–" : `%${sayiBicimle(n, b)}`);

// Dosyada bunlar yoksa eski ya da yarım üretilmiş demektir.
const GEREKEN_ALANLAR = ["model", "bant", "gecmis", "yon", "backtest", "sinyal", "mum"];
class EskiDosyaHatasi extends Error {
  constructor(sembol) {
    super(`${sembol} için tahmin dosyası eski ya da eksik. Tahminler yeniden üretilince düzelir.`);
  }
}

/** Katlanabilir gerekçe bölümü: başlık + tek satırlık özet (kapalıyken de bilgi verir). */
function bolumHtml(ad, baslik, icerik, gizli = false) {
  return `<details class="kart bolum" data-bolum="${ad}"${gizli ? " hidden" : ""}>
    <summary><span class="bolum-baslik">${baslik}</span><span class="bolum-ozet" data-ozet="${ad}"></span></summary>
    <div class="bolum-govde">${icerik}</div>
  </details>`;
}

const SABLON = `
  <header class="ust">
    <p class="marka">Borsa Kaplanı</p>
    <h1 class="ekran-adi">Tahmin</h1>
    <div class="tahmin-arama">
      <label class="gizli" for="tahmin-hisse">Hisse ara (kod ya da şirket adı)</label>
      <input id="tahmin-hisse" class="hisse-secici" type="search" autocomplete="off" autocapitalize="characters"
        spellcheck="false" enterkeyhint="search" placeholder="Kod ya da şirket adı yaz"
        role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="tahmin-oneriler">
      <ul class="oneriler" id="tahmin-oneriler" data-alan="tahmin-oneriler" role="listbox" hidden></ul>
    </div>
  </header>
  <main class="icerik tahmin" data-alan="icerik">
    <p class="mesaj" data-alan="mesaj" role="status" hidden></p>
    <section class="siralama" data-alan="siralama" hidden>
      <h2 class="sira-baslik" data-alan="sira-baslik">Yükselme ihtimaline göre</h2>
      <div class="araliklar sira-olcut" data-alan="sira-olcut" role="group" aria-label="Neye göre sırala" hidden>
        <button type="button" data-sira-olcut="yukselme" aria-pressed="true">Yükselme ihtimali</button>
        <button type="button" data-sira-olcut="goreli" aria-pressed="false">Piyasadan iyi gidecekler</button>
      </div>
      <div class="araliklar sira-ufuk" role="group" aria-label="Ne zamana göre sırala">
        ${SIRA_UFUKLARI.map((g) => `<button type="button" data-sira-ufuk="${g}" aria-pressed="false">${
          g === 1 ? "Yarın" : `${g} iş günü`}</button>`).join("")}
      </div>
      <p class="seans-ici-notu" data-alan="sira-seans-ici" hidden></p>
      <p class="mesaj" data-alan="sira-mesaj" role="status" hidden></p>
      <ol class="sira-liste" data-alan="sira-liste"></ol>
      <p class="not" data-alan="sira-not"></p>
    </section>
    <div data-alan="govde" hidden>
      <a class="geri" href="#/tahmin">‹ Sıralı liste</a>
      <section class="baslik">
        <h2 data-alan="sembol">–</h2>
        <p class="tarih" data-alan="tarih"></p>
        <p class="seans-ici-notu" data-alan="seans-ici-notu" hidden></p>
      </section>

      <!-- 1) Tek bakışta sonuç: ölçülmüş yükselme ihtimali + beklenen % (Yarın / 5 iş günü) -->
      <section class="kart sonuc" data-alan="sonuc" hidden>
        <div class="sonuc-ufuklar" data-alan="sonuc-ufuklar"></div>
        <p class="not" data-alan="sonuc-not"></p>
      </section>

      <!-- 2) Kısa / uzun vade görünümü (gerekçeleri aşağıda "Göstergeler" bölümünde) -->
      <section class="kart vadeler" data-alan="vadeler">
        <div class="vade" data-alan="kisa" data-guven="dusuk"></div>
        <div class="vade" data-alan="uzun" data-guven="dusuk"></div>
      </section>

      <!-- 3) Gerekçeler: her konu katlanabilir bir bölüm. Yeni bölüm eklemek için
           bolumHtml(...) ile bir <details class="kart bolum"> ekleyin; özetini bolumOzeti() yazar. -->
      <h3 class="bolumler-baslik">Neden? Ayrıntılar</h3>
      <div class="bolumler" data-alan="bolumler">
        ${bolumHtml("analiz", "Analiz puanı", `<div class="analiz" data-alan="analiz" hidden></div>`, true)}

        ${bolumHtml("gostergeler", "Göstergeler", `
          <h4>Kısa vade (1–10 gün)</h4>
          <p class="not guven-notu" data-alan="kisa-dogrulama"></p>
          <ul class="gerekceler" data-alan="kisa-gerekceler"></ul>
          <h4>Uzun vade (3–12 ay)</h4>
          <p class="not guven-notu" data-alan="uzun-dogrulama"></p>
          <ul class="gerekceler" data-alan="uzun-gerekceler"></ul>`)}

        ${bolumHtml("temel", "Bilanço ve temel analiz", `<div data-alan="temel"></div>`, true)}

        ${bolumHtml("fiyat-araligi", "Fiyat aralığı", `
          <div data-alan="bant-kart" data-guven="dusuk">
            <div class="araliklar" role="group" aria-label="Kaç gün sonrası">
              ${UFUK_SECENEKLERI.map((g) => `<button type="button" data-gun="${g}" aria-pressed="false">${g} gün</button>`).join("")}
            </div>
            <div class="tahmin-grafik" data-alan="grafik"></div>
            <ul class="lejant">
              <li><i class="renk renk-gecmis"></i>Kapanış</li>
              <li><i class="renk renk-tahmin-bant"></i>%80 olasılıklı aralık</li>
            </ul>
            <p class="aralik" data-alan="aralik"></p>
            <p class="not guven-notu" data-alan="aralik-guven"></p>
            <p class="not">Kullanılan model: <strong data-alan="model"></strong>. <span data-alan="model-not"></span></p>
          </div>`)}

        ${bolumHtml("modeller", "Tahmin modelleri", `
          <div class="alt-bolum beklenen" data-alan="beklenen" hidden>
            <h4>Beklenen değişim</h4>
            <div data-alan="beklenen-satirlar"></div>
            <p class="not" data-alan="beklenen-aciklama"></p>
          </div>
          <div class="alt-bolum" data-alan="ertesi" data-guven="dusuk" hidden>
            <h4>Ertesi gün</h4>
            <p class="yon-olasilik" data-alan="ertesi-yon"></p>
            <p class="not" data-alan="ertesi-guven"></p>
            <p class="aralik" data-alan="ertesi-aralik"></p>
            <p class="not" data-alan="ertesi-isabet"></p>
          </div>
          <div class="alt-bolum" data-alan="yon" data-guven="dusuk">
            <h4>5 günlük yön</h4>
            <p class="yon-olasilik" data-alan="yon-metin"></p>
            <p class="not" data-alan="yon-guven"></p>
            <details>
              <summary>Modelin en çok baktığı göstergeler</summary>
              <ol data-alan="ozellikler"></ol>
              <p class="not">Bu liste modelin neye baktığını gösterir, işe yaradığını göstermez.</p>
            </details>
          </div>`)}

        ${bolumHtml("mum", "Mum grafiği", `
          <div data-alan="mum"></div>
          <details class="mum-katalog" data-alan="mum-katalog">
            <summary>Tüm mum formasyonları ve BIST'teki geçmiş başarıları</summary>
            <div data-alan="mum-katalog-icerik"><p class="not">Yükleniyor…</p></div>
          </details>`)}

        ${bolumHtml("haberler", "Haberler", `<div class="gelisme" data-alan="gelisme"></div>`, true)}

        ${bolumHtml("gecmis-basari", "Geçmiş başarı", `
          <p class="not" data-alan="backtest-donem"></p>
          <div class="tablo-kap">
            <table class="backtest" data-alan="backtest">
              <thead><tr>
                <th scope="col">Model</th><th scope="col">Ort. hata</th><th scope="col">Yön</th>
                <th scope="col">%80 aralık tuttu</th><th scope="col">Sonuç</th>
              </tr></thead>
              <tbody></tbody>
            </table>
          </div>
          <p class="not" data-alan="coklu-test"></p>`)}
      </div>
    </div>
    <p class="uyari tahmin-uyari" data-alan="uyari">${TAHMIN_UYARISI}</p>
  </main>
`;

// Seans içi tahmin (Yavuz 2026-12-15: ertesi gün tahmini 16.30'da hazır olsun). Zaman İstanbul
// saatiyle ISO yazılır ("2026-12-15T15:30:12+03:00") → "15.30".
const saatYaz = (iso) => iso.slice(11, 16).replace(":", ".");
const seansIciNotu = (iso) => `Bu tahmin seans bitmeden, saat ${saatYaz(iso)} fiyatıyla yapıldı (bugünkü ` +
  `mum henüz kapanmadı). Akşam kapanıştan sonra kesin kapanış fiyatıyla yeniden hesaplanır; ` +
  `ihtimaller biraz değişebilir.`;

export async function tahminEkraniKur(kok, {
  listeGetir, tahminGetir, gelismeGetir = null, ozetGetir = null, mumKataloguGetir = null, adresGit = null, depo,
  sembol: istenen = null,
}) {
  kok.innerHTML = SABLON;
  const $ = (alan) => kok.querySelector(`[data-alan="${alan}"]`);
  const secici = kok.querySelector("#tahmin-hisse");
  const oneriKutusu = kok.querySelector('[data-alan="tahmin-oneriler"]');
  let liste = [];
  let veri = null;
  let gun = VARSAYILAN_TAHMIN_GUNU;
  let istekNo = 0;
  let siraUfku = Number(depo.oku("tahmin-sira-ufku")) || VARSAYILAN_SIRA_UFKU;
  if (!SIRA_UFUKLARI.includes(siraUfku)) siraUfku = VARSAYILAN_SIRA_UFKU;
  let siraOlcut = depo.oku("tahmin-sira-olcut");
  if (!SIRA_OLCUTLERI.includes(siraOlcut)) siraOlcut = "yukselme";
  let ozetler = null;

  function mesajGoster(metin) {
    $("mesaj").textContent = metin ?? "";
    $("mesaj").hidden = !metin;
  }

  // Kapalı bölüm başlığındaki tek satırlık özet.
  function bolumOzeti(ad, metin) {
    const yer = kok.querySelector(`[data-ozet="${ad}"]`);
    if (yer) yer.textContent = metin ?? "";
  }

  // En üstteki sonuç: sıralı listedeki kartla aynı ölçülmüş ihtimal + beklenen %.
  function sonucSutunu(ufuk, y, b) {
    const ihtimal = typeof y?.gerceklesen === "number" ? y.gerceklesen : null;
    const etiket = ihtimalEtiketi(ihtimal);
    const ad = ufuk === 1 ? "Yarın" : `${ufuk} iş günü`;
    const beklenenTon = b ? tonu(Math.round(b.yuzde * 10)) : "notr";
    const oz = ozetler?.[veri?.sembol]?.beklenen;
    const gor = typeof oz?.[`goreli_${ufuk}`] === "number" ? oz[`goreli_${ufuk}`] : null;
    const gorSira = oz?.[`goreli_sira_${ufuk}`];
    return `<div class="sonuc-ufuk">
      <p class="sonuc-adi">${ad}</p>
      <p class="sonuc-ihtimal" data-ton="${etiket?.ton ?? "notr"}">${ihtimal === null ? "–" : `%${Math.round(ihtimal)}`}</p>
      <p class="sonuc-etiket" data-ton="${etiket?.ton ?? "notr"}">${kac(etiket?.metin ?? "İhtimal yok")}</p>
      ${b ? `<p class="sonuc-beklenen">Beklenen <strong data-ton="${beklenenTon}">${yuzdeBicimle(b.yuzde)}</strong></p>
      <p class="sonuc-aralik">${tlBicimle(b.alt)} – ${tlBicimle(b.ust)}</p>` : ""}
      ${gor === null ? "" : `<p class="sonuc-goreli" data-ton="${goreliEtiketi(gor) ? "yukselis" : "notr"}">Piyasadan iyi gitme %${
        Math.round(gor)}${typeof gorSira === "number" ? ` · ${gorSira}. sırada` : ""}</p>`}
    </div>`;
  }

  function sonucCiz() {
    const gunler = veri.beklenen?.gunler ?? [];
    const yonler = { 1: veri.ertesi_gun?.yon, 5: veri.yon?.ufuk === 5 ? veri.yon : null };
    const sutunlar = SIRA_UFUKLARI.map((u) => {
      const y = yonler[u];
      const b = gunler.find((g) => g.ufuk === u) ?? null;
      const gor = typeof ozetler?.[veri.sembol]?.beklenen?.[`goreli_${u}`] === "number";
      return typeof y?.gerceklesen === "number" || b || gor ? sonucSutunu(u, y, b) : "";
    }).filter(Boolean);
    $("sonuc").hidden = sutunlar.length === 0;
    $("sonuc-ufuklar").innerHTML = sutunlar.join("");
    const ornek = veri.yon?.gerceklesen_ornek ?? veri.ertesi_gun?.yon?.gerceklesen_ornek ?? 40;
    const notlar = [["Yarın", veri.ertesi_gun?.yon?.ogrenme_notu], ["5 iş günü", veri.yon?.ogrenme_notu]]
      .filter(([, n]) => n).map(([ad, n]) => `${ad}: ${n}`);
    $("sonuc-not").textContent = `Yüzde: model geçmiş 2 yılda bugünküne en yakın olasılığı verdiği ${ornek} ` +
      `günde fiyatın gerçekten yükseldiği oran. Altındaki aralık %80 olasılıklı fiyat aralığı.` +
      (notlar.length ? ` ${notlar.join(" ")}` : "");
  }

  function bandiCiz() {
    kok.querySelectorAll("[data-gun]").forEach((d) =>
      d.setAttribute("aria-pressed", String(Number(d.dataset.gun) === gun)));
    $("grafik").innerHTML = tahminGrafigiSvg(veri.gecmis, veri.bant, gun);
    const b = bantGunu(veri.bant, gun);
    if (!b) {
      $("aralik").textContent = `${gun} gün için aralık yok.`;
      $("bant-kart").dataset.guven = "dusuk";
      $("aralik-guven").textContent = "";
      bolumOzeti("fiyat-araligi", "");
      return;
    }
    $("aralik").textContent =
      `${gun} iş günü sonra (${tarihBicimle(b.tarih)}): ${tlBicimle(b.alt)} – ${tlBicimle(b.ust)} ` +
      `(%80 olasılıkla). Orta değer ${tlBicimle(b.orta)}.`;
    bolumOzeti("fiyat-araligi", `${gun} iş günü: ${tlBicimle(b.alt)} – ${tlBicimle(b.ust)}`);
    $("bant-kart").dataset.guven = b.guvenilir === true ? "yuksek" : "dusuk";
    $("aralik-guven").textContent = aralikGuvenMetni(b, `Bu ${gun} günlük aralık`);
  }

  // Aralığın geçmiş isabeti; doğrulama alanı yoksa (eski dosya) "doğrulanmadı".
  function aralikGuvenMetni(a, ad) {
    if (typeof a.guvenilir !== "boolean" || !a.ornek) return "";
    return `${ad} geçmişte ${a.ornek} örnekte ${yuzde(a.isabet, 0)} tuttu (hedef %80).`;
  }

  function kisaDogrulamaMetni(s) {
    const d = s.kisa_dogrulama;
    if (!d) return { guven: false, metin: "" };
    const g = d[s.kisa_gorunum];
    if (!g) {
      return { guven: false, metin: `Nötr: yön iddiası yok. (Geçmiş ${d.toplam_ornek} örnekte test edildi.)` };
    }
    const olay = s.kisa_gorunum === "Olumlu görünüm" ? "yükseldi" : "düştü";
    const temel = `Geçmişte "${s.kisa_gorunum}" dendiği ${g.ornek} kez fiyat ${d.ufuk} iş günü sonra ` +
      `${yuzde(g.isabet, 0)} oranında ${olay}; tüm günlerde bu oran ${yuzde(g.taban, 0)}.`;
    return { guven: Boolean(g.guvenilir), metin: temel };
  }

  function vadeHtml(ad, puan, gorunum) {
    return `<span class="vade-adi">${ad}</span>
      <span class="rozet" data-ton="${ton(gorunum)}">${kac(gorunum)}</span>
      <span class="puan">${isaretli(puan)}</span>`;
  }

  function gerekceHtml(g) {
    return `<li data-ton="${tonu(g.katki)}"><span class="katki">${isaretli(g.katki)}</span> ${kac(g.metin)}</li>`;
  }

  function beklenenSatiri(g) {
    const m = beklenenMetni(g);
    return `<div class="beklenen-satir">
      <p class="beklenen-ufuk">${kac(m.baslik)}</p>
      <p class="beklenen-sayi" data-ton="${m.ton}">${kac(m.sayi)} <span>bekleniyor</span></p>
      <p class="beklenen-aralik">${kac(m.aralik)}</p>
      <p class="not">${kac(g.neden)} ${kac(m.aralikNotu)}</p>
    </div>`;
  }

  function beklenenCiz() {
    const b = veri.beklenen;
    $("beklenen").hidden = !b?.gunler?.length;
    if (!b?.gunler?.length) return;
    $("beklenen-satirlar").innerHTML = b.gunler.map(beklenenSatiri).join("");
    $("beklenen-aciklama").textContent = `Model: ${b.model}. ${b.aciklama}`;
  }

  function ciz() {
    $("govde").hidden = false;
    $("sembol").textContent = veri.sembol;
    const seans = veri.seans_ici?.zaman;
    $("tarih").textContent = seans
      ? `${tarihBicimle(veri.tarih)} saat ${saatYaz(seans)} fiyatı: ${tlBicimle(veri.son_kapanis)}`
      : `${tarihBicimle(veri.tarih)} kapanışı: ${tlBicimle(veri.son_kapanis)}`;
    $("seans-ici-notu").hidden = !seans;
    $("seans-ici-notu").textContent = seans ? seansIciNotu(seans) : "";
    $("model").textContent = veri.model.ad;
    $("model-not").textContent = veri.model.not;
    sonucCiz();
    beklenenCiz();
    bandiCiz();

    const e = veri.ertesi_gun;
    $("ertesi").hidden = !e;
    if (e) {
      $("ertesi").dataset.guven = e.yon?.anlamli ? "yuksek" : "dusuk";
      $("ertesi-aralik").textContent =
        `${tarihBicimle(e.tarih)} için %80 olasılıkla ${yuzdeBicimle(e.alt_yuzde)} ile ${yuzdeBicimle(e.ust_yuzde)} ` +
        `arası (${tlBicimle(e.alt)} – ${tlBicimle(e.ust)}).`;
      $("ertesi-isabet").textContent =
        `Bu aralık geçmiş ${e.gun_sayisi} işlem gününde ${yuzde(e.isabet, 0)} oranında tuttu ` +
        `(hedef %80). Aralık yönü değil, olası oynaklığı gösterir.`;
      $("ertesi-yon").textContent = e.yon ? yonMetni(e.yon) : "";
      $("ertesi-guven").textContent = !e.yon ? "" : `Geçmiş 2 yılda: ${e.yon.hukum}` +
        (e.yon.olasilik_hukmu ? ` ${e.yon.olasilik_hukmu}` : "");
    }

    const y = veri.yon;
    $("yon").dataset.guven = y.anlamli ? "yuksek" : "dusuk";
    $("yon-metin").textContent = yonMetni(y);
    $("yon-guven").textContent = `Geçmiş 2 yılda: ${y.hukum}` +
      (y.olasilik_hukmu ? ` ${y.olasilik_hukmu}` : "");
    $("ozellikler").innerHTML = (y.onemli_ozellikler ?? [])
      .map((o) => `<li>${kac(ozellikAdi(o.ad))} <span class="soluk">${yuzde(o.pay)}</span></li>`).join("");

    const s = veri.sinyal;
    bolumOzeti("gostergeler", `Kısa ${isaretli(s.kisa_puan)} · Uzun ${isaretli(s.uzun_puan)}`);
    $("kisa").innerHTML = vadeHtml("Kısa vade (1–10 gün)", s.kisa_puan, s.kisa_gorunum);
    $("uzun").innerHTML = vadeHtml("Uzun vade (3–12 ay)", s.uzun_puan, s.uzun_gorunum);
    const kd = kisaDogrulamaMetni(s);
    $("kisa").dataset.guven = kd.guven ? "yuksek" : "dusuk";
    $("kisa-dogrulama").textContent = kd.metin;
    $("uzun").dataset.guven = s.uzun_dogrulama?.guvenilir === true ? "yuksek" : "dusuk";
    $("uzun-dogrulama").textContent = s.uzun_dogrulama?.neden ?? "";
    $("kisa-gerekceler").innerHTML = s.gerekceler.filter((g) => g.vade === "kisa").map(gerekceHtml).join("");
    $("uzun-gerekceler").innerHTML = s.gerekceler.filter((g) => g.vade === "uzun").map(gerekceHtml).join("");

    const a = veri.analiz;
    $("analiz").innerHTML = analizKartiHtml(a);
    $("analiz").hidden = !a;
    kok.querySelector('[data-bolum="analiz"]').hidden = !a;
    bolumOzeti("analiz", a && typeof a.ortalama === "number" ? `Ortalama ${sayiBicimle(a.ortalama, 1)} / 10` : "");
    const tm = veri.temel;
    $("temel").innerHTML = temelKartiHtml(tm);
    kok.querySelector('[data-bolum="temel"]').hidden = !tm?.oranlar;
    bolumOzeti("temel", tm?.oranlar ? temelOzeti(tm) : "");
    $("mum").innerHTML = mumKartiHtml(veri.mum);
    const mumAdlari = Array.isArray(veri.mum.detay) ? veri.mum.detay.map((x) => x.ad) : (veri.mum.formasyonlar ?? []);
    bolumOzeti("mum", mumAdlari.length ? mumAdlari.join(", ") : "Belirgin formasyon yok");

    const bt = veri.backtest;
    bolumOzeti("gecmis-basari", `${bt.satirlar.length} model, 2 yıl`);
    bolumOzeti("modeller", veri.beklenen?.model ?? veri.model.ad);
    $("backtest-donem").textContent =
      `Son 2 yıl, ${bt.gun_sayisi} işlem günü (${tarihBicimle(bt.donem[0])} – ${tarihBicimle(bt.donem[1])}), ` +
      `1 gün sonrası tahmini. Bir model ancak referanstan anlamlı biçimde iyiyse "geçti" sayılır.`;
    $("coklu-test").textContent = veri.coklu_test?.not ?? "";
    $("backtest").querySelector("tbody").innerHTML = bt.satirlar.map((r) => `<tr>
      <th scope="row">${kac(r.model)}</th>
      <td class="sayi">${tlBicimle(r.mae)}</td>
      <td class="sayi">${yuzde(r.yon_dogrulugu, 0)}</td>
      <td class="sayi">${yuzde(r.aralik_isabeti, 0)}</td>
      <td>${kac(r.sonuc)}</td></tr>`).join("");
    $("uyari").textContent = veri.uyari ?? TAHMIN_UYARISI;
  }

  // Haber kartı ayrı yüklenir: haber dosyası yoksa ya da alınamazsa tahmin yine görünür.
  async function gelismeYukle(sembol, no) {
    const bolum = kok.querySelector('[data-bolum="haberler"]');
    const kart = $("gelisme");
    bolum.hidden = kart.hidden = true;
    if (!gelismeGetir) return;
    try {
      const g = await gelismeGetir(sembol);
      if (no !== istekNo || !g) return;
      $("gelisme").innerHTML = gelismeKartiHtml(g);
      bolumOzeti("haberler", `${(g.onemli ?? []).length} önemli haber`);
      bolum.hidden = kart.hidden = false;
    } catch {
      // kart gizli kalır
    }
  }

  // --- Sıralı liste: her hisse küçük bir kart, ölçülmüş yükselme ihtimaline göre ---
  function siraKartiHtml(r, i) {
    const goreli = siraOlcut === "goreli";
    const deger = goreli ? r.goreli : r.ihtimal;
    const e = goreli ? (goreliEtiketi(deger) ?? (deger === null ? null : { metin: "Piyasa kadar", ton: "notr" }))
      : ihtimalEtiketi(deger);
    const ihtimal = deger === null ? "–" : `%${Math.round(deger)}`;
    return `<li><a class="sira-kart" href="${tahminAdresi(r.sembol)}" data-sembol="${kac(r.sembol)}">
      <span class="sira-no">${i + 1}</span>
      <span class="sira-hisse"><strong>${kac(r.sembol)}</strong><small>${kac(r.ad)}</small></span>
      <span class="sira-ihtimal" data-ton="${e?.ton ?? "notr"}"><strong>${ihtimal}</strong><small>${
        kac(e?.metin ?? "İhtimal yok")}</small></span>
      <span class="sira-alt"><span>${tlBicimle(r.fiyat)}</span> · <span>bugün ${yuzdeBicimle(r.degisim_yuzde)}</span> · <span>beklenen ${
        yuzdeBicimle(r.beklenen)}</span>${r.eski ? ` · <span class="sira-eski" data-alan="sira-eski">${
        r.tarih ? `${kac(tarihBicimle(r.tarih))} tahmini` : "eski tahmin"}</span>` : ""}</span>
    </a></li>`;
  }

  function siralamaCiz() {
    kok.querySelectorAll("[data-sira-ufuk]").forEach((d) =>
      d.setAttribute("aria-pressed", String(Number(d.dataset.siraUfuk) === siraUfku)));
    const goreliVar = SIRA_UFUKLARI.some((u) => Object.values(ozetler ?? {})
      .some((o) => typeof o?.beklenen?.[`goreli_${u}`] === "number"));
    $("sira-olcut").hidden = !goreliVar;
    if (!goreliVar && siraOlcut === "goreli") siraOlcut = "yukselme";
    kok.querySelectorAll("[data-sira-olcut]").forEach((d) =>
      d.setAttribute("aria-pressed", String(d.dataset.siraOlcut === siraOlcut)));
    $("sira-baslik").textContent = siraOlcut === "goreli" ? "Piyasadan iyi gidecekler" : "Yükselme ihtimaline göre";
    const satirlar = tahminSiralamasi(ozetler, siraUfku, undefined, siraOlcut);
    $("sira-liste").innerHTML = satirlar.map(siraKartiHtml).join("");
    const seans = satirlar.filter((r) => !r.eski && r.seans_ici).map((r) => r.seans_ici).sort().at(-1);
    $("sira-seans-ici").hidden = !seans;
    $("sira-seans-ici").textContent = seans ? seansIciNotu(seans) : "";
    const ihtimalli = satirlar.filter((r) => r.ihtimal !== null);
    const mesaj = ozetler === null ? "Fiyat özeti alınamadı; liste gösterilemiyor."
      : ihtimalli.length === 0 ? "Yükselme ihtimali henüz hesaplanmadı. Bir sonraki kapanış çalışmasında üretilir."
        : null;
    $("sira-mesaj").textContent = mesaj ?? "";
    $("sira-mesaj").hidden = !mesaj;
    const ornek = ihtimalli[0]?.ornek ?? 40;
    const sure = siraUfku === 1 ? "ertesi gün" : `${siraUfku} iş günü sonra`;
    const eskiSayisi = satirlar.filter((r) => r.eski).length;
    const eskiNotu = eskiSayisi === 0 ? "" : ` ${eskiSayisi} hissenin tahmini bu akşam yenilenemedi ` +
      `(ücretsiz süre sınırı); onlar listenin sonunda, tahmin tarihiyle. Sonraki akşamlarda önce onlar yenilenir.`;
    const duzeltildi = satirlar.some((r) => r.duzeltildi);
    const tanim = duzeltildi
      ? `Yükselme ihtimali: ana modelin söylediği yüzde, hatalarından öğrenerek geçmişte ${sure} ` +
        `gerçekten yükselme oranına çevrildi (Performans > Hatalardan öğrenme).`
      : `Yükselme ihtimali: model geçmiş 2 yılda bugünküne en yakın olasılığı verdiği ${ornek} günde ` +
        `fiyatın ${sure} gerçekten yükseldiği oran.`;
    const goreliNot = `Piyasadan iyi gidecekler: hisse ertesi gün açılışta alınıp ${siraUfku === 1 ? "o gün" :
      `${siraUfku}. iş günü`} kapanışta satılsaydı, o günün hisselerinin yarısından iyi getirme ihtimali. ` +
      `Yükseleceği anlamına gelmez; piyasa düşerse listedekiler de düşebilir. Geçmişte görmediği aylarda ` +
      `bu listenin ilk 10'u piyasadan iyi gitti (Performans > Hatalardan öğrenme). Ayrıntı için karta bas.`;
    $("sira-not").textContent = ihtimalli.length === 0 ? "" : siraOlcut === "goreli" ? goreliNot + eskiNotu :
      `${tanim} %65 ve üstü "Yükselecek", %55–65 "Büyük ihtimalle ` +
      `yükselecek", %45–55 "Sabit kalacak" (yön belirsiz), altı "Düşecek". Beklenen: ${sure} için ` +
      `beklenen % değişim. Ayrıntı için karta bas.` + eskiNotu;
  }

  async function listeGoster() {
    ++istekNo;
    $("govde").hidden = true;
    mesajGoster(null);
    secici.value = "";
    $("siralama").hidden = false;
    try { ozetler = ozetGetir ? await ozetGetir() : null; } catch { ozetler = null; }
    siralamaCiz();
  }

  kok.querySelector(".sira-olcut").addEventListener("click", (e) => {
    const d = e.target.closest("[data-sira-olcut]");
    if (!d) return;
    siraOlcut = d.dataset.siraOlcut;
    depo.yaz("tahmin-sira-olcut", siraOlcut);
    siralamaCiz();
  });

  kok.querySelector(".sira-ufuk").addEventListener("click", (e) => {
    const d = e.target.closest("[data-sira-ufuk]");
    if (!d) return;
    siraUfku = Number(d.dataset.siraUfuk);
    depo.yaz("tahmin-sira-ufku", String(siraUfku));
    siralamaCiz();
  });

  // Adres yönlendirmesi varsa bağlantı kendi işini yapar (iPhone'da geri hareketi listeye döner).
  $("sira-liste").addEventListener("click", (e) => {
    const kart = e.target.closest("[data-sembol]");
    if (!kart || adresGit) return;
    e.preventDefault();
    ac(kart.dataset.sembol);
  });
  kok.querySelector("a.geri").addEventListener("click", (e) => {
    if (adresGit) return;
    e.preventDefault();
    listeGoster();
  });

  async function ac(sembol) {
    if (!sembol) return;
    const no = ++istekNo;
    $("siralama").hidden = true;
    secici.value = sembol;
    try {
      const yeni = await tahminGetir(sembol);
      if (no !== istekNo) return;
      if (!GEREKEN_ALANLAR.every((a) => yeni?.[a])) throw new EskiDosyaHatasi(sembol);
      veri = yeni;
      depo.yaz("tahmin-sembol", sembol);
      mesajGoster(null);
      ciz();
      gelismeYukle(sembol, no);
    } catch (hata) {
      if (no !== istekNo) return;
      $("govde").hidden = true;
      mesajGoster(hata instanceof VeriYokHatasi
        ? `${sembol} için tahmin verisi yok. Tahmin BIST 500 ve izlenen hisseler için her akşam kapanıştan sonra üretiliyor; 1 yıldan kısa süredir işlem gören yeni hisselerde geçmişte test edilemediği için üretilmez.`
        : hata.message);
    }
  }

  // Tüm formasyonların listesi büyük: yalnız açılınca, bir kez yüklenir.
  let katalogYuklendi = false;
  $("mum-katalog").addEventListener("toggle", async () => {
    if (!$("mum-katalog").open || katalogYuklendi) return;
    katalogYuklendi = true;
    let k = null;
    try { k = mumKataloguGetir ? await mumKataloguGetir() : null; } catch { k = null; }
    $("mum-katalog-icerik").innerHTML = mumKataloguHtml(k);
  });

  kok.querySelector('[data-alan="bant-kart"] .araliklar').addEventListener("click", (e) => {
    const d = e.target.closest("[data-gun]");
    if (!d || !veri) return;
    gun = Number(d.dataset.gun);
    bandiCiz();
  });

  // --- Kod ya da şirket adıyla öneri (portföydeki hisse alanıyla aynı arama) ---
  function oneriKapat() {
    oneriKutusu.hidden = true;
    secici.setAttribute("aria-expanded", "false");
  }
  function onerileriGoster() {
    const bulunan = hisseAra(liste, secici.value, 6);
    if (bulunan.length === 0) {
      oneriKutusu.innerHTML = "";
      oneriKapat();
      return;
    }
    oneriKutusu.innerHTML = bulunan
      .map((h) => `<li role="option"><button type="button" data-oneri="${kac(h.sembol)}">${kac(h.sembol)}${
        h.ad ? ` <small>${kac(h.ad)}</small>` : ""}</button></li>`)
      .join("");
    oneriKutusu.hidden = false;
    secici.setAttribute("aria-expanded", "true");
  }
  function sec(sembol) {
    oneriKapat();
    secici.blur();
    if (adresGit) adresGit(tahminAdresi(sembol));
    else ac(sembol);
  }
  // Dokunurken giriş alanı odağı kaybetmesin, yoksa liste tıklamadan önce kapanır.
  oneriKutusu.addEventListener("pointerdown", (e) => e.preventDefault());
  oneriKutusu.addEventListener("mousedown", (e) => e.preventDefault());
  oneriKutusu.addEventListener("click", (e) => {
    const dugme = e.target.closest("[data-oneri]");
    if (dugme) sec(dugme.dataset.oneri);
  });
  secici.addEventListener("input", onerileriGoster);
  secici.addEventListener("focus", () => secici.select());
  secici.addEventListener("blur", () => {
    oneriKapat();
    // Seçmeden çıkılırsa açık hissenin kodu geri gelir.
    if (veri && !secici.value.trim() && $("siralama").hidden) secici.value = veri.sembol;
  });
  secici.addEventListener("keydown", (e) => {
    if (e.key === "Escape") oneriKapat();
    if (e.key !== "Enter") return;
    e.preventDefault();
    const ilkOneri = hisseAra(liste, secici.value, 1)[0];
    if (ilkOneri) sec(ilkOneri.sembol);
  });

  try { liste = (await listeGetir()) ?? []; } catch { liste = []; }
  // Sekme açılışı sıralı listeyle başlar (Yavuz, 2026-12-10); sembollü adres detayı açar.
  if (istenen) await ac(istenen);
  else await listeGoster();

  return { ac, listeGoster };
}
