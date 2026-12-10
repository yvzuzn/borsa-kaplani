// Portföy ekranlarının üstündeki seçim: kendi (gerçek) portföyün, elle tutulan deneme
// portföyü ve uygulamanın önerileriyle kendi kendine işlem yapan model portföy.
export const PORTFOY_TURLERI = ["portfoy", "deneme", "model"];
const ADLAR = { portfoy: "Benim", deneme: "Deneme", model: "Model" };

export function portfoySeciciHtml(aktif) {
  return `<nav class="araliklar portfoy-secici" aria-label="Hangi portföy">
    ${PORTFOY_TURLERI.map((t) => `<a href="#/${t}"${t === aktif ? ' aria-current="page"' : ""}>${ADLAR[t]}</a>`).join("")}
  </nav>`;
}
