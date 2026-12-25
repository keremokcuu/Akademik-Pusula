"""Profilim: kişisel bilgiler, belge yükleme (CV, öğrenci belgesi, transkript, sertifika), hesabı silme."""

import re
import secrets
import shutil
from functools import wraps
from pathlib import Path

from flask import (
    Blueprint, Response, abort, current_app, flash, redirect, render_template, request,
    session, url_for,
)
from itsdangerous import BadSignature, URLSafeSerializer
from werkzeug.utils import secure_filename
from werkzeug.security import check_password_hash

from .. import repository as repo, universiteler
from ..content import DOC_LABELS
from .auth import SINIFLAR, parse_gpa

bp = Blueprint("account", __name__)

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_DOCS = 20
# uzantı -> dosyanın başında olması gereken imza (uzantıyı değiştirerek zararlı dosya yüklemeyi zorlaştırır)
SIGNATURES = {
    ".pdf": (b"%PDF",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".docx": (b"PK\x03\x04",),
}


ENC_MARK = b"APENC1:"  # şifreli dosyaların başındaki işaret (anahtar sonradan eklenirse eski dosyalar bozulmaz)


def _fernet():
    key = current_app.config.get("DOC_KEY")
    if not key:
        return None
    from cryptography.fernet import Fernet
    return Fernet(key.encode() if isinstance(key, str) else key)


def encrypt_bytes(data):
    f = _fernet()
    return ENC_MARK + f.encrypt(data) if f else data


def decrypt_bytes(data):
    if not data.startswith(ENC_MARK):
        return data
    f = _fernet()
    if f is None:
        abort(500)  # dosya şifreli ama anahtar tanımlı değil
    return f.decrypt(data[len(ENC_MARK):])


def unsubscribe_token(user_id):
    return URLSafeSerializer(current_app.config["SECRET_KEY"], salt="bulten").dumps(user_id)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def _user_dir(user_id):
    return Path(current_app.config["UPLOAD_DIR"]) / str(user_id)


def _clean_name(name):
    name = Path(str(name).replace("\\", "/")).name  # yol bilgisini at
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
    return name[:120] or "belge"


def _current_user():
    user = repo.get_user(session["user_id"])
    if user is None:  # hesap silinmiş ama oturum kalmış
        session.clear()
        abort(404)
    return user


@bp.route("/profil")
@login_required
def profil():
    user = _current_user()
    docs = repo.list_documents(user["id"])
    return render_template(
        "profil.html", user=user, docs=docs, doc_labels=DOC_LABELS, siniflar=SINIFLAR,
        max_docs=MAX_DOCS, active="profil", form=None, error=None,
    )


@bp.route("/profil/guncelle", methods=["POST"])
@login_required
def guncelle():
    user = _current_user()
    form = {k: request.form.get(k, "").strip()[:150] for k in ("ad_soyad", "universite", "bolum", "sinif", "gpa")}
    form["universite"] = universiteler.kanonik(form["universite"])
    form["bulten"] = request.form.get("bulten") == "1"
    gpa, gpa_error = parse_gpa(form["gpa"])
    error = None
    if not form["ad_soyad"]:
        error = "Ad soyad boş olamaz."
    elif form["sinif"] and form["sinif"] not in SINIFLAR:
        error = "Geçersiz sınıf seçimi."
    elif gpa_error:
        error = gpa_error

    if error:
        return render_template(
            "profil.html", user=user, docs=repo.list_documents(user["id"]), doc_labels=DOC_LABELS,
            siniflar=SINIFLAR, max_docs=MAX_DOCS, active="profil", form=form, error=error,
        ), 400

    repo.update_profile(user["id"], form["ad_soyad"], form["universite"], form["bolum"], form["sinif"], gpa,
                        bulten=request.form.get("bulten") == "1")
    session["user_name"] = form["ad_soyad"]
    flash("Profil bilgileriniz güncellendi.", "ok")
    return redirect(url_for("account.profil"))


@bp.route("/profil/belge", methods=["POST"])
@login_required
def belge_yukle():
    uid = session["user_id"]
    tur = request.form.get("tur", "")
    upload = request.files.get("dosya")

    def fail(msg):
        flash(msg, "error")
        return redirect(url_for("account.profil") + "#belgeler")

    if not current_app.config.get("DOC_KEY"):
        # kişisel belgeler asla şifresiz saklanmaz: anahtar yoksa yükleme kapalı
        return fail("Belge yükleme şu an kapalı: sunucuda şifreleme anahtarı (DOC_KEY) tanımlı değil.")
    if tur not in DOC_LABELS:
        return fail("Geçerli bir belge türü seçin.")
    if upload is None or not upload.filename:
        return fail("Bir dosya seçin.")
    ext = Path(upload.filename).suffix.lower()
    if ext not in SIGNATURES:
        return fail("Yalnızca PDF, PNG, JPG veya DOCX dosyaları yüklenebilir.")
    if repo.count_documents(uid) >= MAX_DOCS:
        return fail(f"En fazla {MAX_DOCS} belge yükleyebilirsiniz; önce eskilerini silin.")

    data = upload.read(MAX_FILE_BYTES + 1)
    if not data:
        return fail("Dosya boş görünüyor.")
    if len(data) > MAX_FILE_BYTES:
        return fail("Dosya 5 MB'tan büyük olamaz.")
    if not any(data.startswith(sig) for sig in SIGNATURES[ext]):
        return fail("Dosya içeriği uzantısıyla uyuşmuyor.")

    stored = secrets.token_hex(16) + ext  # kullanıcının verdiği ad diske yazılmaz
    folder = _user_dir(uid)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / stored).write_bytes(encrypt_bytes(data))
    repo.add_document(uid, tur, _clean_name(upload.filename), stored, len(data))
    flash(f"{DOC_LABELS[tur]} yüklendi.", "ok")
    return redirect(url_for("account.profil") + "#belgeler")


@bp.route("/profil/belge/<int:doc_id>")
@login_required
def belge_indir(doc_id):
    doc = repo.get_document(doc_id, session["user_id"])  # yalnızca kendi belgesi
    if doc is None:
        abort(404)
    path = _user_dir(session["user_id"]) / doc["dosya_adi"]
    if not path.is_file():
        abort(404)
    ext = Path(doc["dosya_adi"]).suffix
    name = secure_filename(doc["orijinal_ad"]) or f"belge{ext}"
    if not name.lower().endswith(ext):
        name += ext
    resp = Response(decrypt_bytes(path.read_bytes()), mimetype="application/octet-stream")
    resp.headers["Content-Disposition"] = f'attachment; filename="{name}"'
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


@bp.route("/profil/belge/<int:doc_id>/sil", methods=["POST"])
@login_required
def belge_sil(doc_id):
    uid = session["user_id"]
    doc = repo.get_document(doc_id, uid)
    if doc is None:
        abort(404)
    (_user_dir(uid) / doc["dosya_adi"]).unlink(missing_ok=True)
    repo.delete_document(doc_id, uid)
    flash("Belge silindi.", "ok")
    return redirect(url_for("account.profil") + "#belgeler")


@bp.route("/profil/hesap-sil", methods=["POST"])
@login_required
def hesap_sil():
    user = _current_user()
    if not check_password_hash(user["sifre"], request.form.get("sifre", "")):
        flash("Şifre yanlış; hesap silinmedi.", "error")
        return redirect(url_for("account.profil") + "#hesap")
    shutil.rmtree(_user_dir(user["id"]), ignore_errors=True)
    repo.delete_user(user["id"])
    session.clear()
    return redirect(url_for("public.index"))


@bp.route("/bulten-iptal/<token>", methods=["GET", "POST"])
def bulten_iptal(token):
    """E-postadaki link: giriş gerekmez. GET onay sayfasını gösterir, POST aboneliği kapatır."""
    try:
        uid = URLSafeSerializer(current_app.config["SECRET_KEY"], salt="bulten").loads(token)
    except BadSignature:
        abort(404)
    if request.method == "POST":
        repo.set_bulten(uid, False)
        return render_template("bulten_iptal.html", done=True, token=token)
    return render_template("bulten_iptal.html", done=False, token=token)
