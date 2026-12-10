// Açılış efekti: index.html'deki #acilis katmanını yönetir. Katman HTML ile hemen
// görünür ve kendi CSS animasyonuyla oynar; burası yalnızca süresi dolunca (ya da
// dokununca) kaldırır ve aynı oturumda (ör. giriş sonrası yenileme) tekrar oynatmaz.
// Uygulama altta aynı anda kurulur: açılış veri yüklemesini bekletmez.
export const ACILIS_MS = 1400;
const KISA_MS = 450;
const CIKIS_MS = 280;
const ANAHTAR = "bk.acilisGoruldu";

export function acilisKur(belge = globalThis.document, {
  depo = globalThis.sessionStorage,
  hareketAzalt = globalThis.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false,
  zamanla = (f, ms) => globalThis.setTimeout(f, ms),
} = {}) {
  const el = belge.getElementById("acilis");
  if (!el) return;
  let goruldu = false;
  try { goruldu = depo?.getItem(ANAHTAR) === "1"; depo?.setItem(ANAHTAR, "1"); } catch { /* gizli sekme */ }
  if (goruldu) { el.remove(); return; }

  let bitti = false;
  const kapat = () => {
    if (bitti) return;
    bitti = true;
    el.classList.add("bitiyor");
    zamanla(() => el.remove(), CIKIS_MS);
  };
  el.addEventListener("pointerdown", kapat, { once: true });
  zamanla(kapat, hareketAzalt ? KISA_MS : ACILIS_MS);
}
