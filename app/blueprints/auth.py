"""Üyelik: kayıt, giriş, çıkış. TC kimlik ve telefon artık toplanmıyor (KVKK)."""

import time
import re

from flask import Blueprint, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .. import repository as repo, universiteler

bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SINIFLAR = ["Hazırlık", "1", "2", "3", "4", "Yüksek Lisans", "Doktora", "Mezun"]
MIN_PASSWORD = 8
# Kullanıcı yoksa da hash kontrolü yapılsın ki yanıt süresinden hesap varlığı anlaşılmasın.
_DUMMY_HASH = generate_password_hash("kullanici-yok")


def safe_next(target):
    """Yalnızca site içi göreli yolları kabul eder (açık yönlendirme / open redirect koruması)."""
    target = (target or "").strip()
    if target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return None


def parse_gpa(raw):
    raw = (raw or "").strip().replace(",", ".")
    if not raw:
        return None, None
    try:
        value = float(raw)
    except ValueError:
        return None, "Not ortalaması sayı olmalı (örn. 3.25)."
    if not 0 <= value <= 4:
        return None, "Not ortalaması 0 ile 4 arasında olmalı."
    return value, None


@bp.route("/register", methods=["GET", "POST"])
def register():
    form, error = {}, None
    if request.method == "POST":
        form = {k: request.form.get(k, "").strip()[:150] for k in
                ("ad_soyad", "email", "universite", "bolum", "sinif", "gpa")}
        form["email"] = form["email"].lower()
        form["universite"] = universiteler.kanonik(form["universite"])
        password = request.form.get("sifre", "")
        gpa, gpa_error = parse_gpa(form["gpa"])

        if not form["ad_soyad"]:
            error = "Ad soyad gerekli."
        elif not EMAIL_RE.match(form["email"]):
            error = "Geçerli bir e-posta adresi girin."
        elif len(password) < MIN_PASSWORD:
            error = f"Şifre en az {MIN_PASSWORD} karakter olmalı."
        elif form["sinif"] and form["sinif"] not in SINIFLAR:
            error = "Geçersiz sınıf seçimi."
        elif gpa_error:
            error = gpa_error
        elif not repo.create_user(
            form["ad_soyad"], form["email"], generate_password_hash(password),
            form["universite"], form["bolum"], form["sinif"], gpa,
        ):
            error = "Bu e-posta adresiyle zaten bir hesap var."
        else:
            return redirect(url_for("auth.login", kayit="ok"))
    return render_template("register.html", error=error, form=form, siniflar=SINIFLAR)


# Giriş hız sınırı: aynı IP + e-posta için 15 dakikada en fazla 5 başarısız deneme (tek süreçli bellek içi;
# birden fazla sunucuya çıkıldığında Redis/DB'ye taşınmalı).
_FAILS = {}
MAX_FAILS, WINDOW = 5, 15 * 60


def _blocked(key):
    now = time.time()
    _FAILS[key] = [t for t in _FAILS.get(key, []) if now - t < WINDOW]
    return len(_FAILS[key]) >= MAX_FAILS


@bp.route("/login", methods=["GET", "POST"])
def login():
    error, email = None, ""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("sifre", "")
        key = (request.remote_addr, email)
        if _blocked(key):
            return render_template(
                "login.html", error="Çok fazla başarısız deneme. 15 dakika sonra tekrar deneyin.", email=email,
                kayit_ok=False, next_url=safe_next(request.form.get("next")) or "",
            ), 429
        user = repo.get_user_by_email(email)
        ok = check_password_hash(user["sifre"] if user else _DUMMY_HASH, password)
        if user and ok:
            session.clear()  # oturum sabitlemeyi (session fixation) önler
            session["user_id"] = user["id"]
            session["user_name"] = user["ad_soyad"]
            return redirect(safe_next(request.form.get("next")) or url_for("public.index"))
        _FAILS.setdefault(key, []).append(time.time())
        error = "E-posta veya şifre hatalı."
    return render_template(
        "login.html", error=error, email=email, kayit_ok=request.args.get("kayit") == "ok", sifre_ok=request.args.get("sifre") == "ok",
        next_url=safe_next(request.values.get("next")) or "",
    )


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("public.index"))


# --- parola sıfırlama ---------------------------------------------------------
_RESET_REQ = {}
RESET_MAX, RESET_WINDOW, RESET_TTL = 3, 3600, 3600  # saatte en çok 3 istek; link 1 saat geçerli


def _hash(token):
    import hashlib
    return hashlib.sha256(token.encode()).hexdigest()


@bp.route("/sifremi-unuttum", methods=["GET", "POST"])
def sifremi_unuttum():
    import secrets
    from datetime import datetime, timedelta, timezone

    from flask import current_app

    from ..services import mailer

    sent = False
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        now = time.time()
        key = (request.remote_addr, email)
        hits = [t for t in _RESET_REQ.get(key, []) if now - t < RESET_WINDOW]
        _RESET_REQ[key] = hits
        user = repo.get_user_by_email(email) if EMAIL_RE.match(email) else None
        if user and len(hits) < RESET_MAX:
            token = secrets.token_urlsafe(32)
            exp = (datetime.now(timezone.utc) + timedelta(seconds=RESET_TTL)).isoformat()
            repo.create_reset(user["id"], _hash(token), exp)
            link = f"{current_app.config['SITE_URL']}/sifre-sifirla/{token}"
            mailer.send(user["email"], "Akademik Pusula: şifre sıfırlama",
                        f"Merhaba {user['ad_soyad']},\n\nŞifreni sıfırlamak için (1 saat geçerli):\n{link}\n\n"
                        "Bu isteği sen yapmadıysan bu e-postayı yok say; şifren değişmez.")
        _RESET_REQ[key].append(now)
        sent = True  # hesap olsa da olmasa da aynı yanıt (hesap varlığı sızmasın)
    return render_template("sifre_unuttum.html", sent=sent)


@bp.route("/sifre-sifirla/<token>", methods=["GET", "POST"])
def sifre_sifirla(token):
    from datetime import datetime, timezone

    row = repo.get_reset(_hash(token))
    valid = bool(row) and datetime.fromisoformat(row["expires_at"]) > datetime.now(timezone.utc)
    error = None
    if valid and request.method == "POST":
        pw = request.form.get("sifre", "")
        if len(pw) < MIN_PASSWORD:
            error = f"Şifre en az {MIN_PASSWORD} karakter olmalı."
        elif pw != request.form.get("sifre2", ""):
            error = "Şifreler aynı değil."
        else:
            repo.set_password(row["user_id"], generate_password_hash(pw))
            return redirect(url_for("auth.login", sifre="ok"))
    return render_template("sifre_sifirla.html", valid=valid, error=error, token=token), (200 if valid else 400)
