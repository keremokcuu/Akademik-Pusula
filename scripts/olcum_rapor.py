"""olcum_sonuclari/*.json dosyalarından özet tablo (OZET.md) üretir:  py scripts/olcum_rapor.py"""
import json
from statistics import mean

from _olcum_ortak import SONUC_DIR

AD = {"kural": "Kural tabanlı", "groq": "Groq", "gemini": "Gemini"}


def yukle(ad):
    y = SONUC_DIR / ad
    return json.loads(y.read_text(encoding="utf-8")) if y.exists() else None


def ort(l):
    l = [x for x in l if x is not None]
    return f"{mean(l):.2f}" if l else "-"


satir = ["# Ölçüm özeti", ""]
satir += ["## 1. Asistan (30 soru)", "",
          "| Yöntem | Model / tarih | İlan kesinliği | İlan anma@6 | Site soruları doğru | Cevapsızda ilan uydurmama | \"Bilmiyorum\" diyen (cevapsız) | Uydurma ilan no | Yanlış tarih | Hata | Ort. süre (sn) |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
for k in ("kural", "groq", "gemini"):
    d = yukle(f"asistan_{k}.json")
    if not d:
        satir.append(f"| {AD[k]} | ölçülmedi | | | | | | | | | |")
        continue
    r = d["sonuclar"]
    il = [x for x in r if x["tur"] == "ilan"]
    si = [x for x in r if x["tur"] == "site"]
    ce = [x for x in r if x["tur"] == "cevapsiz"]
    satir.append(f"| {AD[k]} | {d.get('model') or '-'} {d['tarih']} | {ort([x.get('kesinlik') for x in il])} | {ort([x.get('anma6') for x in il])} | "
                 f"{sum(1 for x in si if x.get('dogru'))}/{len(si)} | {sum(1 for x in ce if x.get('ilan_uydurmadi'))}/{len(ce)} | "
                 f"{sum(1 for x in ce if x.get('bilmedigini_soyledi'))}/{len(ce)} | {sum(x['uydurma_ilan'] for x in r)} | "
                 f"{sum(x['yanlis_tarih'] for x in r)} | {sum(1 for x in r if x['hata'])} | {ort([x['sure_sn'] for x in r])} |")
satir += ["", "## 2. Sana uygun ilanlar (8 profil)", "", "| Yöntem | Kesinlik@5 | Anma@8 | Boş dönen profil | Hata |", "|---|---|---|---|---|"]
for k, ad in (("eski", "Eski bölüm eşleştirmesi"), ("groq", "Groq"), ("gemini", "Gemini")):
    d = yukle(f"uygun_{k}.json")
    if not d:
        satir.append(f"| {ad} | ölçülmedi | | | |")
        continue
    r = d["sonuclar"]
    satir.append(f"| {ad} ({d['tarih']}) | {ort([x['kesinlik5'] for x in r])} | {ort([x['anma8'] for x in r])} | {sum(1 for x in r if x['bos'])}/{len(r)} | {sum(1 for x in r if x['hata'])} |")
g = yukle("gizlilik.json")
satir += ["", "## 3. Gizlilik maskelemesi", ""]
satir.append(f"{g['toplam']} farklı yazım biçiminden {g['sizan']} tanesi maskelemeden sızdı ({g['tarih']})." if g else "ölçülmedi")
(SONUC_DIR / "OZET.md").write_text("\n".join(satir) + "\n", encoding="utf-8")
print("\n".join(satir))
