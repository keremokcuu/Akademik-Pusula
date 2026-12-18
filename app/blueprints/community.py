"""Faz 2: topluluk ilan gönderimi (/ilan-gonder) ve yönetici onayı (/yonetim)."""

import re
from datetime import date

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for

from .. import repository as repo
from .tracking import login_required

bp = Blueprint("community", __name__)

TURLER = ["Staj", "Burs", "Yarışma", "Gönüllülük & Değişim", "Eğitim"]
MAX_PENDING = 5


def is_admin():
    uid = session.get("user_id")
    if not uid:
        return False
    user = repo.get_user(uid)
    return bool(user) and user["email"].lower() in current_app.config.get("ADMIN_EMAILS", [])


def admin_required(view):
    from functools import wraps

    @wraps(view)
    @login_required
    def wrapped(*a, **kw):
        if not is_admin():
            abort(404)  # varlığını belli etme
        return view(*a, **kw)
    return wrapped


def _validate(form):
    title = form["title"]
    if not 8 <= len(title) <= 200:
        return "Başlık 8-200 karakter olmalı."
    if form["tur"] not in TURLER:
        return "Geçerli bir tür seçin."
    if not re.match(r"^https?://[^\s]+$", form["link"]) or len(form["link"]) > 500:
        return "Resmî başvuru bağlantısı http:// veya https:// ile başlamalı."
    try:
        d = date.fromisoformat(form["deadline"])
    except ValueError:
        return "Son başvuru tarihini seçin."
    if d < date.today():
        return "Son başvuru tarihi geçmiş olamaz."
    if len(form["description"]) < 20:
        return "Açıklama en az 20 karakter olmalı."
    return None


@bp.route("/ilan-gonder", methods=["GET", "POST"])
@login_required
def ilan_gonder():
    uid = session["user_id"]
    form, error = {}, None
    if request.method == "POST":
        form = {k: request.form.get(k, "").strip() for k in ("title", "tur", "alan", "deadline", "link", "description", "tags", "min_gpa")}
        form["title"], form["alan"] = form["title"][:200], form["alan"][:60]
        form["description"], form["tags"] = form["description"][:2000], form["tags"][:200]
        error = _validate(form)
        min_gpa = None
        if not error and form["min_gpa"]:
            from .auth import parse_gpa
            min_gpa, gerr = parse_gpa(form["min_gpa"])
            error = gerr
        if not error and repo.count_pending_submissions(uid) >= MAX_PENDING:
            error = f"Onay bekleyen en fazla {MAX_PENDING} gönderiminiz olabilir; önce onaylanmalarını bekleyin."
        gorsel_adi = ""
        up = request.files.get("gorsel")
        if not error and up is not None and up.filename:
            from ..services import gorsel as gorsel_srv
            try:
                gorsel_adi = gorsel_srv.process(up.read(gorsel_srv.MAX_BYTES + 1))
            except gorsel_srv.GorselHatasi as e:
                error = f"Görsel: {e}"
        if not error:
            kategori = f"{form['tur']} & {form['alan']}" if form["alan"] else form["tur"]
            repo.add_submission(uid, form["title"], kategori, form["deadline"], form["link"], form["description"], form["tags"], min_gpa)
            if gorsel_adi:
                sub_id = repo.get_db().execute("SELECT MAX(id) FROM submissions WHERE user_id = ?", (uid,)).fetchone()[0]
                repo.set_submission_image(sub_id, gorsel_adi)
            flash("Gönderin alındı. Yönetici bağlantıyı inceledikten sonra yayınlanır.", "ok")
            return redirect(url_for("community.ilan_gonder"))
    return render_template("ilan_gonder.html", form=form, error=error, turler=TURLER,
                           mine=repo.user_submissions(uid), active="gonder"), (400 if error else 200)


@bp.route("/yonetim")
@admin_required
def yonetim():
    return render_template("yonetim.html", pending=repo.pending_submissions(), reported=repo.moderation_queue(),
                           topluluklar=repo.list_communities("bekliyor"), kampus=repo.campus_moderation_queue(), active="yonetim")


@bp.route("/yonetim/<int:sub_id>/onayla", methods=["POST"])
@admin_required
def onayla(sub_id):
    s = repo.get_submission(sub_id)
    if s is None or s["durum"] != "bekliyor":
        abort(404)
    opp_id, dup = repo.add_opportunity(
        s["title"], s["kategori"], s["deadline"], s["link"], s["description"], s["tags"], kaynak_turu="topluluk", min_gpa=s["min_gpa"],
    )
    if opp_id is None:
        repo.resolve_submission(sub_id, "reddedildi", "Bu ilan zaten listede.", dup)
        flash("Bu ilan zaten vardı; gönderim kapatıldı.", "ok")
    else:
        repo.resolve_submission(sub_id, "onaylandi", "", opp_id)
        if s["gorsel"]:
            repo.set_opportunity_image(opp_id, s["gorsel"])
        flash("İlan yayınlandı.", "ok")
    return redirect(url_for("community.yonetim"))


@bp.route("/yonetim/<int:sub_id>/reddet", methods=["POST"])
@admin_required
def reddet(sub_id):
    s = repo.get_submission(sub_id)
    if s is None or s["durum"] != "bekliyor":
        abort(404)
    repo.resolve_submission(sub_id, "reddedildi", request.form.get("neden", "").strip()[:200] or "Uygun bulunmadı.")
    if s["gorsel"]:
        from ..services import gorsel as gorsel_srv
        gorsel_srv.delete(s["gorsel"])
        repo.set_submission_image(sub_id, "")
    flash("Gönderim reddedildi.", "ok")
    return redirect(url_for("community.yonetim"))


# --- Yönetici: yayındaki ilanları listele, düzenle, kaldır ---------------------------------------------

def _geri(deger, varsayilan):
    """Yalnızca site içi yola dönülür (açık yönlendirme olmasın): '/' ile başlar, '//' ya da '\\' içermez."""
    d = deger or ""
    return d if d.startswith("/") and not d.startswith("//") and "\\" not in d and "\n" not in d else varsayilan


KAYNAK_TURLERI = (("", "Doğrulanmadı"), ("resmi", "Resmî kaynak"), ("topluluk", "Topluluk onaylı"))


def _admin_ilan_form(form):
    """-> (alanlar, hata). Yönetici geçmiş tarih girebilir (arşiv)."""
    f = {k: form.get(k, "").strip() for k in ("title", "kategori", "deadline", "link", "description", "tags", "min_gpa", "kaynak_turu")}
    f["title"], f["kategori"] = f["title"][:200], f["kategori"][:80]
    f["description"], f["tags"], f["link"] = f["description"][:2000], f["tags"][:200], f["link"][:500]
    if not 8 <= len(f["title"]) <= 200:
        return f, "Başlık 8-200 karakter olmalı."
    if len(f["kategori"]) < 2:
        return f, "Kategori yazın (örn. Burs & Devlet Desteği)."
    try:
        date.fromisoformat(f["deadline"])
    except ValueError:
        return f, "Son başvuru tarihini seçin."
    if not re.match(r"^https?://[^\s]+$", f["link"]):
        return f, "Bağlantı http:// veya https:// ile başlamalı."
    if f["kaynak_turu"] not in {k for k, _ in KAYNAK_TURLERI}:
        return f, "Geçersiz kaynak türü."
    from .auth import parse_gpa
    f["gpa"], err = parse_gpa(f["min_gpa"])
    return f, err


@bp.route("/yonetim/ilanlar")
@admin_required
def yonetim_ilanlar():
    q = request.args.get("q", "").strip()[:100]
    durum = request.args.get("durum", "aktif")
    if durum not in repo.ADMIN_DURUMLAR:
        durum = "aktif"
    rows, total = repo.admin_opportunities(q, durum)
    return render_template("yonetim_ilanlar.html", rows=rows, total=total, q=q, durum=durum, today=date.today().isoformat(),
                           removed=repo.REMOVED, active="yonetim")


@bp.route("/yonetim/ilan/<int:opp_id>/duzenle", methods=["GET", "POST"])
@admin_required
def ilan_duzenle(opp_id):
    opp = repo.get_opportunity(opp_id)
    if opp is None:
        abort(404)
    error = None
    if request.method == "POST":
        f, error = _admin_ilan_form(request.form)
        if not error:
            try:
                repo.update_opportunity(opp_id, f["title"], f["kategori"], f["deadline"], f["link"], f["description"], f["tags"],
                                        f["gpa"], f["kaynak_turu"], dogrulandi=bool(request.form.get("dogrulandi")))
            except ValueError as e:
                error = str(e)
        if not error:
            flash("İlan güncellendi.", "ok")
            return redirect(_geri(request.form.get("geri"), url_for("community.yonetim_ilanlar")))
        form = dict(f, min_gpa=f["min_gpa"])
    else:
        form = {"title": opp["title"], "kategori": opp["kategori"], "deadline": opp["deadline"], "link": opp["link"],
                "description": opp["description"], "tags": opp["tags"], "kaynak_turu": opp["kaynak_turu"],
                "min_gpa": "" if opp["min_gpa"] is None else f"{opp['min_gpa']:g}"}
    return render_template("yonetim_ilan_duzenle.html", opp=opp, form=form, error=error, kaynaklar=KAYNAK_TURLERI,
                           geri=_geri(request.args.get("geri"), ""), removed=repo.REMOVED, active="yonetim"), (400 if error else 200)


@bp.route("/yonetim/ilan/<int:opp_id>/kaldir", methods=["POST"])
@admin_required
def ilan_kaldir(opp_id):
    if repo.get_opportunity(opp_id) is None:
        abort(404)
    repo.remove_opportunity(opp_id)
    flash("İlan listelerden kaldırıldı (silinmedi; \"Kaldırılanlar\" sekmesinden geri alabilirsin).", "ok")
    return redirect(_geri(request.form.get("geri"), url_for("community.yonetim_ilanlar")))


@bp.route("/yonetim/ilan/<int:opp_id>/geri-al", methods=["POST"])
@admin_required
def ilan_geri_al(opp_id):
    if repo.get_opportunity(opp_id) is None:
        abort(404)
    repo.restore_opportunity(opp_id)
    flash("İlan yeniden yayında.", "ok")
    return redirect(_geri(request.form.get("geri"), url_for("community.yonetim_ilanlar", durum="kaldirilmis")))
