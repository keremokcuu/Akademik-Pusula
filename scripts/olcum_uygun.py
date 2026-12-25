"""\"Sana uygun ilanlar\" isabet ölçümü: 8 örnek profil (data/olcum/profiller.json), üç yöntem.

    py scripts/olcum_uygun.py                       # eski bölüm eşleştirmesi + Groq + Gemini (anahtarı olmayan atlanır)
    py scripts/olcum_uygun.py --bekle 4

Doğru cevap (referans): her profil için "uygun_anahtar" listesindeki sözcüklerden biri ilanın başlık/kategori/etiketinde
geçiyorsa ilan uygun sayılır. data/olcum/isaretler.json varsa (profil adı -> uygun ilan başlıkları listesi) o dosya
anahtar sözcüklerin YERİNE geçer: hocanın istediği gibi ilanları kendiniz elle işaretleyin ve bu dosyayı doldurun.
Ölçütler: Kesinlik@5 (ilk 5 öneriden kaçı uygun), Anma@8 (uygun ilanların kaçı, en fazla 8, önerildi), boş dönme sayısı.
Dikkat: anahtar sözcük referansı eski eşleştirmeye benzer çalıştığı için ona avantaj sağlar; elle işaretli referans daha adildir.
"""
import argparse
import json
import time
from datetime import date

from _olcum_ortak import KOK, fold, kaydet, uygulama, yukle

from app import repository as repo
from app.services import ai_asistan, matcher


def referans(profil, aktif, isaretler):
    if profil["ad"] in isaretler:
        basliklar = {fold(b) for b in isaretler[profil["ad"]]}
        return {o["id"] for o in aktif if fold(o["title"]) in basliklar}
    return {o["id"] for o in aktif if any(k in fold(f"{o['title']} {o['kategori']} {o['tags']}") for k in profil["uygun_anahtar"])}


def puan(idler, ref):
    k5 = idler[:5]
    return {"kesinlik5": round(len(set(k5) & ref) / len(k5), 2) if k5 else None,
            "anma8": round(len(set(idler[:8]) & ref) / min(len(ref), 8), 2) if ref else None, "bos": not idler}


def calistir(yontem, bekle, gercek_db):
    app = uygulama(gercek_db, None if yontem == "eski" else yontem)
    profiller = yukle("profiller.json")
    isaretler = {}
    yol = KOK / "data" / "olcum" / "isaretler.json"
    if yol.exists():
        isaretler = json.loads(yol.read_text(encoding="utf-8"))
    with app.app_context():
        if yontem != "eski" and yontem not in ai_asistan.saglayicilar():
            print(f"[{yontem}] anahtar yok, atlandı")
            return None
        aktif = repo.active_opportunities()
        sonuc = []
        for n, p in enumerate(profiller, 1):
            user = {"bolum": p["bolum"], "sinif": p["sinif"], "gpa": None, "id": 0}
            ref = referans(p, aktif, isaretler)
            hata = ""
            try:
                if yontem == "eski":
                    out = matcher.for_user(aktif, user, 8)
                    idler, nedenler = [o["id"] for o, _ in out], [w for _, w in out]
                else:
                    out = ai_asistan.uygun_ilanlar(user, aktif)
                    idler, nedenler = [o["id"] for o, _ in out["items"]], [w for _, w in out["items"]]
            except ai_asistan.AIHatasi as e:
                idler, nedenler, hata = [], [], str(e)[:200]
            r = {"profil": p["ad"], "referans_sayisi": len(ref), "oneriler": [{"id": i, "baslik": next(o["title"] for o in aktif if o["id"] == i), "neden": w}
                                                                              for i, w in zip(idler, nedenler)], "hata": hata, **puan(idler, ref)}
            sonuc.append(r)
            print(f"[{yontem}] {n}/{len(profiller)} {p['ad']:34} referans={len(ref):2} K@5={r['kesinlik5']} A@8={r['anma8']} {hata}")
            if yontem != "eski" and n < len(profiller):
                time.sleep(bekle)
    print("Kaydedildi:", kaydet(f"uygun_{yontem}.json", {"yontem": yontem, "tarih": date.today().isoformat(), "sonuclar": sonuc}))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--yontem", choices=["eski", "groq", "gemini"])
    ap.add_argument("--bekle", type=float, default=3.0)
    ap.add_argument("--gercek-db", action="store_true")
    a = ap.parse_args()
    for y in ([a.yontem] if a.yontem else ["eski", "groq", "gemini"]):
        calistir(y, a.bekle, a.gercek_db)
