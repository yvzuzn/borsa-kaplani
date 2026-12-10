// E-posta koduyla giriş Cloudflare Access ile sitenin önünde yapılır (bkz. docs/giris.md).
// Uygulama yalnızca oturum bittiğinde sayfayı yeniler; Access giriş ekranını gösterir.
// Aynı dakikada tekrar yenilemez ki bir sorun varsa sonsuz döngüye girmesin.
const ANAHTAR = "bk.oturumYenileme";
const BEKLEME_MS = 60_000;

export function oturumBittiDinleyicisi({
  yenile = () => globalThis.location.reload(),
  simdi = () => Date.now(),
  depo = globalThis.sessionStorage,
} = {}) {
  return () => {
    const son = Number(depo?.getItem(ANAHTAR) ?? 0);
    if (simdi() - son < BEKLEME_MS) return;
    depo?.setItem(ANAHTAR, simdi());
    yenile();
  };
}
