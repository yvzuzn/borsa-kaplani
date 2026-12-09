// İzleme listesi ekranı: ekle/çıkar ve özet tablo.
import { sayiBicimle, yuzdeBicimle, tarihBicimle, tonu } from "../bicim.js";
import { rsiTonu } from "../hesap.js";
import { izlemeListesi, izlemeSatirlari } from "../izleme.js";
import { hisseAdresi } from "../yonlendirme.js";
import { RSI_YAZI } from "../metinler.js";
import { UYARI_METNI } from "../ayarlar.js";

const SABLON = `
  <header class="ust">
    <p class="marka">Borsa Kaplanı</p>
    <h1 class="ekran-adi">İzleme listesi</h1>
    <form class="ekle" autocomplete="off">
      <label class="gizli" for="izleme-ekle">Eklenecek hisse</label>
      <input id="izleme-ekle" type="text" placeholder="Hisse ekle, ör. THYAO"
        autocapitalize="characters" autocorrect="off" spellcheck="false" enterkeyhint="done" />
      <button type="submit">Ekle</button>
    </form>
  </header>
  <main class="icerik">
    <p class="mesaj" data-alan="mesaj" role="status" hidden></p>
    <table class="izleme">
      <thead><tr>
        <th scope="col">Hisse</th><th scope="col">Son fiyat</th><th scope="col">Günlük</th><th scope="col">RSI</th>
        <th scope="col" title="Ertesi gün için %80 olasılıklı değişim aralığı">Yarın (%80)</th>
        <th scope="col" title="Modelin yarın için beklediği % değişim ve geçmişte tutup tutmadığı">Beklenen</th>
        <th scope="col"><span class="gizli">Çıkar</span></th>
      </tr></thead>
      <tbody></tbody>
    </table>
    <p class="bos" data-alan="bos" hidden>Listen boş. Yukarıdan sembol yazıp ekle.</p>
    <p class="dipnot" data-alan="dipnot"></p>
    <p class="uyari">${UYARI_METNI}</p>
  </main>
`;

// Ertesi gün aralığı ve geçmişte ne kadar tuttuğu (iPhone'da başlık ipucu görünmez).
function yarinHucresi(e) {
  if (!e) return "–";
  const isabet = e.isabet === null || e.isabet === undefined ? "" : `tuttu %${Math.round(e.isabet)}`;
  const guven = e.guvenilir === false ? " · güvenme" : "";
  return `${yuzdeBicimle(e.alt_yuzde)} / ${yuzdeBicimle(e.ust_yuzde)}` +
    (isabet ? `<small class="${e.guvenilir === false ? "eski-fiyat" : "soluk"}">${isabet}${guven}</small>` : "");
}

// Beklenen yarınki değişim; geçmişte tutmadıysa altında "güvenilmez" yazar.
function beklenenHucresi(b) {
  if (!b || b.yuzde === null || b.yuzde === undefined) return "–";
  const etiket = b.guvenilir === true
    ? `<small class="soluk">tuttu</small>`
    : `<small class="eski-fiyat">güvenilmez</small>`;
  return `<span data-ton="${tonu(Math.round(b.yuzde * 10))}">${yuzdeBicimle(b.yuzde)}</span>${etiket}`;
}

function satirHtml(s, eskiTarih) {
  const ton = tonu(s.degisim_yuzde);
  const eski = eskiTarih ? `<small class="eski-fiyat">${tarihBicimle(eskiTarih)} fiyatı</small>` : "";
  const ilk = `<td class="sembol"><a href="${hisseAdresi(s.sembol)}">${s.sembol}</a>${eski}</td>`;
  const cikar = `<td class="islem"><button type="button" data-cikar="${s.sembol}" aria-label="${s.sembol} hissesini listeden çıkar">Çıkar</button></td>`;
  if (!s.veriVar) {
    return `<tr data-sembol="${s.sembol}">${ilk}<td class="veri-yok" colspan="5">Veri yok</td>${cikar}</tr>`;
  }
  return `<tr data-sembol="${s.sembol}">${ilk}
    <td class="sayi">${sayiBicimle(s.fiyat, 2)}</td>
    <td class="sayi" data-ton="${ton}">${yuzdeBicimle(s.degisim_yuzde)}</td>
    <td><span class="rozet" data-ton="${rsiTonu(s.rsi_sinyal)}">${RSI_YAZI[s.rsi_sinyal] ?? s.rsi_sinyal}</span></td>
    <td class="sayi yarin">${yarinHucresi(s.ertesi_gun)}</td>
    <td class="sayi beklenen">${beklenenHucresi(s.beklenen)}</td>
    ${cikar}</tr>`;
}

export async function izlemeEkraniKur(kok, { ozetGetir, depo, hisseAc }) {
  kok.innerHTML = SABLON;
  const $ = (alan) => kok.querySelector(`[data-alan="${alan}"]`);
  const govde = kok.querySelector("tbody");
  const kutu = kok.querySelector("input");
  const liste = izlemeListesi(depo);
  let ozetler = {};

  function mesajGoster(metin) {
    $("mesaj").textContent = metin ?? "";
    $("mesaj").hidden = !metin;
  }

  function ciz() {
    const satirlar = izlemeSatirlari(liste.oku(), ozetler);
    const tarihler = Object.values(ozetler).map((o) => o.tarih).filter(Boolean).sort();
    const enYeni = tarihler.at(-1);
    const eskiTarihi = (s) => {
      const t = ozetler[s.sembol]?.tarih;
      return s.veriVar && t && enYeni && t < enYeni ? t : null;
    };
    govde.innerHTML = satirlar.map((s) => satirHtml(s, eskiTarihi(s))).join("");
    kok.querySelector("table").hidden = satirlar.length === 0;
    $("bos").hidden = satirlar.length > 0;
    const eskiler = satirlar.filter(eskiTarihi).map((s) => s.sembol);
    $("dipnot").textContent = enYeni
      ? `Fiyatlar ${tarihBicimle(enYeni)} kapanışı` +
        (eskiler.length ? ` (güncellenemeyen, eski fiyatlı: ${eskiler.join(", ")})` : "") +
        `. "Veri yok" yazan hisseyi izlenecekler.txt dosyasına ekle.`
      : "";
  }

  kok.querySelector("form").addEventListener("submit", (e) => {
    e.preventDefault();
    try {
      liste.ekle(kutu.value);
      kutu.value = "";
      mesajGoster(null);
      ciz();
    } catch (hata) {
      mesajGoster(hata.message);
    }
  });

  govde.addEventListener("click", (e) => {
    const cikar = e.target.closest("[data-cikar]");
    if (cikar) {
      liste.cikar(cikar.dataset.cikar);
      ciz();
      return;
    }
    const satir = e.target.closest("tr[data-sembol]");
    if (satir) {
      e.preventDefault();
      hisseAc(satir.dataset.sembol);
    }
  });

  async function yenile() {
    try {
      ozetler = (await ozetGetir()) ?? {};
      mesajGoster(null);
    } catch (hata) {
      mesajGoster(hata.message);
    }
    ciz();
  }

  ciz();
  await yenile();
  return { yenile };
}
