// Hatalardan öğrenme (ogrenme.json, python -m src.ogrenme) için HTML parçaları; DOM'a dokunmaz.
// Ana model (eski bilgi) + düzeltme modeli (yeni öğrenilen) birlikte; karışım oranı geçmiş
// isabetten. Düzeltme yalnız geçmişte görmediği aylarda anlamlı iyileştirdiyse devrededir.
import { htmlKac as kac, sayiBicimle, tarihBicimle } from "./bicim.js";

const bos = (x) => x === null || x === undefined;
const oran = (x) => (bos(x) ? "–" : `%${Math.round(x)}`);
const sayi = (x, b = 3) => (bos(x) ? "–" : sayiBicimle(x, b));

const OLAYLAR = {
  ilk: "İlk eğitim",
  "devreye girdi": "Devreye girdi",
  kapandı: "Kapatıldı",
  "ağırlık değişti": "Karışım oranı değişti",
  "yöntem değişti": "Yöntem değişti",
  aynı: "Yeniden eğitildi",
};

function satir(ad, deger, alt = "", ozel = "") {
  return `<div class="karne-satir ${ozel}"><span>${ad}</span><strong>${deger}</strong>${alt ? `<small>${alt}</small>` : ""}</div>`;
}

/** Ufkun durum kartı: devrede mi, neden, karışım, test, eğitim, canlı kıyas, neye bakıyor. */
export function ogrenmeKartiHtml(u, canli, ufuk) {
  if (!u) return "";
  const t = u.test ?? {};
  const durum = u.devrede
    ? '<span class="rozet" data-ton="yukselis">Devrede</span>'
    : '<span class="rozet">Devrede değil</span>';
  const parcalar = [`<p class="karne-baslik">${ufuk === 1 ? "Yarın" : `${ufuk} iş günü`} tahminleri ${durum}</p>`,
    `<p class="ogrenme-neden" data-alan="neden">${kac(u.neden)}</p>`];
  if (u.yontem === "kalibrasyon") {
    parcalar.push(satir("Yöntem", "Kalibrasyon",
      "Ana modelin söylediği yüzde, geçmişte o yüzdeyi söylediğinde fiyatın gerçekten yükseldiği orana çevrilir. Her akşam bütün geçmişle yeniden hesaplanır."));
  } else if (!bos(u.agirlik) && u.yontem !== null) {
    const yeni = Math.round(u.agirlik * 100);
    parcalar.push(satir("Eski bilgi + yeni öğrenilen", `%${100 - yeni} / %${yeni}`,
      `Son ihtimal: %${100 - yeni} ana model, %${yeni} düzeltme modeli. Oran, geçmişte hangi karışımın daha isabetli olduğuna göre seçildi.`));
  }
  if (t.gun) {
    const iyi = !bos(t.iyilesme) ? ` · ${t.iyilesme > 0 ? "%" + sayiBicimle(t.iyilesme, 1) + " iyi" : "iyileşme yok"}` : "";
    parcalar.push(satir("Görmediği günlerde ihtimal skoru",
      `${sayi(t.brier_ham)} → ${sayi(t.brier_karma)}`,
      `${tarihBicimle(t.bas)} – ${tarihBicimle(t.son)}, ${t.gun} gün, ${t.n.toLocaleString("tr-TR")} tahmin · Brier, küçük olan iyi${iyi} · p = ${sayi(t.p, 4)} (gereken &lt; ${sayi(t.esik, 3)})`));
    if (!bos(t.brier_taban)) {
      parcalar.push(satir("Hep aynı oranı söylese", sayi(t.brier_taban),
        "Her hisseye her gün geçmişteki ortalama yükselme oranını söyleyen tahminin skoru. Buna yakınsa tek tek hisselerin yönü tahmin edilemiyor demektir."));
    }
    if (!bos(t.isabet_ham)) {
      parcalar.push(satir("Kararlı tahmin isabeti", `${oran(t.isabet_ham)} → ${oran(t.isabet_karma)}`,
        `Ana model ${t.kararli_ham.toLocaleString("tr-TR")}, karma ${t.kararli_karma.toLocaleString("tr-TR")} kararlı tahmin (%55 ve üstü / %45 ve altı)`));
    }
  }
  const adlar = { duzeltme: "Düzeltme modeli", kalibrasyon: "Kalibrasyon" };
  const ad = Object.entries(u.adaylar ?? {});
  if (ad.length) {
    parcalar.push(`<p class="karne-baslik">Denenen yollar</p>`);
    for (const [k, a] of ad) {
      parcalar.push(satir(adlar[k] ?? k, `${sayi(a.brier_ham)} → ${sayi(a.brier_karma)}`,
        a.gecti ? "Testi geçti" : "Testi geçemedi", "ogrenme-aday"));
    }
  }
  const e = u.egitim ?? {};
  if (e.ornek) {
    parcalar.push(satir("Öğrendiği geçmiş", `${e.ornek.toLocaleString("tr-TR")} tahmin`,
      `${e.hisse} hisse, ${tarihBicimle(e.bas)} – ${tarihBicimle(e.son)} · her akşam yeni sonuçlar eklenip baştan eğitilir, eski veri atılmaz`));
  }
  if (u.devrede) {
    parcalar.push(satir("Bu akşam düzeltilen", `${u.duzeltilen ?? 0} hisse`,
      bos(u.ort_degisim) ? "" : `İhtimal ortalama ${sayiBicimle(u.ort_degisim, 1)} puan değişti`));
  }
  if (canli?.gun) {
    parcalar.push(satir("Canlıda (gerçek sonuçlarla)", `${sayi(canli.brier_ham)} → ${sayi(canli.brier_yeni)}`,
      `${canli.gun} gün, ${canli.n} tahmin · kararlı isabet ${oran(canli.isabet_ham)} → ${oran(canli.isabet_yeni)} · canlıda anlamlı kötüleşirse kendini kapatır`));
  }
  const onem = (u.onemler ?? []).slice(0, 5);
  if (onem.length) {
    parcalar.push(`<p class="karne-baslik ogrenme-onem-baslik">Düzeltirken en çok neye bakıyor?</p>
      <ul class="ogrenme-onem">${onem.map((o) => `<li><span>${kac(o.ad)}</span>
        <span class="onem-cubuk" style="--pay:${Math.min(100, Math.max(2, o.pay)).toFixed(0)}%"></span>
        <b>%${Math.round(o.pay)}</b></li>`).join("")}</ul>`);
  }
  return parcalar.join("");
}

const yuzde2 = (x) => (bos(x) ? "–" : `%${sayiBicimle(x, 2)}`);

/** Piyasadan iyi gidecekler (src/goreli.py) kartı: test, bugünkü ilk 10, canlı karne, neye bakıyor. */
export function goreliKartiHtml(g, canli, ufuk) {
  if (!g) return "";
  const t = g.test ?? {};
  const sure = ufuk === 1 ? "o gün" : `${ufuk}. iş günü`;
  const durum = g.devrede
    ? '<span class="rozet" data-ton="yukselis">Devrede</span>'
    : '<span class="rozet">Devrede değil</span>';
  const p = [`<p class="karne-baslik">${ufuk === 1 ? "Yarın" : `${ufuk} iş günü`} ${durum}</p>`,
    `<p class="ogrenme-neden" data-alan="goreli-neden">${kac(g.neden)}</p>`];
  if (t.gun && !bos(t.fazla)) {
    p.push(satir("Görmediği günlerde ilk 10", `${yuzde2(t.ilk)} / ${yuzde2(t.hepsi)}`,
      `${tarihBicimle(t.bas)} – ${tarihBicimle(t.son)}, ${t.gun} gün · ertesi gün açılışta alınıp ${sure} kapanışta satılsaydı: ilk 10'un ortalama getirisi / bütün hisselerin · fark ${yuzde2(t.fazla)} · p = ${sayi(t.p, 4)} (gereken &lt; ${sayi(t.esik, 3)}) · komisyon düşülmedi`));
    p.push(satir("İlk 10'un piyasanın yarısını geçme oranı", oran(t.isabet),
      `Yazı-tura %50 · ilk 10'dan artıda bitenlerin payı ${oran(t.arti)} (piyasa düşerse ilk 10 da düşebilir)`));
  }
  if (canli?.gun) {
    p.push(satir("Canlıda (gerçek sonuçlarla)", `${yuzde2(canli.ilk)} / ${yuzde2(canli.hepsi)}`,
      `${canli.gun} gün · fark ${yuzde2(canli.fazla)} · piyasanın yarısını geçme ${oran(canli.isabet)} · canlıda anlamlı kötüleşirse kendini kapatır`));
  }
  if (g.devrede && (g.liste ?? []).length) {
    p.push(`<p class="karne-baslik">Bu akşamın ilk 10'u</p><ol class="goreli-liste">${g.liste.map((x) =>
      `<li><a href="#/tahmin/${encodeURIComponent(x.sembol)}">${kac(x.sembol)}</a> <b>${oran(x.ihtimal)}</b></li>`).join("")}</ol>`);
  }
  const e = g.egitim ?? {};
  if (e.ornek) {
    p.push(satir("Öğrendiği geçmiş", `${e.ornek.toLocaleString("tr-TR")} gün-hisse`,
      `${e.hisse} hisse · her akşam yeni sonuçlar eklenip baştan eğitilir`));
  }
  const onem = (g.onemler ?? []).slice(0, 5);
  if (onem.length) {
    p.push(`<p class="karne-baslik ogrenme-onem-baslik">Sıralarken en çok neye bakıyor?</p>
      <ul class="ogrenme-onem">${onem.map((o) => `<li><span>${kac(o.ad)}</span>
        <span class="onem-cubuk" style="--pay:${Math.min(100, Math.max(2, o.pay)).toFixed(0)}%"></span>
        <b>%${Math.round(o.pay)}</b></li>`).join("")}</ul>`);
  }
  return p.join("");
}

/** Kararlı tahminlerin koşula göre isabeti; en kötü durum önce. */
export function hatalarHtml(h, kaynak = "gecmis") {
  if (!h?.n) {
    return `<p class="dipnot">${kaynak === "canli"
      ? "Canlı karnede henüz vadesi dolmuş kararlı tahmin yok; koşullar bu akşamdan itibaren arşivleniyor."
      : "Geçmiş test henüz yapılmadı."}</p>`;
  }
  const duzeltme = h.boyutlar.some((b) => b.gruplar.some((g) => !bos(g.isabet_duzeltilmis)));
  const tablolar = h.boyutlar.map((b) => `
    <details class="hata-boyut" ${b.ad === "Söylediğimiz" ? "open" : ""}>
      <summary>${kac(b.ad)}</summary>
      <div class="tablo-kap"><table class="backtest">
        <thead><tr><th scope="col">Durum</th><th scope="col" class="sayi">Tahmin</th>
          <th scope="col" class="sayi">İsabet</th>${duzeltme ? '<th scope="col" class="sayi">Düzeltilince</th>' : ""}</tr></thead>
        <tbody>${b.gruplar.map((g) => `<tr data-hata-grup="${kac(g.ad)}">
          <td>${kac(g.ad)}${g.anlamli ? ` <span class="rozet" data-ton="${g.fark < 0 ? "dikkat" : "yukselis"}">${g.fark < 0 ? "anlamlı zayıf" : "anlamlı güçlü"}</span>` : ""}</td>
          <td class="sayi">${g.n.toLocaleString("tr-TR")}</td>
          <td class="sayi"><strong data-ton="${g.anlamli ? (g.fark < 0 ? "dusus" : "yukselis") : "notr"}">${oran(g.isabet)}</strong></td>
          ${duzeltme ? `<td class="sayi">${oran(g.isabet_duzeltilmis)}</td>` : ""}</tr>`).join("")}</tbody>
      </table></div>
    </details>`).join("");
  return `<p class="dipnot">${h.n.toLocaleString("tr-TR")} kararlı tahminin genel isabeti ${oran(h.isabet)}.
    "Anlamlı" yazmayan farklar şans olabilir (aynı gün hisseler birlikte hareket eder; günler üzerinden test).${duzeltme
    ? " \"Düzeltilince\": aynı tahminlerde hatalardan öğrenerek düzeltilmiş ihtimalin yön isabeti." : ""}</p>${tablolar}`;
}

/** Karar günlüğü: değişiklikler ve en son kayıt, yeniden eskiye. */
export function gunlukHtml(gunluk, ufuk) {
  const liste = (gunluk ?? []).filter((g) => g.ufuk === ufuk);
  if (!liste.length) return '<li class="dipnot">Günlük ilk kapanış çalışmasında başlayacak.</li>';
  const son = liste.at(-1);
  const onemli = liste.filter((g) => g.olay !== "aynı" || g === son).reverse().slice(0, 15);
  const tekrar = liste.filter((g) => g.olay === "aynı").length;
  return onemli.map((g) => `<li data-olay="${kac(g.olay)}">
      <span class="gunluk-tarih">${tarihBicimle(g.tarih)}</span>
      <b>${kac(OLAYLAR[g.olay] ?? g.olay)}</b>${bos(g.agirlik) || g.yontem === "kalibrasyon" ? "" : ` <small>karışım %${Math.round((1 - g.agirlik) * 100)} / %${Math.round(g.agirlik * 100)}</small>`}
      <span class="gunluk-neden">${kac(g.neden)}</span></li>`).join("")
    + (tekrar ? `<li class="dipnot">Ayrıca ${tekrar} akşam değişiklik olmadan yeniden eğitildi.</li>` : "");
}
