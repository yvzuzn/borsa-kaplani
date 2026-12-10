// Portföy ekranındaki "Karne" bölümü: portföyün, aynı parayla BIST 100, dolar, gram altın
// ve enflasyona (TÜFE) göre durumu; isteyene zaman grafiği (hisse geçmişleri o an indirilir).
import { htmlKac, sayiBicimle, tarihBicimle, tlBicimle, tonu, yuzdeBicimle } from "../bicim.js";
import { KIYAS_SIRASI, karneHesapla, karneSerisi } from "../portfoy_karnesi.js";

const AYLAR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"];
const ayBicimle = (yilAy) => {
  const [y, a] = yilAy.split("-").map(Number);
  return `${AYLAR[a - 1]} ${y}`;
};
const RENK = { PORTFOY: "portfoy", XU100: "xu100", USDTRY: "usdtry", ALTIN: "altin", TUFE: "tufe" };

function farkMetni(fark) {
  if (fark === null) return "";
  if (Math.abs(fark) < 0.005) return "Aynı";
  return fark > 0 ? `Sen ${tlBicimle(fark)} önde` : `Sen ${tlBicimle(-fark)} geride`;
}

function tabloHtml(k) {
  const satir = (kod, ad, deger, kazanc, getiri, alt = "", ton = "") => `
    <tr data-kod="${kod}">
      <td class="sembol"><span class="renk-nokta renk-${RENK[kod]}" aria-hidden="true"></span>${htmlKac(ad)}${
        alt ? `<small data-ton="${ton}">${htmlKac(alt)}</small>` : ""}</td>
      <td class="sayi">${deger === null ? "–" : sayiBicimle(deger, 2)}</td>
      <td class="sayi" data-ton="${tonu(kazanc)}">${kazanc === null ? "–" : `${kazanc > 0 ? "+" : ""}${sayiBicimle(kazanc, 2)}`}<small>${yuzdeBicimle(getiri)}</small></td>
    </tr>`;
  return `
    <table class="izleme karne-tablo">
      <thead><tr><th scope="col">Para nerede olsaydı</th><th scope="col">Bugün</th><th scope="col">Kazanç</th></tr></thead>
      <tbody>
        ${satir("PORTFOY", "Senin portföyün", k.deger, k.kazanc, k.getiri)}
        ${k.kiyaslar.map((s) => satir(s.kod, s.ad, s.deger, s.kazanc, s.getiri,
          s.eksik ?? farkMetni(s.fark), s.eksik ? "notr" : tonu(s.fark))).join("")}
      </tbody>
    </table>`;
}

function hukum(k) {
  const olan = k.kiyaslar.filter((s) => s.fark !== null);
  if (!olan.length) return "";
  const gecilen = olan.filter((s) => s.fark > 0).length;
  if (gecilen === olan.length) return `${olan.length} seçeneğin hepsini geçtin.`;
  if (gecilen === 0) return `${olan.length} seçeneğin hiçbirini geçemedin.`;
  return `${olan.length} seçenekten ${gecilen} tanesini geçtin.`;
}

function notMetni(k, kiyas) {
  const tufe = k.kiyaslar.find((s) => s.kod === "TUFE" && s.son_ay);
  return [
    "Her alışta ödediğin para (komisyon dahil) aynı gün o seçeneğe yatırılmış, her satışta eline geçen para aynı gün ondan çekilmiş sayıldı.",
    "Yüzde: dönem içi getiri, paranın içeride kaldığı süreye göre ağırlıklı (yıllık değil).",
    "Kaydetmediğin temettüler dahil değil.",
    "Gram altın: ons altın × dolar/TL ÷ 31,1035 (kuyumcu fiyatından farklı olabilir).",
    tufe ? `TÜFE ${ayBicimle(tufe.son_ay)} ayına kadar açıklanan veriyle; sonraki aylar açıklanınca eklenir.` : "",
    kiyas?.zaman ? `Kıyas verisi: ${tarihBicimle(kiyas.zaman.slice(0, 10))}.` : "",
  ].filter(Boolean).join(" ");
}

// --- Zaman grafiği (SVG, kütüphanesiz) ---
const G = { en: 340, boy: 180, sol: 4, sag: 4, ust: 8, alt: 8 };

function cizgiler(tarihler, seriler) {
  const tum = seriler.flatMap((s) => s.degerler).filter((x) => x !== null && Number.isFinite(x));
  if (!tum.length || tarihler.length < 2) return "";
  let min = Math.min(...tum), max = Math.max(...tum);
  if (max === min) { max += 1; min -= 1; }
  const x = (i) => G.sol + (i / (tarihler.length - 1)) * (G.en - G.sol - G.sag);
  const y = (v) => G.ust + (1 - (v - min) / (max - min)) * (G.boy - G.ust - G.alt);
  const parcalar = (degerler) => {
    const sonuc = [];
    let parca = [];
    degerler.forEach((v, i) => {
      if (v === null || !Number.isFinite(v)) { if (parca.length > 1) sonuc.push(parca); parca = []; return; }
      parca.push(`${x(i).toFixed(1)},${y(v).toFixed(1)}`);
    });
    if (parca.length > 1) sonuc.push(parca);
    return sonuc;
  };
  const yollar = seriler.flatMap((s) => parcalar(s.degerler).map((p) =>
    `<polyline class="cizgi-${RENK[s.kod]}" points="${p.join(" ")}" />`)).join("");
  return `
    <div class="karne-eksen"><span>${tlBicimle(max)}</span></div>
    <svg viewBox="0 0 ${G.en} ${G.boy}" class="karne-svg" role="img"
      aria-label="Portföyün ve kıyasların ${tarihBicimle(tarihler[0])} – ${tarihBicimle(tarihler.at(-1))} arası TL değeri">${yollar}</svg>
    <div class="karne-eksen"><span>${tlBicimle(min)}</span></div>
    <div class="karne-tarihler"><span>${tarihBicimle(tarihler[0])}</span><span>${tarihBicimle(tarihler.at(-1))}</span></div>`;
}

export function karneBolumuKur(kap, { kiyasGetir, hisseGetir }) {
  let kiyas;
  let kiyasSozu = null;
  const gecmisler = new Map(); // sembol → [[tarih, kapanış]] | null (alınamadı)
  let son = null;

  async function gecmisleriYukle(semboller) {
    await Promise.all(semboller.filter((s) => !gecmisler.has(s)).map(async (s) => {
      try {
        const veri = await hisseGetir(s);
        gecmisler.set(s, (veri?.gunler ?? []).filter((g) => g.kapanis !== null).map((g) => [g.tarih, g.kapanis]));
      } catch {
        gecmisler.set(s, null);
      }
    }));
  }

  async function grafikCiz() {
    if (!son) return;
    const alan = kap.querySelector('[data-alan="karne-grafik"]');
    if (!alan) return;
    const { islemler, toplam, bugun } = son;
    const semboller = [...new Set(islemler.map((i) => i.sembol))];
    alan.innerHTML = '<p class="not">Grafik hazırlanıyor…</p>';
    await gecmisleriYukle(semboller);
    const alinamayan = semboller.filter((s) => gecmisler.get(s) === null);
    const g = Object.fromEntries(semboller.filter((s) => gecmisler.get(s)).map((s) => [s, gecmisler.get(s)]));
    const s = karneSerisi(islemler, kiyas, g, bugun, toplam.deger);
    if (!s) { alan.innerHTML = ""; return; }
    const seriler = [{ kod: "PORTFOY", ad: "Portföyün", degerler: s.portfoy },
      ...KIYAS_SIRASI.filter((k) => s.kiyaslar[k]).map((k) => ({ kod: k, ad: kiyas.seriler[k].ad, degerler: s.kiyaslar[k] }))];
    alan.innerHTML = `
      ${cizgiler(s.tarihler, seriler)}
      <ul class="karne-lejant">${seriler.map((x) =>
        `<li><span class="renk-nokta renk-${RENK[x.kod]}" aria-hidden="true"></span>${htmlKac(x.ad)}</li>`).join("")}</ul>
      ${alinamayan.length ? `<p class="not">${htmlKac(alinamayan.join(", "))} geçmiş fiyatı alınamadı; portföy çizgisi o günlerde boş.</p>` : ""}
      <p class="not">Portföy çizgisi o gün elindeki adet × hissenin o günkü kapanışı (Yahoo, temettüye göre düzeltilmiş kapanış); son nokta bugünkü değerin.</p>`;
  }

  async function ciz(islemler, toplam, bugun) {
    if (!islemler?.length) { kap.hidden = true; kap.innerHTML = ""; son = null; return; }
    if (kiyas === undefined) {
      kiyasSozu ??= Promise.resolve().then(kiyasGetir).catch(() => null);
      kiyas = await kiyasSozu;
    }
    if (!kiyas?.seriler) { kap.hidden = true; return; }
    kap.hidden = false;
    if (toplam.deger === null || toplam.fiyatsizlar?.length) {
      son = null;
      kap.innerHTML = `<h2>Karne</h2><p class="not">Fiyatı bulunamayan hisse var (${htmlKac((toplam.fiyatsizlar ?? []).join(", "))}); karne hesaplanamıyor.</p>`;
      return;
    }
    const k = karneHesapla(islemler, toplam.deger, kiyas, bugun);
    const acikti = kap.querySelector("details")?.open ?? false;
    son = { islemler, toplam, bugun };
    kap.innerHTML = `
      <h2>Karne</h2>
      <p class="not">${tarihBicimle(k.baslangic)} tarihinden bugüne: alışlarına ${tlBicimle(k.yatirilan)} ödedin${
        k.cekilen ? `, satışlardan ${tlBicimle(k.cekilen)} aldın` : ""}. Aynı parayı aynı günlerde şunlara koysaydın:</p>
      ${tabloHtml(k)}
      <p class="karne-hukum">${htmlKac(hukum(k))}</p>
      <details class="karne-grafik-kutu"${acikti ? " open" : ""}><summary>Zaman içinde grafik</summary>
        <div data-alan="karne-grafik"></div></details>
      <p class="not">${htmlKac(notMetni(k, kiyas))}</p>`;
    const detay = kap.querySelector("details");
    detay.addEventListener("toggle", () => { if (detay.open) grafikCiz(); });
    if (acikti) await grafikCiz();
  }

  return { ciz };
}
