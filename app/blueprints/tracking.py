"""Faz 1: başvuru takibi (/basvurularim) ve kaydedilenlerin hesaba bağlanması (JSON API)."""

import re
from datetime import date
from functools import wraps

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, session, url_for

from .. import repository as repo
from ..content import STATUS_LABELS, STATUSES
from ..services import notifier

bp = Blueprint("tracking", __name__)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def login_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if not session.get("user_id"):
            if request.path.startswith("/api/"):
                return jsonify(error="giris_gerekli"), 401
            return redirect(url_for("auth.login", next=request.path))
        return view(*a, **kw)
    return wrapped


@bp.route("/basvurularim")
@login_required
def basvurularim():
    rows = repo.list_applications(session["user_id"])
    today = date.today()
    columns = {key: [] for key, _ in STATUSES}
    reminders = []
    for r in rows:
        item = dict(r)
        item["left"] = notifier.days_left(r["deadline"], today)
        columns[r["durum"]].append(item)
        if r["hatirlatma"] and r["durum"] in ("ilgileniyorum", "hazirlaniyorum"):
            try:
                if date.fromisoformat(r["hatirlatma"]) <= today:
                    reminders.append(item)
            except ValueError:
                pass
    return render_template("basvurularim.html", statuses=STATUSES, columns=columns, reminders=reminders,
                           total=len(rows), active="takip")


@bp.route("/takip/<int:opp_id>", methods=["POST"])
@login_required
def takip_kaydet(opp_id):
    if repo.get_opportunity(opp_id) is None:
        abort(404)
    durum = request.form.get("durum", "")
    hat = request.form.get("hatirlatma", "").strip()
    if durum not in STATUS_LABELS:
        flash("Geçersiz durum.", "error")
    elif hat and not (DATE_RE.match(hat) and _valid_date(hat)):
        flash("Hatırlatma tarihi geçersiz.", "error")
    else:
        repo.upsert_application(session["user_id"], opp_id, durum, request.form.get("notu", "").strip()[:500], hat)
        flash("Başvuru takibin güncellendi.", "ok")
    return redirect(request.form.get("geri") if request.form.get("geri") == "/basvurularim"
                    else url_for("public.ilan_detay", opp_id=opp_id) + "#takip")


@bp.route("/takip/<int:opp_id>/sil", methods=["POST"])
@login_required
def takip_sil(opp_id):
    repo.delete_application(session["user_id"], opp_id)
    flash("Takipten çıkarıldı.", "ok")
    return redirect(url_for("tracking.basvurularim"))


def _valid_date(s):
    try:
        date.fromisoformat(s)
        return True
    except ValueError:
        return False


@bp.route("/api/kaydet/<int:opp_id>", methods=["POST"])
@login_required
def api_kaydet(opp_id):
    if repo.get_opportunity(opp_id) is None:
        return jsonify(error="yok"), 404
    return jsonify(saved=repo.toggle_saved(session["user_id"], opp_id))


@bp.route("/api/kaydet/<int:opp_id>/kaldir", methods=["POST"])
@login_required
def api_kaldir(opp_id):
    """Kaydı kesin olarak kaldırır (toggle'dan farkı: tekrar çağrılırsa geri eklemez)."""
    repo.unsave(session["user_id"], opp_id)
    return jsonify(saved=False)


@bp.route("/api/kaydedilenler/senkron", methods=["POST"])
@login_required
def api_senkron():
    """Tarayıcıdaki kayıtları hesaba ekler ve hesabın güncel listesini döndürür."""
    body = request.get_json(silent=True) or {}
    ids = [i for i in body.get("ids", [])[:200] if isinstance(i, int)]
    repo.merge_saved(session["user_id"], ids)
    return jsonify(items=[
        {"id": r["id"], "title": r["title"], "kategori": r["kategori"], "deadline": r["deadline"], "tags": r["tags"]}
        for r in repo.list_saved(session["user_id"])
    ])
