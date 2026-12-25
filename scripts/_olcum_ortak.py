"""Ölçüm betiklerinin ortak parçası: tekrarlanabilir bir ölçüm ortamı kurar.

Varsayılan: geçici bir veritabanına örnek (demo) ilanlar yüklenir ve tarihleri bugüne göre kaydırılır, böylece ölçüm
her gün aynı koşullarda tekrarlanabilir. --gercek-db verilirse sitenin kendi veritabanındaki aktif ilanlar kullanılır.
Anahtarlar .env dosyasından okunur (yoksa ilgili sağlayıcı atlanır).
"""
import json
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from app import create_app  # noqa: E402
from app.db import get_db  # noqa: E402
from app.textutil import fold  # noqa: E402,F401

SONUC_DIR = KOK / "olcum_sonuclari"


def uygulama(gercek_db=False, saglayici=None):
    """saglayici: 'groq' | 'gemini' | 'kural' | None. Seçilmeyen sağlayıcının anahtarı boşaltılır (yedeğe düşüp sonucu karıştırmasın)."""
    cfg = {"SEED_DEMO": not gercek_db, "TESTING": False}
    if not gercek_db:
        cfg["DATABASE_PATH"] = str(Path(tempfile.mkdtemp()) / "olcum.db")
    app = create_app(cfg)
    if saglayici == "groq":
        app.config["GEMINI_API_KEY"] = ""
    elif saglayici == "gemini":
        app.config["GROQ_API_KEY"] = ""
    elif saglayici == "kural":
        app.config["ASISTAN_AI"] = False
    if not gercek_db:
        with app.app_context():
            db = get_db()
            son = db.execute("SELECT MAX(deadline) FROM opportunities WHERE is_demo = 1").fetchone()[0]
            fark = (date.today() + timedelta(days=60) - date.fromisoformat(son)).days
            db.execute("UPDATE opportunities SET deadline = date(deadline, ? || ' days') WHERE is_demo = 1", (f"{fark:+d}",))
            db.commit()
    return app


def yukle(ad):
    return json.loads((KOK / "data" / "olcum" / ad).read_text(encoding="utf-8"))


def kaydet(ad, veri):
    SONUC_DIR.mkdir(exist_ok=True)
    yol = SONUC_DIR / ad
    yol.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    return yol
