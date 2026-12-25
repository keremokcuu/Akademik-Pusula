"""data/uni_adaylari.json içindeki TÜM üniversite adaylarını sırayla dener, her üniversite için en çok etkinlik bulanı seçer.

    py scripts/uni_toplu_test.py          # sadece dener ve özet yazar (hiçbir şey kaydetmez)
    py scripts/uni_toplu_test.py --yaz    # çalışanları data/universite_kaynaklari.json'a yazar (aynı üniversite varsa değiştirir)

Çalışmayan/0 etkinlik bulanlar yazılmaz; özetin sonunda hangi üniversite için ne yapılacağı görünür.
Dikkat: her aday için birkaç sayfa indirilir (sitelere nazik davranmak için bekleme var), tamamı birkaç dakika sürebilir."""
import json
import sys
from pathlib import Path

K = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(K))
from app.collectors import etkinlik  # noqa: E402

yaz = "--yaz" in sys.argv
adaylar = json.loads((K / "data/uni_adaylari.json").read_text(encoding="utf-8"))
en_iyi = {}  # universite -> (sayı, kaynak, örnek başlıklar)
rapor = {}   # universite -> [(url, filtre, sonuç)]

for a in adaylar:
    uni = a["universite"]
    for parca in a["link_contains"]:
        src = {"universite": uni, "url": a["url"], "link_contains": parca, "max": 15}
        try:
            ok, skipped = etkinlik.collect(src, pause=0.5)
            sonuc = f"{len(ok)} etkinlik, {len(skipped)} atlandı"
            if not ok and skipped:
                sonuc += f" (ör. {skipped[0][1]})"
        except Exception as exc:  # noqa: BLE001
            ok, sonuc = [], f"HATA: {str(exc)[:80]}"
        print(f"[{uni}] {a['url']}  filtre='{parca}'  ->  {sonuc}")
        rapor.setdefault(uni, []).append((a["url"], parca, sonuc))
        if len(ok) > en_iyi.get(uni, (0,))[0]:
            en_iyi[uni] = (len(ok), src, [e["title"][:60] for e in ok[:3]])

print("\n=== ÖZET ===")
calisan = 0
for a in adaylar:
    pass
for uni in dict.fromkeys(a["universite"] for a in adaylar):
    if uni in en_iyi:
        calisan += 1
        n, src, ornek = en_iyi[uni]
        print(f"OK   {uni}: {n} etkinlik  ({src['url']}  '{src['link_contains']}')")
        for t in ornek:
            print(f"       + {t}")
    else:
        print(f"YOK  {uni}: hiçbir adayda etkinlik bulunamadı -> sayfayı elle bulup uni_kaynak_test.py ile deneyin")
print(f"\n{calisan}/{len(set(a['universite'] for a in adaylar))} üniversite çalıştı")

if yaz and en_iyi:
    yol = K / "data/universite_kaynaklari.json"
    mevcut = json.loads(yol.read_text(encoding="utf-8") or "[]")
    mevcut = [m for m in mevcut if m.get("universite") not in en_iyi]
    for uni, (n, src, _) in en_iyi.items():
        mevcut.append({"universite": uni, "url": src["url"], "link_contains": src["link_contains"], "max": 15})
    yol.write_text(json.dumps(mevcut, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(en_iyi)} üniversite data/universite_kaynaklari.json dosyasına yazıldı.")
elif not yaz:
    print("Kaydetmek için:  py scripts/uni_toplu_test.py --yaz")
