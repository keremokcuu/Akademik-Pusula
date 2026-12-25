"""Veri hattı arayüzü: herkese açık Program Takvimi (/programlar) ve yöneticinin veri masası (/yonetim/veri)."""

import json
import re
from datetime import date

from pathlib import Path

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_from_directory, session, url_for

from .. import repository as repo
from ..services import gorsel as gorsel_srv, pipeline
from .community import admin_required
from .tracking import login_required

bp = Blueprint("veri", __name__)

RED_NEDENLERI = ("Yanlış tarih", "İlgisiz duyuru", "Tekrar", "Süresi geçmiş / sonuç duyurusu", "Diğer")
AY_ADLARI = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def _months(p):
    return [int(a) for a in (p["aylar"] or "").split(",") if a.strip()]


def ay_araligi(months):
    """[10, 11] -> 'Ekim-Kasım', [3, 10] -> 'Mart, Ekim'"""
    if not months:
        return ""
    groups, cur = [], [months[0]]
    for m in months[1:]:
        if m == cur[-1] + 1:
            cur.append(m)
        else:
            groups.append(cur)
            cur = [m]
    groups.append(cur)
    return ", ".join(AY_ADLARI[g[0] - 1] + (f"-{AY_ADLARI[g[-1] - 1]}" if len(g) > 1 else "") for g in groups)


@bp.app_template_filter("aylar")
def aylar_filter(value):
    """'10,11' -> 'Ekim-Kasım' (şablonlar için)"""
    return ay_araligi([int(a) for a in str(value or "").split(",") if a.strip()])


# --- herkese açık: Program Takvimi -------------------------------------------------

@bp.route("/programlar")
def programlar():
    today = date.today()
    soon = {(today.month + i - 1) % 12 + 1 for i in range(3)}  # bu ay ve sonraki iki ay
    acik, yakinda, diger = [], [], []
    for p in repo.list_programs():
        item = dict(p)
        item["ay_metni"] = ay_araligi(_months(p))
        if p["acik_id"]:
            acik.append(item)
        elif soon & set(_months(p)):
            yakinda.append(item)
        else:
            diger.append(item)
    acik.sort(key=lambda x: x["acik_deadline"])
    takvim = [(AY_ADLARI[m - 1], [x for x in acik + yakinda + diger if m in _months(x)]) for m in range(1, 13)]
    uid = session.get("user_id")
    return render_template("programlar.html", acik=acik, yakinda=yakinda, diger=diger, takvim=takvim,
                           bu_ay=today.month, takip=repo.followed_program_ids(uid) if uid else set(), active="programlar")


@bp.route("/program/<int:program_id>/takip", methods=["POST"])
@login_required
def takip(program_id):
    p = repo.get_program(program_id)
    if p is None:
        abort(404)
    on = repo.toggle_follow(session["user_id"], program_id)
    flash(f"\"{p['ad']}\" açıldığında e-posta alacaksın." if on else f"\"{p['ad']}\" bildirimleri kapatıldı.", "ok")
    return redirect(url_for("veri.programlar") + f"#p-{p['slug']}")


# --- yönetici: veri masası ---------------------------------------------------------

def _item(row):
    d = dict(row)
    try:
        d["v"] = json.loads(row["veri"] or "{}")
    except ValueError:
        d["v"] = {}
    return d


@bp.route("/yonetim/veri")
@admin_required
def veri_masasi():
    tur = request.args.get("tur") or None
    labels = dict(pipeline.QUEUE_LABELS)
    if tur not in labels:
        tur = None
    items = [_item(r) for r in repo.queue_pending(tur)]
    return render_template("veri_masasi.html", items=items, counts=repo.queue_counts(), labels=pipeline.QUEUE_LABELS,
                           tur=tur, programs=repo.list_programs(), today=date.today().isoformat(), active="veri",
                           red_nedenleri=RED_NEDENLERI)


def _pending_or_404(item_id):
    q = repo.queue_get(item_id)
    if q is None or q["durum"] != "bekliyor":
        abort(404)
    return q


def _form_errors(f):
    if not 8 <= len(f["title"]) <= 200:
        return "Başlık 8-200 karakter olmalı."
    if not re.match(r"^https?://\S+$", f["link"]) or len(f["link"]) > 500:
        return "Link http:// veya https:// ile başlamalı."
    try:
        if date.fromisoformat(f["deadline"]) < date.today():
            return "Son başvuru tarihi geçmiş olamaz."
    except ValueError:
        return "Son başvuru tarihini seçin."
    return None


def _back(q):
    return redirect(url_for("veri.veri_masasi", tur=request.form.get("geri_tur") or None))


@bp.route("/yonetim/veri/<int:item_id>/yayinla", methods=["POST"])
@admin_required
def yayinla(item_id):
    """aday / degisti / beklenen -> ilan olarak yayınla (programa bağlıysa takip edenlere e-posta gider)."""
    q = _pending_or_404(item_id)
    if q["tur"] not in ("aday", "degisti", "beklenen"):
        abort(400)
    f = {k: request.form.get(k, "").strip() for k in ("title", "deadline", "link", "description", "kategori", "tags", "program_id")}
    err = _form_errors(f)
    if err:
        flash(err, "hata")
        return _back(q)
    program = repo.get_program(int(f["program_id"])) if f["program_id"].isdigit() else None
    if program:
        opp_id, dup = pipeline.publish_cycle(program, f["title"], f["deadline"], f["link"], f["description"][:5000],
                                             f["tags"] or None)
    else:
        v = _item(q)["v"]
        opp_id, dup = repo.add_opportunity(
            f["title"], f["kategori"] or v.get("kategori") or "Fırsat", f["deadline"], f["link"], f["description"][:5000],
            f["tags"], kaynak_turu="resmi", source_url=v.get("source_url", ""), min_gpa=v.get("min_gpa"),
        )
    repo.queue_resolve(item_id, "islendi")
    if opp_id is None:
        flash("Bu ilan zaten yayındaydı; uyarı kapatıldı.", "ok")
    else:
        n = len(repo.program_followers(program["id"])) if program else 0
        flash(f"Yayınlandı.{f' {n} takipçiye e-posta gönderildi.' if n else ''}", "ok")
    return _back(q)


@bp.route("/yonetim/veri/<int:item_id>/etkinlik-yayinla", methods=["POST"])
@admin_required
def etkinlik_yayinla(item_id):
    """etkinlik_aday -> etkinlik olarak yayınla (events tablosu)."""
    q = _pending_or_404(item_id)
    if q["tur"] != "etkinlik_aday":
        abort(400)
    f = {k: request.form.get(k, "").strip() for k in ("title", "date", "link", "description", "kategori", "yer", "tags")}
    if not 8 <= len(f["title"]) <= 200:
        flash("Başlık 8-200 karakter olmalı.", "hata")
        return _back(q)
    try:
        if date.fromisoformat(f["date"]) < date.today():
            raise ValueError
    except ValueError:
        flash("Etkinlik tarihi geçmiş olamaz.", "hata")
        return _back(q)
    if not re.match(r"^https?://\S+$", f["link"]) or len(f["link"]) > 500:
        flash("Link http:// veya https:// ile başlamalı.", "hata")
        return _back(q)
    eid = repo.add_event(f["title"], f["kategori"] or "Üniversite Etkinliği", f["date"], f["yer"], f["tags"],
                         f["description"][:5000], f["link"])
    repo.queue_resolve(item_id, "islendi")
    flash("Etkinlik yayınlandı." if eid else "Bu etkinlik zaten yayındaydı; uyarı kapatıldı.", "ok")
    return _back(q)


@bp.route("/yonetim/veri/<int:item_id>/yoksay", methods=["POST"])
@admin_required
def yoksay(item_id):
    q = _pending_or_404(item_id)
    neden = request.form.get("neden", "")
    if neden in RED_NEDENLERI and q["tur"] in ("aday", "etkinlik_aday"):
        repo.queue_set_neden(item_id, neden)
    repo.queue_resolve(item_id, "yoksayildi")
    flash("Yok sayıldı. Aynı uyarı tekrar gelmez.", "ok")
    return _back(q)


@bp.route("/yonetim/veri/<int:item_id>/dogrulandi", methods=["POST"])
@admin_required
def dogrulandi(item_id):
    """olu_link / eski: ilan hâlâ geçerli -> doğrulama tarihi bugün olur, rozet tazelenir."""
    q = _pending_or_404(item_id)
    if not q["opp_id"]:
        abort(400)
    repo.mark_verified(q["opp_id"])
    repo.queue_resolve_for_opp(q["opp_id"])
    flash("İlan doğrulandı olarak işaretlendi.", "ok")
    return _back(q)


def _target_opp(q):
    """Uyarının ilgili olduğu ilan. 'degisti' uyarısında (örn. süre uzatıldı) programın açık ilanı formdan gelir."""
    if q["opp_id"]:
        return q["opp_id"]
    oid = request.form.get("opp_id", "")
    if q["tur"] == "degisti" and oid.isdigit():
        o = repo.get_db().execute("SELECT id FROM opportunities WHERE id = ? AND program_id = ?",
                                  (int(oid), q["program_id"])).fetchone()
        if o:
            return o["id"]
    abort(400)


@bp.route("/yonetim/veri/<int:item_id>/guncelle", methods=["POST"])
@admin_required
def guncelle(item_id):
    """olu_link / eski / degisti (süre uzatıldı): yeni link ya da yeni son gün."""
    q = _pending_or_404(item_id)
    opp_id = _target_opp(q)
    link, deadline = request.form.get("link", "").strip(), request.form.get("deadline", "").strip()
    if link and not re.match(r"^https?://\S+$", link):
        flash("Link http:// veya https:// ile başlamalı.", "hata")
        return _back(q)
    if deadline:
        try:
            date.fromisoformat(deadline)
        except ValueError:
            flash("Tarih geçersiz.", "hata")
            return _back(q)
    repo.update_opportunity_fields(opp_id, link=link, deadline=deadline)
    repo.queue_resolve_for_opp(opp_id)
    repo.queue_resolve(item_id, "islendi")
    flash("İlan güncellendi ve doğrulandı.", "ok")
    return _back(q)


@bp.route("/yonetim/veri/<int:item_id>/kaldir", methods=["POST"])
@admin_required
def kaldir(item_id):
    """olu_link / eski: ilanı listelerden kaldır (silinmez; takip eden kullanıcıların kaydı durur)."""
    q = _pending_or_404(item_id)
    if not q["opp_id"]:
        abort(400)
    repo.remove_opportunity(q["opp_id"])
    repo.queue_resolve_for_opp(q["opp_id"])
    flash("İlan yayından kaldırıldı.", "ok")
    return _back(q)


# --- ilan görselleri ---------------------------------------------------------------

@bp.route("/gorsel/<name>")
def gorsel(name):
    if not gorsel_srv.NAME_RE.match(name):
        abort(404)
    yol = Path(current_app.config["GORSEL_DIR"]) / name
    if not yol.is_file():
        abort(404)
    # Baytları okuyup dosyayı hemen kapat: Windows'ta açık kalan dosya silinemez (WinError 32).
    resp = current_app.response_class(yol.read_bytes(), mimetype="image/jpeg")
    resp.cache_control.max_age = 60 * 60 * 24 * 30
    resp.cache_control.public = True
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


@bp.route("/ilan/<int:opp_id>/gorsel", methods=["POST"])
@admin_required
def ilan_gorsel(opp_id):
    """Yönetici: ilanın kapak görselini yükler, değiştirir ya da kaldırır."""
    if repo.get_opportunity(opp_id) is None:
        abort(404)
    if request.form.get("kaldir"):
        gorsel_srv.delete(repo.set_opportunity_image(opp_id, ""))
        flash("Görsel kaldırıldı; ilan otomatik kapağı kullanıyor.", "ok")
    else:
        f = request.files.get("gorsel")
        try:
            name = gorsel_srv.process(f.read(gorsel_srv.MAX_BYTES + 1) if f else b"")
        except gorsel_srv.GorselHatasi as e:
            flash(str(e), "hata")
            return redirect(url_for("public.ilan_detay", opp_id=opp_id) + "#gorsel")
        gorsel_srv.delete(repo.set_opportunity_image(opp_id, name))
        flash("Görsel güncellendi.", "ok")
    return redirect(url_for("public.ilan_detay", opp_id=opp_id) + "#gorsel")
