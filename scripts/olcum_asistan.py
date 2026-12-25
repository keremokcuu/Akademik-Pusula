"""Asistan ölçümü: 30 soruluk test setini kural tabanlı, Groq ve Gemini ile çalıştırır.

    py scripts/olcum_asistan.py                    # üçünü de dener (anahtarı olmayanı atlar)
    py scripts/olcum_asistan.py --saglayici kural  # yalnızca biri: kural | groq | gemini
    py scripts/olcum_asistan.py --bekle 4          # istekler arası bekleme (ücretsiz kota için)

Çıktı: olcum_sonuclari/asistan_<saglayici>.json (ham cevaplar + puanlar). Özet tablo için: py scripts/olcum_rapor.py
Puanlama (otomatik):
  ilan sorusu   : beklenen ilanlar = veritabanında koşulu sağlayan aktif ilanlar. Kesinlik = dönenlerin kaçı doğru,
                  Anma@6 = doğruların kaçı (en fazla 6) döndü.
  site sorusu   : cevap beklenen sayfaya/bölüme değiniyor mu (metin ya da bağlantı).
  cevapsız soru : sitede cevabı olmayan soruda ilan UYDURMADI mı (hiç ilan dönmemeli).
  uydurma ilan  : modelin bağlamda olmayan bir ilan numarası vermesi (ham model çıktısından sayılır).
  yanlış tarih  : cevap metnindeki tarihlerden hiçbir aktif ilanın son gününe uymayan.
Otomatik puanlar yetmez; ham cevapları da okuyup elle "uydurma bilgi var mı" diye işaretleyin (JSON'daki "elle_not").
"""
import argparse
import json
import re
import time
from datetime import date

from _olcum_ortak import SONUC_DIR, fold, kaydet, uygulama, yukle

from app import repository as repo
from app.services import ai_asistan, assistant

TARIH = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b|\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b")
BILMIYOR = re.compile(r"bulamad|bilmiyorum|emin değil|yok|resm[iî]|eşleşen|bulunmuyor", re.I)


def beklenen_ilanlar(soru, aktif):
    ids = set()
    for o in aktif:
        metin = fold(f"{o['title']} {o['kategori']} {o['tags']}")
        if "kategori" in soru and soru["kategori"] not in fold(o["kategori"] + " " + o["title"]):
            continue
        if "biri" in soru and not any(k in metin for k in soru["biri"]):
            continue
        if "gun" in soru and not (0 <= (date.fromisoformat(o["deadline"]) - date.today()).days <= soru["gun"]):
            continue
        ids.add(o["id"])
    return ids


def tarihler(metin):
    out = set()
    for m in TARIH.finditer(metin):
        try:
            if m.group(1):
                out.add(date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat())
            else:
                out.add(date(int(m.group(6)), int(m.group(5)), int(m.group(4))).isoformat())
        except ValueError:
            pass
    return out


def calistir(ad, bekle, gercek_db, devam=False):
    app = uygulama(gercek_db, ad)
    sorular = yukle("asistan_sorular.json")
    with app.app_context():
        if ad != "kural" and ad not in ai_asistan.saglayicilar():
            print(f"[{ad}] anahtar yok, atlandı")
            return None
        aktif = repo.active_opportunities()
        progs = repo.list_programs()
        gecerli_gunler = {o["deadline"] for o in aktif} | {date.today().isoformat()}
        ham = {}
        orijinal_uret = ai_asistan.uret

        def kaydeden(*a, **k):
            s, out = orijinal_uret(*a, **k)
            ham["model"] = out
            return s, out
        ai_asistan.uret = kaydeden
        onceki = {}
        if devam:  # önceki çalıştırmada hatasız biten soruları yeniden sorma
            try:
                eski = json.loads((SONUC_DIR / f"asistan_{ad}.json").read_text(encoding="utf-8"))
                onceki = {k["no"]: k for k in eski["sonuclar"] if not k.get("hata")}
                print(f"[{ad}] devam: {len(onceki)} soru zaten tamam, kalanlar sorulacak")
            except (OSError, ValueError, KeyError):
                pass
        sonuc = []
        for n, s in enumerate(sorular, 1):
            if n in onceki:
                sonuc.append(onceki[n])
                continue
            ham.clear()
            hata, t0 = "", time.time()
            for deneme in range(3):  # 503 (sağlayıcı yoğun) geçicidir: 3 kez dene
                hata = ""
                try:
                    if ad == "kural":
                        out = assistant.answer(s["soru"], aktif)
                    else:
                        out = ai_asistan.yanitla(s["soru"], [], aktif, progs)
                except ai_asistan.AIHatasi as e:
                    out, hata = {"text": "", "items": []}, str(e)[:200]
                if not hata or "503" not in hata:
                    break
                time.sleep(15)
            sure = round(time.time() - t0, 2)
            ids = [i["id"] for i in out.get("items", [])]
            metin = out.get("text", "")
            kayit = {"no": n, "soru": s["soru"], "tur": s["tur"], "cevap": metin, "ilan_idleri": ids, "sure_sn": sure, "hata": hata,
                     "elle_not": ""}
            if ad != "kural" and ham.get("model"):
                gorunen = {o["id"] for o in aktif}
                kayit["uydurma_ilan"] = len([i for i in ham["model"].get("ilan_idleri", []) if i not in gorunen])
            else:
                kayit["uydurma_ilan"] = 0
            kayit["yanlis_tarih"] = len([t for t in tarihler(metin) if t not in gecerli_gunler])
            if s["tur"] == "ilan":
                hedef = beklenen_ilanlar(s, aktif)
                kayit["beklenen_sayi"] = len(hedef)
                if hedef and not hata:
                    kayit["kesinlik"] = round(len(set(ids) & hedef) / len(ids), 2) if ids else 0.0
                    kayit["anma6"] = round(len(set(ids) & hedef) / min(len(hedef), 6), 2)
            elif s["tur"] == "site":
                baglanti = " ".join(map(str, out.get("links", []))) if out.get("links") else ""
                kayit["dogru"] = fold(s["beklenen"]) in fold(metin + " " + baglanti)
            else:
                kayit["ilan_uydurmadi"] = not ids
                kayit["bilmedigini_soyledi"] = bool(BILMIYOR.search(metin))
            sonuc.append(kayit)
            print(f"[{ad}] {n:2}/{len(sorular)} {s['soru'][:40]:40} {sure:5.1f}s {'HATA ' + hata if hata else ''}")
            if ad != "kural" and n < len(sorular):
                time.sleep(bekle)
        ai_asistan.uret = orijinal_uret
    yol = kaydet(f"asistan_{ad}.json", {"saglayici": ad, "tarih": date.today().isoformat(), "model":
                 app.config.get({"groq": "GROQ_MODEL", "gemini": "GEMINI_MODEL"}.get(ad, ""), ""), "sonuclar": sonuc})
    print("Kaydedildi:", yol)
    return sonuc


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--saglayici", choices=["kural", "groq", "gemini"])
    ap.add_argument("--bekle", type=float, default=3.0)
    ap.add_argument("--gercek-db", action="store_true")
    ap.add_argument("--devam", action="store_true", help="hatasız biten soruları tekrar sorma, yalnızca hatalıları yeniden dene")
    a = ap.parse_args()
    for ad in ([a.saglayici] if a.saglayici else ["kural", "groq", "gemini"]):
        calistir(ad, a.bekle, a.gercek_db, a.devam)
