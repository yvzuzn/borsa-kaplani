// Vite eklentisi: derlenen dist/sw.js içindeki "__SURUM__" yerine her derlemeye özgü
// bir değer yazar. sw.js'in bir baytı değişince telefon yeni service worker'ı kurar,
// o da eski önbellekleri siler (denetim 2 #14).
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";

export function swSurumu(surum = Date.now().toString(36)) {
  let dizin;
  return {
    name: "bk-sw-surumu",
    apply: "build",
    configResolved(ayar) {
      dizin = resolve(ayar.root, ayar.build.outDir);
    },
    closeBundle() {
      const yol = resolve(dizin, "sw.js");
      if (!existsSync(yol)) return;
      writeFileSync(yol, readFileSync(yol, "utf8").replaceAll("__SURUM__", surum));
    },
  };
}
