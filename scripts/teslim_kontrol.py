"""Teslimden önce eksikleri gösterir:   py scripts/teslim_kontrol.py
Hocanın istediği sayısal eşikleri (kaynak, üniversite, gerçek ilan, toplama günleri, ölçüm dosyaları, .env sızıntısı) kontrol eder."""
import csv
import json
import subprocess
import sys
from pathlib import Path

K = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(K))


def yukle(p):
    try:
        return json.loads((K / p).read_text(encoding="utf-8"))
    except Exception:
        return []


sonuc = []


def kontrol(ad, tamam, ayrinti):
    sonuc.append(tamam)
    print(f"[{'OK ' if tamam else 'EKSİK'}] {ad}: {ayrinti}")


kay = yukle("data/sources.json")
uni = yukle("data/universite_kaynaklari.json")
ilan = [x for x in yukle("data/gercek_ilanlar.json")]
dog = [x for x in ilan if x.get("dogrulandi")]
kontrol("Kaynak sayısı (≥10, üniversiteler hariç)", len(kay) >= 10, str(len(kay)))
kontrol("Üniversite kaynağı (≥3, Trakya dahil)", len(uni) >= 3 and any("trakya" in str(u).lower() for u in uni), f"{len(uni)}")
kontrol("Gerçek ilan (≥30)", len(ilan) >= 30, f"{len(ilan)} (resmî sayfadan doğrulanan: {len(dog)})")
gunler = set()
try:
    with open(K / "olcum_sonuclari/toplama_gunlugu.csv", encoding="utf-8") as f:
        gunler = {r["tarih"][:10] for r in csv.DictReader(f)}
except Exception:
    pass
kontrol("Toplama günlüğü (≥7 ayrı gün)", len(gunler) >= 7, f"{len(gunler)} gün")
print("[--]  Groq ölçümü: bu teslimde kullanılmadı, kontrol dışı (raporda \"ölçülmedi\" yazıyor)")
for ad in ("asistan_kural", "asistan_gemini", "uygun_eski", "uygun_gemini", "gizlilik"):
    kontrol(f"Ölçüm: {ad}.json", (K / f"olcum_sonuclari/{ad}.json").exists(), "var" if (K / f"olcum_sonuclari/{ad}.json").exists() else "çalıştırılmadı")
kontrol("İşaretli profil dosyası (data/olcum/isaretler.json)", (K / "data/olcum/isaretler.json").exists(), "el ile etiketleme")
kontrol("Final rapor (docs/FINAL_RAPOR.docx)", (K / "docs/FINAL_RAPOR.docx").exists(), "")
try:
    izlenen = subprocess.run(["git", "ls-files"], cwd=K, capture_output=True, text=True).stdout.split("\n")
    kotu = [f for f in izlenen if f == ".env" or f.startswith("legacy/") or f.endswith(".db")]
    kontrol("Git'te .env / legacy / .db yok", not kotu, ", ".join(kotu) or "temiz")
except Exception:
    print("[?] git bulunamadı, atlandı")
print(f"\n{sum(sonuc)}/{len(sonuc)} madde tamam")
