"""SQLite bağlantısı, şema kurulumu ve demo veri yükleme.

Not: Supabase (PostgreSQL) geçişinde yalnızca bu dosya ve repository.py değişir;
route'lar ve şablonlar veritabanını doğrudan görmez.
"""

import json
import sqlite3
from pathlib import Path

from flask import current_app, g

from config import BASE_DIR

SCHEMA_FILE = BASE_DIR / "database" / "schema.sql"
DATA_DIR = BASE_DIR / "data"


def get_db():
    if "db" not in g:
        conn = sqlite3.connect(current_app.config["DATABASE_PATH"])
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        g.db = conn
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


COLUMNS = [  # (tablo, sütun, tanım): eski veritabanlarına sonradan eklenenler
    ("opportunities", "kaynak_turu", "TEXT NOT NULL DEFAULT ''"),
    ("opportunities", "min_gpa", "REAL"),
    ("submissions", "min_gpa", "REAL"),
    ("users", "bulten", "INTEGER NOT NULL DEFAULT 0"),
    ("opportunities", "program_id", "INTEGER REFERENCES programs (id) ON DELETE SET NULL"),  # hangi programın dönemi
    ("opportunities", "link_hata", "INTEGER NOT NULL DEFAULT 0"),  # art arda başarısız link kontrolü
    ("opportunities", "gorsel", "TEXT NOT NULL DEFAULT ''"),       # isteğe bağlı kapak görseli (kalıcı veri klasörü/gorseller)
    ("submissions", "gorsel", "TEXT NOT NULL DEFAULT ''"),
    ("programs", "kisaltma", "TEXT NOT NULL DEFAULT ''"),          # kartlardaki kurum rozeti (TÜBİTAK, KYK ...)
    ("communities", "is_demo", "INTEGER NOT NULL DEFAULT 0"),      # 1 = örnek topluluk (data/demo_topluluklar.json)
    ("users", "is_demo", "INTEGER NOT NULL DEFAULT 0"),            # 1 = örnek kişi (giriş yapılamaz)
]


def migrate(conn):
    """CREATE IF NOT EXISTS mevcut tabloyu değiştirmez; eksik sütunlar burada eklenir (veri silinmez)."""
    for table, col, ddl in COLUMNS:
        if col not in {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")


def create_schema(conn):
    conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
    migrate(conn)
    conn.commit()


def seed_demo(conn):
    """Tablolar boşsa ÖRNEK (is_demo=1) kayıtları yükler. Var olan kayıtlara dokunmaz, tablo silmez."""
    added = 0
    if conn.execute("SELECT COUNT(*) FROM opportunities").fetchone()[0] == 0:
        for o in json.loads((DATA_DIR / "demo_opportunities.json").read_text(encoding="utf-8")):
            conn.execute(
                "INSERT OR IGNORE INTO opportunities (title, kategori, deadline, status, tags, description, is_demo)"
                " VALUES (?, ?, ?, 'Açık', ?, ?, 1)",
                (o["title"], o["kategori"], o["deadline"], o["tags"], o["description"]),
            )
            added += 1
    if conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0:
        for e in json.loads((DATA_DIR / "demo_events.json").read_text(encoding="utf-8")):
            conn.execute(
                "INSERT OR IGNORE INTO events (title, category, date, location, tags, description, is_demo)"
                " VALUES (?, ?, ?, ?, ?, ?, 1)",
                (e["title"], e["category"], e["date"], e["location"], e["tags"], e["description"]),
            )
            added += 1
    conn.commit()
    return added


ROLL_DAYS = 56  # 8 hafta


def roll_demo_dates(conn, today=None):
    """Örnek (is_demo=1) ETKİNLİKLERİN tarihi geçtiyse 8 haftalık adımlarla ileri alır; böylece etkinlik sayfası boşalmaz.
    Gerçek kayıtlara dokunmaz. Gerçek veri girilince `scripts/ilan_ekle.py --demo-sil` ile demolar silinir."""
    from datetime import date, timedelta
    today = (today or date.today())
    for table, col in (("events", "date"),):  # ilanlar ileri alınmaz: Geçmiş İlanlar arşivi örnek verilerle de görülebilsin
        for rid, d in conn.execute(f"SELECT id, {col} FROM {table} WHERE is_demo = 1 AND {col} < ?", (today.isoformat(),)).fetchall():
            try:
                old = date.fromisoformat(d)
            except ValueError:
                continue
            steps = -(-(today - old).days // ROLL_DAYS) or 1
            new = old + timedelta(days=steps * ROLL_DAYS)
            conn.execute(f"UPDATE OR IGNORE {table} SET {col} = ? WHERE id = ?", (new.isoformat(), rid))
    conn.commit()


PROGRAM_FIELDS = ("ad", "kurum", "kisaltma", "kategori", "resmi_url", "izle_url", "aylar", "tahmini", "etiketler", "aciklama")


def sync_programs(conn, path=None):
    """data/programs.json'daki program kataloğunu veritabanına yazar (slug'a göre ekle/güncelle).
    Nöbetçinin tuttuğu sayfa özeti ve kontrol tarihleri korunur; izlenen adres değişirse özet sıfırlanır.
    Dosyadan çıkarılan programlar silinmez (takip edenler kaybolmasın). -> eklenen sayısı"""
    path = Path(path or DATA_DIR / "programs.json")
    if not path.exists():
        return 0
    added = 0
    for p in json.loads(path.read_text(encoding="utf-8")):
        vals = {k: p.get(k, "") for k in PROGRAM_FIELDS}
        vals["tahmini"] = 1 if p.get("tahmini") else 0
        vals["aylar"] = ",".join(str(int(a)) for a in p.get("aylar", []))
        row = conn.execute("SELECT id, izle_url FROM programs WHERE slug = ?", (p["slug"],)).fetchone()
        if row is None:
            conn.execute(f"INSERT INTO programs (slug, {', '.join(PROGRAM_FIELDS)}) VALUES (?{', ?' * len(PROGRAM_FIELDS)})",
                         (p["slug"], *[vals[k] for k in PROGRAM_FIELDS]))
            added += 1
        else:
            conn.execute(f"UPDATE programs SET {', '.join(k + ' = ?' for k in PROGRAM_FIELDS)} WHERE id = ?",
                         (*[vals[k] for k in PROGRAM_FIELDS], row[0]))
            if row[1] != vals["izle_url"]:
                conn.execute("UPDATE programs SET sayfa_hash = '', hata_sayisi = 0 WHERE id = ?", (row[0],))
    conn.commit()
    return added


def init_db(app):
    path = Path(app.config["DATABASE_PATH"])
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        create_schema(conn)
        sync_programs(conn, app.config.get("PROGRAMS_FILE"))
        if app.config.get("SEED_DEMO"):
            seed_demo(conn)
            roll_demo_dates(conn)
    finally:
        conn.close()


def init_app(app):
    app.teardown_appcontext(close_db)
    init_db(app)
    if app.config.get("SEED_DEMO"):
        from .services import kampus_demo
        with app.app_context():
            kampus_demo.seed()
            kampus_demo.roll_dates()
