import "./stil.css";
import { grafikOlustur } from "./grafik.js";
import { gunIciGrafikOlustur } from "./gunici_grafik.js";
import { erisimGetir, oturumBittiDinleyicisi } from "./giris.js";
import { uygulamaKur } from "./uygulama.js";
import { acilisRotasi } from "./yonlendirme.js";
import { acilisKur } from "./acilis.js";

// Her açılış Piyasa ekranıyla başlar (geri tuşu geçmişine ekleme yapmadan).
const acilis = acilisRotasi(location.hash);
if (acilis !== location.hash) history.replaceState(null, "", acilis);

// Açılış efekti üstte oynarken uygulama altta kurulur (veri beklenmez).
acilisKur(document);

// Kim girdi (Pro mu, sahip mi) önce sorulur; Pro olmayan yalnız Piyasa'yı görür.
const erisim = await erisimGetir();
const uygulama = uygulamaKur(document.getElementById("uygulama"), { grafikOlustur, gunIciGrafikOlustur, erisim });
uygulama.goster();
uygulama.bildirim.baslat();
if (erisim.pro) uygulama.bildirimEsitle();

// Bildirime dokununca açık uygulama ilgili ekrana geçer (public/sw.js mesajı).
navigator.serviceWorker?.addEventListener?.("message", (e) => {
  if (e.data?.tur === "bildirim" && typeof e.data.adres === "string" && e.data.adres.startsWith("#/")) {
    location.hash = e.data.adres;
  }
});

// Telefon koyu/açık temaya geçince grafik renklerini yenile.
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () =>
  uygulama.kurulumlar.hisse?.then((h) => h?.temaDegisti?.()));

// E-posta girişinin oturumu bitince sayfayı yenile: giriş ekranı gelir.
addEventListener("bk-oturum-bitti", oturumBittiDinleyicisi());

// Çevrimdışı açılış için service worker (yalnız derlenmiş sürümde).
if (import.meta.env.PROD && "serviceWorker" in navigator) {
  navigator.serviceWorker.register("./sw.js").catch(() => {});
}
