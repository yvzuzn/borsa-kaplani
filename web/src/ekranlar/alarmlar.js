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
    <section class="bildirim-karti" data-alan="bildirim" hidden>
      <h2>Telefona bildirim</h2>
      <p data-alan="bildirim-durum"></p>
      <div class="bildirim-dugmeler">
        <button type="button" class="kaydet" data-bildirim="ac" hidden>Bildirimlere izin ver</button>
        <button type="button" data-bildirim="dene" hidden>Deneme bildirimi gönder</button>
        <button type="button" data-bildirim="kapat" hidden>Bildirimleri kapat</button>
      </div>
      <label class="bildirim-secenek" data-alan="aksam-alani" hidden>
        <input type="checkbox" data-bildirim="aksam" /> Her akşam özet gönder (patlama ve düşüş adayları)</label>
      <div data-alan="kap-alani" hidden>
        <label class="alan">KAP duyuruları (portföy + izleme listesi)
          <select data-bildirim="kap">
            <option value="onemli">Önemliler</option>
            <option value="hepsi">Hepsi (rutin formlar dahil)</option>
            <option value="kapali">Bildirme</option>
          </select></label>
        <p class="dipnot">Önemli: temettü, sermaye artırımı, yeni iş/ihale, finansal rapor, pay geri alım, satın alma, dava, ortak alım-satımı, özel durum. Hepsi Haberler ekranında listelenir.</p>
      </div>
      <p class="form-mesaj" data-alan="bildirim-mesaj" role="status"></p>
    </section>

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
    <p class="dipnot">Alarmlar uygulama açıkken birkaç dakikada bir ve uygulamaya her dönüşünde kontrol edilir. Bildirimler açıksa borsa açıkken (10:00–18:30) 5 dakikada bir sunucuda da kontrol edilir ve uygulama kapalıyken telefona bildirim gelir. Fiyat Yahoo'dan ~15 dk gecikmeli, RSI günde 4 kez güncellenir. Portföy ve izleme listendeki hisselerin KAP duyuruları hafta içi 10:00–24:00 arası 5 dakikada bir kontrol edilir.</p>
    <p class="uyari">${UYARI_METNI}</p>
  </main>
`;

const BILDIRIM_METINLERI = {
  "ana-ekran": "Bildirim için uygulamayı ana ekrandan açmalısın: Safari'de Paylaş → Ana Ekrana Ekle, sonra ana ekrandaki simgeden aç.",
  yok: "Bu tarayıcı bildirim desteklemiyor. iPhone'da ana ekrana eklenmiş uygulamada çalışır (iOS 16.4 ve sonrası).",
  reddedildi: "Bildirim izni kapalı. iPhone Ayarlar → Bildirimler → Borsa Kaplanı'ndan açıp buraya dön.",
  kapali: "Alarm tutunca uygulama kapalıyken de telefonuna bildirim gelsin. Alarmların Cloudflare'de de saklanır; portföy yalnız telefonda kalır.",
  acik: "Bildirimler açık. Alarm tutunca uygulama kapalıyken de telefonuna bildirim gelir.",
};

function bildirimKartiKur(kart, bildirimler) {
  if (!bildirimler) return;
  kart.hidden = false;
  const $ = (s) => kart.querySelector(s);
  const dugme = (ad) => $(`[data-bildirim="${ad}"]`);
  const mesaj = (m, ton = "notr") => { $('[data-alan="bildirim-mesaj"]').textContent = m; $('[data-alan="bildirim-mesaj"]').dataset.ton = ton; };

  async function ciz() {
    const d = bildirimler.durum();
    const acik = d.destek === "var" && d.acik && d.izin === "granted";
    const anahtar = d.destek !== "var" ? d.destek : d.izin === "denied" ? "reddedildi" : acik ? "acik" : "kapali";
    $('[data-alan="bildirim-durum"]').textContent = BILDIRIM_METINLERI[anahtar];
    dugme("ac").hidden = anahtar !== "kapali";
    dugme("dene").hidden = dugme("kapat").hidden = $('[data-alan="aksam-alani"]').hidden = !acik;
    $('[data-alan="kap-alani"]').hidden = !acik;
    if (acik) {
      try {
        const ayar = await bildirimler.ayarlarGetir();
        dugme("aksam").checked = ayar.aksam !== false;
        dugme("kap").value = ayar.kap ?? "onemli";
      } catch { /* ağ yok */ }
    }
  }

  async function isle(d, is) {
    d.disabled = true;
    mesaj("");
    try { await is(); } catch (h) { mesaj(h?.message ?? String(h), "dusus"); } finally { d.disabled = false; }
    await ciz();
  }

  dugme("ac").addEventListener("click", () => isle(dugme("ac"), async () => {
    await bildirimler.ac();
    mesaj("Bildirimler açıldı.");
  }));
  dugme("dene").addEventListener("click", () => isle(dugme("dene"), async () => {
    const s = await bildirimler.dene();
    mesaj(s?.gonderilen ? "Deneme bildirimi gönderildi. Birkaç saniye içinde gelmeli." : "Kayıtlı telefon bulunamadı. Bildirimleri kapatıp yeniden aç.", s?.gonderilen ? "notr" : "dusus");
  }));
  dugme("kapat").addEventListener("click", () => isle(dugme("kapat"), async () => {
    await bildirimler.kapat();
    mesaj("Bildirimler kapatıldı.");
  }));
  dugme("aksam").addEventListener("change", () => isle(dugme("aksam"), async () => {
    const aksam = dugme("aksam").checked;
    await bildirimler.ayarKaydet({ aksam });
    mesaj(aksam ? "Akşam özeti açık." : "Akşam özeti kapalı.");
  }));
  const KAP_MESAJI = {
    onemli: "Önemli KAP duyuruları bildirilecek.",
    hepsi: "Bütün KAP duyuruları bildirilecek.",
    kapali: "KAP duyuruları bildirilmeyecek; Haberler ekranında yine listelenir.",
  };
  dugme("kap").addEventListener("change", () => isle(dugme("kap"), async () => {
    const kap = dugme("kap").value;
    await bildirimler.ayarKaydet({ kap });
    mesaj(KAP_MESAJI[kap] ?? "");
  }));
  ciz();
}

export async function alarmEkraniKur(kok, { alarmlar, ozetGetir, kontrolEt = () => {}, bildirimler = null }) {
  kok.innerHTML = SABLON;
  const $ = (alan) => kok.querySelector(`[data-alan="${alan}"]`);
  const form = kok.querySelector("form");
  const alan = (ad) => form.querySelector(`[name="${ad}"]`);
  let ozetler = {};
  bildirimKartiKur(kok.querySelector('[data-alan="bildirim"]'), bildirimler);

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
