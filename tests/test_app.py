"""Çalıştırmak için (proje klasöründe):  python -m unittest discover -s tests -v"""

import os as _os, tempfile as _tf
_os.environ.setdefault("TOPLAMA_GUNLUGU", _os.path.join(_tf.mkdtemp(), "test_gunlugu.csv"))  # testler gerçek günlüğü kirletmesin
import json
import re
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import os  # noqa: E402
os.environ["GEMINI_API_KEY"] = ""
os.environ["GROQ_API_KEY"] = ""  # gerçek .env anahtarı testlere karışmasın (ağ çağrısı yapılmaz)

from app import create_app  # noqa: E402
from app import repository as repo  # noqa: E402
from app.services import matcher, notifier  # noqa: E402
from app.textutil import fold, tokens  # noqa: E402


def kaydir_demo_tarihleri(app):
    """Örnek ilanların tarihleri sabit (2026 güzü). Testler takvime bağlı kalmasın diye en geç son günü bugünden 60 gün
    sonraya, diğerlerini aynı aralıkla kaydırır: her zaman hem açık hem süresi geçmiş ilan olur."""
    with app.app_context():
        from app.db import get_db
        db = get_db()
        son = db.execute("SELECT MAX(deadline) FROM opportunities WHERE is_demo = 1").fetchone()[0]
        if son:
            fark = (date.today() + timedelta(days=60) - date.fromisoformat(son)).days
            db.execute("UPDATE opportunities SET deadline = date(deadline, ? || ' days') WHERE is_demo = 1", (f"{fark:+d}",))
            db.commit()


def make_app(seed=True):
    from cryptography.fernet import Fernet
    tmp = tempfile.mkdtemp()
    app = create_app({
        "DOC_KEY": Fernet.generate_key().decode(),
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE_PATH": str(Path(tmp) / "test.db"),
        "SEED_DEMO": seed,
    })
    if seed:
        kaydir_demo_tarihleri(app)
    return app


def csrf_from(html):
    return re.search(r'name="_csrf" value="([^"]+)"', html).group(1)


class TextTests(unittest.TestCase):
    def test_turkish_fold(self):
        self.assertEqual(fold("İktisat"), fold("iktisat"))
        self.assertEqual(fold("TÜBİTAK"), fold("tübitak"))
        self.assertEqual(fold("Işık"), fold("isik"))
        self.assertEqual(tokens("Hukuk, Tıp  python"), ["hukuk", "tip", "python"])


class ServiceTests(unittest.TestCase):
    def test_days_left_and_urgent(self):
        today = date(2026, 11, 27)
        self.assertEqual(notifier.days_left("2026-12-02", today), 5)
        self.assertIsNone(notifier.days_left("bozuk", today))
        rows = [{"deadline": "2026-11-20"}, {"deadline": "2026-11-29"}, {"deadline": "2027-03-01"}]
        self.assertEqual([r["deadline"] for r in notifier.urgent(rows, 15, today)], ["2026-11-29"])

    def test_match_ranks_by_hits(self):
        rows = [
            {"title": "A", "kategori": "", "tags": "Hukuk", "description": "", "deadline": "2026-12-02"},
            {"title": "B", "kategori": "", "tags": "Hukuk, Tıp", "description": "", "deadline": "2026-12-05"},
            {"title": "C", "kategori": "", "tags": "Mimarlık", "description": "", "deadline": "2026-12-01"},
        ]
        self.assertEqual([r["title"] for r in matcher.match(rows, "hukuk tıp")], ["B", "A"])

    def test_turkish_search_finds_capital_dotted_i(self):
        # Eski kodda 'iktisat' araması 'İktisat' içeren ilanı bulamıyordu.
        rows = [{"title": "İktisat Fakültesi Bursu", "kategori": "", "tags": "", "description": "", "deadline": "2026-12-01"}]
        self.assertEqual(len(matcher.match(rows, "iktisat")), 1)
        self.assertEqual(len(matcher.match(rows, "IKTISAT")), 1)


class PublicRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = make_app().test_client()

    def test_pages_load(self):
        for path in ("/", "/tum-firsatlar", "/stajlar", "/burslar", "/yarismalar", "/gonulluluk",
                     "/gecmis", "/etkinlikler", "/etkinlikler?gecmis=1", "/kaydedilenler",
                     "/login", "/register"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_404(self):
        self.assertEqual(self.client.get("/yok").status_code, 404)

    def test_expired_hidden_from_active_lists(self):
        today = date.today().isoformat()
        from app import repository as repo
        with self.client.application.app_context():
            active = repo.active_opportunities()
            past = repo.past_opportunities()
            self.assertTrue(all(o["deadline"] >= today for o in active))
            self.assertTrue(all(o["deadline"] < today for o in past))
            self.assertEqual(len(active) + len(past), 100)
            self.assertEqual(repo.count_active(), len(active))

    def test_active_count_not_hardcoded(self):
        html = self.client.get("/").get_data(as_text=True)
        self.assertNotIn("100+ Aktif", html)
        self.assertIn("aktif fırsat", html.lower())

    def test_demo_notice_shown(self):
        self.assertIn("Örnek veri", self.client.get("/").get_data(as_text=True))

    def test_search_query_is_escaped(self):
        r = self.client.get("/?user_tags=<script>alert(1)</script>")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("<script>alert(1)</script>", r.get_data(as_text=True))

    def test_past_events_page(self):
        # örnek etkinlik tarihleri ileri alınır; gerçek bir geçmiş etkinlik "geçmiş" sekmesinde görünür
        with self.client.application.app_context():
            from app import repository as repo
            repo.get_db().execute("INSERT INTO events (title, category, date) VALUES ('Geçmiş Gerçek Zirve', 'Zirve', '2020-05-01')")
            repo.get_db().commit()
        up = self.client.get("/etkinlikler").get_data(as_text=True)
        past = self.client.get("/etkinlikler?gecmis=1").get_data(as_text=True)
        self.assertIn("/etkinlik/", up)
        self.assertNotIn("Geçmiş Gerçek Zirve", up)
        self.assertIn("Geçmiş Gerçek Zirve", past)


class SeedTests(unittest.TestCase):
    def test_no_seed_when_disabled(self):
        client = make_app(seed=False).test_client()
        html = client.get("/").get_data(as_text=True)
        self.assertNotIn("Örnek veri", html)

    def test_seed_is_idempotent(self):
        app = make_app()
        from app import db
        db.init_db(app)  # ikinci kez çalıştır: kayıt çoğalmamalı
        from app import repository as repo
        with app.app_context():
            total = len(repo.active_opportunities()) + len(repo.past_opportunities())
        self.assertEqual(total, 100)


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.client = make_app().test_client()

    def _token(self, path):
        return csrf_from(self.client.get(path).get_data(as_text=True))

    def test_post_without_csrf_rejected(self):
        self.assertEqual(self.client.post("/login", data={"email": "a@b.co", "sifre": "x"}).status_code, 400)
        self.assertEqual(self.client.post("/logout").status_code, 400)

    def test_register_login_logout(self):
        tok = self._token("/register")
        data = {"_csrf": tok, "ad_soyad": "Ayşe Yılmaz", "email": "Ayse@Example.com",
                "sifre": "supergizli1", "universite": "ODTÜ", "bolum": "Hukuk", "sinif": "3", "gpa": "3,25"}
        r = self.client.post("/register", data=data)
        self.assertEqual(r.status_code, 302)

        # aynı e-posta tekrar
        tok = self._token("/register")
        r = self.client.post("/register", data={**data, "_csrf": tok})
        self.assertIn("zaten bir hesap", r.get_data(as_text=True))

        tok = self._token("/login")
        bad = self.client.post("/login", data={"_csrf": tok, "email": "ayse@example.com", "sifre": "yanlis"})
        self.assertIn("hatalı", bad.get_data(as_text=True))

        tok = self._token("/login")
        ok = self.client.post("/login", data={"_csrf": tok, "email": "ayse@example.com", "sifre": "supergizli1"})
        self.assertEqual(ok.status_code, 302)
        home = self.client.get("/").get_data(as_text=True)
        self.assertIn("Ayşe", home)
        self.assertIn("Çıkış", home)

        tok = csrf_from(home)
        self.assertEqual(self.client.post("/logout", data={"_csrf": tok}).status_code, 302)
        self.assertNotIn("Merhaba, Ayşe", self.client.get("/").get_data(as_text=True))

    def test_password_not_stored_plain_and_no_tc(self):
        tok = self._token("/register")
        self.client.post("/register", data={"_csrf": tok, "ad_soyad": "Can", "email": "can@x.co",
                                            "sifre": "uzunsifre123", "tc_kimlik": "12345678901"})
        from app import repository as repo
        with self.client.application.app_context():
            user = repo.get_user_by_email("can@x.co")
            self.assertNotEqual(user["sifre"], "uzunsifre123")
            self.assertNotIn("tc_kimlik", user.keys())

    def test_validation(self):
        tok = self._token("/register")
        short = self.client.post("/register", data={"_csrf": tok, "ad_soyad": "A", "email": "a@b.co", "sifre": "kisa"})
        self.assertIn("en az 8", short.get_data(as_text=True))
        tok = self._token("/register")
        badmail = self.client.post("/register", data={"_csrf": tok, "ad_soyad": "A", "email": "yok", "sifre": "uzunsifre123"})
        self.assertIn("Geçerli bir e-posta", badmail.get_data(as_text=True))
        tok = self._token("/register")
        badgpa = self.client.post("/register", data={"_csrf": tok, "ad_soyad": "A", "email": "a@b.co", "sifre": "uzunsifre123", "gpa": "7"})
        self.assertIn("0 ile 4", badgpa.get_data(as_text=True))


PDF = b"%PDF-1.4 test"


class DetailAndProfileTests(unittest.TestCase):
    def setUp(self):
        self.app = make_app()
        self.c = self.app.test_client()

    def register_login(self, c, email="a@b.com"):
        html = c.get("/register").get_data(as_text=True)
        c.post("/register", data={"_csrf": csrf_from(html), "ad_soyad": "Ali Veli", "email": email,
                                  "sifre": "parola1234", "universite": "ODTÜ", "bolum": "Bilgisayar", "sinif": "2"})
        html = c.get("/login").get_data(as_text=True)
        c.post("/login", data={"_csrf": csrf_from(html), "email": email, "sifre": "parola1234"})

    def token(self, c):
        return csrf_from(c.get("/profil").get_data(as_text=True))

    def upload(self, c, name="cv.pdf", data=PDF, tur="cv"):
        import io
        return c.post("/profil/belge", data={"_csrf": self.token(c), "tur": tur, "dosya": (io.BytesIO(data), name)},
                      content_type="multipart/form-data")

    def test_detail_pages(self):
        for url in ("/ilan/1", "/etkinlik/1", "/rehber", "/rehber/cv-hazirlama", "/sss", "/sss/staj-sigortasi"):
            self.assertEqual(self.c.get(url).status_code, 200, url)
        for url in ("/ilan/99999", "/etkinlik/99999", "/rehber/yok", "/sss/yok"):
            self.assertEqual(self.c.get(url).status_code, 404, url)

    def test_date_format_dd_mm_yyyy(self):
        html = self.c.get("/ilan/1").get_data(as_text=True)
        self.assertRegex(html, r"\d{2}\.\d{2}\.\d{4}")
        self.assertNotRegex(html, r"Son başvuru tarihi: <strong>\d{4}-")

    def test_register_has_no_tc_note(self):
        html = self.c.get("/register").get_data(as_text=True)
        self.assertNotIn("TC", html)

    def test_profile_requires_login(self):
        r = self.c.get("/profil")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login", r.headers["Location"])

    def test_upload_flow(self):
        self.register_login(self.c)
        self.assertIn("Profilim", self.c.get("/").get_data(as_text=True))
        self.assertEqual(self.upload(self.c, "belge.pdf", PDF, "ogrenci_belgesi").status_code, 302)
        page = self.c.get("/profil").get_data(as_text=True)
        self.assertIn("belge.pdf", page)
        # ilan sayfasında hazırlık listesinde "Profilinde var"
        self.assertIn("Profilinde var", self.c.get("/ilan/1").get_data(as_text=True))
        self.assertEqual(self.c.get("/profil/belge/1").data, PDF)
        self.c.post("/profil/belge/1/sil", data={"_csrf": self.token(self.c)})
        self.assertEqual(self.c.get("/profil/belge/1").status_code, 404)

    def test_upload_rejections(self):
        self.register_login(self.c)
        self.upload(self.c, "x.exe", b"MZ")
        self.upload(self.c, "fake.pdf", b"not a pdf")
        self.upload(self.c, "big.pdf", PDF + b"0" * (5 * 1024 * 1024))
        self.upload(self.c, "cv.pdf", PDF, tur="bilinmeyen")
        self.assertNotIn("x.exe", self.c.get("/profil").get_data(as_text=True))
        with self.app.app_context():
            from app import repository as repo
            self.assertEqual(repo.count_documents(1), 0)

    def test_cross_user_download_blocked(self):
        self.register_login(self.c)
        self.upload(self.c)
        other = self.app.test_client()
        self.register_login(other, "c@d.com")
        self.assertEqual(other.get("/profil/belge/1").status_code, 404)
        self.assertEqual(other.post("/profil/belge/1/sil", data={"_csrf": self.token(other)}).status_code, 404)

    def test_profile_update_and_account_delete(self):
        self.register_login(self.c)
        self.c.post("/profil/guncelle", data={"_csrf": self.token(self.c), "ad_soyad": "Yeni Ad",
                    "universite": "İTÜ", "bolum": "Elektrik", "sinif": "3", "gpa": "3.5"})
        self.assertIn("Yeni Ad", self.c.get("/profil").get_data(as_text=True))
        self.upload(self.c)
        self.c.post("/profil/hesap-sil", data={"_csrf": self.token(self.c), "sifre": "yanlis"})
        self.assertEqual(self.c.get("/profil").status_code, 200)
        self.c.post("/profil/hesap-sil", data={"_csrf": self.token(self.c), "sifre": "parola1234"})
        self.assertEqual(self.c.get("/profil").status_code, 302)


class TrackingTests(DetailAndProfileTests):
    """Faz 1: başvuru takibi, hesaba bağlı kaydedilenler, giriş hız sınırı."""

    def tok(self, c):
        return csrf_from(c.get("/basvurularim").get_data(as_text=True)) if False else self.token(c)

    def test_tracking_requires_login(self):
        self.assertEqual(self.c.get("/basvurularim").status_code, 302)
        self.assertEqual(self.c.post("/api/kaydet/1", headers={"X-CSRF-Token": "x"}).status_code, 400)

    def test_tracking_flow(self):
        self.register_login(self.c)
        t = self.token(self.c)
        self.c.post("/takip/1", data={"_csrf": t, "durum": "hazirlaniyorum", "notu": "CV hazır", "hatirlatma": "2026-11-01"})
        page = self.c.get("/basvurularim").get_data(as_text=True)
        self.assertIn("CV hazır", page)
        self.assertIn("Hatırlatmalar", page)  # geçmiş tarihli hatırlatma görünür
        self.c.post("/takip/1", data={"_csrf": t, "durum": "bozuk"})
        self.assertIn("CV hazır", self.c.get("/basvurularim").get_data(as_text=True))
        self.assertEqual(self.c.post("/takip/99999", data={"_csrf": t, "durum": "basvurdum"}).status_code, 404)
        self.c.post("/takip/1/sil", data={"_csrf": t})
        self.assertNotIn("CV hazır", self.c.get("/basvurularim").get_data(as_text=True))

    def test_tracking_is_per_user(self):
        self.register_login(self.c)
        self.c.post("/takip/1", data={"_csrf": self.token(self.c), "durum": "basvurdum", "notu": "gizli not"})
        other = self.app.test_client()
        self.register_login(other, "z@z.com")
        self.assertNotIn("gizli not", other.get("/basvurularim").get_data(as_text=True))

    def test_saved_sync(self):
        self.register_login(self.c)
        h = {"X-CSRF-Token": self.token(self.c)}
        self.assertTrue(self.c.post("/api/kaydet/2", headers=h).get_json()["saved"])
        r = self.c.post("/api/kaydedilenler/senkron", json={"ids": [3, "x", 99999]}, headers=h).get_json()
        self.assertEqual(sorted(i["id"] for i in r["items"]), [2, 3])
        self.assertFalse(self.c.post("/api/kaydet/2", headers=h).get_json()["saved"])

    def test_unsave_is_permanent(self):
        self.register_login(self.c)
        h = {"X-CSRF-Token": self.token(self.c)}
        self.c.post("/api/kaydet/2", headers=h)
        for _ in range(2):  # tekrar çağrılsa da geri eklemez
            self.assertFalse(self.c.post("/api/kaydet/2/kaldir", headers=h).get_json()["saved"])
        r = self.c.post("/api/kaydedilenler/senkron", json={"ids": []}, headers=h).get_json()
        self.assertEqual(r["items"], [])

    def test_saved_page_separates_expired(self):
        page = self.c.get("/kaydedilenler").get_data(as_text=True)
        self.assertIn("Süresi dolanlar", page)
        self.assertIn("Süresi doldu", page)

    def test_login_rate_limit(self):
        c = self.app.test_client()
        html = c.get("/login").get_data(as_text=True)
        codes = [c.post("/login", data={"_csrf": csrf_from(html), "email": "x@y.com", "sifre": "yanlis"}).status_code
                 for _ in range(7)]
        self.assertEqual(codes[:5], [200] * 5)
        self.assertEqual(codes[5], 429)


class Faz2Tests(unittest.TestCase):
    """Faz 2: güvenilirlik rozeti, topluluk gönderimi + yönetici onayı, toplayıcılar."""
    register_login = DetailAndProfileTests.register_login
    token = DetailAndProfileTests.token

    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.app = create_app({"TESTING": True, "SECRET_KEY": "t", "DATABASE_PATH": str(Path(tmp) / "t.db"),
                               "SEED_DEMO": True, "ADMIN_EMAILS": ["admin@x.com"]})
        self.c = self.app.test_client()
        self.future = (date.today() + timedelta(days=30)).isoformat()

    def payload(self, c, **kw):
        d = {"_csrf": self.token(c), "title": "Örnek Burs Programı 2027", "tur": "Burs", "alan": "Hukuk",
             "deadline": self.future, "link": "https://ornek.org/burs", "description": "Hukuk öğrencileri için burs programı açıklaması.",
             "tags": "Hukuk"}
        d.update(kw)
        return d

    def test_trust_levels(self):
        from app.services import trust
        base = {"is_demo": 0, "source_url": "https://a.org", "link": "https://a.org", "verified_at": date.today().isoformat(), "kaynak_turu": "resmi"}
        class R(dict):
            pass
        self.assertEqual(trust.level(R(base, is_demo=1))[0], "demo")
        self.assertEqual(trust.level(R(base))[1], "Resmî kaynak doğrulandı")
        old = (date.today() - timedelta(days=100)).isoformat()
        self.assertIn("eski", trust.level(R(base, verified_at=old))[1])
        self.assertEqual(trust.level(R(base, kaynak_turu="topluluk"))[0], "topluluk")
        self.assertEqual(trust.level(R(base, kaynak_turu=""))[0], "dogrulanmadi")

    def test_submission_requires_login_and_validates(self):
        self.assertEqual(self.c.get("/ilan-gonder").status_code, 302)
        self.register_login(self.c, "u@x.com")
        r = self.c.post("/ilan-gonder", data=self.payload(self.c, link="javascript:alert(1)"))
        self.assertEqual(r.status_code, 400)
        r = self.c.post("/ilan-gonder", data=self.payload(self.c, deadline="2020-01-01"))
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.c.post("/ilan-gonder", data=self.payload(self.c)).status_code, 302)
        self.assertIn("İnceleniyor", self.c.get("/ilan-gonder").get_data(as_text=True))

    def test_pending_limit(self):
        self.register_login(self.c, "u@x.com")
        for i in range(6):
            self.c.post("/ilan-gonder", data=self.payload(self.c, title=f"Örnek Burs Programı {i}"))
        with self.app.app_context():
            self.assertEqual(repo_count(), 5)

    def test_admin_flow(self):
        user = self.app.test_client()
        self.register_login(user, "u@x.com")
        user.post("/ilan-gonder", data=self.payload(user))
        self.assertEqual(user.get("/yonetim").status_code, 404)  # yönetici değil
        self.assertEqual(user.post("/yonetim/1/onayla", data={"_csrf": self.token(user)}).status_code, 404)
        admin = self.app.test_client()
        self.register_login(admin, "admin@x.com")
        self.assertIn("Örnek Burs Programı 2027", admin.get("/yonetim").get_data(as_text=True))
        admin.post("/yonetim/1/onayla", data={"_csrf": self.token(admin)})
        with self.app.app_context():
            from app import repository as repo
            opp = repo.get_db().execute("SELECT id, kaynak_turu, is_demo FROM opportunities WHERE title = ?", ("Örnek Burs Programı 2027",)).fetchone()
        self.assertEqual((opp["kaynak_turu"], opp["is_demo"]), ("topluluk", 0))
        self.assertIn("Topluluk onaylı", admin.get(f"/ilan/{opp['id']}").get_data(as_text=True))
        # aynı gönderim ikinci kez onaylanamaz
        self.assertEqual(admin.post("/yonetim/1/onayla", data={"_csrf": self.token(admin)}).status_code, 404)

    def test_admin_reject_and_duplicate(self):
        user = self.app.test_client()
        self.register_login(user, "u@x.com")
        user.post("/ilan-gonder", data=self.payload(user))
        user.post("/ilan-gonder", data=self.payload(user, title="Başka Başlık Burs Programı"))
        admin = self.app.test_client()
        self.register_login(admin, "admin@x.com")
        admin.post("/yonetim/1/reddet", data={"_csrf": self.token(admin), "neden": "Link çalışmıyor"})
        self.assertIn("Link çalışmıyor", user.get("/ilan-gonder").get_data(as_text=True))
        admin.post("/yonetim/2/onayla", data={"_csrf": self.token(admin)})  # aynı link zaten yok -> eklenir
        with self.app.app_context():
            from app import repository as repo
            self.assertEqual(repo.add_opportunity("Başka Başlık Burs Programı", "Burs", self.future, "https://yeni.org")[0], None)
            self.assertEqual(repo.add_opportunity("Farklı", "Burs", self.future, "https://ornek.org/burs")[0], None)  # aynı link

    def test_date_extraction(self):
        from app.collectors.dates import find_deadline
        self.assertEqual(find_deadline("Son başvuru: 15 Aralık 2026 saat 17:00"), "2026-12-15")
        self.assertEqual(find_deadline("Başvurular 01.03.2026 tarihinde başladı. Son başvuru tarihi 31.03.2026"), "2026-03-31")
        self.assertIsNone(find_deadline("Başvurular 01.03.2026 ve 15.03.2026 arasında, mülakat 20.04.2026"))
        self.assertIsNone(find_deadline("Tarih yok"))

    def test_rss_collector_end_to_end(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
        import topla
        d1 = (date.today() + timedelta(days=20))
        xml = f"""<?xml version="1.0"?><rss version="2.0"><channel>
        <item><title>Yaz Staj Programı</title><link>https://k.org/staj</link><description>&lt;p&gt;Son başvuru: {d1.strftime('%d.%m.%Y')}&lt;/p&gt;</description></item>
        <item><title>Tarihsiz Duyuru</title><link>https://k.org/x</link><description>Detaylar yakında</description></item>
        <item><title>Eski Burs</title><link>https://k.org/e</link><description>Son başvuru: 01.01.2020</description></item>
        <item><title>Linksiz</title><description>Son başvuru: {d1.strftime('%d.%m.%Y')}</description></item>
        </channel></rss>""".encode()
        src = [{"name": "Test", "url": "https://k.org/rss", "kategori": "Staj & Kamu"}]
        self.assertEqual(topla.run(self.app, src, fetcher=lambda s: xml), 1)
        self.assertEqual(topla.run(self.app, src, fetcher=lambda s: xml), 0)  # tekrar çalıştırınca çoğalmaz
        self.assertEqual(topla.run(self.app, src, fetcher=lambda s: (_ for _ in ()).throw(OSError("ağ yok"))), 0)  # hata yutulur
        with self.app.app_context():
            from app import repository as repo
            # varsayılan: yayınlanmaz, inceleme kuyruğuna "aday" olarak düşer
            self.assertIsNone(repo.get_db().execute("SELECT 1 FROM opportunities WHERE title = 'Yaz Staj Programı'").fetchone())
            q = repo.queue_pending("aday")
            self.assertEqual([(x["baslik"], x["link"]) for x in q], [("Yaz Staj Programı", "https://k.org/staj")])
        # "otomatik": true kaynaklar doğrudan yayınlanır
        xml2 = xml.replace(b"k.org/staj", b"k.org/staj2").replace(b"Yaz Staj", b"Kis Staj")
        auto = [dict(src[0], otomatik=True)]
        self.assertEqual(topla.run(self.app, auto, fetcher=lambda s: xml2), 1)
        with self.app.app_context():
            row = repo.get_db().execute("SELECT kaynak_turu, source_url, deadline FROM opportunities WHERE title = 'Kis Staj Programı'").fetchone()
        self.assertEqual((row["kaynak_turu"], row["source_url"], row["deadline"]), ("resmi", "https://k.org/rss", d1.isoformat()))


def repo_count():
    from app import repository as repo
    return repo.get_db().execute("SELECT COUNT(*) FROM submissions").fetchone()[0]


class Faz3Tests(unittest.TestCase):
    """Parola sıfırlama, bülten, belge şifreleme, uygunluk, KVKK, HTML toplayıcı."""
    register_login = DetailAndProfileTests.register_login
    token = DetailAndProfileTests.token
    upload = DetailAndProfileTests.upload

    def setUp(self):
        from cryptography.fernet import Fernet
        tmp = tempfile.mkdtemp()
        self.tmp = Path(tmp)
        self.app = create_app({"TESTING": True, "SECRET_KEY": "t", "DATABASE_PATH": str(self.tmp / "t.db"),
                               "UPLOAD_DIR": str(self.tmp / "up"), "SEED_DEMO": True,
                               "DOC_KEY": Fernet.generate_key().decode(), "SITE_URL": "http://site.test"})
        self.c = self.app.test_client()

    def outbox(self):
        return self.app.extensions.get("outbox", [])

    def test_password_reset_flow(self):
        self.register_login(self.c, "r@x.com")
        c = self.app.test_client()
        html = c.get("/sifremi-unuttum").get_data(as_text=True)
        tok = csrf_from(html)
        # var olmayan hesap da aynı yanıtı alır, e-posta gitmez
        r1 = c.post("/sifremi-unuttum", data={"_csrf": tok, "email": "yok@x.com"})
        self.assertIn("gönderildi", r1.get_data(as_text=True))
        self.assertEqual(len(self.outbox()), 0)
        c.post("/sifremi-unuttum", data={"_csrf": tok, "email": "r@x.com"})
        self.assertEqual(len(self.outbox()), 1)
        link = re.search(r"http://site.test(/sifre-sifirla/[\w-]+)", self.outbox()[0]["body"]).group(1)
        page = c.get(link)
        self.assertEqual(page.status_code, 200)
        t2 = csrf_from(page.get_data(as_text=True))
        # kısa şifre / uyuşmayan şifre reddedilir
        self.assertIn("en az 8", c.post(link, data={"_csrf": t2, "sifre": "kisa", "sifre2": "kisa"}).get_data(as_text=True))
        self.assertIn("aynı değil", c.post(link, data={"_csrf": t2, "sifre": "yenisifre123", "sifre2": "baska12345"}).get_data(as_text=True))
        self.assertEqual(c.post(link, data={"_csrf": t2, "sifre": "yenisifre123", "sifre2": "yenisifre123"}).status_code, 302)
        # link tek kullanımlık
        self.assertEqual(c.get(link).status_code, 400)
        # yeni şifreyle giriş, eskisiyle olmaz
        h = csrf_from(c.get("/login").get_data(as_text=True))
        self.assertEqual(c.post("/login", data={"_csrf": h, "email": "r@x.com", "sifre": "yenisifre123"}).status_code, 302)
        d = self.app.test_client()
        h = csrf_from(d.get("/login").get_data(as_text=True))
        self.assertEqual(d.post("/login", data={"_csrf": h, "email": "r@x.com", "sifre": "parola1234"}).status_code, 200)

    def test_reset_expired_and_bogus(self):
        self.assertEqual(self.c.get("/sifre-sifirla/uydurma").status_code, 400)
        self.register_login(self.c, "e@x.com")
        with self.app.app_context():
            from app import repository as repo
            from app.blueprints.auth import _hash
            repo.create_reset(1, _hash("eski"), "2020-01-01T00:00:00+00:00")
        self.assertEqual(self.c.get("/sifre-sifirla/eski").status_code, 400)

    def test_reset_rate_limit(self):
        self.register_login(self.c, "l@x.com")
        c = self.app.test_client()
        tok = csrf_from(c.get("/sifremi-unuttum").get_data(as_text=True))
        for _ in range(6):
            c.post("/sifremi-unuttum", data={"_csrf": tok, "email": "l@x.com"})
        self.assertEqual(len(self.outbox()), 3)

    def test_documents_encrypted_at_rest(self):
        self.register_login(self.c, "d@x.com")
        self.upload(self.c, "cv.pdf", PDF, "cv")
        stored = next((self.tmp / "up").rglob("*.pdf"))
        raw = stored.read_bytes()
        self.assertTrue(raw.startswith(b"APENC1:"))
        self.assertNotIn(b"%PDF-1.4 test", raw)
        r = self.c.get("/profil/belge/1")
        self.assertEqual(r.data, PDF)
        self.assertIn("cv.pdf", r.headers["Content-Disposition"])

    def test_bulten_opt_in_digest_and_unsubscribe(self):
        from app.services import digest
        self.register_login(self.c, "b@x.com")
        soon = (date.today() + timedelta(days=3)).isoformat()
        with self.app.app_context():
            from app import repository as repo
            oid, _ = repo.add_opportunity("Yaklaşan Burs Duyurusu", "Burs", soon, "https://k.org/y")
        self.c.post("/api/kaydet/%d" % oid, headers={"X-CSRF-Token": self.token(self.c)})
        # izin yokken bülten gitmez
        self.assertEqual(digest.send_all(self.app), 0)
        self.c.post("/profil/guncelle", data={"_csrf": self.token(self.c), "ad_soyad": "Ali", "bulten": "1"})
        self.assertEqual(digest.send_all(self.app), 1)
        mail = self.outbox()[-1]
        self.assertIn("Yaklaşan Burs Duyurusu", mail["body"])
        self.assertIn(soon[8:] + "." + soon[5:7], mail["body"])  # GG.AA biçimi
        link = re.search(r"http://site.test(/bulten-iptal/[\w.-]+)", mail["body"]).group(1)
        anon = self.app.test_client()
        page = anon.get(link)
        self.assertEqual(page.status_code, 200)
        anon.post(link, data={"_csrf": csrf_from(page.get_data(as_text=True))})
        self.assertEqual(digest.send_all(self.app), 0)  # artık gitmez
        self.assertEqual(anon.get("/bulten-iptal/sahte").status_code, 404)

    def test_eligibility_and_sana_uygun(self):
        from app.services import matcher
        class R(dict):
            pass
        opp = R(min_gpa=3.0)
        self.assertEqual(matcher.eligibility(opp, None)[0], "bilinmiyor")
        self.assertEqual(matcher.eligibility(opp, {"gpa": None})[0], "bilinmiyor")
        self.assertEqual(matcher.eligibility(opp, {"gpa": 3.2})[0], "uygun")
        self.assertEqual(matcher.eligibility(opp, {"gpa": 2.5})[0], "sart_tutmuyor")
        self.assertEqual(matcher.eligibility(R(min_gpa=None), {"gpa": 2.5})[0], "bilinmiyor")
        self.assertEqual(self.c.get("/sana-uygun").status_code, 302)
        self.register_login(self.c, "s@x.com")  # bölüm: Bilgisayar
        soon = (date.today() + timedelta(days=9)).isoformat()
        with self.app.app_context():
            from app import repository as repo
            repo.add_opportunity("Bilgisayar Mühendisliği Staj Programı", "Staj", soon, "https://k.org/bm")
            repo.add_opportunity("Bilgisayar Bursu Yüksek Not", "Burs", soon, "https://k.org/bb", min_gpa=3.9)
        self.c.post("/profil/guncelle", data={"_csrf": self.token(self.c), "ad_soyad": "Ali", "bolum": "Bilgisayar", "gpa": "3.0"})
        page = self.c.get("/sana-uygun").get_data(as_text=True)
        self.assertIn("Bölümünle eşleşen", page)
        self.assertIn("Bilgisayar Mühendisliği Staj Programı", page)
        self.assertNotIn("Bilgisayar Bursu Yüksek Not", page)  # not ortalaması şartını tutmuyor, elenir

    def test_min_gpa_extraction(self):
        from app.collectors.dates import find_min_gpa
        self.assertEqual(find_min_gpa("Ağırlıklı genel not ortalaması en az 3,00 olmalıdır"), 3.0)
        self.assertEqual(find_min_gpa("AGNO 3.50 ve üstü"), 3.5)
        self.assertIsNone(find_min_gpa("Not ortalaması en az 70 olmalı"))
        self.assertIsNone(find_min_gpa("Staj programı, 3.00 TL ödenir"))

    def test_kvkk_and_register_link(self):
        page = self.c.get("/kvkk").get_data(as_text=True)
        self.assertIn("Hangi verileri işliyoruz", page)
        self.assertIn("/kvkk", self.c.get("/register").get_data(as_text=True))

    def test_html_collector(self):
        from app.collectors import htmlpage
        d = date.today() + timedelta(days=25)
        pages = {
            "https://k.org/robots.txt": b"User-agent: *\nDisallow: /gizli/\n",
            "https://k.org/duyurular": b'<a href="/duyuru/1">a</a><a href="/duyuru/2">b</a><a href="/hakkimizda">c</a>'
                                       b'<a href="https://baska.org/duyuru/9">d</a><a href="/gizli/duyuru/3">e</a>',
            "https://k.org/duyuru/1": f"<html><head><title>Genel</title></head><body><h1>Yaz Bursu</h1><nav>menu</nav><p>Son başvuru: {d.strftime('%d.%m.%Y')}. Not ortalaması en az 3.00</p></body></html>".encode(),
            "https://k.org/duyuru/2": "<html><body><h1>Tarihsiz</h1><p>Yakında</p></body></html>".encode(),
        }
        seen = []
        def fake(url):
            seen.append(url)
            if url not in pages:
                raise OSError("404")
            return pages[url]
        src = {"type": "html", "name": "T", "url": "https://k.org/duyurular", "link_contains": "duyuru", "kategori": "Burs & Eğitim"}
        ok, skipped = htmlpage.collect(src, fake, pause=0)
        self.assertEqual([i["title"] for i in ok], ["Yaz Bursu"])
        self.assertEqual(ok[0]["deadline"], d.isoformat())
        self.assertEqual(ok[0]["min_gpa"], 3.0)
        self.assertEqual(ok[0]["link"], "https://k.org/duyuru/1")
        self.assertNotIn("https://baska.org/duyuru/9", seen)        # başka site açılmaz
        self.assertNotIn("https://k.org/gizli/duyuru/3", seen)      # robots.txt'e uyulur (listede var ama /gizli/ yasak)
        self.assertTrue(any("bulunamadı" in why for _, why in skipped))


class ImportTests(unittest.TestCase):
    def test_import_validate_and_delete_demo(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
        import ilan_ekle
        tmp = tempfile.mkdtemp()
        app = create_app({"TESTING": True, "SECRET_KEY": "t", "DATABASE_PATH": str(Path(tmp) / "t.db"), "SEED_DEMO": True})
        d = (date.today() + timedelta(days=10)).isoformat()
        good = {"title": "Gerçek Burs", "kategori": "Burs", "deadline": d, "link": "https://k.org/b", "dogrulandi": True, "min_gpa": 3.0}
        bad = [dict(good, title="A", link="ftp://x"), dict(good, title="B", deadline="2020-01-01"), dict(good, title="C", min_gpa=9)]
        self.assertEqual(ilan_ekle.load(app, [good] + bad), 1)
        self.assertEqual(ilan_ekle.load(app, [good]), 0)  # tekrar eklenmez
        old = dict(good, title="Eski Çağrı", deadline="2020-01-01", link="https://k.org/eski")
        self.assertEqual(ilan_ekle.load(app, [old]), 0)  # geçmiş tarih normalde reddedilir
        self.assertEqual(ilan_ekle.load(app, [dict(old, arsiv=True)]), 1)  # arsiv:true ile Geçmiş'e girer
        ev = {"title": "Gerçek Zirve", "category": "Zirve", "date": d, "location": "İstanbul", "link": "https://k.org/z"}
        self.assertEqual(ilan_ekle.load_events(app, [ev, dict(ev, title="Eski", date="2020-01-01"), dict(ev, title="Kötü", link="javascript:x")]), 1)
        self.assertEqual(ilan_ekle.load_events(app, [ev]), 0)
        ilan_ekle.delete_demo(app)
        with app.app_context():
            from app import repository as repo
            rows = repo.get_db().execute("SELECT title, kaynak_turu, is_demo FROM opportunities").fetchall()
        self.assertEqual([(r["title"], r["kaynak_turu"], r["is_demo"]) for r in rows], [("Gerçek Burs", "resmi", 0), ("Eski Çağrı", "resmi", 0)])


class Faz4Tests(unittest.TestCase):
    register_login = DetailAndProfileTests.register_login
    token = DetailAndProfileTests.token

    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.app = create_app({"TESTING": True, "SECRET_KEY": "t", "DATABASE_PATH": str(Path(tmp) / "t.db"),
                               "SEED_DEMO": True, "ADMIN_EMAILS": ["admin@x.com"]})
        self.c = self.app.test_client()

    def post_comment(self, c, text, opp=1):
        return c.post(f"/ilan/{opp}/yorum", data={"_csrf": self.token(c), "yorum": text})

    def test_comment_flow_and_escaping(self):
        self.assertEqual(self.c.post("/ilan/1/yorum", data={"yorum": "merhaba dünya"}).status_code, 400)  # csrf'siz
        self.register_login(self.c, "a@x.com")
        self.post_comment(self.c, "Mülakat <script>alert(1)</script> kolaydı")
        page = self.c.get("/ilan/1").get_data(as_text=True)
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&lt;script&gt;", page)
        self.post_comment(self.c, "ab")  # çok kısa
        self.assertNotIn(">ab<", self.c.get("/ilan/1").get_data(as_text=True))
        self.assertEqual(self.c.get("/ilan/99999").status_code, 404)

    def test_comment_rate_limit(self):
        self.register_login(self.c, "a@x.com")
        for i in range(7):
            self.post_comment(self.c, f"yorum numarası {i}")
        with self.app.app_context():
            from app import repository as repo
            self.assertEqual(repo.get_db().execute("SELECT COUNT(*) FROM comments").fetchone()[0], 5)

    def test_report_auto_hide_and_moderation(self):
        self.register_login(self.c, "a@x.com")
        self.post_comment(self.c, "uygunsuz bir yorum metni")
        self.assertEqual(self.c.post("/yorum/1/sikayet", data={"_csrf": self.token(self.c)}).status_code, 302)  # kendi yorumu
        reporters = []
        for i in range(3):
            r = self.app.test_client()
            self.register_login(r, f"r{i}@x.com")
            reporters.append(r)
        reporters[0].post("/yorum/1/sikayet", data={"_csrf": self.token(reporters[0])})
        reporters[0].post("/yorum/1/sikayet", data={"_csrf": self.token(reporters[0])})  # aynı kişi iki kez sayılmaz
        self.assertIn("uygunsuz bir yorum", self.c.get("/ilan/1").get_data(as_text=True))
        for r in reporters[1:]:
            r.post("/yorum/1/sikayet", data={"_csrf": self.token(r)})
        self.assertNotIn("uygunsuz bir yorum", self.c.get("/ilan/1").get_data(as_text=True))  # 3 farklı kişi -> gizlendi
        admin = self.app.test_client()
        self.register_login(admin, "admin@x.com")
        self.assertIn("uygunsuz bir yorum", admin.get("/yonetim").get_data(as_text=True))
        admin.post("/yonetim/yorum/1/geri-al", data={"_csrf": self.token(admin)})
        self.assertIn("uygunsuz bir yorum", self.c.get("/ilan/1").get_data(as_text=True))
        self.assertEqual(reporters[0].post("/yonetim/yorum/1/gizle", data={"_csrf": self.token(reporters[0])}).status_code, 404)

    def test_delete_own_only(self):
        self.register_login(self.c, "a@x.com")
        self.post_comment(self.c, "benim yorumum burada")
        other = self.app.test_client()
        self.register_login(other, "o@x.com")
        self.assertEqual(other.post("/yorum/1/sil", data={"_csrf": self.token(other)}).status_code, 404)
        self.c.post("/yorum/1/sil", data={"_csrf": self.token(self.c)})
        self.assertNotIn("benim yorumum burada", self.c.get("/ilan/1").get_data(as_text=True))

    def ask(self, c, msg):
        return c.post("/asistan/sor", json={"mesaj": msg}, headers={"X-CSRF-Token": re.search(r'var CSRF = "([^"]+)"', c.get("/asistan").get_data(as_text=True)).group(1)}).get_json()

    def test_assistant_only_real_listings(self):
        r = self.ask(self.c, "staj")
        self.assertTrue(r["items"])
        self.assertTrue(all("staj" in (i["kategori"] + i["title"]).lower() for i in r["items"]))
        with self.app.app_context():
            from app import repository as repo
            real = {o["id"] for o in repo.active_opportunities()}
        self.assertTrue({i["id"] for i in r["items"]} <= real)
        self.assertIn("giriş", self.ask(self.c, "bana uygun ilanlar")["text"])
        self.assertFalse(self.ask(self.c, "zzzxxyy qqqq")["items"])
        self.assertEqual(self.ask(self.c, "   ")["items"], [])
        self.assertEqual(self.c.post("/asistan/sor", json={"mesaj": "staj"}).status_code, 400)  # csrf'siz

    def test_assistant_urgent_and_personal(self):
        soon = (date.today() + timedelta(days=4)).isoformat()
        with self.app.app_context():
            from app import repository as repo
            repo.add_opportunity("Bilgisayar Acil Burs", "Burs", soon, "https://k.org/a")
        r = self.ask(self.c, "yaklaşan burslar")
        self.assertIn("Bilgisayar Acil Burs", [i["title"] for i in r["items"]])
        self.register_login(self.c, "u@x.com")  # bölüm Bilgisayar
        r = self.ask(self.c, "bana uygun ilanlar")
        self.assertIn("Bilgisayar Acil Burs", [i["title"] for i in r["items"]])


class ListUiTests(unittest.TestCase):
    """Liste filtreleri, geçmişte Başvur yok, etkinlikler dolu, yan menü, üst şerit."""

    def setUp(self):
        self.app = make_app()
        self.c = self.app.test_client()

    def get(self, url):
        r = self.c.get(url)
        self.assertEqual(r.status_code, 200, url)
        return r.get_data(as_text=True)

    def test_filters_on_every_list_page(self):
        with self.app.app_context():
            from app import repository as repo
            repo.add_opportunity("Eski Hukuk Bursu Duyurusu", "Burs & Hukuk", "2020-01-01", "https://k.org/h")
        for url in ("/tum-firsatlar", "/stajlar", "/burslar", "/yarismalar", "/gonulluluk", "/gecmis"):
            page = self.get(url)
            self.assertIn('name="search"', page, url)
            self.assertIn('name="alan"', page, url)
        for url in ("/tum-firsatlar", "/stajlar", "/burslar", "/yarismalar", "/gonulluluk"):
            self.assertIn('name="sure"', self.get(url), url)
        self.assertNotIn('name="sure"', self.get("/gecmis"))
        self.assertIn('name="bolum"', self.get("/stajlar"))
        self.assertNotIn('name="bolum"', self.get("/burslar"))

    def test_burs_filters_work(self):
        page = self.get("/burslar?alan=Hukuk")
        self.assertIn("Hukuk", page)
        n_all = self.get("/burslar").count("/ilan/")
        n_f = page.count("/ilan/")
        self.assertLess(n_f, n_all)
        self.assertIn("Temizle", page)
        self.assertEqual(self.c.get("/burslar?search=<script>").status_code, 200)
        none = self.get("/burslar?search=zzzqqqxxx")
        self.assertIn("Bu filtrelere uyan ilan bulunamadı", none)
        soon = self.get("/tum-firsatlar?sure=7").count("data-deadline=")
        self.assertLessEqual(soon, self.get("/tum-firsatlar").count("data-deadline="))
        self.assertEqual(self.c.get("/burslar?sure=abc").status_code, 200)

    def test_alan_options_come_from_unfiltered_pool(self):
        a = self.get("/burslar?alan=Hukuk")
        self.assertIn("Tüm alanlar", a)

    def test_past_page_has_no_apply_button(self):
        with self.app.app_context():
            from app import repository as repo
            repo.add_opportunity("Süresi Dolmuş Eski Burs", "Burs", "2020-01-01", "https://k.org/e")
        page = self.get("/gecmis")
        self.assertIn("Süresi Dolmuş Eski Burs", page)
        self.assertIn("Süresi doldu", page)
        self.assertNotIn(">\n                                Başvur\n", page)
        self.assertIn("Başvur", self.get("/burslar"))  # aktif sayfada hâlâ var

    def test_events_not_empty_and_filterable(self):
        page = self.get("/etkinlikler")
        self.assertIn("/etkinlik/", page)  # örnek etkinlik tarihleri ileri alındığı için liste boş değil
        self.assertIn('name="kategori"', page)
        self.assertIn("Bu filtrelere uyan etkinlik bulunamadı", self.get("/etkinlikler?search=zzzqqq"))
        self.assertIn("Siber Güvenlik", self.get("/etkinlikler?kategori=Siber+G%C3%BCvenlik+Zirvesi"))

    def test_demo_dates_roll_forward(self):
        import sqlite3
        from datetime import date as D
        from app import db
        tmp = tempfile.mkdtemp()
        con = sqlite3.connect(str(Path(tmp) / "x.db"))
        db.create_schema(con)
        con.execute("INSERT INTO events (title, category, date, is_demo) VALUES ('Eski Demo', 'Zirve', '2026-10-05', 1)")
        con.execute("INSERT INTO events (title, category, date, is_demo) VALUES ('Eski Gerçek', 'Zirve', '2026-10-05', 0)")
        db.roll_demo_dates(con, D(2026, 11, 29))
        rows = dict(con.execute("SELECT title, date FROM events").fetchall())
        self.assertGreaterEqual(rows["Eski Demo"], "2026-11-29")
        self.assertEqual(rows["Eski Gerçek"], "2026-10-05")  # gerçek kayda dokunulmaz

    def test_sidebar_groups_and_header_auth_buttons(self):
        page = self.get("/")
        for label in ("Fırsatlar", "Etkinlikler", "Kariyer Rehberi", "SSS", "Yarışmalar", "Gönüllülük &amp; Değişim", "Asistan", "Kaydedilenler", "Giriş Yap", "Kayıt Ol"):
            self.assertIn(label, page)
        self.assertNotIn("Yarışma &amp; TEKNOFEST", page)
        self.assertNotIn("TEKNOFEST &amp; Projeler", page)
        self.assertIn('id="sidebar"', page)  # sol menü + üst çubuk birlikte
        self.assertNotIn('role="search"', page)  # üst arama kaldırıldı
        self.assertIn("aktif fırsat", page)
        # Etkin sayfa kenar çubuğunda işaretlenir
        self.assertRegex(self.get("/burslar"), r'href="/burslar"[^>]*aria-current="page"')
        self.assertNotRegex(self.get("/etkinlikler"), r'href="/burslar"[^>]*aria-current="page"')

    def test_trust_badge_on_cards_and_detail(self):
        self.assertIn("Örnek veri", self.get("/tum-firsatlar").split('id="sidebar"')[1].split("</aside>")[1])
        self.assertRegex(self.get("/ilan/1"), r"rounded-full text-xs font-extrabold\">[^<]*<svg[^>]*>.*?</svg>Örnek veri")

    def test_no_emoji_in_pages(self):
        import re as _re
        emoji = _re.compile("[\U0001F000-\U0001FAFF\u2600-\u26FF\u2B50\u2728\u23F3\u23F0\u2705\u274C\u2753\u2795\uFE0F]")
        for url in ("/", "/tum-firsatlar", "/burslar", "/etkinlikler", "/kaydedilenler", "/ilan/1", "/etkinlik/1", "/rehber", "/sss", "/asistan", "/kvkk", "/gecmis"):
            self.assertIsNone(emoji.search(self.get(url)), url)

    def test_logged_in_user_menu(self):
        DetailAndProfileTests.register_login(self, self.c, "m@x.com")
        page = self.get("/")
        for label in ("Profilim ve belgelerim", "Başvurularım", "Sana uygun ilanlar", "İlan gönder", "Çıkış yap"):
            self.assertIn(label, page)
        self.assertNotIn("Giriş Yap", page)


class VeriHattiTests(unittest.TestCase):
    """Veri hattı: program kataloğu, sayfa nöbetçisi, link/tazelik kontrolü, veri masası, takip bildirimi."""
    register_login = DetailAndProfileTests.register_login
    token = DetailAndProfileTests.token

    def setUp(self):
        import json
        tmp = Path(tempfile.mkdtemp())
        self.month = date.today().month
        other = self.month % 12 + 6 if self.month % 12 + 6 <= 12 else (self.month + 5) % 12 + 1
        progs = [
            {"slug": "p-izle", "ad": "Test Bursu Programı", "kurum": "Kurum", "kategori": "Burs & Devlet Desteği",
             "resmi_url": "https://kurum.gov.tr/burs", "izle_url": "https://kurum.gov.tr/burs/tarihler",
             "aylar": [self.month], "etiketler": "Burs", "aciklama": "Her yıl açılan test bursu."},
            {"slug": "p-sessiz", "ad": "Sessiz Staj Programı", "kurum": "Şirket", "kategori": "Staj & Özel",
             "resmi_url": "https://sirket.com", "izle_url": "", "aylar": [other], "tahmini": True},
        ]
        (tmp / "programs.json").write_text(json.dumps(progs, ensure_ascii=False), encoding="utf-8")
        self.app = create_app({"TESTING": True, "SECRET_KEY": "t", "DATABASE_PATH": str(tmp / "t.db"), "SEED_DEMO": True,
                               "ADMIN_EMAILS": ["admin@x.com"], "PROGRAMS_FILE": str(tmp / "programs.json")})
        self.c = self.app.test_client()
        self.future = (date.today() + timedelta(days=40))

    def page(self, body):
        return f"<html><head><title>Burs</title><script>var t='{date.today()}';</script></head><body><nav>Menü</nav><h1>Test Bursu</h1>{body}</body></html>".encode()

    def prog(self, slug="p-izle"):
        from app import repository as repo
        return repo.get_program(slug=slug)

    def admin(self):
        a = self.app.test_client()
        self.register_login(a, "admin@x.com")
        return a

    def test_catalog_sync_and_public_page(self):
        with self.app.app_context():
            self.assertEqual(self.prog()["aylar"], str(self.month))
            self.assertEqual(self.prog("p-sessiz")["tahmini"], 1)
        html = self.c.get("/programlar").get_data(as_text=True)
        self.assertIn("Test Bursu Programı", html)
        self.assertIn("Yakında açılması beklenenler", html)
        self.assertIn("(tahmini)", html)
        self.assertIn("Program Takvimi", self.c.get("/").get_data(as_text=True))  # yan menüde

    def test_ay_araligi(self):
        from app.blueprints.veri import ay_araligi
        self.assertEqual(ay_araligi([10, 11]), "Ekim-Kasım")
        self.assertEqual(ay_araligi([3, 10]), "Mart, Ekim")
        self.assertEqual(ay_araligi([1, 2, 3]), "Ocak-Mart")
        self.assertEqual(ay_araligi([]), "")

    def test_watcher_first_same_changed(self):
        from app.services import watcher
        from app import repository as repo
        d = self.future.strftime("%d.%m.%Y")
        with self.app.app_context():
            v1 = self.page("<p>Başvurular yakında duyurulacaktır. Saat 10:15</p>")
            self.assertEqual(watcher.check_program(self.prog(), lambda u: v1), "ilk")
            v1b = self.page("<p>Başvurular yakında duyurulacaktır. Saat 23:59</p>")  # yalnızca saat değişti
            self.assertEqual(watcher.check_program(self.prog(), lambda u: v1b), "ayni")
            v2 = self.page(f"<p>2027 çağrısı açıldı. Son başvuru tarihi: {d}</p>")
            self.assertEqual(watcher.check_program(self.prog(), lambda u: v2), "degisti")
            self.assertEqual(watcher.check_program(self.prog(), lambda u: v2), "ayni")
            q = repo.queue_pending("degisti")
            self.assertEqual(len(q), 1)
            import json
            v = json.loads(q[0]["veri"])
            self.assertEqual(v["oneri"], self.future.isoformat())
            self.assertIn(self.future.isoformat(), v["tarihler"])
            self.assertIn("Son başvuru", v["ozet"])
            self.assertIsNotNone(self.prog()["son_degisim"])

    def test_watcher_errors_reported_once(self):
        from app.services import watcher
        from app import repository as repo

        def boom(u):
            raise OSError("ağ yok")
        with self.app.app_context():
            for _ in range(4):
                self.assertEqual(watcher.check_program(self.prog(), boom), "hata")
            self.assertEqual(self.prog()["hata_sayisi"], 4)
            self.assertEqual(len(repo.queue_pending("erisilemiyor")), 1)
            watcher.check_program(self.prog(), lambda u: self.page("ok"))
            self.assertEqual(self.prog()["hata_sayisi"], 0)

    def test_expected_reminder(self):
        from app.services import watcher
        from app import repository as repo
        with self.app.app_context():
            self.assertEqual(watcher.expected_reminders(), 1)  # yalnızca bu ay açılan, açık dönemi olmayan
            self.assertEqual(watcher.expected_reminders(), 0)  # aynı pencere için tekrar gelmez
            self.assertEqual(repo.queue_pending("beklenen")[0]["program_id"], self.prog()["id"])
        self.assertEqual(watcher._window_start([10, 11], 11), 10)
        self.assertEqual(watcher._window_start([12, 1, 2], 2), 12)
        self.assertEqual(watcher._window_start([3, 10], 10), 10)
        self.assertEqual(watcher._window_start(list(range(1, 13)), 5), 6)  # tüm yıl: sonsuz döngü yok

    def test_publish_cycle_from_queue_notifies_followers(self):
        from app.services import watcher
        from app import repository as repo
        user = self.app.test_client()
        self.register_login(user, "ogr@x.com")
        self.assertEqual(self.c.post("/program/1/takip", data={}).status_code, 400)  # CSRF yok
        anon = self.app.test_client()
        self.assertEqual(anon.post("/program/1/takip", data={"_csrf": csrf_from(anon.get("/login").get_data(as_text=True))}).status_code, 302)
        pid = None
        with self.app.app_context():
            pid = self.prog()["id"]
        user.post(f"/program/{pid}/takip", data={"_csrf": self.token(user)})
        self.assertIn("Takip ediliyor", user.get("/programlar").get_data(as_text=True))
        with self.app.app_context():
            watcher.expected_reminders()
            qid = repo.queue_pending("beklenen")[0]["id"]
        self.assertEqual(user.get("/yonetim/veri").status_code, 404)  # yönetici değil
        self.assertEqual(user.post(f"/yonetim/veri/{qid}/yayinla", data={"_csrf": self.token(user)}).status_code, 404)
        a = self.admin()
        self.assertIn("Açılması beklenen program", a.get("/yonetim/veri").get_data(as_text=True))
        form = {"_csrf": self.token(a), "title": "Test Bursu Programı 2027 Dönemi", "deadline": self.future.isoformat(),
                "link": "https://kurum.gov.tr/burs/2027", "description": "", "tags": "", "program_id": str(pid)}
        bad = dict(form, deadline="2020-01-01")
        a.post(f"/yonetim/veri/{qid}/yayinla", data=bad)
        with self.app.app_context():
            self.assertEqual(len(repo.queue_pending("beklenen")), 1)  # hatalı form: hiçbir şey olmadı
        self.app.extensions["outbox"] = []
        self.assertEqual(a.post(f"/yonetim/veri/{qid}/yayinla", data=form).status_code, 302)
        with self.app.app_context():
            o = repo.get_db().execute("SELECT * FROM opportunities WHERE program_id = ?", (pid,)).fetchone()
            self.assertEqual((o["title"], o["kaynak_turu"], o["kategori"]), (form["title"], "resmi", "Burs & Devlet Desteği"))
            self.assertEqual(o["description"], "Her yıl açılan test bursu.")  # boş bırakılınca programın açıklaması
            self.assertEqual(repo.queue_pending(), [])
        mails = [m for m in self.app.extensions["outbox"] if m["to"] == "ogr@x.com"]
        self.assertEqual(len(mails), 1)
        self.assertIn(f"/ilan/{o['id']}", mails[0]["body"])
        self.assertIn("Açık", self.c.get("/programlar").get_data(as_text=True))
        self.assertEqual(a.post(f"/yonetim/veri/{qid}/yayinla", data=form).status_code, 404)  # ikinci kez işlenemez
        user.post(f"/program/{pid}/takip", data={"_csrf": self.token(user)})  # takibi bırak
        with self.app.app_context():
            self.assertEqual(repo.program_followers(pid), [])

    def test_extend_open_cycle_from_change_alert(self):
        from app.services import pipeline, watcher
        from app import repository as repo
        later = self.future + timedelta(days=10)
        with self.app.app_context():
            opp_id, _ = pipeline.publish_cycle(self.prog(), "Test Bursu 2027", self.future.isoformat(), "https://kurum.gov.tr/b")
            watcher.check_program(self.prog(), lambda u: self.page("eski"))
            watcher.check_program(self.prog(), lambda u: self.page(f"Süre uzatıldı. Son başvuru {later.strftime('%d.%m.%Y')}"))
            q = repo.queue_pending("degisti")[0]
        import json
        self.assertEqual(json.loads(q["veri"])["acik_id"], opp_id)
        a = self.admin()
        self.assertIn("Tarihi güncelle", a.get("/yonetim/veri?tur=degisti").get_data(as_text=True))
        self.assertEqual(a.post(f"/yonetim/veri/{q['id']}/guncelle", data={"_csrf": self.token(a), "opp_id": "999",
                                                                           "deadline": later.isoformat()}).status_code, 400)
        a.post(f"/yonetim/veri/{q['id']}/guncelle", data={"_csrf": self.token(a), "opp_id": str(opp_id), "deadline": later.isoformat()})
        with self.app.app_context():
            self.assertEqual(repo.get_opportunity(opp_id)["deadline"], later.isoformat())
            self.assertEqual(repo.queue_pending(), [])

    def test_collector_candidate_publish_and_ignore(self):
        from app.services import pipeline
        from app import repository as repo
        item = {"title": "Örnek Vakıf Bursu 2027", "kategori": "Burs & Vakıf", "deadline": self.future.isoformat(),
                "link": "https://vakif.org/burs-2027", "description": "Açıklama", "source_url": "https://vakif.org/rss"}
        with self.app.app_context():
            self.assertEqual(pipeline.ingest([item, dict(item, link="https://vakif.org/x", title="Alakasız Duyuru Başlığı")],
                                             {"name": "Vakıf"}), (2, 0))
            self.assertEqual(pipeline.ingest([item], {"name": "Vakıf"}), (0, 1))
            q1, q2 = repo.queue_pending("aday")
        a = self.admin()
        a.post(f"/yonetim/veri/{q2['id']}/yoksay", data={"_csrf": self.token(a)})
        a.post(f"/yonetim/veri/{q1['id']}/yayinla", data={"_csrf": self.token(a), "title": item["title"], "deadline": item["deadline"],
                                                       "link": item["link"], "description": "Gerçek açıklama metni", "kategori": "Burs & Vakıf",
                                                       "tags": "Vakıf", "program_id": ""})
        with self.app.app_context():
            o = repo.get_db().execute("SELECT * FROM opportunities WHERE link = ?", (item["link"],)).fetchone()
            self.assertEqual((o["source_url"], o["program_id"]), ("https://vakif.org/rss", None))
            self.assertEqual(pipeline.ingest([dict(item, link="https://vakif.org/x")], {"name": "Vakıf"}), (0, 1))  # yok sayılan geri gelmez

    def test_dead_link_and_remove(self):
        from app.services import linkcheck, pipeline
        from app import repository as repo
        with self.app.app_context():
            opp_id, _ = pipeline.publish_cycle(self.prog(), "Ölü Linkli Burs 2027", self.future.isoformat(), "https://kurum.gov.tr/yok")
            self.assertEqual(linkcheck.check_links(lambda u: 404)["kuyruga"], 0)  # tek hata yetmez
            self.assertEqual(linkcheck.check_links(lambda u: 200)["sorunlu"], 0)  # düzelince sayaç sıfırlanır
            self.assertEqual(linkcheck.check_links(lambda u: 403)["sorunlu"], 0)  # bot engeli ölü sayılmaz
            linkcheck.check_links(lambda u: 0)
            self.assertEqual(linkcheck.check_links(lambda u: 410)["kuyruga"], 1)
            q = repo.queue_pending("olu_link")[0]
        a = self.admin()
        a.post(f"/yonetim/veri/{q['id']}/kaldir", data={"_csrf": self.token(a)})
        with self.app.app_context():
            self.assertEqual(repo.get_opportunity(opp_id)["status"], "Kaldırıldı")
            self.assertNotIn(opp_id, [r["id"] for r in repo.active_opportunities()])
            self.assertNotIn(opp_id, [r["id"] for r in repo.past_opportunities("2999-01-01")])
            self.assertIsNone(repo.open_cycle_id(self.prog()["id"]))
        self.assertNotIn("Ölü Linkli Burs", self.c.get("/tum-firsatlar").get_data(as_text=True))

    def test_stale_and_verify(self):
        from app.services import linkcheck, pipeline
        from app import repository as repo
        with self.app.app_context():
            opp_id, _ = pipeline.publish_cycle(self.prog(), "Eski Doğrulamalı Burs", self.future.isoformat(), "https://kurum.gov.tr/e")
            self.assertEqual(linkcheck.check_stale(), 0)
            repo.get_db().execute("UPDATE opportunities SET verified_at = '2020-01-01' WHERE id = ?", (opp_id,))
            repo.get_db().commit()
            self.assertEqual(linkcheck.check_stale(), 1)
            self.assertEqual(linkcheck.check_stale(), 0)
            q = repo.queue_pending("eski")[0]
        a = self.admin()
        a.post(f"/yonetim/veri/{q['id']}/dogrulandi", data={"_csrf": self.token(a)})
        with self.app.app_context():
            self.assertEqual(repo.get_opportunity(opp_id)["verified_at"], date.today().isoformat())
            self.assertEqual(repo.queue_pending(), [])

    def test_gunluk_end_to_end_and_admin_digest(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
        import gunluk
        self.app.extensions["outbox"] = []
        rep = gunluk.run(self.app, steps=("izle", "link", "eski"), fetcher=lambda u: self.page("sabit"), checker=lambda u: 200, pause=0)
        self.assertEqual(rep["izle"]["ilk"], 1)
        self.assertEqual(rep["izle"]["beklenen"], 1)
        self.assertEqual(rep["kuyruk"], {"beklenen": 1})
        self.assertTrue(any(m["to"] == "admin@x.com" and "1 iş bekliyor" in m["subject"] for m in self.app.extensions["outbox"]))
        rep = gunluk.run(self.app, steps=("izle",), fetcher=lambda u: self.page("sabit"), pause=0)
        self.assertEqual((rep["izle"]["ayni"], rep["izle"]["beklenen"]), (1, 0))

    def test_import_links_program(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
        import ilan_ekle
        e = {"title": "Test Bursu Programı 2027 Çağrısı", "kategori": "Burs", "deadline": self.future.isoformat(),
             "link": "https://kurum.gov.tr/burs/2027c", "description": "x", "tags": "", "program": "p-izle"}
        ilan_ekle.load(self.app, [e])
        with self.app.app_context():
            from app import repository as repo
            self.assertEqual(repo.open_cycle_id(self.prog()["id"]) is not None, True)

    def test_real_catalog_file_is_valid(self):
        import json
        from config import BASE_DIR
        progs = json.loads((BASE_DIR / "data" / "programs.json").read_text(encoding="utf-8"))
        slugs = [p["slug"] for p in progs]
        self.assertEqual(len(slugs), len(set(slugs)))
        for p in progs:
            with self.subTest(p=p["slug"]):
                self.assertTrue(p["resmi_url"].startswith("https://"))
                self.assertTrue(all(1 <= m <= 12 for m in p["aylar"]))
                self.assertTrue(p["ad"] and p["kategori"] and p["aciklama"])
        real = json.loads((BASE_DIR / "data" / "gercek_ilanlar.json").read_text(encoding="utf-8"))
        self.assertTrue(all(e.get("program") in slugs for e in real if e.get("program")))


class TemaVeDuzenTests(unittest.TestCase):
    """Ortak <head>, koyu tema ve tüm sayfalarda büyük footer."""

    def setUp(self):
        self.c = make_app().test_client()

    def test_every_page_has_shared_head_theme_toggle_and_footer(self):
        pages = ["/", "/tum-firsatlar", "/stajlar", "/gecmis", "/etkinlikler", "/kaydedilenler", "/ilan/1", "/etkinlik/1",
                 "/rehber", "/sss", "/asistan", "/kvkk", "/programlar", "/login", "/register", "/sifremi-unuttum",
                 "/sifre-sifirla/gecersiz", "/yok-boyle-sayfa"]
        for url in pages:
            with self.subTest(url=url):
                html = self.c.get(url).get_data(as_text=True)
                self.assertIn("static/theme.css", html)
                self.assertIn("temaDegistir()", html)
                self.assertIn("Hızlı Erişim", html)
                self.assertIn("kg-imza.png", html)
                self.assertNotIn("Göknil", html)
                self.assertNotIn("Kerem", html)
                self.assertEqual(html.count("cdn.tailwindcss.com"), 1)

    def test_theme_css_is_up_to_date(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
        import tema_css
        self.assertEqual(tema_css.missing(), [])
        css = (Path(tema_css.OUT)).read_text(encoding="utf-8")
        self.assertIn("html.dark .bg-white {", css)
        self.assertIn("html.dark .text-slate-800", css)

    def test_dark_mapping_rules(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
        import tema_css
        self.assertIsNone(tema_css.dark_value("bg", "white", None, "10"))      # koyu zemin üstündeki katman
        self.assertIsNone(tema_css.dark_value("bg", "teal", "600", None))      # doygun düğme rengi kalır
        self.assertIsNone(tema_css.dark_value("text", "white", None, None))
        self.assertEqual(tema_css.dark_value("text", "teal", "700", None), "#5eead4")
        self.assertEqual(tema_css.dark_value("bg", "white", None, None), "#141f36")

    def test_home_strip_uses_real_deadline_and_no_fake_testimonial(self):
        html = self.c.get("/").get_data(as_text=True)
        self.assertNotIn("Başarı Hikayesi", html)
        self.assertNotIn(">Popüler<", html)
        self.assertNotIn("TÜBİTAK 2209-A / B</strong>", html)
        self.assertTrue("gün kaldı" in html or "Son gün bugün" in html)
        self.assertIn("/programlar", html)


class AsistanSekmesiTests(unittest.TestCase):
    """Sağ kenardaki asistan sekmesi ve daraltılabilir sol menü."""

    def setUp(self):
        self.c = make_app().test_client()

    def test_widget_on_pages_but_not_on_assistant_page(self):
        for url in ("/", "/tum-firsatlar", "/login", "/programlar", "/ilan/1"):
            with self.subTest(url=url):
                html = self.c.get(url).get_data(as_text=True)
                self.assertIn('id="asistanPanel"', html)
                self.assertIn("static/asistan.js", html)
        page = self.c.get("/asistan").get_data(as_text=True)
        self.assertNotIn('id="asistanPanel"', page)
        self.assertIn("APAsistan.baglan", page)

    def test_sidebar_collapse_control(self):
        html = self.c.get("/").get_data(as_text=True)
        self.assertIn("menuDaralt()", html)
        self.assertIn("html.sb-dar #sidebar", html)
        for t in ("Fırsat türleri", "Planla", "Kaynaklar"):
            self.assertIn(t, html)

    def test_assistant_understands_week_and_narrowing(self):
        from app.services import assistant
        today = date(2026, 12, 1)
        rows = [{"id": 1, "title": "Hukuk Bursu", "kategori": "Burs", "tags": "Hukuk", "description": "", "deadline": "2026-12-04"},
                {"id": 2, "title": "Mühendislik Bursu", "kategori": "Burs", "tags": "Mühendislik", "description": "", "deadline": "2026-12-20"},
                {"id": 3, "title": "Yazılım Stajı", "kategori": "Staj", "tags": "Yazılım", "description": "", "deadline": "2026-12-05"}]
        r = assistant.answer("Bu hafta bitenler", rows, today=today)
        self.assertEqual([x["id"] for x in r["items"]], [1, 3])
        self.assertIn("7 gün", r["text"])
        self.assertEqual([x["id"] for x in assistant.answer("hukuk bursu", rows, today=today)["items"]], [1])
        r = assistant.answer("tıp bursu", rows, today=today)
        self.assertIn("bulamadım; genel sonuçları", r["text"])
        self.assertEqual(len(r["items"]), 2)


def _png(w=800, h=600, color=(20, 140, 160)):
    import io
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (w, h), color).save(b, "PNG")
    return b.getvalue()


class KapakVeGorselTests(unittest.TestCase):
    """Otomatik kapaklar, kurum rozeti, yönetici ve topluluk görselleri."""
    register_login = DetailAndProfileTests.register_login
    token = DetailAndProfileTests.token

    def setUp(self):
        tmp = Path(tempfile.mkdtemp())
        self.app = create_app({"TESTING": True, "SECRET_KEY": "t", "DATABASE_PATH": str(tmp / "t.db"), "SEED_DEMO": True,
                               "ADMIN_EMAILS": ["admin@x.com"], "GORSEL_DIR": str(tmp / "gorseller")})
        self.c = self.app.test_client()
        self.dir = tmp / "gorseller"
        with self.app.app_context():  # örnek toplulukların görseli sayımları bozmasın
            from app.services import kampus_demo
            kampus_demo.delete_all()

    def test_cover_types(self):
        from app.services import kapak
        self.assertEqual(kapak.bilgi("Staj & Kamu")["tur"], "Staj")
        self.assertEqual(kapak.bilgi("Burs & Devlet Desteği")["tur"], "Burs")
        self.assertEqual(kapak.bilgi("Yarışma")["ikon"], "trophy")
        self.assertEqual(kapak.bilgi("Proje Desteği & Araştırma")["tur"], "Destek")
        self.assertEqual(kapak.bilgi("", "Yaz Staj Programı")["tur"], "Staj")  # kategoride yoksa başlığa bakar
        self.assertEqual(kapak.bilgi("Diğer", "Bilinmeyen")["tur"], "Fırsat")

    def test_cards_have_covers_and_program_badge(self):
        from app import repository as repo
        with self.app.app_context():
            pid = repo.get_program(slug="tubitak-2209a")["id"]
            future = (date.today() + timedelta(days=30)).isoformat()
            oid, _ = repo.add_opportunity("TÜBİTAK 2209-A Deneme Çağrısı", "Proje Desteği & Araştırma", future,
                                          "https://tubitak.gov.tr/x", "aciklama", "", program_id=pid)
        for url in ("/", "/tum-firsatlar", "/etkinlikler"):
            self.assertIn("rounded-t-2xl overflow-hidden bg-gradient-to-br", self.c.get(url).get_data(as_text=True), url)
        html = self.c.get("/tum-firsatlar").get_data(as_text=True)
        self.assertIn(">TÜBİTAK</span>", html)
        self.assertIn(">TÜBİTAK</span>", self.c.get(f"/ilan/{oid}").get_data(as_text=True))

    def test_image_validation(self):
        from app.services import gorsel
        with self.app.app_context():
            for bad, msg in ((b"", "boş"), (b"%PDF-1.4 sahte", "geçerli"), (_png(100, 100), "en az"),
                             (b"\x89PNG\r\n\x1a\n" + b"0" * 100, "geçerli")):
                with self.subTest(msg=msg):
                    with self.assertRaises(gorsel.GorselHatasi) as cm:
                        gorsel.process(bad)
                    self.assertIn(msg, str(cm.exception))
            name = gorsel.process(_png(2000, 900))
            from PIL import Image
            with Image.open(self.dir / name) as im:
                self.assertEqual((im.format, im.size), ("JPEG", (1200, 630)))
            self.assertTrue(gorsel.NAME_RE.match(name))

    def test_admin_upload_serve_and_remove(self):
        import io
        user = self.app.test_client()
        self.register_login(user, "u@x.com")
        r = user.post("/ilan/1/gorsel", data={"_csrf": self.token(user), "gorsel": (io.BytesIO(_png()), "a.png")},
                      content_type="multipart/form-data")
        self.assertEqual(r.status_code, 404)  # yönetici değil
        self.assertNotIn('id="gorsel"', user.get("/ilan/1").get_data(as_text=True))
        a = self.app.test_client()
        self.register_login(a, "admin@x.com")
        self.assertIn('id="gorsel"', a.get("/ilan/1").get_data(as_text=True))
        a.post("/ilan/1/gorsel", data={"_csrf": self.token(a), "gorsel": (io.BytesIO(b"bozuk"), "a.png")}, content_type="multipart/form-data")
        self.assertEqual(list(self.dir.glob("*.jpg")) if self.dir.exists() else [], [])
        a.post("/ilan/1/gorsel", data={"_csrf": self.token(a), "gorsel": (io.BytesIO(_png()), "a.png")}, content_type="multipart/form-data")
        files = list(self.dir.glob("*.jpg"))
        self.assertEqual(len(files), 1)
        src = f"/gorsel/{files[0].name}"
        self.assertIn(src, self.c.get("/ilan/1").get_data(as_text=True))
        r = self.c.get(src)
        self.assertEqual((r.status_code, r.mimetype), (200, "image/jpeg"))
        self.assertEqual(self.c.get("/gorsel/..%2Fconfig.py").status_code, 404)
        self.assertEqual(self.c.get("/gorsel/abc.jpg").status_code, 404)
        a.post("/ilan/1/gorsel", data={"_csrf": self.token(a), "gorsel": (io.BytesIO(_png(900, 900)), "b.png")}, content_type="multipart/form-data")
        self.assertEqual(len(list(self.dir.glob("*.jpg"))), 1)  # eskisi silindi
        a.post("/ilan/1/gorsel", data={"_csrf": self.token(a), "kaldir": "1"})
        self.assertEqual(list(self.dir.glob("*.jpg")), [])

    def test_community_submission_image(self):
        import io
        future = (date.today() + timedelta(days=30)).isoformat()
        user = self.app.test_client()
        self.register_login(user, "u@x.com")
        base = {"title": "Görselli Burs Programı 2027", "tur": "Burs", "alan": "", "deadline": future,
                "link": "https://ornek.org/gorselli", "description": "Görseli olan örnek bir burs açıklaması.", "tags": ""}
        r = user.post("/ilan-gonder", data=dict(base, _csrf=self.token(user), gorsel=(io.BytesIO(b"bozuk"), "x.png")),
                      content_type="multipart/form-data")
        self.assertEqual(r.status_code, 400)
        user.post("/ilan-gonder", data=dict(base, _csrf=self.token(user), gorsel=(io.BytesIO(_png()), "x.png")),
                  content_type="multipart/form-data")
        user.post("/ilan-gonder", data=dict(base, _csrf=self.token(user), title="Reddedilecek Burs Programı", link="https://ornek.org/r",
                                            gorsel=(io.BytesIO(_png()), "y.png")), content_type="multipart/form-data")
        self.assertEqual(len(list(self.dir.glob("*.jpg"))), 2)
        a = self.app.test_client()
        self.register_login(a, "admin@x.com")
        self.assertIn("/gorsel/", a.get("/yonetim").get_data(as_text=True))
        a.post("/yonetim/1/onayla", data={"_csrf": self.token(a)})
        a.post("/yonetim/2/reddet", data={"_csrf": self.token(a)})
        self.assertEqual(len(list(self.dir.glob("*.jpg"))), 1)
        with self.app.app_context():
            from app import repository as repo
            o = repo.get_db().execute("SELECT gorsel FROM opportunities WHERE title = ?", (base["title"],)).fetchone()
        self.assertEqual(o["gorsel"], list(self.dir.glob("*.jpg"))[0].name)


class KampusTests(unittest.TestCase):
    """Öğrenci toplulukları: kurma + onay, üyelik, paylaşım izinleri, yorum, ilgi, şikayet, Etkinlikler entegrasyonu."""
    register_login = DetailAndProfileTests.register_login
    token = DetailAndProfileTests.token

    def setUp(self):
        tmp = Path(tempfile.mkdtemp())
        self.app = create_app({"TESTING": True, "SECRET_KEY": "t", "DATABASE_PATH": str(tmp / "t.db"), "SEED_DEMO": False,
                               "ADMIN_EMAILS": ["admin@x.com"], "GORSEL_DIR": str(tmp / "g")})
        self.future = (date.today() + timedelta(days=20)).isoformat()

    def client(self, email):
        c = self.app.test_client()
        self.register_login(c, email)
        return c

    def kur(self, c, ad="Robotik Topluluğu", uni="Pusula Üniversitesi"):
        return c.post("/topluluk/kur", data={"_csrf": self.token(c), "ad": ad, "universite": uni, "kategori": "Bilim & Teknoloji",
                                             "aciklama": "Robot yapan, yarışmalara katılan öğrenci topluluğu."})

    def onayla(self, cid=1):
        a = self.client("admin@x.com")
        a.post(f"/yonetim/topluluk/{cid}/onayla", data={"_csrf": self.token(a)})
        return a

    def paylas(self, c, slug, **kw):
        d = {"_csrf": self.token(c), "tur": "etkinlik", "baslik": "Robot Atölyesi", "icerik": "Arduino ile ilk robotunu yap, malzeme bizden.",
             "tarih": self.future, "yer": "B-201", "link": ""}
        d.update(kw)
        return c.post(f"/topluluk/{slug}/gonderi", data=d)

    def slug(self):
        with self.app.app_context():
            from app import repository as repo
            return repo.get_community(community_id=1)["slug"]

    def test_pages_load_and_sidebar(self):
        c = self.app.test_client()
        self.assertEqual(c.get("/topluluklar").status_code, 200)
        self.assertIn("Öğrenci Toplulukları", c.get("/").get_data(as_text=True))
        self.assertEqual(c.get("/topluluk/kur").status_code, 302)  # giriş gerekir
        self.assertEqual(c.get("/topluluk/yok").status_code, 404)

    def test_create_pending_hidden_until_approved(self):
        u = self.client("kurucu@x.com")
        self.assertEqual(self.kur(u, ad="ab").status_code, 400)
        self.assertEqual(self.kur(u).status_code, 302)
        slug = self.slug()
        self.assertEqual(slug, "robotik-toplulugu-pusula-universitesi")
        self.assertIn("onayı bekliyor", u.get(f"/topluluk/{slug}").get_data(as_text=True))
        other = self.client("baska@x.com")
        self.assertEqual(other.get(f"/topluluk/{slug}").status_code, 404)  # onaysız: başkası göremez
        self.assertNotIn("Robotik Topluluğu", self.app.test_client().get("/topluluklar").get_data(as_text=True))
        self.assertEqual(self.paylas(u, slug).status_code, 302)  # onaysız paylaşım reddedilir
        with self.app.app_context():
            from app import repository as repo
            self.assertEqual(repo.community_posts(1), [])
        self.assertEqual(self.kur(u).status_code, 400)  # aynı ad + üniversite
        self.kur(u, ad="İkinci Topluluk")
        self.assertEqual(self.kur(u, ad="Üçüncü Topluluk").status_code, 400)  # en çok 2 bekleyen
        self.assertEqual(other.post("/yonetim/topluluk/1/onayla", data={"_csrf": self.token(other)}).status_code, 404)
        self.app.extensions["outbox"] = []
        self.onayla()
        self.assertTrue(any(m["to"] == "kurucu@x.com" and "onaylandı" in m["subject"] for m in self.app.extensions["outbox"]))
        self.assertEqual(other.get(f"/topluluk/{slug}").status_code, 200)
        self.assertIn("Robotik Topluluğu", self.app.test_client().get("/topluluklar").get_data(as_text=True))

    def test_reject(self):
        u = self.client("kurucu@x.com")
        self.kur(u)
        a = self.client("admin@x.com")
        a.post("/yonetim/topluluk/1/reddet", data={"_csrf": self.token(a), "neden": "Kaynak bulunamadı"})
        self.assertIn("Kaynak bulunamadı", u.get(f"/topluluk/{self.slug()}").get_data(as_text=True))
        self.assertEqual(a.post("/yonetim/topluluk/1/onayla", data={"_csrf": self.token(a)}).status_code, 404)

    def test_membership_roles_and_post_permissions(self):
        u = self.client("kurucu@x.com")
        self.kur(u)
        self.onayla()
        slug = self.slug()
        m = self.client("uye@x.com")
        self.assertEqual(self.paylas(m, slug).status_code, 404)  # üye değil
        m.post(f"/topluluk/{slug}/katil", data={"_csrf": self.token(m)})
        self.assertIn("Üyesin", m.get(f"/topluluk/{slug}").get_data(as_text=True))
        self.assertEqual(self.paylas(m, slug).status_code, 404)  # üye ama yönetici değil
        # kurucu tek yöneticiyken üyeler varsa ayrılamaz
        u.post(f"/topluluk/{slug}/ayril", data={"_csrf": self.token(u)})
        with self.app.app_context():
            from app import repository as repo
            self.assertEqual(repo.member_role(1, 1), "yonetici")
            uid = repo.get_user_by_email("uye@x.com")["id"]
        self.assertEqual(m.post(f"/topluluk/{slug}/uye/1/yonetici", data={"_csrf": self.token(m)}).status_code, 404)
        u.post(f"/topluluk/{slug}/uye/{uid}/yonetici", data={"_csrf": self.token(u)})
        self.assertEqual(self.paylas(m, slug).status_code, 302)
        with self.app.app_context():
            self.assertEqual(len(repo.community_posts(1)), 1)

    def test_post_validation_comment_interest_and_escaping(self):
        u = self.client("kurucu@x.com")
        self.kur(u)
        self.onayla()
        slug = self.slug()
        for bad in ({"tarih": "2020-01-01"}, {"tarih": ""}, {"link": "javascript:alert(1)"}, {"tur": "reklam"}, {"icerik": "kısa"}):
            with self.subTest(bad=bad):
                self.paylas(u, slug, **bad)
        with self.app.app_context():
            from app import repository as repo
            self.assertEqual(repo.community_posts(1), [])
        self.paylas(u, slug, tur="duyuru", tarih="", baslik="Yeni dönem tanışma", icerik="<script>alert(1)</script> tanışma toplantımız var.")
        self.paylas(u, slug, tur="proje", baslik="TEKNOFEST takımına yazılımcı", icerik="Python bilen iki arkadaş arıyoruz, ROS bilgisi artı.")
        html = self.app.test_client().get("/gonderi/1").get_data(as_text=True)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;", html)
        o = self.client("ogr@x.com")
        o.post("/gonderi/2/yorum", data={"_csrf": self.token(o), "yorum": "Ben C++ ve ROS biliyorum, katılmak isterim!"})
        o.post("/gonderi/2/ilgi", data={"_csrf": self.token(o)})
        page = o.get("/gonderi/2").get_data(as_text=True)
        self.assertIn("Ben C++ ve ROS biliyorum", page)
        self.assertIn("İlgileniyorum · 1", page)
        for i in range(6):
            o.post("/gonderi/2/yorum", data={"_csrf": self.token(o), "yorum": f"Ek yorum numarası {i}"})
        with self.app.app_context():
            self.assertEqual(len(repo.post_comments(2)), 5)  # saatte 5 yorum
        feed = self.app.test_client().get("/topluluklar").get_data(as_text=True)
        self.assertIn("TEKNOFEST takımına yazılımcı", feed)

    def test_reports_hide_and_admin_restore(self):
        u = self.client("kurucu@x.com")
        self.kur(u)
        self.onayla()
        self.paylas(u, self.slug())
        for i in range(3):
            r = self.client(f"r{i}@x.com")
            r.post("/gonderi/1/sikayet", data={"_csrf": self.token(r)})
        self.assertEqual(self.app.test_client().get("/gonderi/1").status_code, 404)
        a = self.client("admin@x.com")
        self.assertIn("Kampüs şikayetleri", a.get("/yonetim").get_data(as_text=True))
        a.post("/yonetim/kampus/gonderi/1/geri-al", data={"_csrf": self.token(a)})
        self.assertEqual(self.app.test_client().get("/gonderi/1").status_code, 200)

    def test_delete_permissions(self):
        u = self.client("kurucu@x.com")
        self.kur(u)
        self.onayla()
        self.paylas(u, self.slug())
        o = self.client("ogr@x.com")
        o.post("/gonderi/1/yorum", data={"_csrf": self.token(o), "yorum": "Harika bir etkinlik olacak."})
        x = self.client("x@x.com")
        self.assertEqual(x.post("/gonderi/1/sil", data={"_csrf": self.token(x)}).status_code, 404)
        self.assertEqual(x.post("/kampus-yorum/1/sil", data={"_csrf": self.token(x)}).status_code, 404)
        u.post("/kampus-yorum/1/sil", data={"_csrf": self.token(u)})  # topluluk yöneticisi yorumu silebilir
        u.post("/gonderi/1/sil", data={"_csrf": self.token(u)})
        self.assertEqual(self.app.test_client().get("/gonderi/1").status_code, 404)

    def test_campus_content_stays_in_its_own_section(self):
        u = self.client("kurucu@x.com")
        self.kur(u)
        self.onayla()
        self.paylas(u, self.slug(), baslik="Kampüs Robot Atölyesi")
        c = self.app.test_client()
        for url in ("/", "/etkinlikler", "/tum-firsatlar", "/programlar"):
            with self.subTest(url=url):
                self.assertNotIn("Kampüs Robot Atölyesi", c.get(url).get_data(as_text=True))
        self.assertIn("Kampüs Robot Atölyesi", c.get("/topluluklar").get_data(as_text=True))


class KampusDemoTests(unittest.TestCase):
    """Örnek topluluklar: etiketli yüklenir, örnek kişiler giriş yapamaz, --demo-sil ile temizlenir."""

    def setUp(self):
        tmp = Path(tempfile.mkdtemp())
        self.app = create_app({"TESTING": True, "SECRET_KEY": "t", "DATABASE_PATH": str(tmp / "t.db"), "SEED_DEMO": True,
                               "GORSEL_DIR": str(tmp / "g")})
        self.dir = tmp / "g"

    def test_seeded_labelled_and_removable(self):
        from app import repository as repo
        c = self.app.test_client()
        html = c.get("/topluluklar").get_data(as_text=True)
        self.assertIn("Robotik ve Otonom Sistemler Topluluğu", html)
        self.assertIn("gerçek topluluklar değildir", html)
        self.assertIn("Örnek", html)
        with self.app.app_context():
            self.assertEqual(len(repo.list_communities()), 5)
            self.assertTrue(all(x["is_demo"] for x in repo.list_communities()))
            feed = repo.campus_feed()
            self.assertEqual(len(feed), 6)
            self.assertTrue(all(p["tarih"] == "" or p["tarih"] >= date.today().isoformat() for p in feed))
        self.assertEqual(len(list(self.dir.glob("*.jpg"))), 1)
        # örnek kişi parolası bilinmiyor; giriş yapılamaz
        t = csrf_from(c.get("/login").get_data(as_text=True))
        r = c.post("/login", data={"_csrf": t, "email": "elif.yilmaz@ornek.invalid", "sifre": "parola1234"})
        self.assertNotEqual(r.status_code, 302)
        # yeniden başlatınca çoğalmaz, geçmiş tarihler ileri alınır
        with self.app.app_context():
            from app.services import kampus_demo
            self.assertEqual(kampus_demo.seed(), 0)
            repo.get_db().execute("UPDATE community_posts SET tarih = '2020-01-01' WHERE tarih != ''")
            repo.get_db().commit()
            kampus_demo.roll_dates()
            self.assertEqual(repo.get_db().execute("SELECT COUNT(*) FROM community_posts WHERE tarih != '' AND tarih < ?",
                                                   (date.today().isoformat(),)).fetchone()[0], 0)
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
        import ilan_ekle
        ilan_ekle.delete_demo(self.app)
        with self.app.app_context():
            self.assertEqual(repo.list_communities(), [])
            self.assertIsNone(repo.get_user_by_email("elif.yilmaz@ornek.invalid"))
            self.assertEqual(repo.get_db().execute("SELECT COUNT(*) FROM community_posts").fetchone()[0], 0)
        self.assertEqual(list(self.dir.glob("*.jpg")), [])


class YapayZekaAsistanTests(unittest.TestCase):
    """Gemini asistanı: sahte bir Gemini ile (gerçek ağa çıkmadan)."""
    register_login = DetailAndProfileTests.register_login

    def setUp(self):
        tmp = Path(tempfile.mkdtemp())
        self.app = create_app({"TESTING": True, "SECRET_KEY": "t", "DATABASE_PATH": str(tmp / "t.db"), "SEED_DEMO": True,
                               "GORSEL_DIR": str(tmp / "g"), "GEMINI_API_KEY": "test-anahtar", "ASISTAN_KISI_GUNLUK": 5})
        self.c = self.app.test_client()
        self.calls = []

    def fake(self, metin="Şu ilanlara bak.", ids=None, raise_=None):
        def transport(url, body, key, timeout):
            self.calls.append({"url": url, "body": body, "key": key})
            if raise_:
                from app.services.ai_asistan import AIHatasi
                raise AIHatasi(raise_)
            return {"candidates": [{"content": {"parts": [{"text": json.dumps({"metin": metin, "ilan_idleri": ids or []})}]}}]}
        self.app.extensions["gemini_transport"] = transport

    def ask(self, c, msg, gecmis=None):
        tok = re.search(r'var CSRF = "([^"]+)"', c.get("/asistan").get_data(as_text=True)).group(1)
        return c.post("/asistan/sor", json={"mesaj": msg, "gecmis": gecmis or []}, headers={"X-CSRF-Token": tok}).get_json()

    def test_ai_answer_keeps_only_real_listing_ids(self):
        with self.app.app_context():
            from app import repository as repo
            real = repo.active_opportunities()[0]["id"]
        self.fake("Bu bursa bakabilirsin.", [real, 999999])
        r = self.ask(self.c, "burs öner")
        self.assertEqual(r["kaynak"], "ai")
        self.assertEqual(r["text"], "Bu bursa bakabilirsin.")
        self.assertEqual([x["id"] for x in r["items"]], [real])  # uydurma id atıldı
        body = self.calls[0]["body"]
        self.assertEqual(self.calls[0]["key"], "test-anahtar")
        self.assertIn("gemini-3.5-flash", self.calls[0]["url"])
        sistem = body["system_instruction"]["parts"][0]["text"]
        self.assertIn("SİTE BİLGİSİ", sistem)
        self.assertIn(f"[id={real}]", sistem)
        self.assertEqual(body["generationConfig"]["responseMimeType"], "application/json")

    def test_personal_data_never_sent(self):
        self.fake()
        u = self.app.test_client()
        self.register_login(u, "gizli.kisi@x.com")
        with self.app.app_context():
            from app import repository as repo
            uid = repo.get_user_by_email("gizli.kisi@x.com")["id"]
            repo.update_profile(uid, "Gizli Kişi", "ODTÜ", "Hukuk", "3", 3.17)
        self.ask(u, "maile yaz ali@ornek.com, tel 0532 123 45 67, tc 12345678901 hukuk bursu",
                 gecmis=[{"rol": "kullanici", "metin": "beni 05551234567 ara"}, {"rol": "asistan", "metin": "Tamam."}])
        dump = json.dumps(self.calls[0]["body"], ensure_ascii=False)
        for secret in ("ali@ornek.com", "0532 123 45 67", "12345678901", "05551234567", "gizli.kisi@x.com", "Gizli Kişi", "3.17"):
            self.assertNotIn(secret, dump, secret)
        self.assertIn("Kullanıcının bölümü: Hukuk", dump)
        roles = [c["role"] for c in self.calls[0]["body"]["contents"]]
        self.assertEqual(roles, ["user", "model", "user"])

    def test_community_content_not_in_context(self):
        self.fake()
        self.ask(self.c, "etkinlik var mı")
        self.assertNotIn("Arduino ile ilk robotun", json.dumps(self.calls[0]["body"], ensure_ascii=False))

    def test_fallbacks(self):
        self.fake(raise_="HTTP 500")
        r = self.ask(self.c, "staj")
        self.assertEqual(r["kaynak"], "kural")
        self.assertTrue(r["items"])
        # model thinkingConfig desteklemezse ayarsız tekrar dener
        seen = []

        def picky(url, body, key, timeout):
            seen.append(dict(body["generationConfig"]))
            from app.services.ai_asistan import AIHatasi
            if "thinkingConfig" in body["generationConfig"]:
                raise AIHatasi("HTTP 400")
            return {"candidates": [{"content": {"parts": [{"text": '{"metin": "tamam", "ilan_idleri": []}'}]}}]}
        self.app.extensions["gemini_transport"] = picky
        self.assertEqual(self.ask(self.c, "merhaba")["kaynak"], "ai")
        self.assertEqual(len(seen), 2)
        # bozuk JSON -> kural tabanlı
        self.app.extensions["gemini_transport"] = lambda *a: {"candidates": [{"content": {"parts": [{"text": "düz metin"}]}}]}
        self.assertEqual(self.ask(self.c, "burs")["kaynak"], "kural")

    def test_no_key_uses_rules_and_daily_limit(self):
        self.app.config["GEMINI_API_KEY"] = ""
        self.assertEqual(self.ask(self.c, "burs")["kaynak"], "kural")
        self.assertNotIn("Yapay zekâ destekli", self.c.get("/").get_data(as_text=True))
        self.app.config["GEMINI_API_KEY"] = "k"
        self.assertIn("Yapay zekâ destekli", self.c.get("/").get_data(as_text=True))
        self.fake()
        kinds = [self.ask(self.c, f"soru {i}")["kaynak"] for i in range(7)]
        self.assertEqual(kinds, ["ai"] * 5 + ["kural"] * 2)
        self.assertIn("sınırına ulaşıldı", self.ask(self.c, "burs")["text"])

    def test_scrub_function(self):
        from app.services.ai_asistan import temizle
        t = temizle("a@b.co +90 532 111 22 33 TR33 0006 1005 1978 6457 8413 26 ve 10987654321")
        self.assertNotIn("a@b.co", t)
        self.assertNotIn("532 111", t)
        self.assertNotIn("10987654321", t)
        self.assertNotIn("0006 1005", t)


class BolumFiltresiTests(unittest.TestCase):
    """Staj sayfasındaki aranabilir bölüm filtresi."""

    def setUp(self):
        self.app = make_app()
        self.c = self.app.test_client()

    def test_list_complete_and_unique(self):
        from app.services import bolumler
        names = [b for g in bolumler.gruplar() for b in g["bolumler"]]
        self.assertGreaterEqual(len(names), 200)
        self.assertEqual(len(names), len(set(names)))
        for must in ("Bilgisayar Mühendisliği", "Hukuk", "Tıp", "Psikoloji", "Mimarlık", "Veteriner Hekimliği", "Bilgisayar Programcılığı"):
            self.assertIn(must, names)

    def test_lookup_and_matching(self):
        from app.services import bolumler
        self.assertEqual(bolumler.bul("bilgisayar")["ad"], "Bilgisayar Mühendisliği")  # eski bağlantılar
        self.assertEqual(bolumler.bul("BİLGİSAYAR MÜHENDİSLİĞİ")["ad"], "Bilgisayar Mühendisliği")
        self.assertEqual(bolumler.bul("tıp")["ad"], "Tıp")
        self.assertIsNone(bolumler.bul("tümü"))
        self.assertEqual(bolumler.bul("kuantum")["anahtar"], ("kuantum",))  # listede yoksa serbest arama
        bm = bolumler.bul("Bilgisayar Mühendisliği")
        row = lambda **k: dict({"title": "", "tags": "", "description": "", "kategori": ""}, **k)
        self.assertTrue(bolumler.eslesir(row(title="Yazılım Stajı"), bm))
        self.assertTrue(bolumler.eslesir(row(tags="İŞKUR, Tüm Bölümler"), bm))   # tüm bölümler
        self.assertTrue(bolumler.eslesir(row(tags="Mühendislik"), bm))            # grup etiketi
        self.assertFalse(bolumler.eslesir(row(title="Hukuk Stajı", tags="Hukuk"), bm))
        self.assertFalse(bolumler.eslesir(row(description="mühendislik fakültesi binasında"), bolumler.bul("Hukuk")))

    def test_staj_page_combobox_and_filter(self):
        html = self.c.get("/stajlar").get_data(as_text=True)
        self.assertIn('class="bolum-sec', html)
        self.assertIn("static/bolum_sec.js", html)
        self.assertIn("Veteriner Hekimli", html)  # gruplu liste sayfada (JSON; Türkçe harfler \\u ile kodlanır)
        self.assertNotIn('<select name="bolum"', html)
        r = self.c.get("/stajlar?bolum=hukuk").get_data(as_text=True)
        self.assertIn('value="Hukuk"', r)
        with self.app.app_context():
            from app import repository as repo
            from app.services import bolumler
            staj = [o for o in repo.active_opportunities() if "staj" in o["kategori"].lower()]
            beklenen = [o for o in staj if bolumler.eslesir(o, bolumler.bul("Hukuk"))]
        self.assertTrue(beklenen)
        for o in beklenen:
            self.assertIn(f"/ilan/{o['id']}", r)


class KaliciVeriTests(unittest.TestCase):
    """Veritabanı ve .env proje klasörünün dışında kalır; yeni zip açınca kaybolmaz."""

    def test_ilk_calistirmada_tasir_sonra_dokunmaz(self):
        import config
        tmp = Path(tempfile.mkdtemp())
        proje, veri = tmp / "proje", tmp / "veri"
        (proje / "instance" / "uploads" / "3").mkdir(parents=True)
        (proje / ".env").write_text("SECRET_KEY=eski\n", encoding="utf-8")
        (proje / "instance" / "firsat_pusulasi.db").write_bytes(b"hesaplarim")
        (proje / "instance" / "uploads" / "3" / "cv.pdf").write_bytes(b"x")
        self.assertEqual(config.kalici_hazirla(veri, proje), [".env", "veritabanı"])
        self.assertEqual((veri / "firsat_pusulasi.db").read_bytes(), b"hesaplarim")
        self.assertTrue((veri / "uploads" / "3" / "cv.pdf").exists())
        # Yeni zip açıldı: proje klasöründe başka bir veritabanı ve .env var -> kalıcı olanlar ezilmez.
        (proje / ".env").write_text("SECRET_KEY=yeni\n", encoding="utf-8")
        (proje / "instance" / "firsat_pusulasi.db").write_bytes(b"bos")
        self.assertEqual(config.kalici_hazirla(veri, proje), [])
        self.assertEqual((veri / "firsat_pusulasi.db").read_bytes(), b"hesaplarim")
        self.assertIn("eski", (veri / ".env").read_text(encoding="utf-8"))

    def test_varsayilan_yollar_proje_disinda(self):
        import os
        import config
        for anahtar in ("DATABASE_PATH", "UPLOAD_DIR", "GORSEL_DIR"):
            yol = Path(getattr(config.Config, anahtar))
            if anahtar in os.environ:
                continue
            self.assertNotIn(config.BASE_DIR, yol.parents, anahtar)


class AsistanYardimTests(unittest.TestCase):
    def test_rule_assistant_answers_site_questions_with_links(self):
        from app.services import assistant
        r = assistant.answer("CV nasıl hazırlanır?", [], None)
        self.assertTrue(any(l["url"] == "/rehber/cv-hazirlama" for l in r["links"]))
        r = assistant.answer("Akademik Pusula nedir", [], None)
        self.assertEqual(r["links"][0]["url"], "/sss/akademik-pusula-nedir")
        self.assertNotIn("links", assistant.answer("yaklaşan burslar", [], None))

    def test_reason_is_reported_and_model_falls_back(self):
        from app.services import ai_asistan
        tmp = tempfile.mkdtemp()
        app = create_app({"TESTING": True, "SECRET_KEY": "t", "DATABASE_PATH": str(Path(tmp) / "t.db"), "SEED_DEMO": True,
                          "GEMINI_API_KEY": "k", "GEMINI_MODEL": "yok-model"})
        c = app.test_client()
        c.get("/")
        with c.session_transaction() as s:
            tok = s.get("_csrf") or s.get("csrf_token")
        gorulen = []

        def transport(url, body, key, timeout):
            gorulen.append(url.split("/models/")[1].split(":")[0])
            if "yok-model" in url:
                raise ai_asistan.AIHatasi("HTTP 404")
            return {"candidates": [{"content": {"parts": [{"text": json.dumps({"metin": "Merhaba!", "ilan_idleri": []})}]}}]}
        app.extensions["gemini_transport"] = transport
        r = c.post("/asistan/sor", json={"mesaj": "selam"}, headers={"X-CSRF-Token": tok}).get_json()
        self.assertEqual((r["kaynak"], r["text"]), ("ai", "Merhaba!"))
        self.assertEqual(gorulen, ["yok-model", "gemini-3.5-flash-lite"])

        def bozuk(url, body, key, timeout):
            raise ai_asistan.AIHatasi("HTTP 500")
        app.extensions["gemini_transport"] = bozuk
        r = c.post("/asistan/sor", json={"mesaj": "selam"}, headers={"X-CSRF-Token": tok}).get_json()
        self.assertEqual((r["kaynak"], r["neden"]), ("kural", "hata"))


class UniversiteVeUygunTests(unittest.TestCase):
    register_login = DetailAndProfileTests.register_login
    token = DetailAndProfileTests.token

    def make(self, key=""):
        tmp = tempfile.mkdtemp()
        app = create_app({"TESTING": True, "SECRET_KEY": "t", "DATABASE_PATH": str(Path(tmp) / "t.db"), "SEED_DEMO": False,
                          "GEMINI_API_KEY": key})
        return app, app.test_client()

    def test_university_list_and_canonical_name(self):
        from app import universiteler
        self.assertGreater(len(universiteler.LISTE), 150)
        self.assertEqual(universiteler.kanonik("trakya universitesi"), "Trakya Üniversitesi")
        self.assertEqual(universiteler.kanonik("Bilinmeyen Kolej"), "Bilinmeyen Kolej")  # listede yoksa olduğu gibi
        self.assertTrue(universiteler.ayni("Trakya Üniversitesi", "TRAKYA UNIVERSITESI"))

    def test_register_and_profile_offer_list_and_normalize(self):
        app, c = self.make()
        html = c.get("/register").get_data(as_text=True)
        self.assertIn('list="uni-listesi"', html)
        self.assertIn('<option value="Trakya Üniversitesi">', html)
        c.post("/register", data={"_csrf": csrf_from(html), "ad_soyad": "Ali Veli", "email": "a@b.com", "sifre": "parola1234",
                                  "universite": "trakya universitesi", "bolum": "Bilgisayar", "sinif": "2"})
        with app.app_context():
            self.assertEqual(repo.get_user(1)["universite"], "Trakya Üniversitesi")

    def test_communities_default_to_own_university(self):
        app, c = self.make()
        with app.app_context():
            repo.create_user("Kurucu", "kurucu@x.com", "x")
            kurucu = repo.get_user_by_email("kurucu@x.com")["id"]
            for ad, uni in (("Trakya Robotik", "Trakya Üniversitesi"), ("ODTÜ Yazılım", "Orta Doğu Teknik Üniversitesi")):
                repo.create_community(ad.lower().replace(" ", "-"), ad, uni, "Teknoloji", "Açıklama " * 5, kurucu)
            db = repo.get_db()
            db.execute("UPDATE communities SET durum = 'onaylandi'"); db.commit()
        html = c.get("/register").get_data(as_text=True)
        c.post("/register", data={"_csrf": csrf_from(html), "ad_soyad": "Ali Veli", "email": "a@b.com", "sifre": "parola1234",
                                  "universite": "Trakya Üniversitesi", "bolum": "Bilgisayar", "sinif": "2"})
        c.post("/login", data={"_csrf": csrf_from(c.get("/login").get_data(as_text=True)), "email": "a@b.com", "sifre": "parola1234"})
        sayfa = c.get("/topluluklar").get_data(as_text=True)
        self.assertIn("Trakya Robotik", sayfa)
        self.assertNotIn("ODTÜ Yazılım", sayfa)
        self.assertIn("Tüm üniversiteleri gör", sayfa)
        hepsi = c.get("/topluluklar?universite=").get_data(as_text=True)
        self.assertIn("ODTÜ Yazılım", hepsi)
        self.assertIn("Trakya Robotik", hepsi)
        # giriş yapmamış ziyaretçi hepsini görür
        self.assertIn("ODTÜ Yazılım", self.app_anon(app).get("/topluluklar").get_data(as_text=True))

    @staticmethod
    def app_anon(app):
        return app.test_client()

    def test_past_listings_never_show_critical_badge_script(self):
        # Hata: tarih UTC gece yarısı okunduğu için dünün ilanı "-0 >= 0" ile kritik görünüyordu.
        for dosya in ("kategori.html", "index.html"):
            kaynak = (Path(__file__).resolve().parent.parent / "templates" / dosya).read_text(encoding="utf-8")
            self.assertNotIn("new Date(deadlineStr)", kaynak)
            self.assertIn("T00:00:00", kaynak)
            self.assertIn("Süresi doldu", kaynak)

    # --- Sana uygun ilanlar (yapay zekâ) ---
    def _ai_setup(self):
        app, c = self.make(key="k")
        gelen = []

        def transport(url, body, key, timeout):
            gelen.append(body["contents"][0]["parts"][0]["text"])
            ids = [int(x) for x in re.findall(r"\[id=(\d+)\]", gelen[-1])]
            cevap = {"ozet": "Bilgisayar bölümüne uygun ilanlar.", "oneriler": [{"id": ids[0], "neden": "Bölümüne yönelik."}, {"id": 99999, "neden": "uydurma"}]}
            return {"candidates": [{"content": {"parts": [{"text": json.dumps(cevap)}]}}]}
        app.extensions["gemini_transport"] = transport
        gelecek = (date.today() + timedelta(days=20)).isoformat()
        with app.app_context():
            repo.add_opportunity("Yazılım Staj Programı Gerçek", "Staj", gelecek, "https://k.org/a", "", "Yazılım")
            repo.add_opportunity("Yüksek Not Şartlı Burs Programı", "Burs", gelecek, "https://k.org/b", "", "Burs", min_gpa=3.9)
        html = c.get("/register").get_data(as_text=True)
        c.post("/register", data={"_csrf": csrf_from(html), "ad_soyad": "Ayşe Gizli", "email": "gizli@x.com", "sifre": "parola1234",
                                  "universite": "Trakya Üniversitesi", "bolum": "Bilgisayar Mühendisliği", "sinif": "3", "gpa": "2.5"})
        c.post("/login", data={"_csrf": csrf_from(c.get("/login").get_data(as_text=True)), "email": "gizli@x.com", "sifre": "parola1234"})
        return app, c, gelen

    def test_ai_ranks_validates_ids_and_protects_privacy(self):
        app, c, gelen = self._ai_setup()
        sayfa = c.get("/sana-uygun").get_data(as_text=True)
        self.assertIn("Yapay zekâ önerisi", sayfa)
        self.assertIn("Yazılım Staj Programı Gerçek", sayfa)
        self.assertIn("Bölümüne yönelik.", sayfa)
        self.assertNotIn("uydurma", sayfa)  # listede olmayan id atıldı
        istek = gelen[0]
        self.assertIn("Bilgisayar Mühendisliği", istek)
        for gizli in ("Ayşe", "gizli@x.com", "Trakya", "2.5"):
            self.assertNotIn(gizli, istek)
        self.assertNotIn("Yüksek Not Şartlı", istek)  # not şartını tutmayan ilan Gemini'ye hiç gitmedi

    def test_ai_result_is_cached(self):
        app, c, gelen = self._ai_setup()
        c.get("/sana-uygun"); c.get("/sana-uygun"); c.get("/sana-uygun")
        self.assertEqual(len(gelen), 1)

    def test_ai_failure_falls_back_to_department_matching(self):
        app, c, gelen = self._ai_setup()

        def bozuk(url, body, key, timeout):
            raise __import__("app.services.ai_asistan", fromlist=["x"]).AIHatasi("HTTP 500")
        app.extensions["gemini_transport"] = bozuk
        sayfa = c.get("/sana-uygun").get_data(as_text=True)
        self.assertEqual(c.get("/sana-uygun").status_code, 200)
        self.assertNotIn("Yapay zekâ önerisi", sayfa)
        self.assertIn("basit eşleştirme", sayfa)

    def test_without_key_uses_rule_matching_silently(self):
        app, c = self.make(key="")
        self.register_login(c)
        sayfa = c.get("/sana-uygun").get_data(as_text=True)
        self.assertEqual(c.get("/sana-uygun").status_code, 200)
        self.assertNotIn("Yapay zekâ önerisi", sayfa)
        self.assertNotIn("basit eşleştirme", sayfa)


class GroqSaglayiciTests(unittest.TestCase):
    """Sohbet: Groq önce, Gemini yedek, kural tabanlı son çare; genel sorulara da cevap."""

    def make(self, **cfg):
        from app.services import ai_asistan
        ai_asistan._GROQ_YOK.clear()
        tmp = tempfile.mkdtemp()
        app = create_app(dict({"TESTING": True, "SECRET_KEY": "t", "DATABASE_PATH": str(Path(tmp) / "t.db"), "SEED_DEMO": True,
                               "GROQ_API_KEY": "g", "GEMINI_API_KEY": "k"}, **cfg))
        c = app.test_client()
        c.get("/")
        with c.session_transaction() as s:
            tok = s.get("_csrf") or s.get("csrf_token")
        return app, c, tok

    @staticmethod
    def groq_cevap(metin, ids=(), duz=False):
        icerik = metin if duz else json.dumps({"metin": metin, "ilan_idleri": list(ids)})
        return {"choices": [{"message": {"content": icerik}}]}

    @staticmethod
    def gemini_cevap(metin):
        return {"candidates": [{"content": {"parts": [{"text": json.dumps({"metin": metin, "ilan_idleri": []})}]}}]}

    def sor(self, c, tok, mesaj="Python'da liste nedir?"):
        return c.post("/asistan/sor", json={"mesaj": mesaj}, headers={"X-CSRF-Token": tok}).get_json()

    def test_groq_is_used_first_and_answers_general_questions(self):
        from app.services import ai_asistan
        app, c, tok = self.make()
        gorulen = {"groq": [], "gemini": 0}

        def groq_t(url, body, key, timeout):
            gorulen["groq"].append(body)
            return self.groq_cevap("Liste, sıralı bir veri yapısıdır.", ids=[99999])  # uydurma id atılmalı

        def gemini_t(url, body, key, timeout):
            gorulen["gemini"] += 1
            return self.gemini_cevap("gemini")
        app.extensions["groq_transport"], app.extensions["gemini_transport"] = groq_t, gemini_t
        r = self.sor(c, tok)
        self.assertEqual((r["kaynak"], r["saglayici"], r["text"]), ("ai", "groq", "Liste, sıralı bir veri yapısıdır."))
        self.assertEqual(r["items"], [])
        self.assertEqual(gorulen["gemini"], 0)
        govde = gorulen["groq"][0]
        self.assertEqual(govde["messages"][0]["role"], "system")
        self.assertIn("genel bir yapay zekâ", govde["messages"][0]["content"])  # genel sorulara cevap veren talimat
        self.assertNotIn("yardımcı olamayacağını", govde["messages"][0]["content"])
        self.assertEqual(govde["messages"][-1], {"role": "user", "content": "Python'da liste nedir?"})
        self.assertEqual(govde["response_format"], {"type": "json_object"})

    def test_falls_back_to_gemini_then_rules(self):
        from app.services import ai_asistan
        app, c, tok = self.make()

        def bozuk(url, body, key, timeout):
            raise ai_asistan.AIHatasi("HTTP 500")
        app.extensions["groq_transport"] = bozuk
        app.extensions["gemini_transport"] = lambda u, b, k, t: self.gemini_cevap("Gemini cevabı")
        r = self.sor(c, tok)
        self.assertEqual((r["saglayici"], r["text"]), ("gemini", "Gemini cevabı"))
        app.extensions["gemini_transport"] = bozuk
        r = self.sor(c, tok, "yaklaşan burslar")
        self.assertEqual((r["kaynak"], r["neden"]), ("kural", "hata"))

    def test_groq_model_fallback_and_plain_text_and_json_mode_retry(self):
        from app.services import ai_asistan
        app, c, tok = self.make(GROQ_MODEL="eski-model")
        modeller, modlar = [], []

        def groq_t(url, body, key, timeout):
            modeller.append(body["model"]); modlar.append("response_format" in body)
            if body["model"] == "eski-model":
                raise ai_asistan.AIHatasi('HTTP 404 {"error":"model_not_found"}')
            if "response_format" in body:  # bu model JSON modunu desteklemiyor: biçimsiz yeniden denenmeli
                raise ai_asistan.AIHatasi("HTTP 400 json_object desteklenmiyor")
            return self.groq_cevap("Düz metin cevap, JSON değil.", duz=True)
        app.extensions["groq_transport"] = groq_t
        r = self.sor(c, tok)
        self.assertEqual(r["text"], "Düz metin cevap, JSON değil.")
        self.assertEqual(modeller, ["eski-model", "openai/gpt-oss-120b", "openai/gpt-oss-120b"])
        self.assertEqual(modlar, [True, True, False])
        modeller.clear()
        self.sor(c, tok)  # 404 veren model bu süreçte bir daha denenmez
        self.assertNotIn("eski-model", modeller)

    def test_markdown_marks_are_stripped(self):
        from app.services import ai_asistan
        self.assertEqual(ai_asistan.duz_metin("# Başlık\n1. **Kişisel Bilgiler**: ad\n- **x** y"), "Başlık\n1. Kişisel Bilgiler: ad\n- x y")

    def test_groq_recommends_only_listed_ilanlar(self):
        app, c, tok = self.make()
        with app.app_context():
            ilan = repo.active_opportunities()[0]
        app.extensions["groq_transport"] = lambda u, b, k, t: self.groq_cevap("Bunu öneririm.", ids=[ilan["id"], 88888])
        r = self.sor(c, tok, "yaklaşan ilanlar")
        self.assertEqual([i["id"] for i in r["items"]], [ilan["id"]])

    def test_provider_order_is_configurable_and_privacy_kept(self):
        app, c, tok = self.make(ASISTAN_SIRA="gemini,groq")
        gelen = []
        app.extensions["gemini_transport"] = lambda u, b, k, t: (gelen.append(json.dumps(b)), self.gemini_cevap("g"))[1]
        app.extensions["groq_transport"] = lambda u, b, k, t: self.groq_cevap("groq")
        r = self.sor(c, tok, "mailim ali@x.com telefonum 0532 111 22 33")
        self.assertEqual(r["saglayici"], "gemini")
        self.assertNotIn("ali@x.com", gelen[0])
        self.assertNotIn("0532", gelen[0])

    def test_only_groq_key_and_no_key(self):
        app, c, tok = self.make(GEMINI_API_KEY="")
        app.extensions["groq_transport"] = lambda u, b, k, t: self.groq_cevap("Sadece Groq.")
        self.assertEqual(self.sor(c, tok)["saglayici"], "groq")
        self.assertIn("Groq", c.get("/kvkk").get_data(as_text=True))
        self.assertIn("Yapay zekâ asistanı", c.get("/kvkk").get_data(as_text=True))
        app2, c2, tok2 = self.make(GEMINI_API_KEY="", GROQ_API_KEY="")
        self.assertEqual(self.sor(c2, tok2, "yaklaşan burslar")["neden"], "anahtar")
        self.assertNotIn("servisine gönderilir", c2.get("/").get_data(as_text=True))
        self.assertNotIn("Yapay zekâ asistanı</h2>", c2.get("/kvkk").get_data(as_text=True))

    def test_sana_uygun_works_with_groq(self):
        app, c, tok = self.make(GEMINI_API_KEY="")
        gelecek = (date.today() + timedelta(days=20)).isoformat()
        with app.app_context():
            ilan_id, _ = repo.add_opportunity("Yazılım Staj Programı Gerçek", "Staj", gelecek, "https://k.org/a", "", "Yazılım")
        icerik = json.dumps({"ozet": "Özet", "oneriler": [{"id": ilan_id, "neden": "Bölümüne uygun."}]})
        app.extensions["groq_transport"] = lambda u, b, k, t: {"choices": [{"message": {"content": icerik}}]}
        c.post("/register", data={"_csrf": csrf_from(c.get("/register").get_data(as_text=True)), "ad_soyad": "Ayşe Gizli",
                                  "email": "g@x.com", "sifre": "parola1234", "universite": "Trakya Üniversitesi",
                                  "bolum": "Bilgisayar", "sinif": "3"})
        c.post("/login", data={"_csrf": csrf_from(c.get("/login").get_data(as_text=True)), "email": "g@x.com", "sifre": "parola1234"})
        sayfa = c.get("/sana-uygun").get_data(as_text=True)
        self.assertIn("Yapay zekâ önerisi", sayfa)
        self.assertIn("Bölümüne uygun.", sayfa)


class KategoriDuzeniTests(unittest.TestCase):
    """Kategoriler: Staj, Burs, Yarışma, Etkinlikler, Gönüllülük & Değişim (Projeler/TEKNOFEST etiketi yok)."""

    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.app = create_app({"TESTING": True, "SECRET_KEY": "t", "DATABASE_PATH": str(Path(tmp) / "t.db"), "SEED_DEMO": False})
        self.c = self.app.test_client()
        self.gelecek = (date.today() + timedelta(days=30)).isoformat()
        with self.app.app_context():
            for baslik, kat in (("Ulusal Algoritma Yarışması Finali", "Yarışma"), ("TEKNOFEST Roket Yarışması Başvurusu", "Yarışma"),
                                ("Erasmus+ Öğrenim Hareketliliği Çağrısı", "Gönüllülük & Değişim"),
                                ("Avrupa Gönüllülük Projesi Çağrısı", "Gönüllülük & Değişim"),
                                ("TÜBİTAK 2209-A Araştırma Desteği", "Burs & Devlet Desteği"),
                                ("Yazılım Staj Programı Gerçek", "Staj & Yazılım")):
                repo.add_opportunity(baslik, kat, self.gelecek, "https://k.org/" + str(abs(hash(baslik)) % 10000))

    def test_yarismalar_and_gonulluluk_pages(self):
        y = self.c.get("/yarismalar").get_data(as_text=True)
        self.assertIn("Ulusal Algoritma Yarışması Finali", y)
        self.assertIn("TEKNOFEST Roket Yarışması Başvurusu", y)
        self.assertNotIn("TÜBİTAK 2209-A", y)  # proje/araştırma desteği artık yarışma değil
        self.assertNotIn("Erasmus+", y)
        self.assertIn("<h1", y)
        self.assertIn(">Yarışmalar<", y)
        g = self.c.get("/gonulluluk").get_data(as_text=True)
        self.assertIn("Erasmus+ Öğrenim Hareketliliği Çağrısı", g)
        self.assertIn("Avrupa Gönüllülük Projesi Çağrısı", g)
        self.assertNotIn("Ulusal Algoritma", g)
        self.assertNotIn("Yazılım Staj Programı", g)
        self.assertIn("Gönüllülük &amp; Değişim", g)

    def test_old_teknofest_address_redirects(self):
        r = self.c.get("/teknofest?search=roket")
        self.assertEqual(r.status_code, 301)
        self.assertTrue(r.headers["Location"].endswith("/yarismalar?search=roket"))

    def test_search_inside_new_pages_keeps_working(self):
        g = self.c.get("/gonulluluk?search=erasmus").get_data(as_text=True)
        self.assertIn("Erasmus+ Öğrenim", g)
        self.assertNotIn("Avrupa Gönüllülük Projesi", g)
        self.assertIn('action="/gonulluluk"', g)

    def test_home_and_footer_use_new_categories(self):
        h = self.c.get("/").get_data(as_text=True)
        for beklenen in ("/yarismalar", "/gonulluluk", "Gönüllülük &amp; Değişim"):
            self.assertIn(beklenen, h)
        for yasak in ("TEKNOFEST &amp; Projeler", "TEKNOFEST projesi", "Projeleri Keşfet", "Mühendislik Projeleri"):
            self.assertNotIn(yasak, h)

    def test_submit_form_offers_new_category_only(self):
        from app.blueprints import community
        self.assertIn("Gönüllülük & Değişim", community.TURLER)
        for eski in ("Proje Desteği", "TEKNOFEST"):
            self.assertNotIn(eski, community.TURLER)

    def test_program_catalog_matches_categories(self):
        import json as _j
        yol = Path(__file__).resolve().parent.parent / "data" / "programs.json"
        kataloglar = {p["slug"]: p for p in _j.loads(yol.read_text(encoding="utf-8"))}
        self.assertEqual(kataloglar["erasmus"]["kategori"], "Gönüllülük & Değişim")
        self.assertEqual(kataloglar["avrupa-dayanisma-birligi"]["kategori"], "Gönüllülük & Değişim")
        self.assertEqual(kataloglar["teknofest"]["kategori"] if "teknofest" in kataloglar else "Yarışma", "Yarışma")
        for p in kataloglar.values():
            self.assertNotIn("Proje Desteği", p["kategori"])
            self.assertNotIn("TEKNOFEST", p["kategori"])

    def test_cover_style_for_volunteer_and_exchange(self):
        from app.services import kapak
        self.assertEqual(kapak.bilgi("Gönüllülük & Değişim")["ikon"], "heart")
        self.assertEqual(kapak.bilgi("", "Erasmus+ Hareketliliği")["ikon"], "heart")


if __name__ == "__main__":
    unittest.main()


class AdminIlanTests(unittest.TestCase):
    """Yönetici yayındaki ilanları listeler, düzenler, kaldırır ve geri alır."""
    register_login = DetailAndProfileTests.register_login
    token = DetailAndProfileTests.token

    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.app = create_app({"TESTING": True, "SECRET_KEY": "t", "DATABASE_PATH": str(Path(tmp) / "t.db"),
                               "SEED_DEMO": True, "ADMIN_EMAILS": ["admin@x.com"]})
        self.c = self.app.test_client()
        self.register_login(self.c, "admin@x.com")
        self.future = (date.today() + timedelta(days=20)).isoformat()
        with self.app.app_context():
            self.opp_id, _ = repo.add_opportunity("Düzenlenecek Gerçek Burs", "Burs & Vakıf", self.future, "https://k.org/burs",
                                                  "Eski açıklama metni burada duruyor.", "Burs", kaynak_turu="")

    def form(self, **kw):
        d = {"_csrf": self.token(self.c), "title": "Düzenlenmiş Gerçek Burs", "kategori": "Burs & Devlet Desteği", "deadline": self.future,
             "link": "https://k.org/yeni", "description": "Yeni açıklama.", "tags": "Burs, TÜBİTAK", "min_gpa": "2,5", "kaynak_turu": "resmi"}
        d.update(kw)
        return d

    def test_only_admin_sees_pages(self):
        other = self.app.test_client()
        self.register_login(other, "u@x.com")
        for url in ("/yonetim/ilanlar", f"/yonetim/ilan/{self.opp_id}/duzenle"):
            self.assertEqual(other.get(url).status_code, 404)
            self.assertEqual(self.app.test_client().get(url).status_code, 302)  # giriş yapmamış
        self.assertEqual(other.post(f"/yonetim/ilan/{self.opp_id}/kaldir", data={"_csrf": self.token(other)}).status_code, 404)
        self.assertIn("İlanları yönet", self.c.get("/").get_data(as_text=True))
        self.assertNotIn("İlanları yönet", other.get("/").get_data(as_text=True))

    def test_list_filter_and_search(self):
        page = self.c.get("/yonetim/ilanlar?durum=aktif&q=Düzenlenecek").get_data(as_text=True)
        self.assertIn("Düzenlenecek Gerçek Burs", page)
        self.assertNotIn("Düzenlenecek Gerçek Burs", self.c.get("/yonetim/ilanlar?durum=gecmis").get_data(as_text=True))
        self.assertIn("Düzenlenecek Gerçek Burs", self.c.get("/yonetim/ilanlar?durum=dogrulanmamis").get_data(as_text=True))
        self.assertEqual(self.c.get("/yonetim/ilanlar?durum=saçma").status_code, 200)  # geçersiz filtre varsayılana düşer

    def test_edit_saves_every_field(self):
        r = self.c.post(f"/yonetim/ilan/{self.opp_id}/duzenle", data=self.form(dogrulandi="1"))
        self.assertEqual(r.status_code, 302)
        with self.app.app_context():
            o = repo.get_opportunity(self.opp_id)
            self.assertEqual((o["title"], o["kategori"], o["link"], o["tags"], o["min_gpa"], o["kaynak_turu"]),
                             ("Düzenlenmiş Gerçek Burs", "Burs & Devlet Desteği", "https://k.org/yeni", "Burs, TÜBİTAK", 2.5, "resmi"))
            self.assertEqual(o["verified_at"], date.today().isoformat())
        # min_gpa ve etiketleri boşaltmak mümkün
        self.c.post(f"/yonetim/ilan/{self.opp_id}/duzenle", data=self.form(min_gpa="", tags="", description=""))
        with self.app.app_context():
            o = repo.get_opportunity(self.opp_id)
            self.assertIsNone(o["min_gpa"])
            self.assertEqual((o["tags"], o["description"]), ("", ""))

    def test_edit_validation(self):
        url = f"/yonetim/ilan/{self.opp_id}/duzenle"
        for bad in (dict(link="javascript:alert(1)"), dict(title="kısa"), dict(deadline="yarın"), dict(min_gpa="7"),
                    dict(kaynak_turu="hile"), dict(kategori="")):
            self.assertEqual(self.c.post(url, data=self.form(**bad)).status_code, 400, bad)
        with self.app.app_context():
            self.assertEqual(repo.get_opportunity(self.opp_id)["title"], "Düzenlenecek Gerçek Burs")  # hiçbiri kaydedilmedi

    def test_edit_to_past_date_moves_to_archive_and_duplicates_blocked(self):
        self.c.post(f"/yonetim/ilan/{self.opp_id}/duzenle", data=self.form(deadline="2025-01-31"))
        self.assertIn("Düzenlenmiş Gerçek Burs", self.c.get("/gecmis").get_data(as_text=True))
        self.assertNotIn("Düzenlenmiş Gerçek Burs", self.c.get("/tum-firsatlar").get_data(as_text=True))
        with self.app.app_context():
            other, _ = repo.add_opportunity("Başka Burs İlanı Metni", "Burs", self.future, "https://k.org/baska")
        r = self.c.post(f"/yonetim/ilan/{other}/duzenle", data=self.form(title="Düzenlenmiş Gerçek Burs", deadline="2025-01-31", link="https://k.org/baska"))
        self.assertEqual(r.status_code, 400)
        self.assertIn("başka bir ilanda var", r.get_data(as_text=True))

    def test_remove_and_restore(self):
        h = {"_csrf": self.token(self.c)}
        self.assertEqual(self.c.post(f"/yonetim/ilan/{self.opp_id}/kaldir", data=h).status_code, 302)
        self.assertNotIn("Düzenlenecek Gerçek Burs", self.c.get("/tum-firsatlar").get_data(as_text=True))
        self.assertIn("Düzenlenecek Gerçek Burs", self.c.get("/yonetim/ilanlar?durum=kaldirilmis").get_data(as_text=True))
        self.c.post(f"/yonetim/ilan/{self.opp_id}/geri-al", data=h)
        self.assertIn("Düzenlenecek Gerçek Burs", self.c.get("/tum-firsatlar").get_data(as_text=True))

    def test_return_url_is_same_site_only(self):
        r = self.c.post(f"/yonetim/ilan/{self.opp_id}/duzenle", data=self.form(geri="https://kotu.example/x"))
        self.assertTrue(r.headers["Location"].endswith("/yonetim/ilanlar"))
        r = self.c.post(f"/yonetim/ilan/{self.opp_id}/duzenle", data=self.form(geri="//kotu.example"))
        self.assertTrue(r.headers["Location"].endswith("/yonetim/ilanlar"))
        r = self.c.post(f"/yonetim/ilan/{self.opp_id}/duzenle", data=self.form(geri=f"/ilan/{self.opp_id}"))
        self.assertTrue(r.headers["Location"].endswith(f"/ilan/{self.opp_id}"))
        self.assertIn("İlanı düzenle", self.c.get(f"/ilan/{self.opp_id}").get_data(as_text=True))  # detayda düzenle düğmesi

    def test_csrf_required(self):
        self.assertEqual(self.c.post(f"/yonetim/ilan/{self.opp_id}/kaldir").status_code, 400)
        self.assertEqual(self.c.post(f"/yonetim/ilan/{self.opp_id}/duzenle", data={k: v for k, v in self.form().items() if k != "_csrf"}).status_code, 400)


class ToplayiciIyilestirmeTests(unittest.TestCase):
    def test_www_farki_ve_haric(self):
        from datetime import date
        from app.collectors import htmlpage
        liste = ('<a href="https://tubitak.gov.tr/tr/duyuru/a-cagrisi">a</a>'
                 '<a href="/tr/duyuru/b-sonuclari">b</a>').encode()
        sayfalar = {
            "https://www.tubitak.gov.tr/tr/duyuru": liste,
            "https://tubitak.gov.tr/tr/duyuru/a-cagrisi": "<h1>2209 Çağrısı Açıldı</h1><p>Son başvuru tarihi: 15.12.2099</p>".encode(),
            "https://www.tubitak.gov.tr/tr/duyuru/b-sonuclari": "<h1>Başvuru Sonuçları Açıklandı</h1><p>Son başvuru: 15.12.2099</p>".encode(),
        }

        def fetcher(url):
            if url in sayfalar:
                return sayfalar[url]
            raise OSError("yok")
        src = {"url": "https://www.tubitak.gov.tr/tr/duyuru", "link_contains": "/tr/duyuru/", "haric": ["sonuç"], "kategori": "Burs"}
        ok, skipped = htmlpage.collect(src, fetcher, today=date(2026, 12, 3), pause=0)
        self.assertEqual([i["title"] for i in ok], ["2209 Çağrısı Açıldı"])
        self.assertTrue(any("hariç" in why for _, why in skipped))


class UniversiteEtkinlikTests(unittest.TestCase):
    def test_tarih_ve_toplama(self):
        from datetime import date
        from app.collectors import dates, etkinlik
        bugun = date(2026, 12, 3)
        self.assertEqual(dates.find_event_date("Etkinlik tarihi: 20.12.2026 saat 14:00", bugun), "2026-12-20")
        self.assertIsNone(dates.find_event_date("Etkinlik 01.10.2025 günü yapıldı", bugun))
        sayfalar = {
            "https://x.edu.tr/etkinlikler": b'<a href="/etkinlik/a">a</a><a href="/etkinlik/b">b</a>',
            "https://x.edu.tr/etkinlik/a": "<h1>Kariyer Günleri</h1><p>Tarih: 18 Aralık 2026</p>".encode(),
            "https://x.edu.tr/etkinlik/b": "<h1>Geçmiş Seminer</h1><p>Tarih: 01.01.2020</p>".encode(),
        }

        def fetcher(u):
            if u in sayfalar:
                return sayfalar[u]
            raise OSError("yok")
        ok, skipped = etkinlik.collect({"universite": "X Üniversitesi", "url": "https://x.edu.tr/etkinlikler",
                                        "link_contains": "/etkinlik/"}, fetcher, bugun, pause=0)
        self.assertEqual([(e["title"], e["date"]) for e in ok], [("Kariyer Günleri", "2026-12-18")])
        self.assertEqual(len(skipped), 1)

    register_login = DetailAndProfileTests.register_login
    token = DetailAndProfileTests.token

    def test_kuyruk_ve_yayin(self):
        tmp = tempfile.mkdtemp()
        app = create_app({"TESTING": True, "SECRET_KEY": "t", "DATABASE_PATH": str(Path(tmp) / "t.db"),
                          "SEED_DEMO": False, "ADMIN_EMAILS": ["admin@x.com"]})
        gelecek = (date.today() + timedelta(days=10)).isoformat()
        item = {"title": "Kariyer Günleri 2026", "date": gelecek, "link": "https://x.edu.tr/etkinlik/a",
                "description": "Açıklama", "location": "X Üniversitesi", "kategori": "Üniversite Etkinliği", "universite": "X Üniversitesi"}
        from app.services import pipeline
        with app.app_context():
            self.assertEqual(pipeline.ingest_events([item], {"universite": "X Üniversitesi"}), (1, 0))
            self.assertEqual(pipeline.ingest_events([item], {"universite": "X Üniversitesi"}), (0, 1))  # tekrar önerilmez
            qid = repo.queue_pending("etkinlik_aday")[0]["id"]
        c = app.test_client()
        self.register_login(c, "admin@x.com")
        self.assertIn("Üniversite etkinliği adayı", c.get("/yonetim/veri").get_data(as_text=True))
        r = c.post(f"/yonetim/veri/{qid}/etkinlik-yayinla", data={
            "_csrf": self.token(c), "title": "Kariyer Günleri 2026", "date": gelecek, "link": item["link"],
            "yer": "X Üniversitesi", "kategori": "Üniversite Etkinliği", "description": "Açıklama", "tags": "X"})
        self.assertEqual(r.status_code, 302)
        with app.app_context():
            self.assertTrue(any(e["title"] == "Kariyer Günleri 2026" and e["location"] == "X Üniversitesi" for e in repo.events()))


class BelgeSifrelemeZorunluTests(unittest.TestCase):
    """DOC_KEY yoksa kişisel belge yüklenemez (şifresiz saklama yok)."""
    register_login = DetailAndProfileTests.register_login
    token = DetailAndProfileTests.token

    def test_anahtar_yoksa_yukleme_kapali(self):
        import io
        tmp = tempfile.mkdtemp()
        app = create_app({"TESTING": True, "SECRET_KEY": "t", "DATABASE_PATH": str(Path(tmp) / "t.db"),
                          "SEED_DEMO": False, "DOC_KEY": ""})
        c = app.test_client()
        self.register_login(c, "a@x.com")
        self.assertIn("Belge yükleme şu an kapalı", c.get("/profil").get_data(as_text=True))
        r = c.post("/profil/belge", data={"_csrf": self.token(c), "tur": "cv", "dosya": (io.BytesIO(b"%PDF-1.4 x"), "cv.pdf")},
                   content_type="multipart/form-data", follow_redirects=True)
        self.assertIn("DOC_KEY", r.get_data(as_text=True))
        with app.app_context():
            self.assertEqual(repo.count_documents(1), 0)


class GizlilikMaskelemeTests(unittest.TestCase):
    """data/olcum/gizlilik_ornekleri.json: farklı yazım biçimlerinde kişisel veri yapay zekâya gitmeden silinir."""

    def test_ornekler(self):
        from app.services.ai_asistan import temizle
        ornekler = json.loads((Path(__file__).resolve().parent.parent / "data" / "olcum" / "gizlilik_ornekleri.json").read_text(encoding="utf-8"))
        for e in ornekler:
            cikti = temizle(e["metin"])
            for gizli in e["gizli"]:
                self.assertNotIn(gizli, cikti, e["ad"])
            if not e["gizli"]:
                self.assertEqual(cikti, e["metin"], e["ad"])  # zararsız metin bozulmamalı

    def test_tarih_ve_surum_bozulmaz(self):
        from app.services.ai_asistan import temizle
        for z in ("Son başvuru 15.12.2026 ve 20.12.2026", "3.2.1 sürümü 1234 5678 9012", "2024 2025 2026 yıllarında"):
            self.assertEqual(temizle(z), z)


class ToplamaGunluguTests(unittest.TestCase):
    """topla.py her çalışmada günlüğe yazar; yönetici 'yok say' nedenini seçebilir."""
    register_login = DetailAndProfileTests.register_login
    token = DetailAndProfileTests.token

    def test_gunluk_ve_red_nedeni(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
        import topla
        tmp = Path(tempfile.mkdtemp())
        app = create_app({"TESTING": True, "SECRET_KEY": "t", "DATABASE_PATH": str(tmp / "t.db"), "SEED_DEMO": False,
                          "ADMIN_EMAILS": ["admin@x.com"]})
        gelecek = (date.today() + timedelta(days=20)).strftime("%d.%m.%Y")
        sayfalar = {
            "https://k.org/duyurular": b'<a href="/duyuru/a">a</a><a href="/duyuru/b">b</a>',
            "https://k.org/duyuru/a": f"<h1>Staj Programı Başvuruları</h1><p>Son başvuru: {gelecek}</p>".encode(),
            "https://k.org/duyuru/b": "<h1>Genel Bilgilendirme Duyurusu</h1><p>Tarih yok</p>".encode(),
        }

        def fetcher(u):
            if u in sayfalar:
                return sayfalar[u]
            raise OSError("yok")
        gunluk = tmp / "g.csv"
        topla.run(app, [{"type": "html", "name": "K Kurumu", "url": "https://k.org/duyurular", "link_contains": "/duyuru/",
                         "kategori": "Staj & Kamu"}], fetcher, gunluk_yolu=gunluk)
        satirlar = gunluk.read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(len(satirlar), 2)  # başlık + 1 kaynak
        self.assertIn("K Kurumu,1,1,1,0", satirlar[1])
        c = app.test_client()
        self.register_login(c, "admin@x.com")
        with app.app_context():
            qid = repo.queue_pending("aday")[0]["id"]
        c.post(f"/yonetim/veri/{qid}/yoksay", data={"_csrf": self.token(c), "neden": "Yanlış tarih"})
        with app.app_context():
            row = repo.queue_get(qid)
            self.assertEqual(row["durum"], "yoksayildi")
            self.assertEqual(json.loads(row["veri"])["red_nedeni"], "Yanlış tarih")

