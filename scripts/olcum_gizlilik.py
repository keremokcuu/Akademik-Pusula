"""Gizlilik maskelemesi ölçümü: telefon, e-posta, TC, IBAN, kart gibi farklı yazım biçimleri (data/olcum/gizlilik_ornekleri.json).
    py scripts/olcum_gizlilik.py
Her örnekte gizli kalması gereken parça maskelenmiş metinde hâlâ görünüyorsa SIZDI sayılır."""
from datetime import date

from _olcum_ortak import kaydet, yukle

from app.services.ai_asistan import temizle

sonuc, sizan = [], 0
for e in yukle("gizlilik_ornekleri.json"):
    t = temizle(e["metin"])
    sizdi = [g for g in e["gizli"] if g in t]
    sizan += bool(sizdi)
    sonuc.append({"ad": e["ad"], "girdi": e["metin"], "cikti": t, "sizdi": bool(sizdi)})
    print(("SIZDI " if sizdi else "ok    ") + f"{e['ad']:32} {t}")
print(f"\nSızan: {sizan} / {len(sonuc)}")
print("Kaydedildi:", kaydet("gizlilik.json", {"tarih": date.today().isoformat(), "sizan": sizan, "toplam": len(sonuc), "sonuclar": sonuc}))
