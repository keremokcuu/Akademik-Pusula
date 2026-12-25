"""Elle doğrulanmış gerçek ilanları toplu yükler / demo verileri siler.

  python scripts/ilan_ekle.py              # data/gercek_ilanlar.json ve data/gercek_etkinlikler.json dosyalarını ekler
  python scripts/ilan_ekle.py --demo-sil   # örnek (demo) ilan ve etkinlikleri siler

JSON biçimi (liste): {"title", "kategori", "deadline": "YYYY-MM-DD", "link": "https://resmi-duyuru", "description",
                      "tags": "A, B", "min_gpa": 3.0 (isteğe bağlı), "dogrulandi": true,
                      "arsiv": true (isteğe bağlı: süresi dolmuş gerçek bir çağrıyı Geçmiş İlanlar'a eklemek için),
                      "program": "tubitak-2209a" (isteğe bağlı: data/programs.json'daki programın bu dönemi ise)}
Etkinlik biçimi: {"title", "category", "date": "YYYY-MM-DD", "location", "tags", "description", "link"}
"dogrulandi": true yalnızca ekibiniz resmî duyuruyu açıp bilgileri kontrol ettiyse yazılmalıdır; o zaman ilan
"Resmî kaynak doğrulandı" rozeti alır, aksi halde "Doğrulanmadı" kalır.
"""

import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app, repository as repo  # noqa: E402
from config import BASE_DIR  # noqa: E402


def validate(e):
    for k in ("title", "kategori", "deadline", "link"):
        if not str(e.get(k, "")).strip():
            return f"'{k}' boş"
    if not re.match(r"^https?://\S+$", e["link"]):
        return "link http(s):// ile başlamalı"
    try:
        if date.fromisoformat(e["deadline"]) < date.today() and not e.get("arsiv"):
            return "son tarih geçmiş (Geçmiş İlanlar'a eklemek için \"arsiv\": true yazın)"
    except ValueError:
        return "deadline YYYY-MM-DD olmalı"
    if e.get("min_gpa") is not None and not 1.0 <= float(e["min_gpa"]) <= 4.0:
        return "min_gpa 1.0-4.0 arası olmalı"
    return None


def load(app, entries):
    added = skipped = 0
    with app.app_context():
        for e in entries:
            err = validate(e)
            if err:
                print(f"[ATLANDI] {e.get('title', '?')[:60]}: {err}")
                skipped += 1
                continue
            prog = repo.get_program(slug=e["program"]) if e.get("program") else None
            if e.get("program") and prog is None:
                print(f"[UYARI] {e['title'][:60]}: '{e['program']}' adlı program data/programs.json'da yok; bağlanmadan eklenecek.")
            new_id, dup = repo.add_opportunity(
                e["title"].strip(), e["kategori"].strip(), e["deadline"], e["link"].strip(),
                e.get("description", ""), e.get("tags", ""),
                kaynak_turu="resmi" if e.get("dogrulandi") else "", min_gpa=e.get("min_gpa"),
                program_id=prog["id"] if prog else None,
            )
            if new_id is None and prog is not None:  # daha önce bağlantısız eklenmişse programa bağla
                repo.get_db().execute("UPDATE opportunities SET program_id = ? WHERE id = ? AND program_id IS NULL", (prog["id"], dup))
                repo.get_db().commit()
            added += new_id is not None
            skipped += new_id is None
    print(f"{added} ilan eklendi, {skipped} atlandı.")
    return added


def load_events(app, entries):
    added = 0
    with app.app_context():
        for e in entries:
            link = str(e.get("link", "")).strip()
            try:
                ok = date.fromisoformat(e["date"]) >= date.today() and e.get("title", "").strip() and (not link or re.match(r"^https?://\S+$", link))
            except (KeyError, ValueError):
                ok = False
            if not ok:
                print(f"[ATLANDI] etkinlik: {str(e.get('title', '?'))[:60]}")
                continue
            added += repo.add_event(e["title"].strip(), e.get("category", "Etkinlik"), e["date"], e.get("location", ""),
                                    e.get("tags", ""), e.get("description", ""), link) is not None
    print(f"{added} etkinlik eklendi.")
    return added


def delete_demo(app):
    with app.app_context():
        db = repo.get_db()
        a = db.execute("DELETE FROM opportunities WHERE is_demo = 1").rowcount
        b = db.execute("DELETE FROM events WHERE is_demo = 1").rowcount
        db.commit()
        from app.services import kampus_demo
        t, k = kampus_demo.delete_all()
    print(f"{a} demo ilan, {b} demo etkinlik, {t} örnek topluluk ve {k} örnek kişi silindi. "
          ".env içinde SEED_DEMO=0 yapın, yoksa boş tablolara tekrar yüklenir.")
    return a, b


if __name__ == "__main__":
    app = create_app()
    if "--demo-sil" in sys.argv:
        delete_demo(app)
    else:
        path = BASE_DIR / "data" / "gercek_ilanlar.json"
        entries = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
        if not entries:
            print("data/gercek_ilanlar.json boş veya yok; biçim için dosyanın başındaki açıklamaya bakın.")
        load(app, entries)
        epath = BASE_DIR / "data" / "gercek_etkinlikler.json"
        load_events(app, json.loads(epath.read_text(encoding="utf-8")) if epath.exists() else [])
