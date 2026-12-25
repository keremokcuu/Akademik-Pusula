"""Öğrenci Toplulukları için ÖRNEK veri (data/demo_topluluklar.json).

SEED_DEMO=1 iken topluluk tablosu boşsa yüklenir. Örnek kişiler, topluluklar ve paylaşımlar is_demo ile işaretlenir,
sitede "Örnek" etiketiyle görünür. Örnek kişilerin parolası rastgeledir (kimse giriş yapamaz), e-postaları .invalid
uzantılıdır (e-posta gitmez). Gerçek veriye geçerken: python scripts/ilan_ekle.py --demo-sil
"""

import json
import secrets
from datetime import date, timedelta

from werkzeug.security import generate_password_hash

from config import BASE_DIR

from .. import repository as repo
from ..db import get_db
from . import gorsel

DATA = BASE_DIR / "data" / "demo_topluluklar.json"
IMG_DIR = BASE_DIR / "data" / "demo_gorseller"
ROLL_DAYS = 28
_KILITLI = None  # örnek kişilerin ortak, kimsenin bilmediği parola özeti (bir kez hesaplanır; scrypt yavaş)


def _kilitli_hash():
    global _KILITLI
    if _KILITLI is None:
        _KILITLI = generate_password_hash(secrets.token_urlsafe(32))
    return _KILITLI


def seed(today=None):
    """-> eklenen topluluk sayısı (tablo boş değilse 0)"""
    db = get_db()
    if not DATA.exists() or db.execute("SELECT COUNT(*) FROM communities").fetchone()[0]:
        return 0
    from ..blueprints.kampus import make_slug
    data = json.loads(DATA.read_text(encoding="utf-8"))
    today = today or date.today()
    uid = {}
    for k in data["kisiler"]:
        row = repo.get_user_by_email(k["email"])
        if row is None:
            db.execute("INSERT INTO users (ad_soyad, email, sifre, universite, bolum, sinif, is_demo) VALUES (?, ?, ?, ?, ?, '3', 1)",
                       (k["ad"], k["email"], _kilitli_hash(), k["universite"], k["bolum"]))
            row = repo.get_user_by_email(k["email"])
        uid[k["email"]] = row["id"]
    cid = {}
    for t in data["topluluklar"]:
        c = repo.create_community(make_slug(t["ad"], t["universite"]), t["ad"], t["universite"], t["kategori"], t["aciklama"], uid[t["kurucu"]])
        db.execute("UPDATE communities SET durum = 'onaylandi', is_demo = 1 WHERE id = ?", (c,))
        for e in t.get("uyeler", []):
            repo.join_community(c, uid[e])
        cid[t["ad"]] = c
    for p in data["paylasimlar"]:
        name = ""
        if p.get("gorsel") and (IMG_DIR / p["gorsel"]).exists():
            try:
                name = gorsel.process((IMG_DIR / p["gorsel"]).read_bytes())
            except gorsel.GorselHatasi:
                name = ""
        tarih = (today + timedelta(days=p["gun"])).isoformat() if p.get("gun") is not None else ""
        pid = repo.add_post(cid[p["topluluk"]], uid[p["yazar"]], p["tur"], p["baslik"], p["icerik"], tarih, p.get("yer", ""),
                            p.get("link", ""), name)
        for e, body in p.get("yorumlar", []):
            repo.add_post_comment(pid, uid[e], body)
        for e in p.get("ilgi", []):
            repo.toggle_interest(pid, uid[e])
    db.commit()
    return len(cid)


def roll_dates(today=None):
    """Örnek etkinlik/projelerin tarihi geçtiyse 4 haftalık adımlarla ileri alır (bölüm boş kalmasın)."""
    today = today or date.today()
    db = get_db()
    rows = db.execute("SELECT p.id, p.tarih FROM community_posts p JOIN communities c ON c.id = p.community_id"
                      " WHERE c.is_demo = 1 AND p.tarih != '' AND p.tarih < ?", (today.isoformat(),)).fetchall()
    for r in rows:
        old = date.fromisoformat(r["tarih"])
        steps = -(-(today - old).days // ROLL_DAYS) or 1
        db.execute("UPDATE community_posts SET tarih = ? WHERE id = ?", ((old + timedelta(days=steps * ROLL_DAYS)).isoformat(), r["id"]))
    db.commit()


def delete_all():
    """Örnek toplulukları (paylaşım, yorum, üyelikleriyle) ve örnek kişileri siler. -> (topluluk, kişi)"""
    db = get_db()
    for r in db.execute("SELECT p.gorsel FROM community_posts p JOIN communities c ON c.id = p.community_id"
                        " WHERE c.is_demo = 1 AND p.gorsel != ''").fetchall():
        gorsel.delete(r["gorsel"])
    a = db.execute("DELETE FROM communities WHERE is_demo = 1").rowcount
    b = db.execute("DELETE FROM users WHERE is_demo = 1").rowcount
    db.commit()
    return a, b
