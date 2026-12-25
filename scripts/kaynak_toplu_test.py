"""data/kaynak_adaylari.json'daki ilan kaynaklarını dener; İLAN (son başvuru tarihi bulunan) çıkaranları sources.json'a yazar.

    py scripts/kaynak_toplu_test.py          # sadece dener
    py scripts/kaynak_toplu_test.py --yaz    # çalışanları data/sources.json'a ekler (aynı adlıyı değiştirmez, atlar)
Çok sayıda sayfa indirir; birkaç dakika sürer."""
import json
import sys
from pathlib import Path

K = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(K))
from app.collectors import htmlpage  # noqa: E402

yaz = "--yaz" in sys.argv
adaylar = json.loads((K / "data/kaynak_adaylari.json").read_text(encoding="utf-8"))
calisan = []
for a in adaylar:
    en_iyi = None
    for parca in a["link_contains"]:
        src = {"type": "html", "name": a["name"], "url": a["url"], "link_contains": parca,
               "kategori": a["kategori"], "max": 15, "haric": ["sonuç", "sonuc", "belli oldu"],
               "etiketler": a.get("etiketler", "")}
        try:
            ok, skipped = htmlpage.collect(src, pause=0.5)
            sonuc = f"{len(ok)} ilan, {len(skipped)} atlandı"
            if not ok and skipped:
                sonuc += f" (ör. {skipped[0][1]})"
        except Exception as exc:  # noqa: BLE001
            ok, sonuc = [], f"HATA: {str(exc)[:70]}"
        print(f"[{a['name']}] filtre='{parca}' -> {sonuc}")
        if ok and (en_iyi is None or len(ok) > en_iyi[0]):
            en_iyi = (len(ok), src, [e["title"][:60] for e in ok[:2]])
        if ok:
            break
    if en_iyi:
        calisan.append(en_iyi)

print("\n=== ÖZET ===")
for n, src, ornek in calisan:
    print(f"OK  {src['name']}: {n} ilan ('{src['link_contains']}')")
    for t in ornek:
        print(f"      + {t}")
yok = [a["name"] for a in adaylar if a["name"] not in [c[1]["name"] for c in calisan]]
print("YOK:", ", ".join(yok) if yok else "-")
print(f"\n{len(calisan)}/{len(adaylar)} kaynak çalıştı")

if yaz and calisan:
    yol = K / "data/sources.json"
    mevcut = json.loads(yol.read_text(encoding="utf-8") or "[]")
    adlar = {m["name"] for m in mevcut}
    eklenen = 0
    for _, src, _ in calisan:
        if src["name"] not in adlar:
            mevcut.append(src)
            eklenen += 1
    yol.write_text(json.dumps(mevcut, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{eklenen} kaynak data/sources.json dosyasına eklendi (toplam {len(mevcut)}).")
elif not yaz:
    print("Kaydetmek için:  py scripts/kaynak_toplu_test.py --yaz")
