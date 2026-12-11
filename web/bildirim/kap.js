// KAP duyuru bildirimi: bildirim servisinin 5 dakikalık turunda, telefonun gönderdiği hisseler
// (portföy + izleme listesi) için KAP'a TEK istek atılır ve yeni duyurular telefona gönderilir.
// - Kaynak: kap.org.tr'nin herkese açık sorgu ucu (disclosure/members/byCriteria), ücretsiz.
//   Şirket kodları (mkkMemberOid) toplayıcının yüklediği piyasa_verisi.kap_oid'den gelir
//   (src/kap_sirketler.py). Hisse başına değil, bütün hisseler için tek istek: KAP sık ve çok
//   sorguda 429 verdiği için. 2026-12-11 Actions denemesi: 6 şirket, 7 gün → 0,2 sn, 4,5 KB.
// - Önem: KAP'ın kendi "konu" alanına göre (dil modeli yok). Rutin formlar (genel bilgi formu,
//   tahvil işlemleri, devre kesici) varsayılan olarak bildirilmez ama listede görünür.
// KV anahtarları: kap_semboller (telefon yazar), kap_son (son görülen bildirim no),
// kap_liste (son 30 gün, en çok 150), kap_gecmis (30 günü doldurulan hisse listesi), kap_durum (son kontrol sonucu, saatte en çok bir yazım).

import { ayarlarOku, herkeseGonder } from "./ortak.js";

export const KAP_ADRES = "https://www.kap.org.tr";
export const KAP_SORGU = `${KAP_ADRES}/tr/api/disclosure/members/byCriteria`;
export const KAP_BILDIRIM_SINIRI = 5; // bir turda tek tek gönderilecek en çok bildirim
export const KAP_AYARLARI = ["onemli", "hepsi", "kapali"];
const GERI_GUN = 3; // hafta sonu ve kesintiler için son 3 gün sorulur
const LISTE_GUN = 30;
const TAZE_SAAT = 6;
const LISTE_EN_COK = 150;
const ILGILI_EN_COK = 3; // "ilgili hisseler" bu kadardan uzunsa toplu duyurudur (ör. MKK listeleri)
const IST_FARK_MS = 3 * 3600 * 1000;

// Sıra önemli: ilk eşleşen kategori seçilir. Konu adları KAP'ın 2026-12 konu listesinden.
const KATEGORILER = [
  { ad: "Devre kesici", onemli: false, kosul: (d, k) => d.disclosureClass === "DKB" && k.includes("devre kesici") },
  { ad: "Temettü", onemli: true, kosul: (_, k) => /kar payı|kâr payı|temettü/.test(k) },
  { ad: "Sermaye artırımı", onemli: true, kosul: (_, k) => /sermaye artırım|bedelsiz|bedelli|kayıtlı sermaye tavanı/.test(k) },
  { ad: "Yeni iş / ihale", onemli: true, kosul: (_, k) => /yeni iş ilişkisi|ihale|sipariş|sözleşme imza/.test(k) },
  { ad: "Pay geri alım", onemli: true, kosul: (_, k) => /geri alın/.test(k) },
  { ad: "Finansal rapor", onemli: true, kosul: (d, k) => k.startsWith("finansal rapor") || k.includes("finansal tablo") || (d.disclosureClass === "FR" && !k.includes("sorumluluk")) },
  { ad: "Satın alma / birleşme", onemli: true, kosul: (_, k) => /birleşme|bölünme|devral|duran varlık|pay alım teklifi|ortaklık yapısı/.test(k) },
  { ad: "Dava / yaptırım", onemli: true, kosul: (_, k) => /dava|tedbir|ceza|soruşturma|işlem yasağı/.test(k) },
  { ad: "Ortak alım-satımı", onemli: true, kosul: (_, k) => k.startsWith("pay alım satım bildirimi") },
  { ad: "Haber ve söylenti", onemli: true, kosul: (_, k) => k.includes("söylenti") },
  { ad: "Genel kurul", onemli: true, kosul: (_, k) => k.includes("genel kurul") },
  { ad: "Kredi notu", onemli: true, kosul: (_, k) => k.includes("kredi derecelendirme") },
  { ad: "Özel durum", onemli: true, kosul: (_, k) => k.startsWith("özel durum açıklaması") },
];

const kucuk = (s) => String(s ?? "").toLocaleLowerCase("tr-TR");

/** { ad, onemli } — eşleşme yoksa "Diğer" (rutin, önemsiz). */
export function kapKategorisi(d) {
  const k = kucuk(d.subject);
  const bulunan = KATEGORILER.find((x) => x.kosul(d, k));
  return bulunan ? { ad: bulunan.ad, onemli: bulunan.onemli } : { ad: "Diğer", onemli: false };
}

const kodlar = (s) => String(s ?? "").split(",").map((x) => x.trim()).filter((x) => /^[A-Z0-9]{1,10}$/.test(x));

/** Duyurunun ait olduğu hisseler: şirketin kendi kodları + kısa "ilgili hisseler" listesi. */
export function kapSembolleri(d) {
  const ilgili = kodlar(d.relatedStocks);
  const tum = [...kodlar(d.stockCodes), ...(ilgili.length <= ILGILI_EN_COK ? ilgili : [])];
  return [...new Set(tum)];
}

/** "11.12.2026 10:15:00" (İstanbul) → "2026-12-11T10:15:00+03:00" */
export function kapZamani(yazi) {
  const m = /^(\d{2})\.(\d{2})\.(\d{4}) (\d{2}):(\d{2}):(\d{2})$/.exec(String(yazi ?? ""));
  return m ? `${m[3]}-${m[2]}-${m[1]}T${m[4]}:${m[5]}:${m[6]}+03:00` : null;
}

const istanbulIso = (t) => new Date(t.getTime() + IST_FARK_MS).toISOString();
const gunOnce = (t, gun) => istanbulIso(new Date(t.getTime() - gun * 86400000)).slice(0, 10);

function kayit(d, izlenen) {
  const no = Number(d.disclosureIndex);
  const kat = kapKategorisi(d);
  return {
    no, semboller: kapSembolleri(d).filter((s) => izlenen.has(s)),
    sirket: d.kapTitle ?? "", konu: String(d.subject ?? "").trim(), ozet: (d.summary ?? "").trim(),
    kategori: kat.ad, onemli: kat.onemli, zaman: kapZamani(d.publishDate),
    adres: `${KAP_ADRES}/tr/Bildirim/${no}`,
  };
}

async function durumYaz(KV, simdi, durum) {
  const saat = istanbulIso(simdi).slice(0, 13);
  const eski = await KV.get("kap_durum", "json");
  if (eski && eski.ok === durum.ok && eski.saat === saat && eski.hata === durum.hata) return;
  await KV.put("kap_durum", JSON.stringify({ ...durum, saat, zaman: simdi.toISOString() }));
}

const bildirimYuku = (k) => ({
  baslik: `${k.semboller.join(", ")} · KAP: ${k.kategori === "Diğer" ? k.konu : k.kategori}`,
  govde: k.ozet || k.konu,
  adres: "#/haberler",
  etiket: `kap-${k.no}`,
});

/** Bir tur: yeni duyuruları bulur, listeye ekler, ayara göre bildirir. */
export async function kapKontrolEt(KV, { simdi, getir, gonder, veri, ayar }) {
  ayar ??= (await ayarlarOku(KV)).kap;
  const semboller = (await KV.get("kap_semboller", "json")) ?? [];
  if (!semboller.length) return { bildirilen: 0 };
  const oidler = veri?.kap_oid ?? {};
  const oidListesi = [...new Set(semboller.map((s) => oidler[s]).filter(Boolean))];
  if (!oidListesi.length) {
    const hata = Object.keys(oidler).length
      ? "İzlenen hisselerin KAP kodu bulunamadı."
      : "KAP şirket listesi henüz yüklenmedi; toplayıcı bir kez çalışınca gelir.";
    await durumYaz(KV, simdi, { ok: false, hata });
    return { bildirilen: 0, hata };
  }

  // Hisse listesi ilk kez ya da değişince son 30 gün tek istekte doldurulur (liste boş kalmasın);
  // sonra her tur son 3 gün. Eskiler bildirilmez (6 saat kuralı), yalnız listeye girer.
  const imza = [...semboller].sort().join(",");
  const doldur = (await KV.get("kap_gecmis", "json")) !== imza;
  let satirlar;
  try {
    const c = await getir(KAP_SORGU, {
      method: "POST",
      headers: { "content-type": "application/json", accept: "application/json", "user-agent": "Mozilla/5.0" },
      body: JSON.stringify({
        fromDate: gunOnce(simdi, doldur ? LISTE_GUN : GERI_GUN), toDate: gunOnce(simdi, 0), mkkMemberOidList: oidListesi, subjectList: [],
      }),
    });
    if (!c.ok) throw new Error(`KAP ${c.status} döndü.`);
    satirlar = await c.json();
    if (!Array.isArray(satirlar)) throw new Error("KAP beklenmeyen cevap verdi.");
  } catch (h) {
    const hata = h?.message?.startsWith("KAP") ? h.message : "KAP'a ulaşılamadı.";
    await durumYaz(KV, simdi, { ok: false, hata });
    return { bildirilen: 0, hata };
  }

  const izlenen = new Set(semboller);
  const bulunan = satirlar.map((d) => kayit(d, izlenen)).filter((k) => Number.isFinite(k.no) && k.semboller.length);
  const sonNo = await KV.get("kap_son", "json");
  const enBuyuk = Math.max(sonNo ?? 0, ...bulunan.map((k) => k.no));
  // İlk turda yalnız başlangıç noktası alınır. Sonra yalnız son 6 saatte yayımlananlar bildirilir:
  // izlemeye yeni eklenen hissenin geçmiş günlerdeki duyuruları telefona yağmasın.
  const tazeSinir = simdi.getTime() - TAZE_SAAT * 3600000;
  const yeniler = sonNo === null ? [] : bulunan
    .filter((k) => k.no > sonNo && (!k.zaman || Date.parse(k.zaman) >= tazeSinir))
    .sort((a, b) => a.no - b.no);

  // Liste: eskilerle birleştir, 30 günden eskiyi ve fazlasını at. Değişmediyse yazma.
  const eskiListe = (await KV.get("kap_liste", "json")) ?? [];
  const sinir = Date.parse(gunOnce(simdi, LISTE_GUN));
  const harita = new Map(eskiListe.map((k) => [k.no, k]));
  for (const k of bulunan) if (!harita.has(k.no)) harita.set(k.no, k);
  const liste = [...harita.values()]
    .filter((k) => !k.zaman || Date.parse(k.zaman) >= sinir)
    .sort((a, b) => b.no - a.no).slice(0, LISTE_EN_COK);
  if (JSON.stringify(liste) !== JSON.stringify(eskiListe)) await KV.put("kap_liste", JSON.stringify(liste));
  if (sonNo === null || enBuyuk > sonNo) await KV.put("kap_son", JSON.stringify(enBuyuk));
  if (doldur) await KV.put("kap_gecmis", JSON.stringify(imza));
  await durumYaz(KV, simdi, { ok: true });

  const gonderilecek = ayar === "kapali" ? [] : yeniler.filter((k) => ayar === "hepsi" || k.onemli);
  if (!gonderilecek.length) return { bildirilen: 0, yeni: yeniler.length };
  for (const k of gonderilecek.slice(0, KAP_BILDIRIM_SINIRI)) await herkeseGonder(KV, bildirimYuku(k), gonder);
  const kalan = gonderilecek.length - KAP_BILDIRIM_SINIRI;
  if (kalan > 0) {
    const hisseler = [...new Set(gonderilecek.slice(KAP_BILDIRIM_SINIRI).flatMap((k) => k.semboller))];
    await herkeseGonder(KV, {
      baslik: `KAP: ${kalan} ${ayar === "hepsi" ? "" : "önemli "}duyuru daha`,
      govde: `${hisseler.join(", ")}. Hepsi Haberler ekranında.`, adres: "#/haberler", etiket: "kap-ozet",
    }, gonder);
  }
  return { bildirilen: gonderilecek.length, yeni: yeniler.length };
}
