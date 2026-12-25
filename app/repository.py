"""Veri erişim katmanı: SQL yalnızca burada. Sütun sırası şablonlarla uyumludur (opp[0]..opp[6])."""

import sqlite3
from datetime import date

from .db import get_db

OPP_COLS = ("id, title, kategori, deadline, status, tags, description, link, is_demo, min_gpa, kaynak_turu, gorsel,"  # yeni sütunlar yalnızca sona
            " (SELECT p.slug FROM programs p WHERE p.id = opportunities.program_id) AS program_slug,"
            " (SELECT p.kisaltma FROM programs p WHERE p.id = opportunities.program_id) AS kurum_kisa")
EVENT_COLS = "id, title, category, date, location, tags, description, link, is_demo"


def today_str():
    return date.today().isoformat()


# --- ilanlar -----------------------------------------------------------------

def active_opportunities(today=None):
    """Son başvuru tarihi bugün veya sonrası olanlar, en yakın tarih önce."""
    return get_db().execute(
        f"SELECT {OPP_COLS} FROM opportunities WHERE deadline >= ? AND status != 'Kaldırıldı' ORDER BY deadline ASC, id ASC",
        (today or today_str(),),
    ).fetchall()


def past_opportunities(today=None):
    """Süresi geçmiş ilanlar (arşiv), en yeni önce."""
    return get_db().execute(
        f"SELECT {OPP_COLS} FROM opportunities WHERE deadline < ? AND status != 'Kaldırıldı' ORDER BY deadline DESC, id ASC",
        (today or today_str(),),
    ).fetchall()


def count_active(today=None):
    return get_db().execute(
        "SELECT COUNT(*) FROM opportunities WHERE deadline >= ? AND status != 'Kaldırıldı'", (today or today_str(),)
    ).fetchone()[0]


def has_demo_data():
    return get_db().execute(
        "SELECT EXISTS (SELECT 1 FROM opportunities WHERE is_demo = 1)"
    ).fetchone()[0] == 1


# --- etkinlikler -------------------------------------------------------------

def events(past=False, today=None):
    today = today or today_str()
    if past:
        sql = f"SELECT {EVENT_COLS} FROM events WHERE date < ? ORDER BY date DESC, id ASC"
    else:
        sql = f"SELECT {EVENT_COLS} FROM events WHERE date >= ? ORDER BY date ASC, id ASC"
    return get_db().execute(sql, (today,)).fetchall()


# --- kullanıcılar ------------------------------------------------------------

def create_user(ad_soyad, email, sifre_hash, universite="", bolum="", sinif="", gpa=None):
    """Kullanıcı ekler; e-posta zaten kayıtlıysa False döner."""
    db = get_db()
    try:
        db.execute(
            "INSERT INTO users (ad_soyad, email, sifre, universite, bolum, sinif, gpa)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (ad_soyad, email, sifre_hash, universite, bolum, sinif, gpa),
        )
        db.commit()
        return True
    except sqlite3.IntegrityError:
        return False


def get_user_by_email(email):
    return get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()


def get_user(user_id):
    return get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def update_profile(user_id, ad_soyad, universite, bolum, sinif, gpa, bulten=None):
    db = get_db()
    db.execute(
        "UPDATE users SET ad_soyad = ?, universite = ?, bolum = ?, sinif = ?, gpa = ? WHERE id = ?",
        (ad_soyad, universite, bolum, sinif, gpa, user_id),
    )
    if bulten is not None:
        db.execute("UPDATE users SET bulten = ? WHERE id = ?", (1 if bulten else 0, user_id))
    db.commit()


def delete_user(user_id):
    """Kullanıcıyı siler; user_documents kayıtları ON DELETE CASCADE ile gider."""
    db = get_db()
    db.execute("DELETE FROM users WHERE id = ?", (user_id,))
    db.commit()


# --- belgeler ----------------------------------------------------------------

def list_documents(user_id):
    return get_db().execute(
        "SELECT id, tur, orijinal_ad, dosya_adi, boyut, yuklenme FROM user_documents"
        " WHERE user_id = ? ORDER BY yuklenme DESC, id DESC",
        (user_id,),
    ).fetchall()


def count_documents(user_id):
    return get_db().execute(
        "SELECT COUNT(*) FROM user_documents WHERE user_id = ?", (user_id,)
    ).fetchone()[0]


def document_types(user_id):
    rows = get_db().execute(
        "SELECT DISTINCT tur FROM user_documents WHERE user_id = ?", (user_id,)
    ).fetchall()
    return {r["tur"] for r in rows}


def add_document(user_id, tur, orijinal_ad, dosya_adi, boyut):
    db = get_db()
    db.execute(
        "INSERT INTO user_documents (user_id, tur, orijinal_ad, dosya_adi, boyut) VALUES (?, ?, ?, ?, ?)",
        (user_id, tur, orijinal_ad, dosya_adi, boyut),
    )
    db.commit()


def get_document(doc_id, user_id):
    """Yalnızca sahibine ait belgeyi döndürür (başkasının belgesi için None)."""
    return get_db().execute(
        "SELECT id, tur, orijinal_ad, dosya_adi, boyut FROM user_documents WHERE id = ? AND user_id = ?",
        (doc_id, user_id),
    ).fetchone()


def delete_document(doc_id, user_id):
    db = get_db()
    db.execute("DELETE FROM user_documents WHERE id = ? AND user_id = ?", (doc_id, user_id))
    db.commit()


# --- tekil kayıtlar ----------------------------------------------------------

def get_opportunity(opp_id):
    return get_db().execute(
        f"SELECT {OPP_COLS}, source_url, verified_at FROM opportunities WHERE id = ?", (opp_id,)
    ).fetchone()


def get_event(event_id):
    return get_db().execute(f"SELECT {EVENT_COLS} FROM events WHERE id = ?", (event_id,)).fetchone()


# --- başvuru takibi ------------------------------------------------------------

def get_application(user_id, opp_id):
    return get_db().execute(
        "SELECT id, opp_id, durum, notu, hatirlatma FROM applications WHERE user_id = ? AND opp_id = ?",
        (user_id, opp_id),
    ).fetchone()


def upsert_application(user_id, opp_id, durum, notu, hatirlatma):
    db = get_db()
    db.execute(
        "INSERT INTO applications (user_id, opp_id, durum, notu, hatirlatma) VALUES (?, ?, ?, ?, ?)"
        " ON CONFLICT (user_id, opp_id) DO UPDATE SET durum = excluded.durum, notu = excluded.notu,"
        " hatirlatma = excluded.hatirlatma, guncelleme = CURRENT_TIMESTAMP",
        (user_id, opp_id, durum, notu, hatirlatma),
    )
    db.commit()


def delete_application(user_id, opp_id):
    db = get_db()
    db.execute("DELETE FROM applications WHERE user_id = ? AND opp_id = ?", (user_id, opp_id))
    db.commit()


def list_applications(user_id):
    return get_db().execute(
        "SELECT a.opp_id, o.title, o.kategori, o.deadline, a.durum, a.notu, a.hatirlatma"
        " FROM applications a JOIN opportunities o ON o.id = a.opp_id"
        " WHERE a.user_id = ? ORDER BY o.deadline ASC, a.id ASC",
        (user_id,),
    ).fetchall()


# --- kaydedilenler (hesaba bağlı) ----------------------------------------------

def list_saved(user_id):
    return get_db().execute(
        "SELECT o.id, o.title, o.kategori, o.deadline, o.tags FROM saved_opportunities s"
        " JOIN opportunities o ON o.id = s.opp_id WHERE s.user_id = ? ORDER BY o.deadline ASC",
        (user_id,),
    ).fetchall()


def toggle_saved(user_id, opp_id):
    """Kayıtlıysa kaldırır (False), değilse ekler (True)."""
    db = get_db()
    cur = db.execute("DELETE FROM saved_opportunities WHERE user_id = ? AND opp_id = ?", (user_id, opp_id))
    saved = cur.rowcount == 0
    if saved:
        db.execute("INSERT INTO saved_opportunities (user_id, opp_id) VALUES (?, ?)", (user_id, opp_id))
    db.commit()
    return saved


def unsave(user_id, opp_id):
    db = get_db()
    db.execute("DELETE FROM saved_opportunities WHERE user_id = ? AND opp_id = ?", (user_id, opp_id))
    db.commit()


def merge_saved(user_id, opp_ids):
    """Tarayıcıdaki kayıtları hesaba ekler (var olmayan ilanlar yok sayılır)."""
    db = get_db()
    for oid in opp_ids:
        db.execute(
            "INSERT OR IGNORE INTO saved_opportunities (user_id, opp_id)"
            " SELECT ?, id FROM opportunities WHERE id = ?", (user_id, oid),
        )
    db.commit()


# --- Faz 2: ilan ekleme, topluluk gönderimleri, toplayıcılar ------------------

def add_opportunity(title, kategori, deadline, link, description="", tags="", kaynak_turu="", source_url="", min_gpa=None,
                    program_id=None):
    """İlan ekler. Aynı (başlık, son gün) veya aynı link zaten varsa eklemez ve mevcut id'yi (None, id) döner."""
    db = get_db()
    dup = db.execute(
        "SELECT id FROM opportunities WHERE (title = ? AND deadline = ?) OR (link != '' AND link = ?)",
        (title, deadline, link),
    ).fetchone()
    if dup:
        return None, dup["id"]
    cur = db.execute(
        "INSERT INTO opportunities (title, kategori, deadline, status, tags, description, link, source_url,"
        " verified_at, is_demo, kaynak_turu, min_gpa, program_id) VALUES (?, ?, ?, 'Açık', ?, ?, ?, ?, ?, 0, ?, ?, ?)",
        (title, kategori, deadline, tags, description, link, source_url or link, today_str(), kaynak_turu, min_gpa, program_id),
    )
    db.commit()
    return cur.lastrowid, None


def add_submission(user_id, title, kategori, deadline, link, description, tags, min_gpa=None):
    db = get_db()
    db.execute(
        "INSERT INTO submissions (user_id, title, kategori, deadline, link, description, tags, min_gpa)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (user_id, title, kategori, deadline, link, description, tags, min_gpa),
    )
    db.commit()


def count_pending_submissions(user_id):
    return get_db().execute(
        "SELECT COUNT(*) FROM submissions WHERE user_id = ? AND durum = 'bekliyor'", (user_id,)
    ).fetchone()[0]


def user_submissions(user_id):
    return get_db().execute(
        "SELECT id, title, deadline, durum, red_nedeni, opp_id FROM submissions WHERE user_id = ? ORDER BY id DESC",
        (user_id,),
    ).fetchall()


def pending_submissions():
    return get_db().execute(
        "SELECT s.id, s.title, s.kategori, s.deadline, s.link, s.description, s.tags, s.min_gpa, s.gorsel, s.olusturma, u.ad_soyad, u.email"
        " FROM submissions s JOIN users u ON u.id = s.user_id WHERE s.durum = 'bekliyor' ORDER BY s.id ASC"
    ).fetchall()


def get_submission(sub_id):
    return get_db().execute("SELECT * FROM submissions WHERE id = ?", (sub_id,)).fetchone()


def resolve_submission(sub_id, durum, red_nedeni="", opp_id=None):
    db = get_db()
    db.execute("UPDATE submissions SET durum = ?, red_nedeni = ?, opp_id = ? WHERE id = ?",
               (durum, red_nedeni, opp_id, sub_id))
    db.commit()


# --- Faz 1/3: parola sıfırlama, bülten, uygunluk ---------------------------------

def create_reset(user_id, token_hash, expires_at):
    db = get_db()
    db.execute("DELETE FROM password_resets WHERE user_id = ?", (user_id,))  # eski linkler geçersiz olur
    db.execute("INSERT INTO password_resets (user_id, token_hash, expires_at) VALUES (?, ?, ?)",
               (user_id, token_hash, expires_at))
    db.commit()


def get_reset(token_hash):
    return get_db().execute(
        "SELECT user_id, expires_at FROM password_resets WHERE token_hash = ?", (token_hash,)
    ).fetchone()


def set_password(user_id, sifre_hash):
    db = get_db()
    db.execute("UPDATE users SET sifre = ? WHERE id = ?", (sifre_hash, user_id))
    db.execute("DELETE FROM password_resets WHERE user_id = ?", (user_id,))
    db.commit()


def set_bulten(user_id, on):
    db = get_db()
    db.execute("UPDATE users SET bulten = ? WHERE id = ?", (1 if on else 0, user_id))
    db.commit()


def bulten_users():
    return get_db().execute("SELECT id, ad_soyad, email FROM users WHERE bulten = 1").fetchall()


def digest_items(user_id, today, within_days=7):
    """Bülten için: yaklaşan son günler (kaydedilen + takip edilen) ve tarihi gelen hatırlatmalar."""
    from datetime import date, timedelta
    db = get_db()
    until = (date.fromisoformat(today) + timedelta(days=within_days)).isoformat()
    deadlines = db.execute(
        "SELECT DISTINCT o.id, o.title, o.deadline FROM opportunities o WHERE o.deadline >= ? AND o.deadline <= ? AND o.status != 'Kaldırıldı' AND ("
        " o.id IN (SELECT opp_id FROM saved_opportunities WHERE user_id = ?) OR"
        " o.id IN (SELECT opp_id FROM applications WHERE user_id = ? AND durum IN ('ilgileniyorum','hazirlaniyorum')))"
        " ORDER BY o.deadline", (today, until, user_id, user_id),
    ).fetchall()
    reminders = db.execute(
        "SELECT o.id, o.title, a.hatirlatma FROM applications a JOIN opportunities o ON o.id = a.opp_id"
        " WHERE a.user_id = ? AND a.hatirlatma != '' AND a.hatirlatma <= ? AND a.durum IN ('ilgileniyorum','hazirlaniyorum')"
        " ORDER BY a.hatirlatma", (user_id, today),
    ).fetchall()
    return deadlines, reminders


# --- Faz 4: yorumlar -------------------------------------------------------------
REPORT_LIMIT = 3  # bu kadar farklı kişi şikayet ederse yorum otomatik gizlenir


def list_comments(opp_id, viewer_id=None):
    return get_db().execute(
        "SELECT c.id, c.body, c.olusturma, c.user_id, u.ad_soyad,"
        " EXISTS (SELECT 1 FROM comment_reports r WHERE r.comment_id = c.id AND r.user_id = ?) AS ben_sikayet"
        " FROM comments c JOIN users u ON u.id = c.user_id WHERE c.opp_id = ? AND c.gizli = 0 ORDER BY c.id DESC",
        (viewer_id or 0, opp_id),
    ).fetchall()


def add_comment(opp_id, user_id, body):
    db = get_db()
    db.execute("INSERT INTO comments (opp_id, user_id, body) VALUES (?, ?, ?)", (opp_id, user_id, body))
    db.commit()


def recent_comment_count(user_id, since_iso):
    return get_db().execute(
        "SELECT COUNT(*) FROM comments WHERE user_id = ? AND olusturma >= ?", (user_id, since_iso)
    ).fetchone()[0]


def get_comment(comment_id):
    return get_db().execute("SELECT id, opp_id, user_id, gizli FROM comments WHERE id = ?", (comment_id,)).fetchone()


def report_comment(comment_id, user_id):
    """Şikayet ekler; eşik aşılırsa yorumu gizler. -> gizlendi mi"""
    db = get_db()
    db.execute("INSERT OR IGNORE INTO comment_reports (comment_id, user_id) VALUES (?, ?)", (comment_id, user_id))
    n = db.execute("SELECT COUNT(*) FROM comment_reports WHERE comment_id = ?", (comment_id,)).fetchone()[0]
    hidden = n >= REPORT_LIMIT
    if hidden:
        db.execute("UPDATE comments SET gizli = 1 WHERE id = ?", (comment_id,))
    db.commit()
    return hidden


def set_comment_hidden(comment_id, hidden):
    db = get_db()
    db.execute("UPDATE comments SET gizli = ? WHERE id = ?", (1 if hidden else 0, comment_id))
    if not hidden:
        db.execute("DELETE FROM comment_reports WHERE comment_id = ?", (comment_id,))
    db.commit()


def delete_comment(comment_id):
    db = get_db()
    db.execute("DELETE FROM comments WHERE id = ?", (comment_id,))
    db.commit()


def moderation_queue():
    """Şikayet edilmiş veya gizlenmiş yorumlar (yönetici için)."""
    return get_db().execute(
        "SELECT c.id, c.opp_id, c.body, c.gizli, u.ad_soyad, o.title,"
        " (SELECT COUNT(*) FROM comment_reports r WHERE r.comment_id = c.id) AS sikayet"
        " FROM comments c JOIN users u ON u.id = c.user_id JOIN opportunities o ON o.id = c.opp_id"
        " WHERE c.gizli = 1 OR EXISTS (SELECT 1 FROM comment_reports r WHERE r.comment_id = c.id)"
        " ORDER BY c.id DESC"
    ).fetchall()


def add_event(title, category, date_str, location="", tags="", description="", link=""):
    """Etkinlik ekler; aynı (başlık, tarih) varsa eklemez. -> yeni id veya None"""
    db = get_db()
    if db.execute("SELECT 1 FROM events WHERE title = ? AND date = ?", (title, date_str)).fetchone():
        return None
    cur = db.execute(
        "INSERT INTO events (title, category, date, location, tags, description, link, is_demo) VALUES (?, ?, ?, ?, ?, ?, ?, 0)",
        (title, category, date_str, location, tags, description, link),
    )
    db.commit()
    return cur.lastrowid


def event_link_known(link):
    """Bu etkinlik linki yayında ya da kuyrukta mı? (toplayıcı aynı etkinliği ikinci kez önermesin)"""
    return get_db().execute("SELECT 1 FROM events WHERE link = ? UNION SELECT 1 FROM veri_kuyrugu WHERE link = ?",
                            (link, link)).fetchone() is not None


# --- Veri hattı: program kataloğu, takip, inceleme kuyruğu, bakım ------------------
REMOVED = "Kaldırıldı"  # status değeri: yönetici kaldırdı (link öldü, iptal edildi ...); listelerde görünmez


def list_programs():
    """Katalog + her programın şu an açık (son günü gelmemiş) dönemi varsa onun id/son günü."""
    return get_db().execute(
        "SELECT p.*, (SELECT o.id FROM opportunities o WHERE o.program_id = p.id AND o.deadline >= ? AND o.status != ?"
        "  ORDER BY o.deadline LIMIT 1) AS acik_id,"
        " (SELECT o.deadline FROM opportunities o WHERE o.program_id = p.id AND o.deadline >= ? AND o.status != ?"
        "  ORDER BY o.deadline LIMIT 1) AS acik_deadline,"
        " (SELECT MAX(o.deadline) FROM opportunities o WHERE o.program_id = p.id AND o.deadline < ?) AS son_donem"
        " FROM programs p ORDER BY p.ad",
        (today_str(), REMOVED, today_str(), REMOVED, today_str()),
    ).fetchall()


def get_program(program_id=None, slug=None):
    if slug is not None:
        return get_db().execute("SELECT * FROM programs WHERE slug = ?", (slug,)).fetchone()
    return get_db().execute("SELECT * FROM programs WHERE id = ?", (program_id,)).fetchone()


def watched_programs():
    return get_db().execute("SELECT * FROM programs WHERE izle_url != '' ORDER BY id").fetchall()


def update_program_check(program_id, sayfa_hash=None, degisti=False, hata=False):
    db = get_db()
    now = today_str()
    if hata:
        db.execute("UPDATE programs SET hata_sayisi = hata_sayisi + 1, son_kontrol = ? WHERE id = ?", (now, program_id))
    else:
        db.execute("UPDATE programs SET sayfa_hash = ?, hata_sayisi = 0, son_kontrol = ?"
                   + (", son_degisim = ?" if degisti else "") + " WHERE id = ?",
                   (sayfa_hash, now, now, program_id) if degisti else (sayfa_hash, now, program_id))
    db.commit()


def open_cycle_id(program_id, today=None):
    """Programın şu an açık (son günü gelmemiş, kaldırılmamış) dönem ilanının id'si; yoksa None."""
    row = get_db().execute(
        "SELECT id FROM opportunities WHERE program_id = ? AND deadline >= ? AND status != ? ORDER BY deadline LIMIT 1",
        (program_id, today or today_str(), REMOVED),
    ).fetchone()
    return row[0] if row else None


def is_following(user_id, program_id):
    return get_db().execute("SELECT 1 FROM program_takip WHERE user_id = ? AND program_id = ?",
                            (user_id, program_id)).fetchone() is not None


def followed_program_ids(user_id):
    return {r[0] for r in get_db().execute("SELECT program_id FROM program_takip WHERE user_id = ?", (user_id,))}


def toggle_follow(user_id, program_id):
    """Takip ediyorsa bırakır (False), etmiyorsa takibe alır (True)."""
    db = get_db()
    cur = db.execute("DELETE FROM program_takip WHERE user_id = ? AND program_id = ?", (user_id, program_id))
    on = cur.rowcount == 0
    if on:
        db.execute("INSERT INTO program_takip (user_id, program_id) VALUES (?, ?)", (user_id, program_id))
    db.commit()
    return on


def program_followers(program_id):
    return get_db().execute(
        "SELECT u.id, u.ad_soyad, u.email FROM program_takip t JOIN users u ON u.id = t.user_id WHERE t.program_id = ?",
        (program_id,),
    ).fetchall()


def queue_add(tur, anahtar, baslik="", link="", veri=None, opp_id=None, program_id=None):
    """Kuyruğa uyarı ekler. Aynı anahtar daha önce eklendiyse (işlenmiş ya da yok sayılmış olsa bile) eklemez.
    -> yeni kayıt id'si veya None"""
    import json
    db = get_db()
    cur = db.execute(
        "INSERT OR IGNORE INTO veri_kuyrugu (tur, anahtar, baslik, link, veri, opp_id, program_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (tur, anahtar, baslik[:300], link[:500], json.dumps(veri or {}, ensure_ascii=False), opp_id, program_id),
    )
    db.commit()
    return cur.lastrowid if cur.rowcount else None


def queue_pending(tur=None):
    sql = ("SELECT q.*, p.ad AS program_ad, p.resmi_url AS program_url, o.title AS opp_title, o.deadline AS opp_deadline,"
           " o.link AS opp_link FROM veri_kuyrugu q LEFT JOIN programs p ON p.id = q.program_id"
           " LEFT JOIN opportunities o ON o.id = q.opp_id WHERE q.durum = 'bekliyor'")
    args = ()
    if tur:
        sql, args = sql + " AND q.tur = ?", (tur,)
    return get_db().execute(sql + " ORDER BY q.id", args).fetchall()


def queue_counts():
    return {r[0]: r[1] for r in get_db().execute(
        "SELECT tur, COUNT(*) FROM veri_kuyrugu WHERE durum = 'bekliyor' GROUP BY tur")}


def queue_get(item_id):
    return get_db().execute("SELECT * FROM veri_kuyrugu WHERE id = ?", (item_id,)).fetchone()


def queue_resolve(item_id, durum):
    db = get_db()
    db.execute("UPDATE veri_kuyrugu SET durum = ? WHERE id = ?", (durum, item_id))
    db.commit()


def queue_set_neden(item_id, neden):
    """Yok sayılan adayın nedenini veri JSON'una yazar (toplayıcı doğruluğunu ölçmek için)."""
    import json
    db = get_db()
    row = db.execute("SELECT veri FROM veri_kuyrugu WHERE id = ?", (item_id,)).fetchone()
    if row is None:
        return
    try:
        v = json.loads(row["veri"] or "{}")
    except ValueError:
        v = {}
    v["red_nedeni"] = neden
    db.execute("UPDATE veri_kuyrugu SET veri = ? WHERE id = ?", (json.dumps(v, ensure_ascii=False), item_id))
    db.commit()


def queue_resolve_for_opp(opp_id, durum="islendi"):
    """Bir ilanla ilgili bekleyen tüm uyarıları kapatır (ilan kaldırıldı/güncellendi)."""
    db = get_db()
    db.execute("UPDATE veri_kuyrugu SET durum = ? WHERE opp_id = ? AND durum = 'bekliyor'", (durum, opp_id))
    db.commit()


def link_known(link):
    """Bu link zaten yayında mı ya da kuyrukta mı? (toplayıcı aynı adayı ikinci kez önermesin)"""
    db = get_db()
    return db.execute("SELECT 1 FROM opportunities WHERE link = ? UNION SELECT 1 FROM veri_kuyrugu WHERE link = ?",
                      (link, link)).fetchone() is not None


def checkable_opportunities(today=None):
    """Link kontrolü yapılacak ilanlar: gerçek, yayında, süresi geçmemiş, linki olan."""
    return get_db().execute(
        "SELECT id, title, link, deadline, link_hata FROM opportunities"
        " WHERE is_demo = 0 AND status != ? AND deadline >= ? AND link LIKE 'http%' ORDER BY id",
        (REMOVED, today or today_str()),
    ).fetchall()


def set_link_errors(opp_id, n):
    db = get_db()
    db.execute("UPDATE opportunities SET link_hata = ? WHERE id = ?", (n, opp_id))
    db.commit()


def stale_opportunities(before, today=None):
    """Son doğrulaması `before` tarihinden eski, hâlâ yayında olan gerçek ilanlar."""
    return get_db().execute(
        "SELECT id, title, link, deadline, verified_at FROM opportunities WHERE is_demo = 0 AND status != ?"
        " AND deadline >= ? AND (verified_at IS NULL OR verified_at < ?) ORDER BY deadline",
        (REMOVED, today or today_str(), before),
    ).fetchall()


def mark_verified(opp_id):
    db = get_db()
    db.execute("UPDATE opportunities SET verified_at = ?, link_hata = 0 WHERE id = ?", (today_str(), opp_id))
    db.commit()


def remove_opportunity(opp_id):
    """İlanı listelerden kaldırır ama silmez (takip eden kullanıcıların kaydı bozulmasın)."""
    db = get_db()
    db.execute("UPDATE opportunities SET status = ? WHERE id = ?", (REMOVED, opp_id))
    db.commit()


ADMIN_DURUMLAR = ("tumu", "aktif", "gecmis", "kaldirilmis", "demo", "dogrulanmamis")


def admin_opportunities(q="", durum="tumu", today=None, limit=300):
    """Yönetici ilan listesi: kaldırılanlar dahil, filtreli. -> (satırlar, toplam)"""
    today = today or today_str()
    where, args = [], []
    if q:
        like = f"%{q}%"
        where.append("(title LIKE ? OR kategori LIKE ? OR tags LIKE ? OR link LIKE ?)")
        args += [like, like, like, like]
    if durum == "aktif":
        where.append("deadline >= ? AND status != ?"); args += [today, REMOVED]
    elif durum == "gecmis":
        where.append("deadline < ? AND status != ?"); args += [today, REMOVED]
    elif durum == "kaldirilmis":
        where.append("status = ?"); args.append(REMOVED)
    elif durum == "demo":
        where.append("is_demo = 1")
    elif durum == "dogrulanmamis":
        where.append("is_demo = 0 AND kaynak_turu = '' AND status != ?"); args.append(REMOVED)
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    db = get_db()
    total = db.execute(f"SELECT COUNT(*) FROM opportunities{clause}", args).fetchone()[0]
    rows = db.execute(f"SELECT {OPP_COLS}, verified_at FROM opportunities{clause} ORDER BY deadline DESC, id DESC LIMIT ?",
                      (*args, limit)).fetchall()
    return rows, total


def update_opportunity(opp_id, title, kategori, deadline, link, description, tags, min_gpa, kaynak_turu, dogrulandi=False):
    """Yönetici düzenlemesi: tüm alanları yazar (boş açıklama/etiket ve min_gpa=None mümkün).
    Aynı (başlık, son gün) başka bir ilanda varsa ValueError."""
    db = get_db()
    dup = db.execute("SELECT id FROM opportunities WHERE title = ? AND deadline = ? AND id != ?", (title, deadline, opp_id)).fetchone()
    if dup:
        raise ValueError(f"Aynı başlık ve son gün başka bir ilanda var (#{dup['id']}).")
    sets = ("title = ?, kategori = ?, deadline = ?, link = ?, description = ?, tags = ?, min_gpa = ?, kaynak_turu = ?,"
            " link_hata = 0")
    args = [title, kategori, deadline, link, description, tags, min_gpa, kaynak_turu]
    if dogrulandi:
        sets += ", verified_at = ?, source_url = CASE WHEN source_url = '' THEN ? ELSE source_url END"
        args += [today_str(), link]
    db.execute(f"UPDATE opportunities SET {sets} WHERE id = ?", (*args, opp_id))
    db.commit()


def restore_opportunity(opp_id):
    """Kaldırılmış ilanı geri yayına alır."""
    db = get_db()
    db.execute("UPDATE opportunities SET status = 'Açık' WHERE id = ? AND status = ?", (opp_id, REMOVED))
    db.commit()


def update_opportunity_fields(opp_id, **fields):
    allowed = {"title", "deadline", "link", "description", "kategori", "tags"}
    fields = {k: v for k, v in fields.items() if k in allowed and v not in (None, "")}
    if not fields:
        return
    db = get_db()
    db.execute(f"UPDATE opportunities SET {', '.join(k + ' = ?' for k in fields)}, verified_at = ?, link_hata = 0 WHERE id = ?",
               (*fields.values(), today_str(), opp_id))
    db.commit()


# --- görseller -----------------------------------------------------------------

def set_opportunity_image(opp_id, name):
    """İlanın kapak görselini ayarlar ('' = kaldır). -> eski görselin adı (silinmesi için)"""
    db = get_db()
    row = db.execute("SELECT gorsel FROM opportunities WHERE id = ?", (opp_id,)).fetchone()
    db.execute("UPDATE opportunities SET gorsel = ? WHERE id = ?", (name, opp_id))
    db.commit()
    return row["gorsel"] if row else ""


def set_submission_image(sub_id, name):
    db = get_db()
    db.execute("UPDATE submissions SET gorsel = ? WHERE id = ?", (name, sub_id))
    db.commit()


# --- Öğrenci toplulukları ------------------------------------------------------------
POST_TURLERI = ("etkinlik", "proje", "duyuru")
COMMUNITY_COLS = ("c.id, c.slug, c.ad, c.universite, c.kategori, c.aciklama, c.kurucu_id, c.durum, c.red_nedeni, c.olusturma, c.is_demo,"
                  " (SELECT COUNT(*) FROM community_members m WHERE m.community_id = c.id) AS uye_sayisi")


def create_community(slug, ad, universite, kategori, aciklama, kurucu_id):
    """Topluluğu 'bekliyor' durumunda kurar, kurucuyu yönetici yapar. Aynı slug varsa None."""
    db = get_db()
    try:
        cur = db.execute("INSERT INTO communities (slug, ad, universite, kategori, aciklama, kurucu_id) VALUES (?, ?, ?, ?, ?, ?)",
                         (slug, ad, universite, kategori, aciklama, kurucu_id))
    except sqlite3.IntegrityError:
        return None
    db.execute("INSERT INTO community_members (community_id, user_id, rol) VALUES (?, ?, 'yonetici')", (cur.lastrowid, kurucu_id))
    db.commit()
    return cur.lastrowid


def community_name_taken(ad, universite):
    return get_db().execute("SELECT 1 FROM communities WHERE lower(ad) = lower(?) AND lower(universite) = lower(?)"
                            " AND durum != 'reddedildi'", (ad, universite)).fetchone() is not None


def get_community(slug=None, community_id=None):
    where, arg = ("c.slug = ?", slug) if slug is not None else ("c.id = ?", community_id)
    return get_db().execute(f"SELECT {COMMUNITY_COLS} FROM communities c WHERE {where}", (arg,)).fetchone()


def list_communities(durum="onaylandi"):
    return get_db().execute(
        f"SELECT {COMMUNITY_COLS}, (SELECT COUNT(*) FROM community_posts p WHERE p.community_id = c.id AND p.gizli = 0) AS gonderi_sayisi"
        " FROM communities c WHERE c.durum = ? ORDER BY uye_sayisi DESC, c.ad", (durum,)).fetchall()


def user_communities(user_id):
    return get_db().execute(
        f"SELECT {COMMUNITY_COLS}, m.rol FROM communities c JOIN community_members m ON m.community_id = c.id"
        " WHERE m.user_id = ? ORDER BY c.ad", (user_id,)).fetchall()


def count_pending_communities(user_id):
    return get_db().execute("SELECT COUNT(*) FROM communities WHERE kurucu_id = ? AND durum = 'bekliyor'",
                            (user_id,)).fetchone()[0]


def resolve_community(community_id, durum, red_nedeni=""):
    db = get_db()
    db.execute("UPDATE communities SET durum = ?, red_nedeni = ? WHERE id = ?", (durum, red_nedeni, community_id))
    db.commit()


def member_role(community_id, user_id):
    if not user_id:
        return None
    row = get_db().execute("SELECT rol FROM community_members WHERE community_id = ? AND user_id = ?",
                           (community_id, user_id)).fetchone()
    return row["rol"] if row else None


def join_community(community_id, user_id):
    db = get_db()
    db.execute("INSERT OR IGNORE INTO community_members (community_id, user_id) VALUES (?, ?)", (community_id, user_id))
    db.commit()


def leave_community(community_id, user_id):
    db = get_db()
    db.execute("DELETE FROM community_members WHERE community_id = ? AND user_id = ?", (community_id, user_id))
    db.commit()


def community_members(community_id):
    return get_db().execute(
        "SELECT m.user_id, m.rol, u.ad_soyad, u.bolum FROM community_members m JOIN users u ON u.id = m.user_id"
        " WHERE m.community_id = ? ORDER BY m.rol DESC, u.ad_soyad", (community_id,)).fetchall()


def set_member_role(community_id, user_id, rol):
    db = get_db()
    db.execute("UPDATE community_members SET rol = ? WHERE community_id = ? AND user_id = ?", (rol, community_id, user_id))
    db.commit()


def count_admins(community_id):
    return get_db().execute("SELECT COUNT(*) FROM community_members WHERE community_id = ? AND rol = 'yonetici'",
                            (community_id,)).fetchone()[0]


POST_COLS = ("p.id, p.community_id, p.user_id, p.tur, p.baslik, p.icerik, p.tarih, p.yer, p.link, p.gorsel, p.gizli, p.olusturma,"
             " c.slug AS c_slug, c.ad AS c_ad, c.universite AS c_universite, c.is_demo AS c_demo,"
             " (SELECT ad_soyad FROM users u WHERE u.id = p.user_id) AS yazar,"
             " (SELECT COUNT(*) FROM post_comments k WHERE k.post_id = p.id AND k.gizli = 0) AS yorum_sayisi,"
             " (SELECT COUNT(*) FROM post_interest i WHERE i.post_id = p.id) AS ilgi_sayisi")


def add_post(community_id, user_id, tur, baslik, icerik, tarih, yer, link, gorsel=""):
    db = get_db()
    cur = db.execute("INSERT INTO community_posts (community_id, user_id, tur, baslik, icerik, tarih, yer, link, gorsel)"
                     " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (community_id, user_id, tur, baslik, icerik, tarih, yer, link, gorsel))
    db.commit()
    return cur.lastrowid


def get_post(post_id):
    return get_db().execute(f"SELECT {POST_COLS} FROM community_posts p JOIN communities c ON c.id = p.community_id"
                            " WHERE p.id = ?", (post_id,)).fetchone()


def community_posts(community_id, tur=None):
    sql = (f"SELECT {POST_COLS} FROM community_posts p JOIN communities c ON c.id = p.community_id"
           " WHERE p.community_id = ? AND p.gizli = 0")
    args = [community_id]
    if tur:
        sql += " AND p.tur = ?"
        args.append(tur)
    return get_db().execute(sql + " ORDER BY p.id DESC", args).fetchall()


def campus_feed(tur=None, universite=None, today=None, limit=30):
    """Onaylı toplulukların görünür gönderileri. Etkinlik/projelerde tarihi geçenler çıkar; en yeni önce."""
    sql = (f"SELECT {POST_COLS} FROM community_posts p JOIN communities c ON c.id = p.community_id"
           " WHERE c.durum = 'onaylandi' AND p.gizli = 0 AND (p.tarih = '' OR p.tarih >= ?)")
    args = [today or today_str()]
    if tur:
        sql += " AND p.tur = ?"
        args.append(tur)
    if universite:
        sql += " AND lower(c.universite) = lower(?)"
        args.append(universite)
    return get_db().execute(sql + " ORDER BY p.id DESC LIMIT ?", args + [limit]).fetchall()


def recent_post_count(user_id, since_iso):
    return get_db().execute("SELECT COUNT(*) FROM community_posts WHERE user_id = ? AND olusturma >= ?",
                            (user_id, since_iso)).fetchone()[0]


def delete_post(post_id):
    db = get_db()
    row = db.execute("SELECT gorsel FROM community_posts WHERE id = ?", (post_id,)).fetchone()
    db.execute("DELETE FROM community_posts WHERE id = ?", (post_id,))
    db.execute("DELETE FROM post_reports WHERE hedef = 'gonderi' AND hedef_id = ?", (post_id,))
    db.commit()
    return row["gorsel"] if row else ""


def toggle_interest(post_id, user_id):
    db = get_db()
    cur = db.execute("DELETE FROM post_interest WHERE post_id = ? AND user_id = ?", (post_id, user_id))
    on = cur.rowcount == 0
    if on:
        db.execute("INSERT INTO post_interest (post_id, user_id) VALUES (?, ?)", (post_id, user_id))
    db.commit()
    return on


def has_interest(post_id, user_id):
    return bool(user_id) and get_db().execute("SELECT 1 FROM post_interest WHERE post_id = ? AND user_id = ?",
                                              (post_id, user_id)).fetchone() is not None


def post_comments(post_id, viewer_id=None):
    return get_db().execute(
        "SELECT k.id, k.body, k.olusturma, k.user_id, u.ad_soyad, u.universite,"
        " EXISTS (SELECT 1 FROM post_reports r WHERE r.hedef = 'yorum' AND r.hedef_id = k.id AND r.user_id = ?) AS ben_sikayet"
        " FROM post_comments k JOIN users u ON u.id = k.user_id WHERE k.post_id = ? AND k.gizli = 0 ORDER BY k.id",
        (viewer_id or 0, post_id)).fetchall()


def add_post_comment(post_id, user_id, body):
    db = get_db()
    db.execute("INSERT INTO post_comments (post_id, user_id, body) VALUES (?, ?, ?)", (post_id, user_id, body))
    db.commit()


def recent_post_comment_count(user_id, since_iso):
    return get_db().execute("SELECT COUNT(*) FROM post_comments WHERE user_id = ? AND olusturma >= ?",
                            (user_id, since_iso)).fetchone()[0]


def get_post_comment(comment_id):
    return get_db().execute("SELECT id, post_id, user_id, gizli FROM post_comments WHERE id = ?", (comment_id,)).fetchone()


def delete_post_comment(comment_id):
    db = get_db()
    db.execute("DELETE FROM post_comments WHERE id = ?", (comment_id,))
    db.execute("DELETE FROM post_reports WHERE hedef = 'yorum' AND hedef_id = ?", (comment_id,))
    db.commit()


def report_campus(hedef, hedef_id, user_id):
    """Gönderi ya da yorum şikayeti; REPORT_LIMIT farklı kişiye ulaşınca gizlenir. -> gizlendi mi"""
    table = {"gonderi": "community_posts", "yorum": "post_comments"}[hedef]
    db = get_db()
    db.execute("INSERT OR IGNORE INTO post_reports (hedef, hedef_id, user_id) VALUES (?, ?, ?)", (hedef, hedef_id, user_id))
    n = db.execute("SELECT COUNT(*) FROM post_reports WHERE hedef = ? AND hedef_id = ?", (hedef, hedef_id)).fetchone()[0]
    hidden = n >= REPORT_LIMIT
    if hidden:
        db.execute(f"UPDATE {table} SET gizli = 1 WHERE id = ?", (hedef_id,))
    db.commit()
    return hidden


def set_campus_hidden(hedef, hedef_id, hidden):
    table = {"gonderi": "community_posts", "yorum": "post_comments"}[hedef]
    db = get_db()
    db.execute(f"UPDATE {table} SET gizli = ? WHERE id = ?", (1 if hidden else 0, hedef_id))
    if not hidden:
        db.execute("DELETE FROM post_reports WHERE hedef = ? AND hedef_id = ?", (hedef, hedef_id))
    db.commit()


def campus_moderation_queue():
    """Şikayet edilmiş ya da gizlenmiş topluluk gönderileri ve yorumları (yönetici)."""
    db = get_db()
    posts = db.execute(
        "SELECT 'gonderi' AS hedef, p.id, p.id AS post_id, p.baslik AS metin, p.gizli, c.ad AS c_ad,"
        " (SELECT COUNT(*) FROM post_reports r WHERE r.hedef = 'gonderi' AND r.hedef_id = p.id) AS sikayet"
        " FROM community_posts p JOIN communities c ON c.id = p.community_id"
        " WHERE p.gizli = 1 OR EXISTS (SELECT 1 FROM post_reports r WHERE r.hedef = 'gonderi' AND r.hedef_id = p.id)").fetchall()
    comments = db.execute(
        "SELECT 'yorum' AS hedef, k.id, k.post_id, k.body AS metin, k.gizli, c.ad AS c_ad,"
        " (SELECT COUNT(*) FROM post_reports r WHERE r.hedef = 'yorum' AND r.hedef_id = k.id) AS sikayet"
        " FROM post_comments k JOIN community_posts p ON p.id = k.post_id JOIN communities c ON c.id = p.community_id"
        " WHERE k.gizli = 1 OR EXISTS (SELECT 1 FROM post_reports r WHERE r.hedef = 'yorum' AND r.hedef_id = k.id)").fetchall()
    return list(posts) + list(comments)


def campus_universities():
    return [r[0] for r in get_db().execute(
        "SELECT DISTINCT universite FROM communities WHERE durum = 'onaylandi' ORDER BY universite")]


# --- yapay zekâ asistanı kullanım sayacı ------------------------------------------------

def ai_usage(anahtar, gun=None):
    row = get_db().execute("SELECT sayi FROM asistan_kullanim WHERE anahtar = ? AND gun = ?",
                           (anahtar, gun or today_str())).fetchone()
    return row["sayi"] if row else 0


def ai_usage_add(anahtarlar, gun=None):
    db = get_db()
    gun = gun or today_str()
    for a in anahtarlar:
        db.execute("INSERT INTO asistan_kullanim (anahtar, gun, sayi) VALUES (?, ?, 1)"
                   " ON CONFLICT (anahtar, gun) DO UPDATE SET sayi = sayi + 1", (a, gun))
    db.execute("DELETE FROM asistan_kullanim WHERE gun < date(?, '-7 day')", (gun,))  # eski sayaçlar
    db.commit()
