// Hisse ekranı: arama, özet kartlar, aralık seçimi ve grafik.
import { ARALIKLAR, VARSAYILAN_ARALIK, UYARI_METNI } from "./ayarlar.js";
import { GECERSIZ_SEMBOL } from "./izleme.js";
import { tlBicimle, yuzdeBicimle, sayiBicimle, tarihBicimle, tonu } from "./bicim.js";
import { araligaKes, aramaOnerileri, rsiTonu, sembolTemizle } from "./hesap.js";
import { VeriYokHatasi } from "./veri.js";
import { RSI_YAZI } from "./metinler.js";
import { haberKartiHtml } from "./haber.js";
import { GUN_ICI_ARALIKLARI, gunIciMi, mumAdi, IST_FARK_SN } from "./gunici.js";
import { cizimDeposu } from "./cizim.js";

const AYLAR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"];
/** Mumun başlangıç zamanı (UTC saniye) → "10 Ara 18:00" (İstanbul). */
function mumZamani(t) {
  const d = new Date((t + IST_FARK_SN) * 1000);
  const iki = (x) => String(x).padStart(2, "0");
  return `${d.getUTCDate()} ${AYLAR[d.getUTCMonth()]} ${iki(d.getUTCHours())}:${iki(d.getUTCMinutes())}`;
}
const CIZIM_IPUCU = {
  yatay: "Çizginin geçeceği fiyata dokun.",
  trend: "Trend çizgisinin ilk noktasına dokun.",
  trend2: "İkinci noktaya dokun.",
};

const sablon = (araliklar) => `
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
    <div class="araliklar" style="grid-template-columns: repeat(${araliklar.length}, 1fr)" role="group" aria-label="Tarih aralığı">
      ${araliklar.map(
        (a) => `<button type="button" data-aralik="${a.kod}" aria-label="${a.ad}" aria-pressed="false">${a.kod}</button>`
      ).join("")}
    </div>
    <div class="mum-secimi" data-alan="mum-secimi" role="group" aria-label="Mum süresi" hidden></div>
    <p class="mesaj" data-alan="mesaj" role="status" hidden></p>
    <div class="grafik" data-alan="grafik"></div>
    <div class="grafik" data-alan="gunici-grafik" hidden></div>
    <p class="gunici-not" data-alan="gunici-not" hidden></p>
    <div class="cizim-araclari" role="group" aria-label="Çizim araçları">
      <button type="button" data-arac="yatay" aria-pressed="false">Yatay çizgi</button>
      <button type="button" data-arac="trend" aria-pressed="false">Trend çizgisi</button>
      <button type="button" data-islem="geri">Geri al</button>
      <button type="button" data-islem="temizle">Temizle</button>
    </div>
    <p class="cizim-ipucu" data-alan="cizim-ipucu" role="status" hidden></p>
    <ul class="lejant" data-alan="lejant" aria-label="Grafikteki çizgiler">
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


export async function hisseEkraniKur(kok, {
  listeGetir, hisseGetir, haberGetir = null, grafikOlustur, depo, sembol: istenen = null,
  gunIciGetir = null, gunIciGrafikOlustur = null, yenilemeMs = 60_000,
}) {
  const gunIciVar = Boolean(gunIciGetir && gunIciGrafikOlustur);
  const tumAraliklar = [...(gunIciVar ? GUN_ICI_ARALIKLARI : []), ...ARALIKLAR];
  kok.innerHTML = sablon(tumAraliklar);
  const $ = (alan) => kok.querySelector(`[data-alan="${alan}"]`);
  const kutu = kok.querySelector("#ara");
  const form = kok.querySelector("form");
  const oneriler = $("oneriler");

  let liste = [];
  let hisse = null;
  let aralik = tumAraliklar.some((a) => a.kod === depo.oku("aralik")) ? depo.oku("aralik") : VARSAYILAN_ARALIK;
  let grafik = null;
  let gunIciGrafik = null;
  let istekNo = 0;
  let gunIciNo = 0;
  const cizimler = cizimDeposu(depo);
  let arac = null; // null | "yatay" | "trend"
  let ilkNokta = null;

  const vurguRengi = () => getComputedStyle(document.documentElement).getPropertyValue("--vurgu").trim() || "#f5a524";
  const kip = () => (gunIciMi(aralik) ? "gunici" : "gunluk");
  const aktifGrafik = () => (gunIciMi(aralik) ? gunIciGrafik : grafik);

  function mumSecili(kod = aralik) {
    const a = GUN_ICI_ARALIKLARI.find((x) => x.kod === kod);
    const kayitli = Number(depo.oku(`mum.${kod}`));
    return a.mumlar.includes(kayitli) ? kayitli : a.mumlar[0];
  }

  function cizimleriCiz() {
    const g = aktifGrafik();
    if (!g?.cizim || !hisse) return;
    const c = cizimler.oku(hisse.sembol);
    g.cizim.goster({ yataylar: c.yataylar, trendler: c.trendler[kip()] }, vurguRengi());
  }

  function aracSec(yeni) {
    arac = yeni;
    ilkNokta = null;
    kok.querySelectorAll("[data-arac]").forEach((d) => d.setAttribute("aria-pressed", String(d.dataset.arac === arac)));
    const ipucu = $("cizim-ipucu");
    ipucu.textContent = arac ? CIZIM_IPUCU[arac] : "";
    ipucu.hidden = !arac;
  }

  function dokunuldu({ zaman, fiyat }) {
    if (!arac || !hisse) return;
    const f = Math.round(fiyat * 100) / 100;
    if (arac === "yatay") {
      cizimler.yatayEkle(hisse.sembol, f);
    } else if (!ilkNokta) {
      ilkNokta = { zaman, fiyat: f };
      $("cizim-ipucu").textContent = CIZIM_IPUCU.trend2;
      return;
    } else if (!cizimler.trendEkle(hisse.sembol, kip(), { t1: ilkNokta.zaman, f1: ilkNokta.fiyat, t2: zaman, f2: f })) {
      $("cizim-ipucu").textContent = "İkinci nokta başka bir mumda olmalı. " + CIZIM_IPUCU.trend2;
      return;
    }
    aracSec(null);
    cizimleriCiz();
  }

  function mesajGoster(metin) {
    $("mesaj").textContent = metin ?? "";
    $("mesaj").hidden = !metin;
  }

  function araliklariIsaretle() {
    kok.querySelectorAll("[data-aralik]").forEach((d) =>
      d.setAttribute("aria-pressed", String(d.dataset.aralik === aralik))
    );
  }

  function mumSeciminiYaz() {
    const kutu = $("mum-secimi");
    const a = GUN_ICI_ARALIKLARI.find((x) => x.kod === aralik);
    kutu.hidden = !a;
    if (!a) return;
    const secili = mumSecili();
    kutu.innerHTML = a.mumlar
      .map((dk) => `<button type="button" data-mum="${dk}" aria-pressed="${dk === secili}">${mumAdi(dk)}</button>`)
      .join("");
  }

  async function gunIciYukle() {
    if (!hisse || !gunIciMi(aralik)) return;
    const no = ++gunIciNo;
    const sembol = hisse.sembol;
    const mum = mumSecili();
    const not = $("gunici-not");
    try {
      const veri = await gunIciGetir(sembol, aralik, mum);
      if (no !== gunIciNo || !gunIciMi(aralik)) return;
      const mumlar = veri?.mumlar ?? [];
      gunIciGrafik.guncelle(mumlar);
      cizimleriCiz();
      mesajGoster(mumlar.length ? null : `${sembol} için gün içi mum yok (Yahoo bu aralıkta veri vermedi).`);
      not.textContent = mumlar.length
        ? `${veri.kaynak} · ${mumAdi(veri.mum_dk ?? mum)} mum · son mum ${mumZamani(mumlar.at(-1).t)} · saatler İstanbul`
        : "";
      not.hidden = !mumlar.length;
    } catch (hata) {
      if (no !== gunIciNo) return;
      gunIciGrafik.guncelle([]);
      not.hidden = true;
      mesajGoster(hata.message);
    }
  }

  function grafigiCiz() {
    if (!hisse) return;
    const gunIci = gunIciMi(aralik);
    $("grafik").hidden = gunIci;
    $("gunici-grafik").hidden = !gunIci;
    $("lejant").hidden = gunIci;
    $("gunici-not").hidden = true;
    mumSeciminiYaz();
    if (gunIci) {
      if (!gunIciGrafik) {
        gunIciGrafik = gunIciGrafikOlustur($("gunici-grafik"));
        gunIciGrafik.cizim?.tiklandiginda(dokunuldu);
      }
      gunIciYukle();
      return;
    }
    if (!grafik) {
      grafik = grafikOlustur($("grafik"));
      grafik.cizim?.tiklandiginda(dokunuldu);
    }
    grafik.guncelle(araligaKes(hisse.gunler, aralik));
    cizimleriCiz();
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
      aracSec(null);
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
      aracSec(null);
      mesajGoster(null);
      grafigiCiz();
    })
  );
  araliklariIsaretle();

  $("mum-secimi").addEventListener("click", (e) => {
    const d = e.target.closest("[data-mum]");
    if (!d) return;
    depo.yaz(`mum.${aralik}`, d.dataset.mum);
    mumSeciminiYaz();
    gunIciYukle();
  });
  kok.querySelectorAll("[data-arac]").forEach((d) =>
    d.addEventListener("click", () => aracSec(arac === d.dataset.arac ? null : d.dataset.arac)));
  kok.querySelector('[data-islem="geri"]').addEventListener("click", () => {
    if (!hisse) return;
    aracSec(null);
    cizimler.geriAl(hisse.sembol);
    cizimleriCiz();
  });
  kok.querySelector('[data-islem="temizle"]').addEventListener("click", () => {
    if (!hisse) return;
    aracSec(null);
    cizimler.temizle(hisse.sembol);
    cizimleriCiz();
  });

  // Uygulama açıkken gün içi grafik dakikada bir yenilenir (sunucu da 60 sn önbellekler).
  if (gunIciVar && yenilemeMs > 0) {
    setInterval(() => {
      if (gunIciMi(aralik) && kok.isConnected && document.visibilityState !== "hidden" && !kok.closest("[hidden]")) gunIciYukle();
    }, yenilemeMs);
  }

  const disari = {
    temaDegisti: () => {
      grafik?.temaUygula();
      gunIciGrafik?.temaUygula();
      cizimleriCiz();
    },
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
