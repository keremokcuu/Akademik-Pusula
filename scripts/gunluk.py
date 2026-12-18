"""Günlük veri bakımı. Günde bir kez çalıştırın (Windows Görev Zamanlayıcı / cron / sunucu zamanlayıcısı):

    python scripts/gunluk.py                 # hepsi
    python scripts/gunluk.py --sadece izle   # yalnızca bir adım: topla | izle | link | eski

Adımlar:
  1. topla : data/sources.json'daki RSS/HTML kaynaklarından yeni ilan adaylarını toplar
  2. izle  : data/programs.json'daki programların resmî sayfalarını kontrol eder; değişeni bildirir,
             açılma ayı gelen programı hatırlatır
  3. link  : yayındaki ilanların linklerini dener; art arda çalışmayanı bildirir
  4. eski  : 45 günden uzun süredir doğrulanmamış ilanları yeniden kontrole alır
Sonunda kuyrukta iş varsa ADMIN_EMAILS adreslerine özet e-postası gider. Kararlar /yonetim/veri sayfasında verilir.
Hiçbir adım ilan silmez; süresi dolan ilanlar zaten listelerden kendiliğinden düşer.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app, db as appdb, repository as repo  # noqa: E402
from app.services import linkcheck, pipeline, watcher  # noqa: E402
from config import BASE_DIR  # noqa: E402

import topla  # noqa: E402  (aynı klasörde)

STEPS = ("topla", "izle", "link", "eski")


def run(app, steps=STEPS, fetcher=None, checker=None, pause=1.0):
    report = {}
    with app.app_context():
        conn = appdb.get_db()
        appdb.sync_programs(conn, app.config.get("PROGRAMS_FILE"))  # programs.json değiştiyse güncelle
        if "topla" in steps:
            sources = topla.kaynaklari_yukle()
            report["topla"] = topla.run(app, sources, fetcher) if sources else 0
        if "izle" in steps:
            report["izle"] = watcher.run(fetcher, pause=pause)
            print(f"[izle] {report['izle']}")
        if "link" in steps:
            report["link"] = linkcheck.check_links(checker)
            print(f"[link] {report['link']}")
        if "eski" in steps:
            report["eski"] = linkcheck.check_stale()
            print(f"[eski] {report['eski']} ilan yeniden kontrole alındı")
        counts = repo.queue_counts()
        report["kuyruk"] = counts
        print(f"Kuyrukta bekleyen: {sum(counts.values())} {counts or ''}")
        if counts:
            pipeline.admin_digest()
            print(f"İncele: {app.config.get('SITE_URL')}/yonetim/veri")
    return report


if __name__ == "__main__":
    steps = STEPS
    if "--sadece" in sys.argv:
        i = sys.argv.index("--sadece")
        steps = tuple(s for s in sys.argv[i + 1:i + 2] if s in STEPS)
        if not steps:
            sys.exit(f"--sadece şunlardan biri olmalı: {', '.join(STEPS)}")
    run(create_app(), steps)
