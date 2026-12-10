// Portföy ekranı: toplam, dağılım, eldeki hisseler, işlem formu ve geçmişi.
import { htmlKac, sayiBicimle, tarihBicimle, tlBicimle, tonu, yuzdeBicimle } from "../bicim.js";
import { portfoyOzeti, PortfoyHatasi } from "../portfoy.js";
import { adetOku, bugunIstanbul, sayiOku } from "../portfoy_deposu.js";
import { sembolTemizle } from "../hesap.js";
import { hisseAra } from "../hisse_adlari.js";
import { hisseAdresi } from "../yonlendirme.js";
import { UYARI_METNI } from "../ayarlar.js";
import { enYeniCanli, istanbulSaati, sonIslemBicimle } from "../canli.js";
import { karneBolumuKur } from "./portfoy_karnesi.js";
import {
  ayarAraligi, pozisyonBuyuklugu, riskAyarlari, yuklenmeUyarilari, zararKesDurumu, zararKesUyarilari,
} from "../risk.js";
import { RISK_OLCUMU } from "../risk_verisi.js";
import { portfoySeciciHtml } from "../portfoy_secici.js";

const isaretliTl = (x) => (x === null ? "–" : `${x > 0 ? "+" : ""}${tlBicimle(x)}`);
const isaretliSayi = (x) => (x === null ? "–" : `${x > 0 ? "+" : ""}${sayiBicimle(x, 2)}`);
// Hafta sonu + resmi tatil payı: bundan eski kapanış "güncellenmedi" sayılır.
const ESKI_VERI_GUN = 4;
const ton = tonu;
const yuzdeYaz = (x) => `%${sayiBicimle(x, 1)}`;
// Satır sonunda "-" ile "%18,7" ayrılmasın.
const eksiYuzde = (x) => `<span class="bolunmez">${yuzdeBicimle(x)}</span>`;
// Sermaye "100.000", "100000" ya da "100.000,50" yazılabilir.
const tutarOku = (x) => {
  const tam = adetOku(x);
  return Number.isFinite(tam) ? tam : sayiOku(x);
};
const bellekDeposu = () => {
  const m = new Map();
  return { oku: (k) => m.get(k) ?? null, yaz: (k, v) => m.set(k, v) };
};

const AYAR_ALANLARI = [
  { ad: "zararKesYuzde", etiket: "Zarar-kes (%)",
    not: "Alış ortalamasının bu kadar altına inen hisse için uyarır. Varsayılan %15: BIST 500'de "
      + "2014–2026 backtest'inde %15 zarar-kes en kötü %5'lik 60 günlük kaybı yaklaşık -%34'ten "
      + "-%20'ye indirdi, ortalama getiriyi yalnız ~1 puan düşürdü. O'Neil'in %8'i BIST'te dar kaldı: "
      + "sinyallerin yarısından fazlasında çalışıp ortalamayı ~3 puan düşürdü." },
  { ad: "riskYuzde", etiket: "İşlem başı risk (%)",
    not: "Zarar-kes çalışırsa bir işlemde sermayenin en çok bu kadarını kaybedersin. Bu senin tercihin; "
      + "%1 klasik kural (Turtle, O'Neil). Hesap: üst üste 10 zarar-kes, %1 riskle sermayenin ~%9,6'sı eder." },
  { ad: "hisseSiniri", etiket: "Tek hisse sınırı (%)",
    not: (oz) => "Bir hisse portföyün bundan fazlası olunca uyarır. Sınır senin tercihin (O'Neil 4–6 hisse önerir, "
      + "hisse başı ~%20–25)." + (oz ? ` Neden önemli: BIST 500 ölçümünde kötü dönemde tek hisse (medyan) `
      + `${yuzdeBicimle(oz.tek_hisse_medyan)}, farklı sektörlerden 5 hisselik sepet ${yuzdeBicimle(oz.bes_hisse_farkli_sektor)}, `
      + `tüm piyasa ${yuzdeBicimle(oz.piyasa_sepeti)} düştü. Sektör ayrıca uyarılmıyor: aynı sektörden 5 hisse `
      + `(${yuzdeBicimle(oz.bes_hisse_ayni_sektor)}) farklı sektörlerden 5 hisseyle neredeyse aynı düştü.` : "") },
];


// tur "deneme": gerçek para koymadan elle tutulan portföy; ayrı kayıt, aynı ekran.
const DENEME_NOTU = `<p class="not deneme-notu">Gerçek para yok: burada denemek istediğin alış ve
  satışları gir, sonucunu izle. Kendi portföyünden tamamen ayrıdır.</p>`;

const sablon = (olcum, tur) => `
  <header class="ust ust-duz">
    <p class="marka">Borsa Kaplanı</p>
    <h1 class="ekran-adi">${tur === "deneme" ? "Deneme portföyü" : "Portföy"}</h1>
    ${portfoySeciciHtml(tur === "deneme" ? "deneme" : "portfoy")}
  </header>
  <main class="icerik">
    ${tur === "deneme" ? DENEME_NOTU : ""}
    <section class="toplam" aria-label="Portföy toplamı">
      <p class="toplam-etiket">Güncel değer</p>
      <p class="toplam-deger" data-alan="toplam-deger">–</p>
      <dl class="toplam-alt">
        <div><dt>Kâr/zarar</dt><dd data-alan="toplam-kz">–</dd></div>
        <div><dt>Satışlardan gerçekleşen</dt><dd data-alan="gerceklesen">–</dd></div>
      </dl>
      <p class="not" data-alan="fiyat-tarihi" hidden></p>
      <p class="not" data-alan="fiyatsiz" hidden></p>
    </section>

    <p class="bos" data-alan="bos" hidden>${tur === "deneme" ? "Deneme portföyün" : "Portföyün"} boş. Aşağıdan ilk alışını gir.</p>

    <section class="risk-uyari" data-alan="risk-uyari-bolum" hidden aria-live="polite">
      <h2>Risk uyarıları</h2>
      <ul class="risk-uyarilari" data-alan="risk-uyarilari"></ul>
      <p class="not" data-alan="risk-uyari-notu"></p>
    </section>

    <section data-alan="dagilim-bolum" hidden>
      <h2>Dağılım</h2>
      <ol class="dagilim" data-alan="dagilim"></ol>
    </section>

    <section class="karne" data-alan="karne-bolum" hidden></section>

    <section data-alan="hisseler-bolum" hidden>
      <h2>Hisseler</h2>
      <table class="izleme portfoy" data-alan="hisseler">
        <thead><tr><th scope="col">Hisse</th><th scope="col">Değer</th><th scope="col">K/Z</th></tr></thead>
        <tbody></tbody>
      </table>
      <div class="zarar-kes-alarm">
        <button type="button" data-alan="zarar-kes-alarm" hidden>Zarar-kes alarmlarını kur</button>
        <p class="not" data-alan="zarar-kes-alarm-mesaj"></p>
      </div>
    </section>

    <section>
      <h2>İşlem ekle</h2>
      <form class="islem-formu" autocomplete="off" novalidate>
        <fieldset class="tur-secimi">
          <legend class="gizli">İşlem türü</legend>
          <label><input type="radio" name="tur" value="alis" checked /><span>Alış</span></label>
          <label><input type="radio" name="tur" value="satis" /><span>Satış</span></label>
        </fieldset>
        <div class="alan alan-genis sembol-alani">
          <label class="alan">Hisse
            <input name="sembol" type="text" placeholder="Kod ya da ad, ör. THYAO, Türk Hava"
              autocapitalize="characters" autocorrect="off" spellcheck="false"
              role="combobox" aria-autocomplete="list" aria-controls="portfoy-oneriler" aria-expanded="false" /></label>
          <ul class="oneriler" id="portfoy-oneriler" data-alan="sembol-oneriler" role="listbox" hidden></ul>
        </div>
        <label class="alan">Adet<input name="adet" type="text" inputmode="numeric" placeholder="100" /></label>
        <label class="alan">Fiyat (TL)<input name="fiyat" type="text" inputmode="decimal" placeholder="280,50" /></label>
        <p class="not alan-genis" data-alan="fiyat-notu" aria-live="polite"></p>
        <label class="alan alan-genis">Komisyon + BSMV (TL)<input name="komisyon" type="text" inputmode="decimal"
          placeholder="isteğe bağlı, ör. 12,40" /></label>
        <p class="tutar alan-genis" data-alan="tutar" aria-live="polite"></p>
        <label class="alan alan-genis">Tarih<input name="tarih" type="date" /></label>
        <button type="submit" class="kaydet">Kaydet</button>
        <p class="form-mesaj" data-alan="form-mesaj" role="status"></p>
      </form>
    </section>

    <section class="risk-hesap">
      <h2>Ne kadar almalıyım?</h2>
      <form class="islem-formu risk-formu" data-alan="risk-formu" autocomplete="off" novalidate>
        <label class="alan">Hisse<input name="risk-sembol" type="text" placeholder="ör. ASELS"
          autocapitalize="characters" autocorrect="off" spellcheck="false" /></label>
        <label class="alan">Fiyat (TL)<input name="risk-fiyat" type="text" inputmode="decimal" placeholder="70,50" /></label>
        <label class="alan alan-genis">Sermaye (TL)<input name="risk-sermaye" type="text" inputmode="decimal"
          placeholder="ör. 100.000" /></label>
        <p class="tutar alan-genis pozisyon-sonuc" data-alan="pozisyon-sonuc" aria-live="polite"></p>
      </form>
      <details class="risk-ayarlari">
        <summary>Risk ayarları</summary>
        <form class="islem-formu" data-alan="ayar-formu" novalidate>
          ${AYAR_ALANLARI.map((a) => `
          <label class="alan alan-genis">${a.etiket}<input name="ayar-${a.ad}" type="text" inputmode="decimal" /></label>
          <p class="not alan-genis">${typeof a.not === "function" ? a.not(olcum?.ozet) : a.not}</p>`).join("")}
          <p class="form-mesaj alan-genis" data-alan="ayar-mesaj" role="status"></p>
          <p class="not alan-genis" data-alan="olcum-notu"></p>
        </form>
      </details>
    </section>

    <section data-alan="islemler-bolum" hidden>
      <h2>İşlemler</h2>
      <ul class="islemler" data-alan="islemler"></ul>
    </section>

    <section class="yedek">
      <h2>Yedek</h2>
      <p class="not">İşlemlerin yalnız bu telefonda. Ara sıra yedeği Dosyalar'a kaydet; telefon
        değişirse ya da kayıtlar silinirse oradan geri yükleyebilirsin.</p>
      <div class="yedek-dugmeleri">
        <button type="button" data-alan="yedek-indir">Yedeği kaydet</button>
        <label class="dugme">Yedekten yükle
          <input type="file" accept="application/json,.json" data-alan="yedek-dosya" hidden /></label>
      </div>
      <p class="form-mesaj" data-alan="yedek-mesaj" role="status"></p>
      <button type="button" class="tehlikeli" data-alan="yedek-onay" hidden>Evet, yedeği yükle</button>
    </section>

    <p class="uyari">Portföy bilgilerin yalnızca bu telefonda saklanır; Safari sekmesi ile Ana Ekran
      uygulaması ayrı kayıt tutar. Uygulamayı hep Ana Ekran'dan aç. ${UYARI_METNI}</p>
  </main>
`;

export async function portfoyEkraniKur(kok, {
  depo, ozetGetir, listeGetir, hisseAc, bugun = bugunIstanbul, ayarDepo = bellekDeposu(), olcum = RISK_OLCUMU,
  alarmlar = null, kiyasGetir = null, hisseGetir = null, tur: portfoyTuru = "gercek",
}) {
  kok.innerHTML = sablon(olcum, portfoyTuru);
  const $ = (alan) => kok.querySelector(`[data-alan="${alan}"]`);
  // Karne: BIST 100, dolar, altın ve enflasyonla kıyas (kiyas.json yoksa gizli kalır).
  const karne = kiyasGetir ? karneBolumuKur($("karne-bolum"), { kiyasGetir, hisseGetir }) : null;
  const form = kok.querySelector("form");
  const alan = (ad) => form.querySelector(`[name="${ad}"]`);
  alan("tarih").value = bugun();

  let ozetler = {};
  let semboller = [];
  const ayarlar = riskAyarlari(ayarDepo);
  let portfoyDegeri = null;
  let sonSatirlar = [];

  function formMesaji(metin, hata = false) {
    $("form-mesaj").textContent = metin;
    $("form-mesaj").dataset.ton = hata ? "dusus" : "notr";
  }

  // Fiyatların hangi günün kapanışı olduğu; eski ya da güncellenmemiş veri uyarısı.
  function fiyatTarihiMetni(toplam, satirlar = []) {
    if (!toplam.fiyatTarihi) return "";
    const canli = enYeniCanli(satirlar.map((s) => ozetler?.[s.sembol]));
    const parcalar = [canli
      ? `Anlık fiyatlarla, son işlem ${sonIslemBicimle(canli)} (~15 dk gecikmeli).`
      : `${tarihBicimle(toplam.fiyatTarihi)} kapanış fiyatlarıyla.`];
    const gun = Math.round((Date.parse(bugun()) - Date.parse(toplam.fiyatTarihi)) / 86400000);
    if (gun > ESKI_VERI_GUN) parcalar.push(`Veriler ${gun} gündür güncellenmedi; değerler eski.`);
    if (toplam.eskiFiyatlilar.length) {
      parcalar.push(`Güncel değil, eski fiyatla hesaplandı: ${toplam.eskiFiyatlilar.join(", ")}.`);
    }
    return parcalar.join(" ");
  }

  function zararKesHucresi(s, oran) {
    const d = zararKesDurumu(s, oran);
    const uzak = d.mesafeYuzde === null ? "" : d.tetiklendi ? ", altında" : `, ${yuzdeYaz(d.mesafeYuzde)} uzakta`;
    return `<small class="zarar-kes">Zarar-kes ${sayiBicimle(d.fiyat, 2)}${uzak}</small>`;
  }

  function riskUyarilariniCiz(satirlar, ayar) {
    const maddeler = [];
    for (const u of zararKesUyarilari(satirlar, ayar.zararKesYuzde)) {
      maddeler.push(`<li data-tur="zarar-kes"><b>${htmlKac(u.sembol)} zarar-kes seviyesinin altında.</b>
        Fiyat ${sayiBicimle(u.guncel, 2)} TL, zarar-kes ${sayiBicimle(u.zararKes, 2)} TL
        (alış ortalaması ${sayiBicimle(u.ortMaliyet, 2)} TL, ${eksiYuzde(u.kayipYuzde)}).</li>`);
    }
    for (const u of yuklenmeUyarilari(satirlar, olcum, ayar)) {
      const etki = u.kotu60 === null ? ""
        : ` Bu hissenin kötü dönem düşüşü ${eksiYuzde(u.kotu60)}; tekrarlanırsa portföy ${eksiYuzde(u.portfoyEtkisi)}.`;
      maddeler.push(`<li data-tur="hisse"><b>${htmlKac(u.sembol)} portföyün %${sayiBicimle(u.agirlikYuzde, 1)}'ı</b>
        (sınır %${sayiBicimle(ayar.hisseSiniri, 0)}).${etki}</li>`);
    }
    $("risk-uyari-bolum").hidden = maddeler.length === 0;
    $("risk-uyarilari").innerHTML = maddeler.join("");
    $("risk-uyari-notu").textContent = maddeler.some((m) => m.includes("kötü dönem"))
      ? "Kötü dönem düşüşü: 60 iş günlük getirilerin en kötü %5'lik dilimi, "
        + `BIST verisi ${olcumDonemi()}. Ayarları "Ne kadar almalıyım?" altından değiştirebilirsin.`
      : "Ayarları \"Ne kadar almalıyım?\" altından değiştirebilirsin.";
  }

  const olcumDonemi = () => (olcum?.donem ? `${tarihBicimle(olcum.donem[0])} – ${tarihBicimle(olcum.donem[1])}` : "");

  // --- Ne kadar almalıyım? ---
  const riskAlan = (ad) => kok.querySelector(`[name="risk-${ad}"]`);
  let otomatikRiskFiyati = null;

  function riskFiyatDoldur() {
    const sembol = sembolTemizle(riskAlan("sembol").value);
    const o = sembol ? ozetler?.[sembol] : null;
    const mevcut = riskAlan("fiyat").value.trim();
    if (mevcut !== "" && mevcut !== otomatikRiskFiyati) return;
    otomatikRiskFiyati = o && Number.isFinite(o.fiyat) ? sayiBicimle(o.fiyat, 2) : null;
    riskAlan("fiyat").value = otomatikRiskFiyati ?? "";
  }

  function pozisyonHesapla() {
    const ayar = ayarlar.oku();
    riskAlan("sermaye").placeholder = portfoyDegeri > 0
      ? `boşsa portföy değeri: ${sayiBicimle(portfoyDegeri, 2)}` : "ör. 100.000";
    const yazilan = riskAlan("sermaye").value.trim();
    const sermaye = yazilan === "" ? portfoyDegeri : tutarOku(yazilan);
    const fiyat = sayiOku(riskAlan("fiyat").value);
    const p = pozisyonBuyuklugu({ sermaye, riskYuzde: ayar.riskYuzde, fiyat, zararKesYuzde: ayar.zararKesYuzde });
    const kutu = $("pozisyon-sonuc");
    if (!p) {
      kutu.textContent = "Fiyat ve sermaye gir; zarar-kes ve risk oranı ayarlardan gelir.";
      return;
    }
    if (p.adet === 0) {
      kutu.textContent = `Bu sermaye ve riskle 1 adet bile alınamaz (1 adetin riski ${tlBicimle(fiyat * ayar.zararKesYuzde / 100)}).`;
      return;
    }
    const sembol = sembolTemizle(riskAlan("sembol").value);
    const kotu = sembol ? olcum?.hisseler?.[sembol]?.kotu60 ?? null : null;
    const parcalar = [
      `<b>${p.adet} adet</b> ≈ ${tlBicimle(p.tutar)} (sermayenin %${sayiBicimle(p.agirlikYuzde, 1)}'i).`,
      `Zarar-kes ${tlBicimle(p.zararKesFiyati)}; çalışırsa kayıp ${tlBicimle(p.riskTl)} `
        + `(sermayenin %${sayiBicimle((p.riskTl / sermaye) * 100, 2)}'i).`,
    ];
    if (p.sermayeSiniri) parcalar.push("Sermayen bu kadarına yetiyor; risk sınırına ulaşılmadı.");
    if (kotu !== null) {
      parcalar.push(`${htmlKac(sembol)} kötü dönem düşüşü ${eksiYuzde(kotu)} (60 iş günü, en kötü %5)`
        + (kotu <= -ayar.zararKesYuzde ? "; böyle bir dönemde zarar-kes büyük ihtimalle çalışır." : "."));
    }
    kutu.innerHTML = parcalar.join(" ");
  }

  for (const ad of ["sembol", "fiyat", "sermaye"]) {
    riskAlan(ad).addEventListener("input", () => {
      if (ad === "sembol") riskFiyatDoldur();
      pozisyonHesapla();
    });
  }

  // --- Zarar-kes alarmı: Alarmlar'a "fiyat X altına düşerse" olarak eklenir; bildirimler açıksa
  // uygulama kapalıyken de telefona gelir (alarmlar sunucuyla eşitlenir). ---
  $("zarar-kes-alarm").addEventListener("click", () => {
    const oran = ayarlar.oku().zararKesYuzde;
    const mevcut = alarmlar.oku().filter((a) => a.olcu === "fiyat" && a.yon === "altina" && !a.tetiklenme);
    const kurulan = [];
    for (const s of sonSatirlar) {
      const esik = Math.round(zararKesDurumu(s, oran).fiyat * 100) / 100;
      if (mevcut.some((a) => a.sembol === s.sembol && Math.abs(a.esik - esik) < 0.005)) continue;
      alarmlar.ekle({ sembol: s.sembol, olcu: "fiyat", yon: "altina", esik });
      kurulan.push(`${s.sembol} ${sayiBicimle(esik, 2)}`);
    }
    $("zarar-kes-alarm-mesaj").textContent = kurulan.length
      ? `${kurulan.length} hisseye zarar-kes alarmı kuruldu (${kurulan.join(", ")}). Alarmlar sekmesinde görünür; `
        + "bildirimler açıksa uygulama kapalıyken de haber verir. Yeni alış ortalamayı değiştirirse tekrar bas."
      : "Hepsinde zarar-kes alarmı zaten var.";
  });

  // --- Risk ayarları ---
  function ayarlariDoldur() {
    const a = ayarlar.oku();
    for (const { ad } of AYAR_ALANLARI) kok.querySelector(`[name="ayar-${ad}"]`).value = sayiBicimle(a[ad], a[ad] % 1 ? 1 : 0);
  }
  $("ayar-formu").addEventListener("change", async (e) => {
    const ad = e.target.name?.replace(/^ayar-/, "");
    const tanim = AYAR_ALANLARI.find((a) => a.ad === ad);
    if (!tanim) return;
    const deger = sayiOku(e.target.value);
    const [alt, ust] = ayarAraligi(ad);
    if (!(deger >= alt && deger <= ust)) {
      $("ayar-mesaj").textContent = `${tanim.etiket.replace(/ \(%\)$/, "")} ${sayiBicimle(alt, alt % 1 ? 1 : 0)} ile ${ust} arasında olmalı.`;
      $("ayar-mesaj").dataset.ton = "dusus";
      ayarlariDoldur();
      return;
    }
    ayarlar.yaz({ [ad]: deger });
    $("ayar-mesaj").textContent = "Kaydedildi.";
    $("ayar-mesaj").dataset.ton = "notr";
    await ciz();
  });
  $("ayar-formu").addEventListener("submit", (e) => e.preventDefault());
  $("risk-formu").addEventListener("submit", (e) => e.preventDefault());
  ayarlariDoldur();
  const oz = olcum?.ozet;
  $("olcum-notu").textContent = oz
    ? `Ölçüm: BIST 500 hisseleri, ${olcumDonemi()}; "kötü dönem düşüşü" 60 iş günlük getirilerin en kötü %5'lik dilimi. `
      + "Uyarılar ortalama maliyete ve son fiyata göre, uygulama açıkken hesaplanır."
    : "";

  async function ciz() {
    let islemler;
    try {
      islemler = await depo.listele();
    } catch (hata) {
      formMesaji(hata.message, true);
      return;
    }
    let ozet;
    try {
      ozet = portfoyOzeti(islemler, ozetler);
    } catch (hata) {
      formMesaji(hata.message, true);
      return;
    }
    const { satirlar, toplam } = ozet;
    karne?.ciz(islemler, toplam, bugun()).catch(() => {});
    const ayar = ayarlar.oku();

    $("toplam-deger").textContent = tlBicimle(toplam.deger);
    const kz = $("toplam-kz");
    kz.textContent = `${isaretliTl(toplam.kzTl)} (${yuzdeBicimle(toplam.kzYuzde)})`;
    kz.dataset.ton = ton(toplam.kzTl);
    $("gerceklesen").textContent = isaretliTl(toplam.gerceklesenKz);
    $("gerceklesen").dataset.ton = ton(toplam.gerceklesenKz);
    $("fiyatsiz").hidden = toplam.fiyatsizlar.length === 0;
    $("fiyatsiz").textContent = toplam.deger === null
      ? "Fiyat verisi alınamadı; toplam değer ve kâr/zarar hesaplanamıyor. İnternet bağlantını kontrol et."
      : `Fiyat bulunamadı, toplama katılmadı: ${toplam.fiyatsizlar.join(", ")}`;
    $("fiyat-tarihi").hidden = !toplam.fiyatTarihi;
    $("fiyat-tarihi").textContent = fiyatTarihiMetni(toplam, satirlar);

    $("bos").hidden = satirlar.length > 0;
    $("hisseler-bolum").hidden = satirlar.length === 0;
    kok.querySelector("tbody").innerHTML = satirlar
      .map((s) => `
        <tr data-sembol="${htmlKac(s.sembol)}"${zararKesDurumu(s, ayar.zararKesYuzde).tetiklendi ? ' data-zarar-kes="tetiklendi"' : ""}>
          <td class="sembol"><a href="${htmlKac(hisseAdresi(s.sembol))}">${htmlKac(s.sembol)}</a>
            <small>${s.adet} adet, ort. ${sayiBicimle(s.ortMaliyet, 2)}</small>
            ${s.eskiFiyat ? `<small class="eski-fiyat">${tarihBicimle(s.fiyatTarihi)} fiyatı, güncel değil</small>` : ""}</td>
          <td class="sayi">${s.deger === null ? '<span class="soluk">Fiyat bulunamadı</span>' : sayiBicimle(s.deger, 2)}</td>
          <td class="sayi" data-ton="${ton(s.kzTl)}">${isaretliSayi(s.kzTl)}<small>${yuzdeBicimle(s.kzYuzde)}</small>
            ${zararKesHucresi(s, ayar.zararKesYuzde)}</td>
        </tr>`)
      .join("");

    riskUyarilariniCiz(satirlar, ayar);
    portfoyDegeri = toplam.deger;
    sonSatirlar = satirlar;
    $("zarar-kes-alarm").hidden = !alarmlar || satirlar.length === 0;
    pozisyonHesapla();

    const fiyatli = satirlar.filter((s) => s.agirlik !== null);
    $("dagilim-bolum").hidden = fiyatli.length === 0;
    const enBuyuk = Math.max(...fiyatli.map((s) => s.agirlik), 0);
    $("dagilim").innerHTML = fiyatli
      .map((s) => `
        <li data-sembol="${htmlKac(s.sembol)}">
          <span class="ad">${htmlKac(s.sembol)}</span>
          <span class="cubuk" aria-hidden="true"><span style="width:${enBuyuk ? (s.agirlik / enBuyuk) * 100 : 0}%"></span></span>
          <span class="oran">%${sayiBicimle(s.agirlik * 100, 1)}</span>
          <span class="gizli">, ${tlBicimle(s.deger)}</span>
        </li>`)
      .join("");

    const sirali = [...islemler].sort((a, b) => (a.tarih === b.tarih ? b.id - a.id : a.tarih < b.tarih ? 1 : -1));
    $("islemler-bolum").hidden = sirali.length === 0;
    $("islemler").innerHTML = sirali
      .map((i) => `
        <li>
          <span class="islem-tur" data-tur="${i.tur}">${i.tur === "alis" ? "Alış" : "Satış"}</span>
          <span class="islem-ana"><b>${htmlKac(i.sembol)}</b> ${i.adet} × ${sayiBicimle(i.fiyat, 2)} TL${
            i.komisyon ? ` + ${sayiBicimle(i.komisyon, 2)} TL komisyon` : ""}
            <small>${tarihBicimle(i.tarih)}</small></span>
          <button type="button" data-sil="${i.id}" aria-label="${htmlKac(i.sembol)} ${tarihBicimle(i.tarih)} işlemini sil">Sil</button>
        </li>`)
      .join("");
  }

  // --- Fiyatı son kapanışla doldur, tutarı anında göster ---
  // Fiyat alanı boşken ya da en son bizim doldurduğumuz değeri taşırken güncellenir;
  // kullanıcının elle yazdığı fiyat hiç ezilmez.
  let otomatikFiyat = null;

  function fiyatDoldur() {
    const sembol = sembolTemizle(alan("sembol").value);
    const ozet = sembol ? ozetler?.[sembol] : null;
    const mevcut = alan("fiyat").value.trim();
    if (mevcut !== "" && mevcut !== otomatikFiyat) return;
    if (ozet && Number.isFinite(ozet.fiyat)) {
      otomatikFiyat = sayiBicimle(ozet.fiyat, 2);
      alan("fiyat").value = otomatikFiyat;
      const kaynak = ozet.canli_zaman ? `Anlık fiyat (${istanbulSaati(ozet.canli_zaman)})`
        : ozet.tarih ? `${tarihBicimle(ozet.tarih)} kapanışı` : "Son fiyat";
      $("fiyat-notu").textContent = `${kaynak} dolduruldu; ` +
        "alış fiyatın farklıysa değiştir.";
    } else {
      if (mevcut !== "") alan("fiyat").value = "";
      otomatikFiyat = null;
      $("fiyat-notu").textContent = "";
    }
  }

  function tutarYaz() {
    const adet = adetOku(alan("adet").value);
    const fiyat = sayiOku(alan("fiyat").value);
    if (!(adet > 0) || !(fiyat > 0)) {
      $("tutar").textContent = "";
      return;
    }
    const tutar = Math.round(adet * fiyat * 100) / 100;
    let metin = `Tutar: ${tlBicimle(tutar)}`;
    const komisyon = alan("komisyon").value.trim() === "" ? 0 : sayiOku(alan("komisyon").value);
    if (komisyon > 0) {
      const satis = form.querySelector("input[name=tur]:checked").value === "satis";
      metin += satis
        ? ` · komisyon sonrası ${tlBicimle(Math.round((tutar - komisyon) * 100) / 100)}`
        : ` · komisyonla ${tlBicimle(Math.round((tutar + komisyon) * 100) / 100)}`;
    }
    $("tutar").textContent = metin;
  }

  // --- Hisse alanında kod ya da şirket adıyla öneri (yalnız toplanan hisseler) ---
  const oneriKutusu = $("sembol-oneriler");
  function oneriKapat() {
    oneriKutusu.hidden = true;
    alan("sembol").setAttribute("aria-expanded", "false");
  }
  function onerileriGoster() {
    const yazi = alan("sembol").value;
    const evren = [...new Set([...semboller, ...Object.keys(ozetler ?? {})])].sort();
    const bulunan = hisseAra(evren, yazi, 6);
    const tamKod = sembolTemizle(yazi);
    if (bulunan.length === 0 || (bulunan.length === 1 && bulunan[0].sembol === tamKod)) {
      oneriKutusu.innerHTML = "";
      oneriKapat();
      return;
    }
    oneriKutusu.innerHTML = bulunan
      .map((h) => `<li role="option"><button type="button" data-oneri="${htmlKac(h.sembol)}">${htmlKac(h.sembol)}${
        h.ad ? ` <small>${htmlKac(h.ad)}</small>` : ""}</button></li>`)
      .join("");
    oneriKutusu.hidden = false;
    alan("sembol").setAttribute("aria-expanded", "true");
  }
  // Dokunurken giriş alanı odağı kaybetmesin, yoksa liste tıklamadan önce kapanır.
  oneriKutusu.addEventListener("pointerdown", (e) => e.preventDefault());
  oneriKutusu.addEventListener("mousedown", (e) => e.preventDefault());
  oneriKutusu.addEventListener("click", (e) => {
    const dugme = e.target.closest("[data-oneri]");
    if (!dugme) return;
    alan("sembol").value = dugme.dataset.oneri;
    oneriKapat();
    fiyatDoldur();
    tutarYaz();
    alan("adet").focus();
  });
  alan("sembol").addEventListener("blur", oneriKapat);
  alan("sembol").addEventListener("keydown", (e) => {
    if (e.key === "Escape") oneriKapat();
  });

  alan("sembol").addEventListener("input", onerileriGoster);
  alan("sembol").addEventListener("input", fiyatDoldur);
  alan("sembol").addEventListener("change", fiyatDoldur);
  alan("fiyat").addEventListener("input", () => {
    if (alan("fiyat").value.trim() !== otomatikFiyat) $("fiyat-notu").textContent = "";
  });
  form.addEventListener("input", tutarYaz);
  form.addEventListener("change", tutarYaz);

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    formMesaji("");
    const tur = form.querySelector("input[name=tur]:checked").value;
    try {
      await depo.ekle(
        { tur, sembol: alan("sembol").value, adet: alan("adet").value, fiyat: alan("fiyat").value,
          komisyon: alan("komisyon").value, tarih: alan("tarih").value },
        semboller.length ? semboller : undefined
      );
      alan("sembol").value = alan("adet").value = alan("fiyat").value = alan("komisyon").value = "";
      otomatikFiyat = null;
      oneriKapat();
      $("fiyat-notu").textContent = $("tutar").textContent = "";
      formMesaji(tur === "alis" ? "Alış kaydedildi." : "Satış kaydedildi.");
      await ciz();
    } catch (hata) {
      formMesaji(hata instanceof PortfoyHatasi ? hata.message : `Kaydedilemedi: ${hata.message}`, true);
    }
  });

  $("islemler").addEventListener("click", async (e) => {
    const dugme = e.target.closest("[data-sil]");
    if (!dugme) return;
    try {
      await depo.sil(Number(dugme.dataset.sil));
      formMesaji("İşlem silindi.");
      await ciz();
    } catch (hata) {
      formMesaji(hata.message, true);
    }
  });

  kok.querySelector("tbody").addEventListener("click", (e) => {
    const satir = e.target.closest("tr[data-sembol]");
    if (satir) {
      e.preventDefault();
      hisseAc(satir.dataset.sembol);
    }
  });

  // --- Yedek (denetim 2 #13) ---
  function yedekMesaji(metin, hata = false) {
    $("yedek-mesaj").textContent = metin;
    $("yedek-mesaj").dataset.ton = hata ? "dusus" : "notr";
  }
  let bekleyenYedek = null;

  $("yedek-indir").addEventListener("click", async () => {
    try {
      const metin = await depo.disaAktar();
      const ad = `borsa-kaplani-${portfoyTuru === "deneme" ? "deneme" : "portfoy"}-${bugun()}.json`;
      const dosya = new File([metin], ad, { type: "application/json" });
      const nav = globalThis.navigator;
      if (nav?.canShare?.({ files: [dosya] }) && nav.share) {
        await nav.share({ files: [dosya], title: "Borsa Kaplanı portföy yedeği" });
      } else {
        const a = document.createElement("a");
        a.href = URL.createObjectURL(dosya);
        a.download = ad;
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 10000);
      }
      yedekMesaji(`Yedek hazır: ${ad}`);
    } catch (hata) {
      if (hata?.name === "AbortError") return; // paylaşım penceresi kapatıldı
      yedekMesaji(`Yedek alınamadı: ${hata.message}`, true);
    }
  });

  $("yedek-dosya").addEventListener("change", async (e) => {
    const dosya = e.target.files?.[0];
    $("yedek-onay").hidden = true;
    bekleyenYedek = null;
    if (!dosya) return;
    try {
      const kayitlar = await depo.yedekOku(await dosya.text());
      const mevcut = (await depo.listele()).length;
      bekleyenYedek = kayitlar;
      yedekMesaji(`Yedekte ${kayitlar.length} işlem var.` +
        (mevcut ? ` Yüklersen mevcut ${mevcut} işlem silinir ve yerine bunlar gelir.` : ""));
      $("yedek-onay").hidden = false;
    } catch (hata) {
      yedekMesaji(hata.message, true);
    }
    e.target.value = "";
  });

  $("yedek-onay").addEventListener("click", async () => {
    if (!bekleyenYedek) return;
    try {
      const adet = await depo.yedektenYukle(bekleyenYedek);
      bekleyenYedek = null;
      $("yedek-onay").hidden = true;
      yedekMesaji(`Yedek yüklendi: ${adet} işlem.`);
      await ciz();
    } catch (hata) {
      yedekMesaji(`Yedek yüklenemedi, kayıtlar değişmedi: ${hata.message}`, true);
    }
  });

  async function yenile() {
    try {
      [ozetler, semboller] = await Promise.all([ozetGetir(), listeGetir()]);
    } catch (hata) {
      formMesaji(hata.message, true);
    }
    await ciz();
  }

  await yenile();
  return { yenile };
}
