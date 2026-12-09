// Alarmlar ekranı: alarm tanımla, listele, yeniden kur, sil.
import { alarmMetni, degerYazisi, tetiklenmeDegeri } from "../alarm.js";
import { tarihBicimle } from "../bicim.js";
import { UYARI_METNI } from "../ayarlar.js";

const SABLON = `
  <header class="ust ust-duz">
    <p class="marka">Borsa Kaplanı</p>
    <h1 class="ekran-adi">Alarmlar</h1>
  </header>
  <main class="icerik">
    <form class="alarm-formu" autocomplete="off" novalidate>
      <label class="alan">Hisse
        <input name="sembol" type="text" placeholder="THYAO"
          autocapitalize="characters" autocorrect="off" spellcheck="false" /></label>
      <label class="alan">Ölçü
        <select name="olcu"><option value="fiyat">Fiyat</option><option value="rsi">RSI (14)</option></select></label>
      <label class="alan">Eşik<input name="esik" type="text" inputmode="decimal" placeholder="300" /></label>
      <label class="alan">Koşul
        <select name="yon"><option value="ustune">üstüne çıkarsa</option><option value="altina">altına düşerse</option></select></label>
      <button type="submit" class="kaydet">Alarm kur</button>
      <p class="form-mesaj" data-alan="mesaj" role="status"></p>
    </form>

    <h2>Kurulu alarmlar</h2>
    <p class="bos" data-alan="bos">Henüz alarm yok. Yukarıdan bir koşul yazıp kur.</p>
    <ul class="alarmlar" data-alan="liste"></ul>
    <p class="dipnot">Alarmlar uygulama açıkken birkaç dakikada bir ve uygulamaya her dönüşünde kontrol edilir. Veriler günde 4 kez güncellenir; bildirim gönderilmez.</p>
    <p class="uyari">${UYARI_METNI}</p>
  </main>
`;

export async function alarmEkraniKur(kok, { alarmlar, ozetGetir, kontrolEt = () => {} }) {
  kok.innerHTML = SABLON;
  const $ = (alan) => kok.querySelector(`[data-alan="${alan}"]`);
  const form = kok.querySelector("form");
  const alan = (ad) => form.querySelector(`[name="${ad}"]`);
  let ozetler = {};

  function simdikiDeger(a) {
    const o = ozetler[a.sembol];
    const deger = a.olcu === "rsi" ? o?.rsi : o?.fiyat;
    if (deger === null || deger === undefined) return "Veri yok";
    return a.olcu === "rsi" ? `Şu an RSI ${degerYazisi("rsi", Math.round(deger))}` : `Şu an ${degerYazisi("fiyat", deger)}`;
  }

  function ciz() {
    const liste = alarmlar.oku();
    $("bos").hidden = liste.length > 0;
    $("liste").innerHTML = liste
      .map((a) => {
        const t = a.tetiklenme;
        const durum = t
          ? `Tetiklendi: ${a.olcu === "rsi" ? "RSI " : ""}${tetiklenmeDegeri(a)} (${tarihBicimle(t.veriTarihi)})`
          : simdikiDeger(a);
        return `
          <li data-durum="${t ? "tetiklendi" : "bekliyor"}">
            <span class="alarm-metni">${alarmMetni(a)}<small>${durum}</small></span>
            <span class="alarm-dugmeler">
              ${t ? `<button type="button" data-yeniden="${a.id}">Yeniden kur</button>` : ""}
              <button type="button" data-sil="${a.id}" aria-label="${alarmMetni(a)} alarmını sil">Sil</button>
            </span>
          </li>`;
      })
      .join("");
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    try {
      alarmlar.ekle({ sembol: alan("sembol").value, olcu: alan("olcu").value, yon: alan("yon").value, esik: alan("esik").value });
      alan("sembol").value = alan("esik").value = "";
      $("mesaj").textContent = "Alarm kuruldu.";
      $("mesaj").dataset.ton = "notr";
      ciz();
      kontrolEt();
    } catch (hata) {
      $("mesaj").textContent = hata.message;
      $("mesaj").dataset.ton = "dusus";
    }
  });

  $("liste").addEventListener("click", (e) => {
    const sil = e.target.closest("[data-sil]");
    const yeniden = e.target.closest("[data-yeniden]");
    if (sil) alarmlar.sil(sil.dataset.sil);
    if (yeniden) {
      alarmlar.yenidenKur(yeniden.dataset.yeniden);
      kontrolEt();
    }
    if (sil || yeniden) ciz();
  });

  async function yenile() {
    try {
      ozetler = (await ozetGetir()) ?? {};
    } catch {
      ozetler = {};
    }
    ciz();
  }

  await yenile();
  return { ciz, yenile };
}
