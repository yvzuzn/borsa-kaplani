// Tahmin ekranı: en iyi modelin 5–20 günlük bandı, yön olasılığı, kısa/uzun vade
// görünümü, mum formasyonu ve modellerin geçmiş başarısı. Sonuç süslenmez:
// model geçmişte işe yaramadıysa bu açıkça yazılır.
import { TAHMIN_UYARISI, VARSAYILAN_TAHMIN_GUNU } from "../ayarlar.js";
import { htmlKac as kac, sayiBicimle, tarihBicimle, tlBicimle, tonu, yuzdeBicimle } from "../bicim.js";
import { bantGunu, beklenenMetni, ozellikAdi, tahminGrafigiSvg, UFUK_SECENEKLERI, yonMetni } from "../tahmin.js";
import { hisseAra } from "../hisse_adlari.js";
import { VeriYokHatasi } from "../veri.js";
import { gelismeKartiHtml } from "../gelisme.js";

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
    <div data-alan="govde" hidden>
      <section class="baslik">
        <h2 data-alan="sembol">–</h2>
        <p class="tarih" data-alan="tarih"></p>
      </section>

      <section class="kart beklenen" data-alan="beklenen" hidden>
        <h3>Beklenen değişim</h3>
        <div data-alan="beklenen-satirlar"></div>
        <p class="not" data-alan="beklenen-aciklama"></p>
      </section>

      <section class="kart" data-alan="bant-kart" data-guven="dusuk">
        <h3>Fiyat aralığı tahmini</h3>
        <p class="model">Kullanılan model: <strong data-alan="model"></strong></p>
        <p class="not" data-alan="model-not"></p>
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
      </section>

      <section class="kart" data-alan="ertesi" data-guven="dusuk" hidden>
        <h3>Ertesi gün</h3>
        <p class="aralik" data-alan="ertesi-aralik"></p>
        <p class="not" data-alan="ertesi-isabet"></p>
        <p class="yon-olasilik" data-alan="ertesi-yon"></p>
        <p class="not" data-alan="ertesi-guven"></p>
      </section>

      <section class="kart" data-alan="yon" data-guven="dusuk">
        <h3>Yön</h3>
        <p class="yon-olasilik" data-alan="yon-metin"></p>
        <p class="not" data-alan="yon-guven"></p>
        <details>
          <summary>Modelin en çok baktığı göstergeler</summary>
          <ol data-alan="ozellikler"></ol>
          <p class="not">Bu liste modelin neye baktığını gösterir, işe yaradığını göstermez.</p>
        </details>
      </section>

      <section class="kart vadeler">
        <h3>Göstergelere göre görünüm</h3>
        <div class="vade" data-alan="kisa" data-guven="dusuk"></div>
        <p class="not guven-notu" data-alan="kisa-dogrulama"></p>
        <ul class="gerekceler" data-alan="kisa-gerekceler"></ul>
        <div class="vade" data-alan="uzun" data-guven="dusuk"></div>
        <p class="not guven-notu" data-alan="uzun-dogrulama"></p>
        <ul class="gerekceler" data-alan="uzun-gerekceler"></ul>
      </section>

      <section class="kart gelisme" data-alan="gelisme" hidden></section>

      <section class="kart" data-alan="mum"></section>

      <section class="kart">
        <h3>Modellerin geçmiş başarısı</h3>
        <p class="not" data-alan="backtest-donem"></p>
        <p class="not" data-alan="coklu-test"></p>
        <div class="tablo-kap">
          <table class="backtest" data-alan="backtest">
            <thead><tr>
              <th scope="col">Model</th><th scope="col">Ort. hata</th><th scope="col">Yön</th>
              <th scope="col">%80 aralık tuttu</th><th scope="col">Sonuç</th>
            </tr></thead>
            <tbody></tbody>
          </table>
        </div>
      </section>
    </div>
    <p class="uyari tahmin-uyari" data-alan="uyari">${TAHMIN_UYARISI}</p>
  </main>
`;

export async function tahminEkraniKur(kok, { listeGetir, tahminGetir, gelismeGetir = null, depo, sembol: istenen = null }) {
  kok.innerHTML = SABLON;
  const $ = (alan) => kok.querySelector(`[data-alan="${alan}"]`);
  const secici = kok.querySelector("#tahmin-hisse");
  const oneriKutusu = kok.querySelector('[data-alan="tahmin-oneriler"]');
  let liste = [];
  let veri = null;
  let gun = VARSAYILAN_TAHMIN_GUNU;
  let istekNo = 0;

  function mesajGoster(metin) {
    $("mesaj").textContent = metin ?? "";
    $("mesaj").hidden = !metin;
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
      return;
    }
    $("aralik").textContent =
      `${gun} iş günü sonra (${tarihBicimle(b.tarih)}): ${tlBicimle(b.alt)} – ${tlBicimle(b.ust)} ` +
      `(%80 olasılıkla). Orta değer ${tlBicimle(b.orta)}.`;
    $("bant-kart").dataset.guven = b.guvenilir === true ? "yuksek" : "dusuk";
    $("aralik-guven").textContent = aralikGuvenMetni(b, `Bu ${gun} günlük aralık`);
  }

  // Aralığın geçmiş isabeti; doğrulama alanı yoksa (eski dosya) "doğrulanmadı".
  function aralikGuvenMetni(a, ad) {
    if (typeof a.guvenilir !== "boolean") return `${ad} geçmişte doğrulanmadı; güvenme.`;
    const gecmis = a.ornek ? `geçmişte ${a.ornek} örnekte ${yuzde(a.isabet, 0)} tuttu (hedef %80)` : "";
    if (a.guvenilir) return `${ad} ${gecmis}.`;
    return `Bu aralığa güvenme: ${[gecmis, a.neden].filter(Boolean).join("; ")}.`;
  }

  function kisaDogrulamaMetni(s) {
    const d = s.kisa_dogrulama;
    if (!d) return { guven: false, metin: "Bu görünüm geçmişte doğrulanmadı; güvenme." };
    const g = d[s.kisa_gorunum];
    if (!g) {
      return { guven: false, metin: `Nötr: yön iddiası yok. (Geçmiş ${d.toplam_ornek} örnekte test edildi.)` };
    }
    const olay = s.kisa_gorunum === "Olumlu görünüm" ? "yükseldi" : "düştü";
    const temel = `Geçmişte "${s.kisa_gorunum}" dendiği ${g.ornek} kez fiyat ${d.ufuk} iş günü sonra ` +
      `${yuzde(g.isabet, 0)} oranında ${olay}; tüm günlerde bu oran ${yuzde(g.taban, 0)}.`;
    return g.guvenilir
      ? { guven: true, metin: `${temel} Fark anlamlı.` }
      : { guven: false, metin: `${temel} Fark kanıtlanmadı, bu görünüme güvenme.` };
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
    return `<div class="beklenen-satir" data-guven="${m.guven}">
      <p class="beklenen-ufuk">${kac(m.baslik)}</p>
      <p class="beklenen-sayi" data-ton="${m.ton}">${kac(m.sayi)} <span>bekleniyor</span></p>
      <p class="beklenen-aralik">${kac(m.aralik)}</p>
      <p class="etiket" data-guven="${m.guven}">${kac(m.etiket)}</p>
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
    $("tarih").textContent = `${tarihBicimle(veri.tarih)} kapanışı: ${tlBicimle(veri.son_kapanis)}`;
    $("model").textContent = veri.model.ad;
    $("model-not").textContent = veri.model.not;
    beklenenCiz();
    bandiCiz();

    const e = veri.ertesi_gun;
    $("ertesi").hidden = !e;
    if (e) {
      $("ertesi").dataset.guven = e.yon?.anlamli ? "yuksek" : "dusuk";
      $("ertesi-aralik").textContent =
        `${tarihBicimle(e.tarih)} için %80 olasılıkla ${yuzdeBicimle(e.alt_yuzde)} ile ${yuzdeBicimle(e.ust_yuzde)} ` +
        `arası (${tlBicimle(e.alt)} – ${tlBicimle(e.ust)}).`;
      $("ertesi-isabet").textContent = e.guvenilir === false
        ? `Bu aralığa güvenme: geçmiş ${e.gun_sayisi} işlem gününde ${yuzde(e.isabet, 0)} oranında tuttu ` +
          `(hedef %80); ${e.neden}.`
        : `Bu aralık geçmiş ${e.gun_sayisi} işlem gününde ${yuzde(e.isabet, 0)} oranında tuttu ` +
          `(hedef %80). Aralık yönü değil, olası oynaklığı gösterir.`;
      $("ertesi-yon").textContent = e.yon ? yonMetni(e.yon) : "";
      $("ertesi-guven").textContent = !e.yon ? "" : (e.yon.anlamli
        ? `Geçmiş 2 yılda: ${e.yon.hukum}`
        : `Bu olasılığa güvenme. 1 günlük yön tahmini geçmiş 2 yılda: ${e.yon.hukum}`) +
        (e.yon.olasilik_hukmu ? ` ${e.yon.olasilik_hukmu}` : "");
    }

    const y = veri.yon;
    $("yon").dataset.guven = y.anlamli ? "yuksek" : "dusuk";
    $("yon-metin").textContent = yonMetni(y);
    $("yon-guven").textContent = (y.anlamli
      ? `Geçmiş 2 yılda: ${y.hukum}`
      : `Bu olasılığa güvenme. Geçmiş 2 yılda: ${y.hukum}`) +
      (y.olasilik_hukmu ? ` ${y.olasilik_hukmu}` : "");
    $("ozellikler").innerHTML = (y.onemli_ozellikler ?? [])
      .map((o) => `<li>${kac(ozellikAdi(o.ad))} <span class="soluk">${yuzde(o.pay)}</span></li>`).join("");

    const s = veri.sinyal;
    $("kisa").innerHTML = vadeHtml("Kısa vade (1–10 gün)", s.kisa_puan, s.kisa_gorunum);
    $("uzun").innerHTML = vadeHtml("Uzun vade (3–12 ay)", s.uzun_puan, s.uzun_gorunum);
    const kd = kisaDogrulamaMetni(s);
    $("kisa").dataset.guven = kd.guven ? "yuksek" : "dusuk";
    $("kisa-dogrulama").textContent = kd.metin;
    $("uzun").dataset.guven = s.uzun_dogrulama?.guvenilir === true ? "yuksek" : "dusuk";
    $("uzun-dogrulama").textContent =
      s.uzun_dogrulama?.neden || "Uzun vade görünümü geçmişte doğrulanmadı; güvenme.";
    $("kisa-gerekceler").innerHTML = s.gerekceler.filter((g) => g.vade === "kisa").map(gerekceHtml).join("");
    $("uzun-gerekceler").innerHTML = s.gerekceler.filter((g) => g.vade === "uzun").map(gerekceHtml).join("");

    const f = veri.mum.formasyonlar;
    $("mum").innerHTML = `<h3>Son mum</h3>
      <p>${f.length ? `Görülen formasyon: <strong>${f.map(kac).join(", ")}</strong>` : "Belirgin bir formasyon yok."}</p>
      <p class="not">${kac(veri.mum.not)}</p>`;

    const bt = veri.backtest;
    $("backtest-donem").textContent =
      `Son 2 yıl, ${bt.gun_sayisi} işlem günü (${tarihBicimle(bt.donem[0])} – ${tarihBicimle(bt.donem[1])}), ` +
      `1 gün sonrası tahmini. Bir model ancak referanstan anlamlı biçimde iyiyse "geçti" sayılır.`;
    $("coklu-test").textContent = veri.coklu_test?.not ?? "";
    $("backtest").querySelector("tbody").innerHTML = bt.satirlar.map((r) => `<tr>
      <th scope="row">${kac(r.model)}</th>
      <td class="sayi">${tlBicimle(r.mae)}</td>
      <td class="sayi">${yuzde(r.yon_dogrulugu, 0)}</td>
      <td class="sayi">${yuzde(r.aralik_isabeti, 0)}${r.aralik_guvenilir === false ? ' <small class="eski-fiyat">güvenme</small>' : ""}</td>
      <td>${kac(r.sonuc)}</td></tr>`).join("");
    $("uyari").textContent = veri.uyari ?? TAHMIN_UYARISI;
  }

  // Haber kartı ayrı yüklenir: haber dosyası yoksa ya da alınamazsa tahmin yine görünür.
  async function gelismeYukle(sembol, no) {
    const kart = $("gelisme");
    kart.hidden = true;
    if (!gelismeGetir) return;
    try {
      const g = await gelismeGetir(sembol);
      if (no !== istekNo || !g) return;
      kart.innerHTML = gelismeKartiHtml(g);
      kart.hidden = false;
    } catch {
      // kart gizli kalır
    }
  }

  async function ac(sembol) {
    if (!sembol) return;
    const no = ++istekNo;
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
        ? `${sembol} için tahmin verisi yok. Tahmin yalnız BIST 100 ve izlenen hisseler için üretiliyor.`
        : hata.message);
    }
  }

  kok.querySelector(".araliklar").addEventListener("click", (e) => {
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
    ac(sembol);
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
    if (veri && !secici.value.trim()) secici.value = veri.sembol;
  });
  secici.addEventListener("keydown", (e) => {
    if (e.key === "Escape") oneriKapat();
    if (e.key !== "Enter") return;
    e.preventDefault();
    const ilkOneri = hisseAra(liste, secici.value, 1)[0];
    if (ilkOneri) sec(ilkOneri.sembol);
  });

  try { liste = (await listeGetir()) ?? []; } catch { liste = []; }
  const ilk = istenen ?? depo.oku("tahmin-sembol") ?? liste[0] ?? null;
  if (ilk) await ac(ilk);
  else mesajGoster("Henüz tahmin üretilmiş hisse yok.");

  return { ac };
}
