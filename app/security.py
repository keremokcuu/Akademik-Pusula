"""CSRF koruması ve temel güvenlik başlıkları (ek bağımlılık gerektirmez)."""

import secrets

from flask import abort, request, session

SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


def init_app(app):
    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def check_csrf():
        if request.method in SAFE_METHODS:
            return
        sent = request.form.get("_csrf") or request.headers.get("X-CSRF-Token") or ""
        expected = session.get("_csrf") or ""
        # Oturumda anahtar yoksa ("" == "" eşleşmesi) istek reddedilir.
        if not expected or not secrets.compare_digest(sent, expected):
            abort(400)

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return resp
