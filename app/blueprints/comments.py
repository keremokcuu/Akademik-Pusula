"""Faz 4: ilan yorumları. Giriş gerekir; saatte en çok 5 yorum; 3 farklı şikayette otomatik gizlenir."""

from datetime import datetime, timedelta, timezone

from flask import Blueprint, abort, flash, redirect, request, session, url_for

from .. import repository as repo
from .community import admin_required, is_admin
from .tracking import login_required

bp = Blueprint("comments", __name__)
MAX_LEN, MIN_LEN, PER_HOUR = 1000, 5, 5


@bp.route("/ilan/<int:opp_id>/yorum", methods=["POST"])
@login_required
def yorum_ekle(opp_id):
    if repo.get_opportunity(opp_id) is None:
        abort(404)
    body = " ".join(request.form.get("yorum", "").split())  # fazla boşluk/satırları sadeleştir
    back = url_for("public.ilan_detay", opp_id=opp_id) + "#yorumlar"
    if len(body) < MIN_LEN:
        flash(f"Yorum en az {MIN_LEN} karakter olmalı.", "error")
    elif len(body) > MAX_LEN:
        flash(f"Yorum en fazla {MAX_LEN} karakter olabilir.", "error")
    else:
        since = (datetime.now(timezone.utc) - timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S")
        if repo.recent_comment_count(session["user_id"], since) >= PER_HOUR:
            flash("Çok hızlı yorum yazıyorsun; biraz sonra tekrar dene.", "error")
        else:
            repo.add_comment(opp_id, session["user_id"], body)
            flash("Yorumun eklendi.", "ok")
    return redirect(back)


@bp.route("/yorum/<int:comment_id>/sikayet", methods=["POST"])
@login_required
def sikayet(comment_id):
    c = repo.get_comment(comment_id)
    if c is None or c["gizli"]:
        abort(404)
    if c["user_id"] == session["user_id"]:
        flash("Kendi yorumunu şikayet edemezsin; silebilirsin.", "error")
    else:
        repo.report_comment(comment_id, session["user_id"])
        flash("Şikayetin alındı, teşekkürler.", "ok")
    return redirect(url_for("public.ilan_detay", opp_id=c["opp_id"]) + "#yorumlar")


@bp.route("/yorum/<int:comment_id>/sil", methods=["POST"])
@login_required
def yorum_sil(comment_id):
    c = repo.get_comment(comment_id)
    if c is None or not (c["user_id"] == session["user_id"] or is_admin()):
        abort(404)
    repo.delete_comment(comment_id)
    flash("Yorum silindi.", "ok")
    return redirect(request.form.get("geri") if request.form.get("geri") == "/yonetim"
                    else url_for("public.ilan_detay", opp_id=c["opp_id"]) + "#yorumlar")


@bp.route("/yonetim/yorum/<int:comment_id>/<islem>", methods=["POST"])
@admin_required
def yorum_moderasyon(comment_id, islem):
    if repo.get_comment(comment_id) is None or islem not in ("gizle", "geri-al"):
        abort(404)
    repo.set_comment_hidden(comment_id, islem == "gizle")
    flash("Yorum güncellendi.", "ok")
    return redirect(url_for("community.yonetim"))
