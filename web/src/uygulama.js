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
import { tahminEkraniKur } from "./ekranlar/tahmin.js";
import { asistanEkraniKur } from "./ekranlar/asistan.js";
import { haberlerEkraniKur } from "./ekranlar/haberler.js";
import { performansEkraniKur } from "./ekranlar/performans.js";
import { asistanaSor, baglamHazirla } from "./asistan.js";
import * as veri from "./veri.js";
import { hisseAdresi, rotaCoz } from "./yonlendirme.js";
import { tazelikMetni } from "./tazelik.js";
import { canliKaynagi, canliVeri } from "./canli.js";

export const EKRANLAR = ["piyasa", "portfoy", "deneme", "model", "izleme", "alarmlar", "hisse", "tahmin", "haberler", "asistan", "performans"];
// Uygulama açıkken anlık fiyatlı ekranlar bu aralıkla kendiliğinden yenilenir.
export const CANLI_YENILEME_MS = 60_000;
const CANLI_EKRANLAR = ["piyasa", "portfoy", "deneme", "izleme"];
// Deneme portföyü gerçek portföyden ayrı bir kayıtta (IndexedDB) durur.
export const DENEME_DEPOSU = "borsa-kaplani-deneme";
export const CEVRIMDISI_METNI = "Çevrimdışı – son kaydedilen veri gösteriliyor.";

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
} = {}) {
  if (canliKaynak) v = canliVeri(v, canliKaynak);
  kok.innerHTML = `
    <p class="cevrimdisi" data-alan="cevrimdisi" role="status" hidden>${CEVRIMDISI_METNI}</p>
    <p class="eski-veri" data-alan="eski-veri" role="status" hidden></p>
    <div id="alarm-bildirimi"></div>
    ${EKRANLAR.map((e) => `<section id="${e}-ekrani" hidden></section>`).join("")}
    <p class="mesaj uygulama-hatasi" data-alan="uygulama-hatasi" role="alert" hidden></p>
    <nav class="sekmeler" aria-label="Ekranlar">
      <a href="#/piyasa" data-sekme="piyasa">Piyasa</a>
      <a href="#/portfoy" data-sekme="portfoy">Portföy</a>
      <a href="#/izleme" data-sekme="izleme">İzleme</a>
      <a href="#/alarmlar" data-sekme="alarmlar">Alarmlar</a>
      <a href="#/hisse" data-sekme="hisse">Grafik</a>
      <a href="#/tahmin" data-sekme="tahmin">Tahmin</a>
      <a href="#/haberler" data-sekme="haberler">Haberler</a>
      <a href="#/asistan" data-sekme="asistan">Canavar</a>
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
  const hisseAc = (s) => { konum.hash = hisseAdresi(s); };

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
      grafikOlustur, depo, sembol: rota.sembol,
    }),
    tahmin: (rota) => ({
      listeGetir: v.listeGetir, tahminGetir: v.tahminGetir, gelismeGetir: v.gelismeGetir,
      mumKataloguGetir: v.mumKataloguGetir, ozetGetir: v.ozetGetir, adresGit: (a) => { konum.hash = a; }, depo, sembol: rota.sembol,
    }),
    haberler: () => ({ radarGetir: v.radarGetir }),
    performans: () => ({ karneGetir: v.karneGetir }),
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
    const rota = rotaCoz(konum.hash);
    for (const e of EKRANLAR) bolum(e).hidden = rota.ekran !== e;
    const sekme = PORTFOY_TURLERI.includes(rota.ekran) ? "portfoy" : rota.ekran;
    kok.querySelectorAll("[data-sekme]").forEach((a) => {
      if (a.dataset.sekme === sekme) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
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
