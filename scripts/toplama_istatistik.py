"""Toplama istatistik tablosu (bir haftalık deneme için):  python scripts/toplama_istatistik.py

Kaynaklar: olcum_sonuclari/toplama_gunlugu.csv (topla.py her çalışmada yazar) ve veritabanındaki veri kuyruğu
(aday: bekleyen / yayınlanan / yok sayılan ve yok sayma nedenleri, /yonetim/veri'de seçilir)."""
import csv
import json
from collections import Counter, defaultdict

from _olcum_ortak import SONUC_DIR

from app import create_app
from app.db import get_db

yol = SONUC_DIR / "toplama_gunlugu.csv"
satir = ["# Toplama istatistikleri", ""]
if yol.exists() and len(yol.read_text(encoding="utf-8").splitlines()) > 1:
    kaynak = defaultdict(lambda: Counter())
    gun = set()
    for r in csv.DictReader(yol.open(encoding="utf-8")):
        k = kaynak[r["kaynak"]]
        gun.add(r["tarih"])
        k["calisma"] += 1
        for a in ("bulunan_uygun", "atlanan", "aday_yeni", "zaten_vardi"):
            k[a] += int(r[a] or 0)
    satir += [f"Toplama günü sayısı: {len(gun)} ({min(gun)} – {max(gun)})", "",
              "| Kaynak | Çalışma | Bulunan uygun | Atlanan | Yeni aday | Zaten vardı |", "|---|---|---|---|---|---|"]
    for ad, k in sorted(kaynak.items()):
        satir.append(f"| {ad} | {k['calisma']} | {k['bulunan_uygun']} | {k['atlanan']} | {k['aday_yeni']} | {k['zaten_vardi']} |")
else:
    satir.append("Henüz toplama günlüğü yok (önce python scripts/topla.py çalıştırın).")
db = None
try:
    app = create_app()
    with app.app_context():
        db = get_db()
        rows = db.execute("SELECT tur, durum, veri FROM veri_kuyrugu WHERE tur IN ('aday', 'etkinlik_aday')").fetchall()
except Exception as e:  # noqa: BLE001
    satir += ["", f"Veritabanı okunamadı: {e}"]
    rows = []
if rows:
    durum = Counter(r["durum"] for r in rows)
    nedenler = Counter()
    for r in rows:
        if r["durum"] == "yoksayildi":
            nedenler[json.loads(r["veri"] or "{}").get("red_nedeni", "belirtilmedi")] += 1
    satir += ["", f"Aday toplamı: {len(rows)} | bekleyen {durum['bekliyor']} | yayınlanan {durum['islendi']} | yok sayılan {durum['yoksayildi']}", "",
              "| Yok sayma nedeni | Adet |", "|---|---|"] + [f"| {n} | {k} |" for n, k in nedenler.most_common()]
(SONUC_DIR).mkdir(exist_ok=True)
(SONUC_DIR / "TOPLAMA.md").write_text("\n".join(satir) + "\n", encoding="utf-8")
print("\n".join(satir))
