"""Öğrenci toplulukları (Kampüs).

Öğrenciler üniversiteleri adına topluluk kurar; topluluk yönetici onayından sonra herkese görünür. Topluluk
yöneticileri etkinlik, proje/takım çağrısı ve duyuru paylaşır; giriş yapmış her öğrenci yorum yazabilir,
"katılacağım / ilgileniyorum" diyebilir, uygunsuz içeriği şikayet edebilir (3 farklı şikayette otomatik gizlenir).
"""

import re
from datetime import date, datetime, timedelta, timezone

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for

from .. import repository as repo, universiteler
from ..services import gorsel as gorsel_srv, mailer
from ..textutil import fold
from .community import admin_required, is_admin
from .tracking import login_required

bp = Blueprint("kampus", __name__)

KATEGORILER = ["Bilim & Teknoloji", "Mühendislik", "Kariyer & Girişimcilik", "Hukuk & Toplum", "Sağlık",
               "Sanat & Kültür", "Spor", "Sosyal Sorumluluk", "Diğer"]
TUR_ADLARI = {"etkinlik": "Etkinlik", "proje": "Proje / Takım çağrısı", "duyuru": "Duyuru"}
MAX_PENDING = 2          # kişi başı onay bekleyen topluluk
POSTS_PER_HOUR = 10
COMMENTS_PER_HOUR = 5


def _since(hours=1):
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")


def make_slug(ad, universite):
    base = re.sub(r"[^a-z0-9]+", "-", fold(f"{ad} {universite}")).strip("-")[:70] or "topluluk"
    slug, n = base, 2
    while repo.get_community(slug=slug) is not None:
        slug, n = f"{base}-{n}", n + 1
    return slug


def _can_see(c):
    uid = session.get("user_id")
    return c["durum"] == "onaylandi" or is_admin() or (uid and c["kurucu_id"] == uid)


def _community_or_404(slug):
    c = repo.get_community(slug=slug)
    if c is None or not _can_see(c):
        abort(404)
    return c


def _is_manager(c):
    return repo.member_role(c["id"], session.get("user_id")) == "yonetici"


# --- sayfalar ----------------------------------------------------------------------

@bp.route("/topluluklar")
def topluluklar():
    uni = request.args.get("universite", "").strip()[:120]
    uid = session.get("user_id")
    benim = repo.get_user(uid) if uid else None
    benim_uni = ((benim["universite"] or "").strip() if benim else "")
    varsayilan = False
    if "universite" not in request.args and benim_uni:  # adres çubuğunda seçim yoksa kendi üniversitesinin toplulukları
        uni, varsayilan = benim_uni, True
    kat = request.args.get("kategori", "")
    q = fold(request.args.get("q", "").strip()[:80])
    tur = request.args.get("tur", "")
    tur = tur if tur in repo.POST_TURLERI else None
    rows = repo.list_communities()
    if uni:
        rows = [c for c in rows if fold(c["universite"]) == fold(uni)]
    if kat in KATEGORILER:
        rows = [c for c in rows if c["kategori"] == kat]
    if q:
        rows = [c for c in rows if q in fold(f"{c['ad']} {c['universite']} {c['aciklama']}")]
    unis = repo.campus_universities()
    if benim_uni and not any(universiteler.ayni(benim_uni, x) for x in unis):
        unis = sorted(unis + [benim_uni])
    return render_template(
        "topluluklar.html", communities=rows, feed=repo.campus_feed(tur=tur, universite=uni or None, limit=12),
        mine=repo.user_communities(uid) if uid else [], universiteler=unis, benim_uni=benim_uni,
        kategoriler=KATEGORILER, sec={"varsayilan": varsayilan, "universite": uni, "kategori": kat, "q": request.args.get("q", ""), "tur": tur or ""},
        tur_adlari=TUR_ADLARI, active="topluluk")


@bp.route("/topluluk/kur", methods=["GET", "POST"])
@login_required
def kur():
    uid = session["user_id"]
    user = repo.get_user(uid)
    form = {"ad": "", "universite": user["universite"] or "", "kategori": KATEGORILER[0], "aciklama": ""}
    error = None
    if request.method == "POST":
        form = {k: " ".join(request.form.get(k, "").split()) for k in ("ad", "universite", "kategori")}
        form["universite"] = universiteler.kanonik(form["universite"])
        form["aciklama"] = request.form.get("aciklama", "").strip()
        if not 3 <= len(form["ad"]) <= 80:
            error = "Topluluk adı 3-80 karakter olmalı."
        elif not 3 <= len(form["universite"]) <= 120:
            error = "Üniversite adını yazın."
        elif form["kategori"] not in KATEGORILER:
            error = "Bir kategori seçin."
        elif not 20 <= len(form["aciklama"]) <= 1000:
            error = "Açıklama 20-1000 karakter olmalı: topluluk ne yapar, kimler katılabilir?"
        elif repo.count_pending_communities(uid) >= MAX_PENDING:
            error = f"Onay bekleyen en fazla {MAX_PENDING} topluluğun olabilir."
        elif repo.community_name_taken(form["ad"], form["universite"]):
            error = "Bu üniversitede aynı adlı bir topluluk zaten var."
        if not error:
            slug = make_slug(form["ad"], form["universite"])
            repo.create_community(slug, form["ad"], form["universite"], form["kategori"], form["aciklama"], uid)
            flash("Topluluğun oluşturuldu. Yönetici onayladıktan sonra herkese görünür; o zamana kadar yalnızca sen görürsün.", "ok")
            return redirect(url_for("kampus.topluluk", slug=slug))
    return render_template("topluluk_kur.html", form=form, error=error, kategoriler=KATEGORILER, active="topluluk"), (400 if error else 200)


@bp.route("/topluluk/<slug>")
def topluluk(slug):
    c = _community_or_404(slug)
    tur = request.args.get("tur", "")
    tur = tur if tur in repo.POST_TURLERI else None
    uid = session.get("user_id")
    return render_template(
        "topluluk.html", c=c, posts=repo.community_posts(c["id"], tur), members=repo.community_members(c["id"]),
        rol=repo.member_role(c["id"], uid), tur=tur, tur_adlari=TUR_ADLARI, today=date.today().isoformat(),
        active="topluluk")


@bp.route("/topluluk/<slug>/katil", methods=["POST"])
@login_required
def katil(slug):
    c = _community_or_404(slug)
    if c["durum"] != "onaylandi":
        abort(400)
    repo.join_community(c["id"], session["user_id"])
    flash(f"{c['ad']} topluluğuna katıldın.", "ok")
    return redirect(url_for("kampus.topluluk", slug=slug))


@bp.route("/topluluk/<slug>/ayril", methods=["POST"])
@login_required
def ayril(slug):
    c = _community_or_404(slug)
    uid = session["user_id"]
    if repo.member_role(c["id"], uid) == "yonetici" and repo.count_admins(c["id"]) <= 1 and c["uye_sayisi"] > 1:
        flash("Ayrılmadan önce başka bir üyeyi yönetici yap; topluluk yöneticisiz kalamaz.", "hata")
    else:
        repo.leave_community(c["id"], uid)
        flash("Topluluktan ayrıldın.", "ok")
    return redirect(url_for("kampus.topluluk", slug=slug))


@bp.route("/topluluk/<slug>/uye/<int:user_id>/yonetici", methods=["POST"])
@login_required
def yonetici_yap(slug, user_id):
    c = _community_or_404(slug)
    if not _is_manager(c) or repo.member_role(c["id"], user_id) != "uye":
        abort(404)
    repo.set_member_role(c["id"], user_id, "yonetici")
    flash("Üye artık topluluk yöneticisi; paylaşım yapabilir.", "ok")
    return redirect(url_for("kampus.topluluk", slug=slug) + "#uyeler")


@bp.route("/topluluk/<slug>/gonderi", methods=["POST"])
@login_required
def gonderi_paylas(slug):
    c = _community_or_404(slug)
    if not _is_manager(c):
        abort(404)
    back = url_for("kampus.topluluk", slug=slug) + "#paylas"
    if c["durum"] != "onaylandi":
        flash("Topluluk onaylanınca paylaşım yapabilirsin.", "hata")
        return redirect(back)
    f = {k: request.form.get(k, "").strip() for k in ("tur", "baslik", "icerik", "tarih", "yer", "link")}
    f["baslik"], f["yer"] = " ".join(f["baslik"].split()), " ".join(f["yer"].split())
    err = None
    if f["tur"] not in repo.POST_TURLERI:
        err = "Paylaşım türünü seçin."
    elif not 5 <= len(f["baslik"]) <= 150:
        err = "Başlık 5-150 karakter olmalı."
    elif not 20 <= len(f["icerik"]) <= 3000:
        err = "Açıklama 20-3000 karakter olmalı."
    elif len(f["yer"]) > 120:
        err = "Yer en fazla 120 karakter olabilir."
    elif f["link"] and (not re.match(r"^https?://\S+$", f["link"]) or len(f["link"]) > 500):
        err = "Bağlantı http:// veya https:// ile başlamalı."
    elif f["tur"] == "duyuru":
        f["tarih"] = ""
    else:
        try:
            if date.fromisoformat(f["tarih"]) < date.today():
                err = "Tarih geçmiş olamaz."
        except ValueError:
            err = "Etkinlik günü / son başvuru tarihini seçin."
    if not err and repo.recent_post_count(session["user_id"], _since()) >= POSTS_PER_HOUR:
        err = "Çok hızlı paylaşım yapıyorsun; biraz sonra tekrar dene."
    name = ""
    up = request.files.get("gorsel")
    if not err and up is not None and up.filename:
        try:
            name = gorsel_srv.process(up.read(gorsel_srv.MAX_BYTES + 1))
        except gorsel_srv.GorselHatasi as e:
            err = f"Görsel: {e}"
    if err:
        flash(err, "hata")
        return redirect(back)
    pid = repo.add_post(c["id"], session["user_id"], f["tur"], f["baslik"], f["icerik"], f["tarih"], f["yer"], f["link"], name)
    flash("Paylaşıldı.", "ok")
    return redirect(url_for("kampus.gonderi", post_id=pid))


@bp.route("/gonderi/<int:post_id>")
def gonderi(post_id):
    p = repo.get_post(post_id)
    if p is None:
        abort(404)
    c = _community_or_404(p["c_slug"])
    if p["gizli"] and not (is_admin() or _is_manager(c)):
        abort(404)
    uid = session.get("user_id")
    return render_template("gonderi.html", p=p, c=c, comments=repo.post_comments(post_id, uid),
                           ilgi=repo.has_interest(post_id, uid), yonetebilir=bool(uid) and (p["user_id"] == uid or _is_manager(c) or is_admin()),
                           uid=uid, tur_adlari=TUR_ADLARI, active="topluluk")


def _visible_post_or_404(post_id):
    p = repo.get_post(post_id)
    if p is None or p["gizli"]:
        abort(404)
    c = _community_or_404(p["c_slug"])
    if c["durum"] != "onaylandi":
        abort(404)
    return p


@bp.route("/gonderi/<int:post_id>/ilgi", methods=["POST"])
@login_required
def ilgi(post_id):
    _visible_post_or_404(post_id)
    repo.toggle_interest(post_id, session["user_id"])
    return redirect(url_for("kampus.gonderi", post_id=post_id))


@bp.route("/gonderi/<int:post_id>/yorum", methods=["POST"])
@login_required
def yorum(post_id):
    _visible_post_or_404(post_id)
    body = " ".join(request.form.get("yorum", "").split())
    if not 5 <= len(body) <= 1000:
        flash("Yorum 5-1000 karakter olmalı.", "hata")
    elif repo.recent_post_comment_count(session["user_id"], _since()) >= COMMENTS_PER_HOUR:
        flash("Çok hızlı yorum yazıyorsun; biraz sonra tekrar dene.", "hata")
    else:
        repo.add_post_comment(post_id, session["user_id"], body)
        flash("Yorumun eklendi.", "ok")
    return redirect(url_for("kampus.gonderi", post_id=post_id) + "#yorumlar")


@bp.route("/gonderi/<int:post_id>/sikayet", methods=["POST"])
@login_required
def gonderi_sikayet(post_id):
    p = _visible_post_or_404(post_id)
    if p["user_id"] == session["user_id"]:
        flash("Kendi paylaşımını şikayet edemezsin.", "hata")
        return redirect(url_for("kampus.gonderi", post_id=post_id))
    hidden = repo.report_campus("gonderi", post_id, session["user_id"])
    flash("Şikayetin alındı, teşekkürler.", "ok")
    return redirect(url_for("kampus.topluluk", slug=p["c_slug"]) if hidden else url_for("kampus.gonderi", post_id=post_id))


@bp.route("/gonderi/<int:post_id>/sil", methods=["POST"])
@login_required
def gonderi_sil(post_id):
    p = repo.get_post(post_id)
    if p is None:
        abort(404)
    c = repo.get_community(community_id=p["community_id"])
    if not (p["user_id"] == session["user_id"] or _is_manager(c) or is_admin()):
        abort(404)
    gorsel_srv.delete(repo.delete_post(post_id))
    flash("Paylaşım silindi.", "ok")
    return redirect(url_for("community.yonetim") if request.form.get("geri") == "/yonetim" else url_for("kampus.topluluk", slug=c["slug"]))


@bp.route("/kampus-yorum/<int:comment_id>/sikayet", methods=["POST"])
@login_required
def yorum_sikayet(comment_id):
    k = repo.get_post_comment(comment_id)
    if k is None or k["gizli"]:
        abort(404)
    if k["user_id"] == session["user_id"]:
        flash("Kendi yorumunu şikayet edemezsin; silebilirsin.", "hata")
    else:
        repo.report_campus("yorum", comment_id, session["user_id"])
        flash("Şikayetin alındı, teşekkürler.", "ok")
    return redirect(url_for("kampus.gonderi", post_id=k["post_id"]) + "#yorumlar")


@bp.route("/kampus-yorum/<int:comment_id>/sil", methods=["POST"])
@login_required
def yorum_sil(comment_id):
    k = repo.get_post_comment(comment_id)
    if k is None:
        abort(404)
    p = repo.get_post(k["post_id"])
    c = repo.get_community(community_id=p["community_id"])
    if not (k["user_id"] == session["user_id"] or _is_manager(c) or is_admin()):
        abort(404)
    repo.delete_post_comment(comment_id)
    flash("Yorum silindi.", "ok")
    return redirect(url_for("community.yonetim") if request.form.get("geri") == "/yonetim"
                    else url_for("kampus.gonderi", post_id=k["post_id"]) + "#yorumlar")


# --- site yöneticisi -------------------------------------------------------------------

@bp.route("/yonetim/topluluk/<int:community_id>/<islem>", methods=["POST"])
@admin_required
def topluluk_karar(community_id, islem):
    c = repo.get_community(community_id=community_id)
    if c is None or c["durum"] != "bekliyor" or islem not in ("onayla", "reddet"):
        abort(404)
    kurucu = repo.get_user(c["kurucu_id"]) if c["kurucu_id"] else None
    site = current_app.config.get("SITE_URL", "")
    if islem == "onayla":
        repo.resolve_community(community_id, "onaylandi")
        if kurucu:
            mailer.send(kurucu["email"], f"Topluluğun onaylandı: {c['ad']}",
                        f"Merhaba {kurucu['ad_soyad']},\n\n\"{c['ad']}\" topluluğun onaylandı ve artık herkese görünüyor. "
                        f"Etkinlik, proje çağrısı ve duyuru paylaşabilirsin:\n{site}/topluluk/{c['slug']}\n")
        flash("Topluluk yayınlandı.", "ok")
    else:
        neden = request.form.get("neden", "").strip()[:200] or "Uygun bulunmadı."
        repo.resolve_community(community_id, "reddedildi", neden)
        if kurucu:
            mailer.send(kurucu["email"], f"Topluluk başvurun: {c['ad']}",
                        f"Merhaba {kurucu['ad_soyad']},\n\n\"{c['ad']}\" topluluk başvurun onaylanmadı. Neden: {neden}\n")
        flash("Topluluk reddedildi.", "ok")
    return redirect(url_for("community.yonetim"))


@bp.route("/yonetim/kampus/<hedef>/<int:hedef_id>/<islem>", methods=["POST"])
@admin_required
def kampus_moderasyon(hedef, hedef_id, islem):
    if hedef not in ("gonderi", "yorum") or islem not in ("gizle", "geri-al"):
        abort(404)
    repo.set_campus_hidden(hedef, hedef_id, islem == "gizle")
    flash("Güncellendi.", "ok")
    return redirect(url_for("community.yonetim"))
