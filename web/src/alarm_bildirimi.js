// Uygulama açıkken alarmları düzenli kontrol eder, tetiklenenleri ekranın üstünde gösterir.
import { alarmKontrol, tetiklenmeMetni } from "./alarm.js";

export const KONTROL_ARALIGI_MS = 5 * 60 * 1000;

export function alarmBildirimiKur(kok, { alarmlar, ozetGetir, degisti = () => {}, aralikMs = KONTROL_ARALIGI_MS }) {
  kok.classList.add("alarm-bildirimi");
  kok.setAttribute("role", "alert");
  kok.hidden = true;
  let zamanlayici = null;

  function goster() {
    const gorulmemis = alarmlar.gorulmemisler();
    kok.hidden = gorulmemis.length === 0;
    kok.innerHTML = gorulmemis.length
      ? `<p class="alarm-baslik">Alarm</p>
         <ul>${gorulmemis.map((a) => `<li>${tetiklenmeMetni(a)}</li>`).join("")}</ul>
         <button type="button" data-tamam>Tamam</button>`
      : "";
  }

  kok.addEventListener("click", (e) => {
    if (!e.target.closest("[data-tamam]")) return;
    for (const a of alarmlar.gorulmemisler()) alarmlar.gorulduIsaretle(a.id);
    goster();
    degisti();
  });

  async function kontrolEt() {
    try {
      const yeniler = alarmKontrol(alarmlar, await ozetGetir());
      if (yeniler.length) degisti();
    } catch {
      // Ağ yoksa bir sonraki kontrolde tekrar denenir.
    }
    goster();
  }

  const gorunurOlunca = () => {
    if (document.visibilityState === "visible") kontrolEt();
  };

  return {
    kontrolEt,
    baslat() {
      kontrolEt();
      zamanlayici = setInterval(kontrolEt, aralikMs);
      document.addEventListener("visibilitychange", gorunurOlunca);
    },
    durdur() {
      clearInterval(zamanlayici);
      document.removeEventListener("visibilitychange", gorunurOlunca);
    },
  };
}
