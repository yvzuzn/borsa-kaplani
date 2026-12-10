// Asistan ekranı: uygulama verisine dayanarak Türkçe cevap veren sohbet (Workers AI, ücretsiz kota).
import { htmlKac } from "../bicim.js";
import { UYARI_METNI } from "../ayarlar.js";
import { sembolleriBul } from "../asistan.js";

const ONERILER = [
  "Yükselme ihtimali en yüksek hisseler hangileri?",
  "Portföyümdeki hisseler için ne görünüyor?",
  "THYAO'yu neden öneriyorsun?",
];

const SABLON = `
  <header class="ust ust-duz">
    <p class="marka">Borsa Kaplanı</p>
    <h1 class="ekran-adi">Borsa Canavarı</h1>
  </header>
  <main class="icerik asistan">
    <p class="soluk">Uygulamadaki tahmin, haber, fiyat ve portföy verine bakarak cevap verir; veride olmayanı uydurmaz.
      Ücretsiz günlük soru sınırı vardır.</p>
    <div class="oneriler" data-alan="oneriler">
      ${ONERILER.map((o) => `<button type="button" data-oneri="${htmlKac(o)}">${htmlKac(o)}</button>`).join("")}
    </div>
    <ol class="konusma" data-alan="konusma" aria-live="polite"></ol>
    <form class="soru-formu" autocomplete="off">
      <label class="gizli" for="asistan-soru">Sorun</label>
      <textarea id="asistan-soru" rows="2" maxlength="1000" placeholder="Ör. ASELS kısa vadede nasıl?"></textarea>
      <button type="submit">Sor</button>
    </form>
    <button type="button" class="temizle" data-alan="temizle" hidden>Konuşmayı temizle</button>
    <p class="uyari">${UYARI_METNI}</p>
  </main>
`;

/** Model metni → güvenli HTML: önce kaçış, sonra yalnız **kalın** ve "- " maddeleri. */
export function cevapHtml(metin) {
  const satirlar = htmlKac(metin).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").split("\n");
  let html = "";
  let listede = false;
  for (const s of satirlar) {
    const madde = /^\s*[-*•]\s+(.*)$/.exec(s);
    if (madde && !listede) { html += "<ul>"; listede = true; }
    if (!madde && listede) { html += "</ul>"; listede = false; }
    if (madde) html += `<li>${madde[1]}</li>`;
    else if (s.trim()) html += `<p>${s.replace(/^#+\s*/, "")}</p>`;
  }
  return html + (listede ? "</ul>" : "");
}

export async function asistanEkraniKur(kok, { listeGetir, sor, baglamHazirla }) {
  kok.innerHTML = SABLON;
  const $ = (a) => kok.querySelector(`[data-alan="${a}"]`);
  const form = kok.querySelector("form");
  const alan = form.querySelector("textarea");
  const dugme = form.querySelector("button");
  let liste = [];
  try { liste = (await listeGetir()) ?? []; } catch { liste = []; }
  const gecmis = []; // { rol: "kullanici" | "asistan", metin }
  let sonSemboller = [];
  let mesgul = false;

  function balon(rol, html) {
    const li = document.createElement("li");
    li.dataset.rol = rol;
    li.innerHTML = html;
    $("konusma").append(li);
    li.scrollIntoView?.({ block: "end", behavior: "smooth" });
    return li;
  }

  async function sorGonder(soru) {
    soru = soru.trim();
    if (!soru || mesgul) return;
    mesgul = true;
    dugme.disabled = true;
    $("oneriler").hidden = true;
    $("temizle").hidden = false;
    balon("kullanici", `<p>${htmlKac(soru)}</p>`);
    const bekle = balon("bekliyor", "<p>Düşünüyor…</p>");
    const bulunan = sembolleriBul(soru, liste);
    const sembolleri = bulunan.length ? bulunan : sonSemboller;
    try {
      const baglam = await baglamHazirla({ soru, sembolleri });
      const cevap = await sor({ soru, baglam, gecmis: gecmis.slice(-6) });
      bekle.remove();
      balon("asistan", cevapHtml(cevap));
      gecmis.push({ rol: "kullanici", metin: soru }, { rol: "asistan", metin: cevap });
      sonSemboller = sembolleri;
    } catch (hata) {
      bekle.remove();
      balon("hata", `<p>${htmlKac(hata?.message ?? hata)}</p>`);
    } finally {
      mesgul = false;
      dugme.disabled = false;
    }
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const soru = alan.value;
    alan.value = "";
    sorGonder(soru);
  });
  alan.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); form.requestSubmit?.(); }
  });
  $("oneriler").addEventListener("click", (e) => {
    const o = e.target.closest("[data-oneri]");
    if (o) sorGonder(o.dataset.oneri);
  });
  $("temizle").addEventListener("click", () => {
    gecmis.length = 0;
    sonSemboller = [];
    $("konusma").innerHTML = "";
    $("oneriler").hidden = false;
    $("temizle").hidden = true;
  });

  return { yenile: async () => {} };
}
