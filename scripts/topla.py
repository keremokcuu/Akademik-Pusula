"""Resmî kaynaklardan ilan toplar:  python scripts/topla.py   (günde bir kez çalıştırın)

Kaynaklar data/sources.json içinde:
  RSS : {"name": "...", "url": "https://.../rss", "kategori": "Burs & Eğitim"}
  HTML: {"type": "html", "name": "...", "url": "https://.../duyurular", "link_contains": "duyuru", "kategori": "...", "max": 15}
İsteğe bağlı alanlar: "etiketler": "A, B"  ·  "otomatik": true (yalnızca çok güvendiğiniz resmî kaynaklar için:
bulunanlar incelemesiz yayınlanır). Varsayılan: bulunanlar /yonetim/veri kuyruğuna "aday" olarak düşer.
Her kaynak kendi içinde hata verebilir; biri çökerse diğerleri çalışmaya devam eder.
Genelde tek başına değil, scripts/gunluk.py içinden çalışır.
"""

import os
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402
from app.collectors import etkinlik, htmlpage, rss  # noqa: E402
from app.services import pipeline  # noqa: E402
from config import BASE_DIR  # noqa: E402


def gunluge_yaz(kaynak, bulunan, atlanan, yeni, tekrar, nedenler, yol=None):
    """Her kaynak için her çalıştırmayı olcum_sonuclari/toplama_gunlugu.csv dosyasına ekler (bir haftalık toplama tablosu için)."""
    import csv
    from datetime import date
    from collections import Counter
    yol = Path(yol or os.environ.get("TOPLAMA_GUNLUGU") or BASE_DIR / "olcum_sonuclari" / "toplama_gunlugu.csv")
    yol.parent.mkdir(exist_ok=True)
    yeni_dosya = not yol.exists()
    with yol.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if yeni_dosya:
            w.writerow(["tarih", "kaynak", "bulunan_uygun", "atlanan", "aday_yeni", "zaten_vardi", "atlanma_nedenleri"])
        w.writerow([date.today().isoformat(), kaynak, bulunan, atlanan, yeni, tekrar,
                    "; ".join(f"{n} x{k}" for n, k in Counter(nedenler).most_common())])


def run(app, sources, fetcher=None, gunluk_yolu=None):
    """-> yeni bulunan (yayınlanan + kuyruğa alınan) ilan sayısı"""
    added = dup = 0
    with app.app_context():
        for src in sources:
            try:
                if src.get("type") == "etkinlik":
                    items, skipped = etkinlik.collect(src, fetcher, pause=0 if fetcher else 1.0)
                    new, old = pipeline.ingest_events(items, src)
                    added, dup = added + new, dup + old
                    gunluge_yaz(src.get("universite") or src.get("name"), len(items), len(skipped), new, old, [w for _, w in skipped], gunluk_yolu)
                    print(f"[{src.get('universite') or src.get('name')}] {len(items)} etkinlik, {len(skipped)} atlandı")
                    for title, why in skipped[:5]:
                        print(f"    - atlandı: {title[:60]} ({why})")
                    continue
                if src.get("type") == "html":
                    items, skipped = htmlpage.collect(src, fetcher, pause=0 if fetcher else 1.0)
                else:
                    items, skipped = rss.collect(src, fetcher(src["url"]) if fetcher else None)
            except Exception as exc:  # noqa: BLE001 - tek kaynak hatası diğerlerini durdurmasın
                gunluge_yaz(src.get("universite") or src.get("name"), 0, 0, 0, 0, [f"HATA: {str(exc)[:60]}"], gunluk_yolu)
                print(f"[HATA] {src.get('name')}: {exc}")
                continue
            new, old = pipeline.ingest(items, src)
            added, dup = added + new, dup + old
            gunluge_yaz(src.get("name"), len(items), len(skipped), new, old, [w for _, w in skipped], gunluk_yolu)
            print(f"[{src.get('name')}] {len(items)} uygun, {len(skipped)} atlandı")
            for title, why in skipped[:5]:
                print(f"    - atlandı: {title[:60]} ({why})")
    print(f"Toplam: {added} yeni (otomatik kaynaklar yayında, diğerleri /yonetim/veri kuyruğunda), {dup} zaten vardı.")
    return added


def kaynaklari_yukle():
    """data/sources.json (ilan kaynakları) + data/universite_kaynaklari.json (üniversite etkinlikleri; hepsi type=etkinlik)."""
    out = []
    for ad, tur in (("sources.json", None), ("universite_kaynaklari.json", "etkinlik")):
        path = BASE_DIR / "data" / ad
        if path.exists():
            for s in json.loads(path.read_text(encoding="utf-8")):
                if tur:
                    s = {**s, "type": tur}
                out.append(s)
    return out


if __name__ == "__main__":
    sources = kaynaklari_yukle()
    if not sources:
        print("data/sources.json boş. Örnek: [{\"name\": \"Kurum\", \"url\": \"https://.../rss\", \"kategori\": \"Burs & Eğitim\"}]")
    run(create_app(), sources)
