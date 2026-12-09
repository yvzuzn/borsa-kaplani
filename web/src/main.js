import "./stil.css";
import { grafikOlustur } from "./grafik.js";
import { uygulamaKur } from "./uygulama.js";

const uygulama = uygulamaKur(document.getElementById("uygulama"), { grafikOlustur });
uygulama.goster();
uygulama.bildirim.baslat();

// Telefon koyu/açık temaya geçince grafik renklerini yenile.
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () =>
  uygulama.kurulumlar.hisse?.then((h) => h?.temaDegisti?.()));

// Çevrimdışı açılış için service worker (yalnız derlenmiş sürümde).
if (import.meta.env.PROD && "serviceWorker" in navigator) {
  navigator.serviceWorker.register("./sw.js").catch(() => {});
}
