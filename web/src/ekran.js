// Hisse ekranı: arama, özet kartlar, aralık seçimi ve grafik.
import { ARALIKLAR, VARSAYILAN_ARALIK, UYARI_METNI } from "./ayarlar.js";
import { GECERSIZ_SEMBOL } from "./izleme.js";
import { tlBicimle, yuzdeBicimle, sayiBicimle, tarihBicimle, tonu } from "./bicim.js";
import { araligaKes, aramaOnerileri, rsiTonu, sembolTemizle } from "./hesap.js";
import { VeriYokHatasi } from "./veri.js";
import { RSI_YAZI } from "./metinler.js";
import { haberKartiHtml } from "./haber.js";

const SABLON = `
  <header class="ust">
    <p class="marka">Borsa Kaplanı</p>
    <form class="arama" role="search" autocomplete="off">
      <label class="gizli" for="ara">Hisse ara</label>
      <input id="ara" type="search" placeholder="Hisse ara, ör. THYAO"
        autocapitalize="characters" autocorrect="off" spellcheck="false" enterkeyhint="search" />
      <ul class="oneriler" data-alan="oneriler" role="listbox" hidden></ul>
    </form>
  </header>
  <main class="icerik" data-alan="icerik">
    <section class="baslik">
      <h1 data-alan="sembol">–</h1>
      <p class="tarih" data-alan="tarih"></p>
    </section>
    <p class="mesaj sicrama" data-alan="sicrama" role="note" hidden></p>
    <dl class="ozet">
      <div class="hucre hucre-fiyat"><dt>Son fiyat</dt><dd data-alan="fiyat">–</dd></div>
      <div class="hucre"><dt>Günlük</dt><dd data-alan="degisim">–</dd></div>
      <div class="hucre"><dt>RSI (14)</dt>
        <dd><span data-alan="rsi">–</span><span class="rozet" data-alan="rsi-sinyal"></span></dd></div>
    </dl>
    <div class="araliklar" role="group" aria-label="Tarih aralığı">
      ${ARALIKLAR.map(
        (a) => `<button type="button" data-aralik="${a.kod}" aria-label="${a.ad}" aria-pressed="false">${a.kod}</button>`
      ).join("")}
    </div>
    <p class="mesaj" data-alan="mesaj" role="status" hidden></p>
    <div class="grafik" data-alan="grafik"></div>
    <ul class="lejant" aria-label="Grafikteki çizgiler">
      <li><i class="renk renk-sma20"></i>SMA 20</li>
      <li><i class="renk renk-sma50"></i>SMA 50</li>
      <li><i class="renk renk-bant"></i>Bollinger (20, 2)</li>
      <li><i class="renk renk-macd"></i>MACD</li>
      <li><i class="renk renk-sinyal"></i>Sinyal</li>
    </ul>
    <section class="kart haber" data-alan="haber" hidden></section>
    <p class="uyari">${UYARI_METNI}</p>
  </main>
`;


export async function hisseEkraniKur(kok, { listeGetir, hisseGetir, haberGetir = null, grafikOlustur, depo, sembol: istenen = null }) {
  kok.innerHTML = SABLON;
  const $ = (alan) => kok.querySelector(`[data-alan="${alan}"]`);
  const kutu = kok.querySelector("#ara");
  const form = kok.querySelector("form");
  const oneriler = $("oneriler");

  let liste = [];
  let hisse = null;
  let aralik = ARALIKLAR.some((a) => a.kod === depo.oku("aralik")) ? depo.oku("aralik") : VARSAYILAN_ARALIK;
  let grafik = null;
  let istekNo = 0;

  function mesajGoster(metin) {
    $("mesaj").textContent = metin ?? "";
    $("mesaj").hidden = !metin;
  }

  function araliklariIsaretle() {
    kok.querySelectorAll("[data-aralik]").forEach((d) =>
      d.setAttribute("aria-pressed", String(d.dataset.aralik === aralik))
    );
  }

  function grafigiCiz() {
    if (!hisse) return;
    grafik ??= grafikOlustur($("grafik"));
    grafik.guncelle(araligaKes(hisse.gunler, aralik));
  }

  function ozetiYaz() {
    const o = hisse.ozet;
    $("sembol").textContent = hisse.sembol;
    $("tarih").textContent = `${tarihBicimle(o.tarih)} kapanışı`;
    $("fiyat").textContent = tlBicimle(o.fiyat);
    const degisim = $("degisim");
    degisim.textContent = yuzdeBicimle(o.degisim_yuzde);
    degisim.dataset.ton = tonu(o.degisim_yuzde);
    $("rsi").textContent = sayiBicimle(o.rsi, 0);
    const sinyal = $("rsi-sinyal");
    sinyal.textContent = RSI_YAZI[o.rsi_sinyal] ?? o.rsi_sinyal;
    sinyal.dataset.ton = rsiTonu(o.rsi_sinyal);
    // ±%10 fiyat sınırını aşan gün: Yahoo bölünme/bedelsizi düzeltmemiş olabilir.
    const s = o.supheli_sicrama ?? [];
    $("sicrama").textContent = s.length
      ? `Yahoo verisinde düzeltilmemiş sıçrama var: ${s.map((x) => `${tarihBicimle(x.tarih)} ${yuzdeBicimle(x.degisim_yuzde)}`).join(", ")} ` +
        "(borsada günlük sınır ±%10; bölünme ya da bedelsiz olabilir). Bu yüzden grafik, gösterge ve tahminlerde " +
        `${tarihBicimle(o.veri_baslangici ?? s.at(-1).tarih)} öncesi kullanılmıyor.`
      : "";
    $("sicrama").hidden = s.length === 0;
  }

  async function haberYukle(sembol, no) {
    const kart = $("haber");
    kart.hidden = true;
    if (!haberGetir) return;
    try {
      const veri = await haberGetir(sembol);
      if (no !== istekNo || !veri) return;
      kart.innerHTML = haberKartiHtml(veri);
      kart.hidden = false;
    } catch {
      // haber yoksa ya da alınamazsa kart gizli kalır; fiyat ekranı etkilenmez
    }
  }

  async function hisseYukle(sembol) {
    const no = ++istekNo;
    $("icerik").dataset.durum = "yukleniyor";
    try {
      const yeni = await hisseGetir(sembol);
      if (no !== istekNo) return;
      hisse = yeni;
      depo.yaz("sembol", hisse.sembol);
      mesajGoster(null);
      ozetiYaz();
      grafigiCiz();
      haberYukle(hisse.sembol, no);
    } catch (hata) {
      if (no !== istekNo) return;
      // Önceki hissenin sayıları yeni hisseninmiş gibi görünmesin.
      for (const a of ["sembol", "fiyat", "degisim", "rsi"]) $(a).textContent = "–";
      $("tarih").textContent = "";
      $("rsi-sinyal").textContent = "";
      $("haber").hidden = true;
      mesajGoster(
        hata instanceof VeriYokHatasi
          ? `${sembol} için veri yok. Bu hisse henüz toplanan listede değil.`
          : hata.message
      );
    } finally {
      if (no === istekNo) delete $("icerik").dataset.durum;
    }
  }

  function onerileriGoster() {
    const bulunan = aramaOnerileri(liste, kutu.value);
    oneriler.innerHTML = bulunan
      .map((s) => `<li role="option"><button type="button" data-oneri="${s}">${s}</button></li>`)
      .join("");
    oneriler.hidden = bulunan.length === 0;
  }

  function sec(sembol) {
    kutu.value = "";
    oneriler.hidden = true;
    kutu.blur();
    return hisseYukle(sembol);
  }

  kutu.addEventListener("input", onerileriGoster);
  oneriler.addEventListener("click", (e) => {
    const dugme = e.target.closest("[data-oneri]");
    if (dugme) sec(dugme.dataset.oneri);
  });
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const sembol = sembolTemizle(kutu.value);
    if (!sembol) {
      mesajGoster(GECERSIZ_SEMBOL);
      return;
    }
    sec(sembol);
  });
  kutu.addEventListener("keydown", (e) => {
    if (e.key === "Escape") oneriler.hidden = true;
  });

  kok.querySelectorAll("[data-aralik]").forEach((d) =>
    d.addEventListener("click", () => {
      aralik = d.dataset.aralik;
      depo.yaz("aralik", aralik);
      araliklariIsaretle();
      grafigiCiz();
    })
  );
  araliklariIsaretle();

  const disari = {
    temaDegisti: () => grafik?.temaUygula(),
    ac: (sembol) => (sembol && sembol !== hisse?.sembol ? hisseYukle(sembol) : Promise.resolve()),
  };

  try {
    liste = await listeGetir();
  } catch (hata) {
    mesajGoster(hata.message);
    return disari;
  }
  if (istenen) {
    await hisseYukle(istenen);
  } else if (!liste.length) {
    mesajGoster("Henüz hisse verisi yok. Toplayıcı ilk kez çalışınca hisseler burada görünür.");
  } else {
    const kayitli = depo.oku("sembol");
    await hisseYukle(liste.includes(kayitli) ? kayitli : liste[0]);
  }
  return disari;
}
