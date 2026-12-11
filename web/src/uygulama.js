// Uygulama iskeleti: sekmeler, ekranların ilk açılışta kurulması, rota değişimi,
// alarm kontrolü ve çevrimdışı uyarısı. Bağımlılıklar dışarıdan verilebilir (test).
import { hisseEkraniKur } from "./ekran.js";
import { izlemeEkraniKur } from "./ekranlar/izleme.js";
import { piyasaEkraniKur } from "./ekranlar/piyasa.js";
import { portfoyEkraniKur } from "./ekranlar/portfoy.js";
import { modelPortfoyEkraniKur } from "./ekranlar/model_portfoy.js";
import { PORTFOY_TURLERI } from "./portfoy_secici.js";
import { portfoyDeposu } from "./portfoy_deposu.js";
import { alarmEkraniKur } from "./ekranlar/alarmlar.js";
import { alarmDeposu } from "./alarm.js";
import { alarmBildirimiKur } from "./alarm_bildirimi.js";
import { bildirimIstemcisi } from "./bildirim.js";
import { kapEsitleyici } from "./kap.js";
import { izlemeListesi } from "./izleme.js";
import { tahminEkraniKur } from "./ekranlar/tahmin.js";
import { asistanEkraniKur } from "./ekranlar/asistan.js";
import { haberlerEkraniKur } from "./ekranlar/haberler.js";
import { performansEkraniKur } from "./ekranlar/performans.js";
import { asistanaSor, baglamHazirla } from "./asistan.js";
import * as veri from "./veri.js";
import { hisseAdresi, rotaCoz } from "./yonlendirme.js";
import { tazelikMetni } from "./tazelik.js";
import { canliKaynagi, canliVeri } from "./canli.js";
import { gunIciKaynagi } from "./gunici.js";
import { anahtarlariGetir as varsayilanAnahtarlar, proGonder as varsayilanProGonder } from "./giris.js";

export const EKRANLAR = ["piyasa", "portfoy", "deneme", "model", "izleme", "alarmlar", "hisse", "tahmin", "haberler", "asistan", "performans"];
// Alt sekmeler: [rota, görünen ad, simge çizgileri (24×24, çizgi stili)].
const SEKMELER = [
  ["piyasa", "Piyasa", '<path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 6-7"/>'],
  ["portfoy", "Portföy", '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><path d="M3 13h18"/>'],
  ["izleme", "İzleme", '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>'],
  ["alarmlar", "Alarmlar", '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>'],
  ["hisse", "Grafik", '<path d="M8 4v16"/><rect x="5.5" y="8" width="5" height="7" rx="1"/><path d="M16 3v18"/><rect x="13.5" y="6" width="5" height="10" rx="1"/>'],
  ["tahmin", "Tahmin", '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>'],
  ["haberler", "Haberler", '<path d="M4 4h13v15a2 2 0 0 0 2 2H6a2 2 0 0 1-2-2z"/><path d="M17 8h3v11a2 2 0 0 1-2 2"/><path d="M8 8h5M8 12h5M8 16h3"/>'],
  ["performans", "Performans", '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.2"/><path d="M12 12l7-7"/><path d="M16 5h3v3"/>'],
  ["asistan", "Canavar", '<path d="M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8z"/><path d="M19 15l.8 2.2 2.2.8-2.2.8L19 21l-.8-2.2-2.2-.8 2.2-.8z"/>'],
];
// Uygulama açıkken anlık fiyatlı ekranlar bu aralıkla kendiliğinden yenilenir.
export const CANLI_YENILEME_MS = 60_000;
const CANLI_EKRANLAR = ["piyasa", "portfoy", "deneme", "izleme"];
// Deneme portföyü gerçek portföyden ayrı bir kayıtta (IndexedDB) durur.
export const DENEME_DEPOSU = "borsa-kaplani-deneme";
export const CEVRIMDISI_METNI = "Çevrimdışı – son kaydedilen veri gösteriliyor.";

const kacir = (m) => String(m ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

const PRO_KUTUSU = `
    <div class="kart pro-kutusu" data-alan="pro">
      <p><strong>Şu an yalnız Piyasa açık.</strong> Tüm uygulama (portföy, grafik, tahmin, Canavar) için Pro anahtarını gir.</p>
      <form>
        <input type="text" inputmode="text" autocomplete="off" autocapitalize="characters" spellcheck="false"
          placeholder="XXXX-XXXX-XXXX" aria-label="Pro anahtarı" required />
        <button>Pro'yu aç</button>
      </form>
      <p class="mesaj" data-alan="pro-mesaj" role="alert"></p>
    </div>`;

const ANAHTAR_KUTUSU = `
    <details class="kart bolum anahtar-kutusu" data-alan="anahtarlar">
      <summary>Kullanıcılar ve Pro anahtarları</summary>
      <p class="soluk">Pro anahtarını yalnız o kişiye ver; anahtar o kişinin e-postasına bağlı, başkasında çalışmaz. İptal için Claude'a söyle.</p>
      <ul data-alan="anahtar-listesi"></ul>
    </details>`;

export function tarayiciDeposu(depolama = globalThis.localStorage) {
  return {
    oku: (k) => {
      try { return depolama.getItem(`bk.${k}`); } catch { return null; }
    },
    yaz: (k, v) => {
      try { depolama.setItem(`bk.${k}`, v); } catch { /* gizli sekme */ }
    },
  };
}

export function uygulamaKur(kok, {
  depo = tarayiciDeposu(),
  kurucular = {
    piyasa: piyasaEkraniKur, portfoy: portfoyEkraniKur, deneme: portfoyEkraniKur, model: modelPortfoyEkraniKur,
    izleme: izlemeEkraniKur, alarmlar: alarmEkraniKur,
    hisse: hisseEkraniKur, tahmin: tahminEkraniKur, haberler: haberlerEkraniKur, asistan: asistanEkraniKur,
    performans: performansEkraniKur,
  },
  v = veri,
  grafikOlustur = null,
  gunIciGrafikOlustur = null,
  // Gün içi mumlar (/api/gunici); gerçek veri katmanında varsayılan açık.
  gunIciGetir = v === veri ? gunIciKaynagi().getir : null,
  portfoyDeposuOlustur = portfoyDeposu,
  konum = globalThis.location,
  pencere = globalThis,
  simdi = () => new Date(),
  // Anlık fiyat kaynağı: gerçek veri katmanında varsayılan açık; testte verilirse kullanılır.
  canliKaynak = v === veri ? canliKaynagi() : null,
  zamanlayici = globalThis.setInterval?.bind(globalThis),
  belge = globalThis.document,
  // Telefona anlık bildirim (Web Push) istemcisi; alarmlar açıkken sunucuyla eşitlenir.
  bildirimIstemcisiOlustur = (secenek) => bildirimIstemcisi(secenek),
  esitlemeGecikmesiMs = 1000,
  // E-posta girişi: { pro, sahip }. Pro olmayan kullanıcı yalnız Piyasa'yı görür (sunucu da
  // diğer veriyi vermez). Sahip, kullanıcıların Pro anahtarlarını Piyasa'nın altında görür.
  erisim = { pro: true, sahip: false },
  proGonder = varsayilanProGonder,
  anahtarlariGetir = varsayilanAnahtarlar,
  yenile = () => globalThis.location?.reload?.(),
} = {}) {
  const pro = erisim?.pro !== false;
  const sekmeler = pro ? SEKMELER : SEKMELER.filter(([ad]) => ad === "piyasa");
  if (canliKaynak) v = canliVeri(v, canliKaynak);
  kok.innerHTML = `
    <p class="cevrimdisi" data-alan="cevrimdisi" role="status" hidden>${CEVRIMDISI_METNI}</p>
    <p class="eski-veri" data-alan="eski-veri" role="status" hidden></p>
    <div id="alarm-bildirimi"></div>
    ${pro ? "" : PRO_KUTUSU}
    ${EKRANLAR.map((e) => `<section id="${e}-ekrani" hidden></section>`).join("")}
    ${erisim?.sahip ? ANAHTAR_KUTUSU : ""}
    <p class="mesaj uygulama-hatasi" data-alan="uygulama-hatasi" role="alert" hidden></p>
    <nav class="sekmeler" aria-label="Ekranlar">
      ${sekmeler.map(([ad, yazi, yol]) => `<a href="#/${ad}" data-sekme="${ad}"><svg class="sekme-simge" viewBox="0 0 24 24" aria-hidden="true" focusable="false">${yol}</svg><span class="sekme-adi">${yazi}</span></a>`).join("")}
    </nav>`;
  const bolum = (e) => kok.querySelector(`#${e}-ekrani`);
  const hataAlani = kok.querySelector('[data-alan="uygulama-hatasi"]');

  // Alarm değişince (kurma, silme, tetiklenme) bildirimler açıksa liste kısa bir beklemeyle
  // bildirim servisine gönderilir; sunucunun tetiklediği alarmlar da telefona alınır.
  let esitlemeZamani = null;
  const esitlemeIste = () => {
    clearTimeout(esitlemeZamani);
    esitlemeZamani = setTimeout(() => bildirimEsitle(), esitlemeGecikmesiMs);
  };
  const alarmlar = alarmDeposu(depo, { degisti: esitlemeIste });
  const bildirimler = bildirimIstemcisiOlustur({ depo, alarmlar });
  // Ekran kurulumu sürerken ikinci rota değişimi aynı ekranı iki kez kurmasın:
  // kurulum sözü (promise) saklanır.
  const kurulumlar = {};
  const bildirim = alarmBildirimiKur(kok.querySelector("#alarm-bildirimi"), {
    alarmlar, ozetGetir: v.ozetGetir,
    degisti: () => kurulumlar.alarmlar?.then((e) => e?.ciz?.()),
  });
  const proMesaj = kok.querySelector('[data-alan="pro-mesaj"]');
  const hisseAc = pro
    ? (s) => { konum.hash = hisseAdresi(s); }
    : () => {
      proMesaj.textContent = "Hisse ayrıntıları, grafik ve tahminler için Pro anahtarı gerekli.";
      kok.querySelector('[data-alan="pro"] input')?.focus?.();
    };
  kok.querySelector('[data-alan="pro"] form')?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const girdi = e.target.querySelector("input");
    const dugme = e.target.querySelector("button");
    dugme.disabled = true;
    proMesaj.textContent = "";
    try {
      await proGonder(girdi.value.trim());
      yenile();
    } catch (hata) {
      proMesaj.textContent = hata?.message ?? "Pro anahtarı geçersiz.";
    } finally {
      dugme.disabled = false;
    }
  });
  const anahtarKutusu = kok.querySelector('[data-alan="anahtarlar"]');
  anahtarKutusu?.addEventListener("toggle", async () => {
    if (!anahtarKutusu.open) return;
    const liste = anahtarKutusu.querySelector("[data-alan=anahtar-listesi]");
    liste.textContent = "Yükleniyor…";
    try {
      const { kullanicilar = [] } = await anahtarlariGetir();
      liste.innerHTML = kullanicilar.length
        ? kullanicilar.map((k) => `<li><span>${kacir(k.eposta)}</span> <code>${kacir(k.anahtar)}</code>${k.iptal ? " <em>(iptal)</em>" : ""}</li>`).join("")
        : "<li>Senden başka kullanıcı yok.</li>";
    } catch (hata) {
      liste.textContent = hata?.message ?? "Anahtarlar alınamadı.";
    }
  });

  /** Sunucuyla eşitle; uygulama kapalıyken tetiklenen alarm varsa üstte gösterilir. */
  async function bildirimEsitle() {
    try {
      const yeni = await bildirimler?.esitle?.();
      if (yeni) {
        await bildirim.kontrolEt();
        await kurulumlar.alarmlar?.then((e) => e?.ciz?.());
      }
      return yeni ?? 0;
    } catch {
      return 0; // ağ yoksa bir sonraki açılışta yeniden denenir
    }
  }
  belge?.addEventListener?.("visibilitychange", () => { if (belge.visibilityState === "visible") bildirimEsitle(); });

  // KAP duyuruları: portföyde elde kalan + izlenen hisseler bildirim servisine gönderilir (değişince).
  const kapEsitle = pro && bildirimler?.kapSembolleriGonder
    ? kapEsitleyici({
      gonder: (l) => bildirimler.kapSembolleriGonder(l),
      izlemeOku: () => izlemeListesi(depo).oku(),
      islemleriOku: async () => {
        const p = portfoyDeposuOlustur();
        return p?.listele ? p.listele() : [];
      },
    })
    : async () => false;

  const ayarlar = {
    piyasa: () => ({ piyasaGetir: v.piyasaGetir, ozetGetir: v.ozetGetir, karneGetir: v.karneGetir, hisseAc }),
    portfoy: () => ({
      depo: portfoyDeposuOlustur(), ozetGetir: v.ozetGetir, listeGetir: v.listeGetir, hisseAc, ayarDepo: depo, alarmlar,
      kiyasGetir: v.kiyasGetir, hisseGetir: v.hisseGetir,
    }),
    deneme: () => ({
      depo: portfoyDeposuOlustur({ ad: DENEME_DEPOSU }), ozetGetir: v.ozetGetir, listeGetir: v.listeGetir, hisseAc,
      ayarDepo: depo, kiyasGetir: v.kiyasGetir, hisseGetir: v.hisseGetir, tur: "deneme",
    }),
    model: () => ({ sanalPortfoyGetir: v.sanalPortfoyGetir }),
    izleme: () => ({ ozetGetir: v.ozetGetir, depo, hisseAc }),
    alarmlar: () => ({ alarmlar, ozetGetir: v.ozetGetir, kontrolEt: bildirim.kontrolEt, bildirimler }),
    hisse: (rota) => ({
      listeGetir: v.listeGetir, hisseGetir: v.hisseGetir, haberGetir: v.haberGetir,
      grafikOlustur, depo, sembol: rota.sembol, gunIciGetir, gunIciGrafikOlustur,
    }),
    tahmin: (rota) => ({
      listeGetir: v.listeGetir, tahminGetir: v.tahminGetir, gelismeGetir: v.gelismeGetir,
      mumKataloguGetir: v.mumKataloguGetir, ozetGetir: v.ozetGetir, adresGit: (a) => { konum.hash = a; }, depo, sembol: rota.sembol,
    }),
    haberler: () => ({
      radarGetir: v.radarGetir,
      kapGetir: bildirimler?.kapGetir ? async () => { await kapEsitle(); return bildirimler.kapGetir(); } : null,
    }),
    performans: () => ({ karneGetir: v.karneGetir, ogrenmeGetir: v.ogrenmeGetir }),
    asistan: () => {
      const portfoy = portfoyDeposuOlustur();
      return {
        listeGetir: v.listeGetir,
        sor: (istek) => asistanaSor(istek),
        baglamHazirla: ({ sembolleri }) => baglamHazirla({
          sembolleri, v, portfoyGetir: portfoy?.listele ? () => portfoy.listele() : null,
        }),
      };
    },
  };

  async function guncelle(ekran, rota) {
    const e = await kurulumlar[ekran];
    if (ekran === "tahmin" && !rota.sembol) {
      await e?.listeGoster?.();
    } else if (ekran === "hisse" || ekran === "tahmin") {
      if (rota.sembol) await e?.ac?.(rota.sembol);
    } else {
      await e?.yenile?.();
    }
  }

  // Her ekran açılışında: toplayıcı durduysa üstte "veriler eski" uyarısı.
  const eskiAlani = kok.querySelector('[data-alan="eski-veri"]');
  async function tazelikKontrol() {
    if (typeof v.metaGetir !== "function") return;
    let meta = null;
    try { meta = await v.metaGetir(); } catch { meta = null; }
    const m = tazelikMetni(meta, simdi());
    eskiAlani.textContent = m ?? "";
    eskiAlani.hidden = !m;
  }

  async function goster() {
    const tazelik = tazelikKontrol();
    const rota = pro ? rotaCoz(konum.hash) : { ekran: "piyasa" };
    if (anahtarKutusu) anahtarKutusu.hidden = rota.ekran !== "piyasa";
    for (const e of EKRANLAR) bolum(e).hidden = rota.ekran !== e;
    const sekme = PORTFOY_TURLERI.includes(rota.ekran) ? "portfoy" : rota.ekran;
    kok.querySelectorAll("[data-sekme]").forEach((a) => {
      if (a.dataset.sekme === sekme) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
    // Sekme çubuğu yana kayar; açılan ekranın sekmesi görünür alana gelsin.
    kok.querySelector(`.sekmeler [data-sekme="${sekme}"]`)
      ?.scrollIntoView?.({ inline: "center", block: "nearest", behavior: "smooth" });
    pencere.scrollTo?.(0, 0);
    hataAlani.hidden = true;
    try {
      if (!kurulumlar[rota.ekran]) {
        kurulumlar[rota.ekran] = kurucular[rota.ekran](bolum(rota.ekran), ayarlar[rota.ekran](rota));
        kurulumlar[rota.ekran].catch(() => { delete kurulumlar[rota.ekran]; });
        await kurulumlar[rota.ekran];
      } else {
        await guncelle(rota.ekran, rota);
      }
    } catch (hata) {
      hataAlani.textContent = `Ekran açılamadı: ${hata?.message ?? hata}. Sayfayı yenilemeyi dene.`;
      hataAlani.hidden = false;
    }
    await tazelik;
    kapEsitle().catch?.(() => {});
  }

  const cevrimdisiAlani = kok.querySelector('[data-alan="cevrimdisi"]');
  pencere.addEventListener("bk-cevrimdisi", (e) => { cevrimdisiAlani.hidden = !e.detail; });
  pencere.addEventListener("hashchange", goster);

  // Anlık fiyat: açık ekran (Piyasa, Portföy, İzleme) dakikada bir ve uygulamaya geri
  // dönülünce yenilenir. Arka plandayken istek atılmaz.
  let yenileniyor = false;
  async function canliYenile() {
    if (!canliKaynak || yenileniyor || belge?.visibilityState === "hidden") return;
    const rota = rotaCoz(konum.hash);
    if (!CANLI_EKRANLAR.includes(rota.ekran) || !kurulumlar[rota.ekran]) return;
    yenileniyor = true;
    try { await guncelle(rota.ekran, rota); } catch { /* bir sonraki turda yeniden denenir */ }
    finally { yenileniyor = false; }
  }
  if (canliKaynak) {
    zamanlayici?.(canliYenile, CANLI_YENILEME_MS);
    belge?.addEventListener?.("visibilitychange", () => { if (belge.visibilityState === "visible") canliYenile(); });
  }

  return { goster, bildirim, kurulumlar, canliYenile, bildirimler, bildirimEsitle };
}
