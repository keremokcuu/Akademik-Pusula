"""Herkese açık sayfalar: ana sayfa, ilan listeleri, geçmiş arşivi, etkinlikler."""

from flask import Blueprint, abort, current_app, redirect, render_template, request, session, url_for

from .. import content, repository as repo
from ..services import matcher, notifier, trust, bolumler
from ..textutil import fold

bp = Blueprint("public", __name__)

MAX_QUERY = 100


def _arg(name):
    return request.args.get(name, "").strip()[:MAX_QUERY]


@bp.route("/")
def index():
    query = _arg("user_tags")
    opps = repo.active_opportunities()
    gercek = [o for o in opps if not o["is_demo"]] or opps  # şerit için önce gerçek ilanlar
    son_dakika = None
    if gercek:
        o = gercek[0]  # listeler son güne göre sıralı
        son_dakika = {"id": o["id"], "title": o["title"], "deadline": o["deadline"],
                      "kalan": notifier.days_left(o["deadline"]) or 0}
    if query:
        opps = matcher.match(opps, query)
    else:
        critical = notifier.urgent(opps, current_app.config["CRITICAL_DAYS"])
        opps = critical[:8] if len(critical) >= 4 else opps[:8]
    return render_template("index.html", all_opps=opps, son_dakika=son_dakika, active="home")


TUR_KELIMELERI = {"staj", "burs", "yarışma", "eğitim", "gönüllülük", "değişim"}


def _parts(kategori):
    return [p.strip() for p in str(kategori or "").split("&") if p.strip()]


def _list_page(title, pool, active, drop_words=(), show_sure=True, bolum_filter=False):
    """Tüm liste sayfaları için ortak: arama + alan (kategori) + kalan süre filtresi."""
    search, alan, sure = _arg("search"), _arg("alan"), _arg("sure")
    bolum = _arg("bolum") if bolum_filter else ""
    secili_bolum = bolumler.bul(bolum) if bolum else None
    drop = {fold(w) for w in drop_words}
    # Alan seçenekleri, filtrelemeden ÖNCEKİ havuzdan çıkarılır; böylece seçince diğer seçenekler kaybolmaz.
    alanlar = sorted({p for o in pool for p in _parts(o["kategori"]) if fold(p) not in drop}, key=fold)
    opps = list(pool)
    if search:
        opps = matcher.match(opps, search)
    if alan:
        opps = [o for o in opps if fold(alan) in {fold(p) for p in _parts(o["kategori"])}]
    if secili_bolum:
        opps = [o for o in opps if bolumler.eslesir(o, secili_bolum)]
    if sure.isdigit() and show_sure:
        opps = [o for o in opps if (notifier.days_left(o["deadline"]) or 0) <= int(sure)]
    return render_template(
        "kategori.html", title=title, opps=opps, active=active, search_val=search,
        selected_bolum=secili_bolum["ad"] if secili_bolum else "", bolum_gruplari=bolumler.gruplar() if bolum_filter else [],
        alanlar=alanlar, selected_alan=alan, selected_sure=sure, show_sure=show_sure, bolum_filter=bolum_filter,
        total=len(pool), filtered=bool(search or alan or secili_bolum or sure),
    )


@bp.route("/tum-firsatlar")
def tum_firsatlar():
    return _list_page("Tüm İlanlar", repo.active_opportunities(), "tum")


@bp.route("/stajlar")
def stajlar():
    pool = matcher.contains_any(repo.active_opportunities(), ["staj"], ("title", "kategori", "tags"))
    return _list_page("Staj Programları", pool, "staj", drop_words=("staj",), bolum_filter=True)


@bp.route("/burslar")
def burslar():
    pool = matcher.contains_any(repo.active_opportunities(), ["burs"])
    return _list_page("Burs Programları", pool, "burs", drop_words=("burs",))


@bp.route("/yarismalar")
def yarismalar():
    pool = matcher.contains_any(repo.active_opportunities(), ["yarışma", "teknofest", "hackathon", "olimpiyat"], ("title", "kategori", "tags"))
    return _list_page("Yarışmalar", pool, "yarisma", drop_words=("yarışma",))


@bp.route("/teknofest")
def teknofest():  # eski adres: kayıtlı bağlantılar bozulmasın
    return redirect(url_for("public.yarismalar", **request.args), 301)


@bp.route("/gonulluluk")
def gonulluluk():
    pool = matcher.contains_any(repo.active_opportunities(), ["gönüllü", "erasmus", "değişim", "dayanışma", "volunteer"], ("title", "kategori", "tags"))
    return _list_page("Gönüllülük & Değişim", pool, "gonulluluk", drop_words=("gönüllülük", "değişim"))


@bp.route("/gecmis")
def gecmis():
    """Süresi dolmuş ilanlar. Aynı programın bir sonraki dönemini tahmin etmek için de işe yarar."""
    return _list_page("Geçmiş İlanlar", repo.past_opportunities(), "gecmis", show_sure=False)


@bp.route("/etkinlikler")
def etkinlikler():
    show_past = request.args.get("gecmis") == "1"
    search, kategori = _arg("search"), _arg("kategori")
    pool = repo.events(past=show_past)
    kategoriler = sorted({e["category"] for e in pool if e["category"]}, key=fold)
    evs = list(pool)
    if search:
        keys = [fold(t) for t in search.split()]
        evs = [e for e in evs if all(k in fold(" ".join((e["title"], e["category"], e["location"], e["tags"], e["description"]))) for k in keys)]
    if kategori:
        evs = [e for e in evs if e["category"] == kategori]
    return render_template(
        "etkinlikler.html", events=evs, active="events", show_past=show_past, search_val=search,
        kategoriler=kategoriler, selected_kategori=kategori, total=len(pool),
    )


@bp.route("/kaydedilenler")
def kaydedilenler():
    # Kaydedilenler şu an tarayıcıda (localStorage) tutuluyor; Faz 1'de hesaba bağlanacak.
    return render_template("kaydedilenler.html", active="saved")


# --- detay sayfaları ---------------------------------------------------------

@bp.route("/ilan/<int:opp_id>")
def ilan_detay(opp_id):
    opp = repo.get_opportunity(opp_id)
    if opp is None:
        abort(404)
    have = repo.document_types(session["user_id"]) if session.get("user_id") else None
    return render_template(
        "ilan_detay.html",
        opp=opp,
        left=notifier.days_left(opp["deadline"]),
        checklist=content.checklist_for(opp),
        have=have,
        app_row=repo.get_application(session["user_id"], opp_id) if session.get("user_id") else None,
        statuses=content.STATUSES,
        trust=trust.level(opp),
        comments=repo.list_comments(opp_id, session.get("user_id")),
        uid=session.get("user_id"),
        elig=matcher.eligibility(opp, repo.get_user(session["user_id"]) if session.get("user_id") else None),
        similar=matcher.similar(repo.active_opportunities(), opp),
        link_ok=str(opp["link"] or "").startswith(("http://", "https://")),
        active="tum",
    )


@bp.route("/etkinlik/<int:event_id>")
def etkinlik_detay(event_id):
    ev = repo.get_event(event_id)
    if ev is None:
        abort(404)
    return render_template(
        "etkinlik_detay.html",
        ev=ev,
        left=notifier.days_left(ev["date"]),
        link_ok=str(ev["link"] or "").startswith(("http://", "https://")),
        active="events",
    )


# --- rehber ve sıkça sorulan sorular -----------------------------------------

@bp.route("/rehber")
def rehber():
    return render_template("rehber.html", articles=content.ARTICLES, active="rehber")


@bp.route("/rehber/<slug>")
def yazi(slug):
    article = content.ARTICLE_BY_SLUG.get(slug)
    if article is None:
        abort(404)
    others = [a for a in content.ARTICLES if a["slug"] != slug]
    return render_template("yazi.html", article=article, others=others, active="rehber")


@bp.route("/sss")
def sss():
    return render_template("sss.html", faqs=content.FAQS, active="sss")


@bp.route("/sss/<slug>")
def sss_detay(slug):
    faq = content.FAQ_BY_SLUG.get(slug)
    if faq is None:
        abort(404)
    others = [f for f in content.FAQS if f["slug"] != slug][:4]
    return render_template("sss_detay.html", faq=faq, others=others, active="sss")


@bp.route("/sana-uygun")
def sana_uygun():
    if not session.get("user_id"):
        return redirect(url_for("auth.login", next="/sana-uygun"))
    user = repo.get_user(session["user_id"])
    if user is None:
        session.clear()
        return redirect(url_for("auth.login"))
    opps = repo.active_opportunities()
    items = matcher.for_user(opps, user) if (user["bolum"] or "").strip() else None
    ai = {"kaynak": "kural", "ozet": "", "neden": ""}
    if items is not None:
        sonuc = _uygun_ai(user, opps)
        if sonuc.get("items"):
            items, ai = sonuc["items"], {"kaynak": "ai", "ozet": sonuc.get("ozet", ""), "neden": ""}
        else:
            ai["neden"] = sonuc.get("neden", "")
    return render_template("sana_uygun.html", user=user, items=items, ai=ai, active="uygun")


def _uygun_ai(user, opps):
    """Yapay zekâ (Groq/Gemini) ile profile göre sıralama. 6 saat önbelleğe alınır (aynı profil + aynı ilan listesi = aynı sonuç, kota harcanmaz)."""
    import hashlib
    import time

    from ..services import ai_asistan
    if not ai_asistan.etkin():
        return {"neden": "anahtar"}
    cfg = current_app.config
    kisi = f"u:{user['id']}"
    imza = hashlib.sha1(f"{user['bolum']}|{user['sinif']}|{user['gpa']}|{sorted(o['id'] for o in opps)}".encode()).hexdigest()
    onbellek = current_app.extensions.setdefault("uygun_onbellek", {})
    kayit = onbellek.get(kisi)
    if kayit and kayit["imza"] == imza and time.time() - kayit["zaman"] < 6 * 3600:
        return kayit["sonuc"]
    if repo.ai_usage(kisi) >= cfg["ASISTAN_KISI_GUNLUK"] or repo.ai_usage("toplam") >= cfg["ASISTAN_TOPLAM_GUNLUK"]:
        return {"neden": "limit"}
    try:
        sonuc = ai_asistan.uygun_ilanlar(user, opps, transport=current_app.extensions.get("gemini_transport"))
        repo.ai_usage_add([kisi, "toplam"])
    except ai_asistan.AIHatasi as e:
        current_app.logger.warning("Sana uygun ilanlar: yapay zekâ kullanılamadı, bölüm eşleştirmesine düşüldü: %s", e)
        return {"neden": "hata"}
    onbellek[kisi] = {"imza": imza, "zaman": time.time(), "sonuc": sonuc}
    return sonuc


@bp.route("/kvkk")
def kvkk():
    return render_template("kvkk.html", sections=content.KVKK, contact=current_app.config.get("CONTACT_EMAIL", ""), active="kvkk")


@bp.route("/asistan")
def asistan():
    return render_template("asistan.html", active="asistan")


@bp.route("/asistan/sor", methods=["POST"])
def asistan_sor():
    from flask import jsonify

    from ..services import ai_asistan, assistant
    body = request.get_json(silent=True) or {}
    mesaj = str(body.get("mesaj", ""))[:ai_asistan.MAX_MSG]
    gecmis = body.get("gecmis") if isinstance(body.get("gecmis"), list) else []
    gecmis = [m for m in gecmis[-10:] if isinstance(m, dict)]
    user = repo.get_user(session["user_id"]) if session.get("user_id") else None
    opps = repo.active_opportunities()
    cfg = current_app.config
    if mesaj.strip() and ai_asistan.etkin():
        kisi = f"u:{user['id']}" if user else f"ip:{request.remote_addr}"
        if repo.ai_usage(kisi) >= cfg["ASISTAN_KISI_GUNLUK"] or repo.ai_usage("toplam") >= cfg["ASISTAN_TOPLAM_GUNLUK"]:
            out = assistant.answer(mesaj, opps, user)
            out["text"] = "Bugünkü yapay zekâ kullanım sınırına ulaşıldı; basit aramayla cevaplıyorum. " + out["text"]
            return jsonify(dict(out, kaynak="kural", neden="limit"))
        uygun = opps
        if user and user["gpa"] is not None:  # not ortalaması yapay zekâ servisine gönderilmez; uymayan ilanlar burada elenir
            uygun = [o for o in opps if not o["min_gpa"] or o["min_gpa"] <= user["gpa"]]
        try:
            out = ai_asistan.yanitla(mesaj, gecmis, uygun, repo.list_programs(), (user["bolum"] or "") if user else "",
                                     transport=current_app.extensions.get("gemini_transport"))
            repo.ai_usage_add([kisi, "toplam"])
            return jsonify(dict(out, kaynak="ai"))
        except ai_asistan.AIHatasi as e:
            current_app.logger.warning("Yapay zekâ kullanılamadı, kural tabanlı asistana düşüldü: %s", e)
            return jsonify(dict(assistant.answer(mesaj, opps, user), kaynak="kural", neden="hata"))
    return jsonify(dict(assistant.answer(mesaj, opps, user), kaynak="kural", neden="" if ai_asistan.etkin() else "anahtar"))
