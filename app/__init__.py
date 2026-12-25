"""Akademik Pusula - Flask uygulama fabrikası (run.py -> create_app)."""

import secrets
import warnings
from datetime import date

from flask import Flask, render_template, session

from config import BASE_DIR, Config


def create_app(overrides=None):
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
    )
    app.config.from_object(Config)
    if overrides is None:
        # Gerçek çalıştırma (run.py / scripts): kalıcı veri klasörünü hazırla, eski kurulumdan taşı.
        from config import kalici_hazirla

        kalici_hazirla()
    if overrides:
        app.config.update(overrides)

    if not app.config.get("SECRET_KEY"):
        warnings.warn(
            "SECRET_KEY tanımlı değil; geçici anahtar üretildi. .env dosyasına sabit bir SECRET_KEY yazın.",
            stacklevel=2,
        )
        app.config["SECRET_KEY"] = secrets.token_hex(32)

    if not overrides:  # testlerde değil, gerçek başlatmada: ayarların okunup okunmadığını açıkça göster
        import config as _cfg
        print("[Akademik Pusula] .env: %s | yönetici e-postası: %d | yapay zekâ asistanı: %s" % (
            ", ".join(_cfg.ENV_YUKLENDI) or "BULUNAMADI (ayarlar okunmadı)", len(app.config.get("ADMIN_EMAILS", [])),
            " -> ".join(
                [n for n, k in (("Groq", "GROQ_API_KEY"), ("Gemini", "GEMINI_API_KEY")) if app.config.get(k)]
                if app.config.get("ASISTAN_SIRA", "groq,gemini").strip().lower().startswith("groq")
                else [n for n, k in (("Gemini", "GEMINI_API_KEY"), ("Groq", "GROQ_API_KEY")) if app.config.get(k)]
            ) or "anahtar yok -> kural tabanlı"))

    from . import db, repository, security, universiteler
    from .services import ai_asistan

    db.init_app(app)
    security.init_app(app)

    from .blueprints.account import bp as account_bp
    from .blueprints.auth import bp as auth_bp
    from .blueprints.public import bp as public_bp
    from .blueprints.tracking import bp as tracking_bp
    from .blueprints.comments import bp as comments_bp
    from .blueprints.community import bp as community_bp, is_admin
    from .blueprints.veri import bp as veri_bp
    from .blueprints.kampus import bp as kampus_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(account_bp)
    app.register_blueprint(tracking_bp)
    app.register_blueprint(community_bp)
    app.register_blueprint(comments_bp)
    app.register_blueprint(veri_bp)
    app.register_blueprint(kampus_bp)

    @app.template_filter("tarih")
    def tarih_filter(value):
        """'2026-10-05' -> '05.10.2026' (gün.ay.yıl). Bozuk değer olduğu gibi döner."""
        parts = str(value or "").split("-")
        if len(parts) == 3 and all(p.isdigit() for p in parts):
            return f"{parts[2]}.{parts[1]}.{parts[0]}"
        return value

    @app.template_filter("boyut")
    def boyut_filter(n):
        n = int(n or 0)
        return f"{n / (1024 * 1024):.1f} MB" if n >= 1024 * 1024 else f"{max(1, round(n / 1024))} KB"

    from .services import gorsel, kapak
    app.jinja_env.globals.update(kapak_bilgi=kapak.bilgi, gorsel_url=gorsel.url, logo_url=gorsel.logo_url,
                                avatar_renk=kapak.avatar_renk, bas_harfler=kapak.bas_harfler)

    @app.context_processor
    def inject_globals():
        # Tüm sayfalarda kullanılır: "100+ Aktif Fırsat" yerine gerçek sayı, demo uyarısı, oturum adı.
        return {
            "active_count": repository.count_active(),
            "demo_notice": repository.has_demo_data(),
            "user_name": session.get("user_name"),
            "is_admin": is_admin(),
            "current_year": date.today().year,
            "universite_listesi": universiteler.LISTE,
            "asistan_ai": ai_asistan.etkin(),
            "asistan_saglayici": " / ".join(ai_asistan.SAGLAYICI_ADI[k] for k in ai_asistan.saglayicilar()),
            "contact_email": app.config.get("CONTACT_EMAIL") or "destek@akademikpusula.com",
        }

    def _error(code, title, text):
        return render_template("hata.html", code=code, title=title, text=text), code

    @app.errorhandler(400)
    def bad_request(_e):
        return _error(400, "İstek doğrulanamadı", "Sayfayı yenileyip tekrar deneyin.")

    @app.errorhandler(413)
    def too_large(_e):
        return _error(413, "Dosya çok büyük", "Dosya başına en fazla 5 MB yükleyebilirsiniz.")

    @app.errorhandler(404)
    def not_found(_e):
        return _error(404, "Sayfa bulunamadı", "Aradığınız sayfa yok ya da taşınmış olabilir.")

    @app.errorhandler(500)
    def server_error(_e):
        return _error(500, "Bir şeyler ters gitti", "Hata kaydedildi, biraz sonra tekrar deneyin.")

    return app
