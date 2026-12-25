"""Kural tabanlı asistan: soruyu anlayıp YALNIZCA veritabanımızdaki ilanları listeler (uydurma yok, dış yapay zekâ yok)."""

from datetime import date

from .. import content
from ..textutil import fold
from . import matcher, notifier

CATEGORIES = {"staj": ["staj"], "burs": ["burs"], "yarisma": ["yarisma"], "teknofest": ["teknofest"],
              "gonullu": ["gonullu"], "erasmus": ["erasmus", "degisim", "dayanisma"], "proje": ["proje"], "egitim": ["egitim"]}
URGENT = ("yaklas", "acil", "son gun", "kritik", "bitmek", "bitiyor", "biten", "kalan", "bu hafta")
WEEK = ("hafta",)
STOP = {"ilan", "ilanlar", "ilanlari", "ilani", "programi", "programlari", "firsat", "firsatlar", "var", "mi", "mı", "icin",
        "bul", "goster", "listele", "neler", "hangi", "olan", "ve", "bir", "bana", "lazim", "ariyorum", "istiyorum"}
PERSONAL = ("bana uygun", "bana gore", "benim icin", "bolumume", "bolumum", "profilime", "uygun olan")
LIMIT = 8


def _pack(opps):
    return [{"id": o["id"], "title": o["title"], "deadline": o["deadline"], "kategori": o["kategori"]} for o in opps[:LIMIT]]


def _kelimeler(text):
    return {w for w in fold(text).replace("?", " ").replace(",", " ").replace(".", " ").split() if len(w) > 3 and w not in STOP}


def _yardim(q):
    """Soru site hakkındaysa (nasıl, nedir, CV, mülakat...) SSS ve rehber yazılarından en uygun olanları bulur."""
    qk = {w[:5] for w in _kelimeler(q)}
    if not qk:
        return None, []
    puanli = []
    for f in content.FAQS:
        ortak = qk & {w[:5] for w in _kelimeler(f["question"] + " " + f["short"])}
        if ortak:
            puanli.append((len(ortak), "faq", f))
    for a in content.ARTICLES:
        ortak = qk & {w[:5] for w in _kelimeler(a["title"] + " " + a["badge"] + " " + a["summary"])}
        if ortak:
            puanli.append((len(ortak), "yazi", a))
    puanli.sort(key=lambda x: -x[0])
    if not puanli or puanli[0][0] < min(2, len(qk)):
        return None, []
    links = [{"title": (x["question"] if k == "faq" else x["title"]), "url": ("/sss/" if k == "faq" else "/rehber/") + x["slug"]}
             for _, k, x in puanli[:3]]
    ilk = puanli[0]
    metin = ilk[2]["short"] if ilk[1] == "faq" else ilk[2]["summary"]
    return metin, links


YARDIM_ISARETLERI = ("nasil", "nedir", "ne demek", "kimler", "neden", "mulakat", "cv", "basvuru yap", "guvenilir", "dogrula", "kvkk", "veri")


def answer(message, opps, user=None, today=None):
    """-> {"text": str, "items": [...]}"""
    today = today or date.today()
    q = fold(message)[:200]
    if not q:
        return {"text": "Ne aradığını yaz: örneğin \"yaklaşan burslar\", \"yazılım stajı\" ya da \"bana uygun ilanlar\".", "items": []}

    if any(k in q for k in PERSONAL):
        if user is None:
            return {"text": "Sana uygun ilanları gösterebilmem için giriş yapmalısın.", "items": []}
        if not (user["bolum"] or "").strip():
            return {"text": "Profiline bölümünü eklersen sana göre listeleyebilirim.", "items": []}
        found = [o for o, _ in matcher.for_user(opps, user, LIMIT)]
        if not found:
            return {"text": f"\"{user['bolum']}\" bölümüyle eşleşen aktif ilan bulamadım.", "items": []}
        return {"text": f"Bölümüne ({user['bolum']}) ve not ortalamana göre {len(found)} ilan:", "items": _pack(found)}

    if any(k in q for k in YARDIM_ISARETLERI) and not any(c in q for c in CATEGORIES):
        metin, links = _yardim(q)
        if metin:
            return {"text": metin, "items": [], "links": links}

    pool = list(opps)
    label = []
    for key, words in CATEGORIES.items():
        if key in q:
            pool = matcher.contains_any(pool, words, ("title", "kategori", "tags"))
            label.append(key)
    # kategori sözcükleri dışında kalan kelimelerle daralt ("yazılım stajı" -> staj + yazılım)
    words = [w for w in q.replace(",", " ").split() if w not in STOP and not any(w.startswith(k) for k in CATEGORIES)
             and not any(u in w for u in ("yaklas", "acil", "kritik", "bit", "kalan", "hafta", "son", "gun"))]
    note = ""
    if label and words:
        narrowed = matcher.match(pool, " ".join(words))
        if narrowed:
            pool = narrowed
            label.append(" ".join(words))
        else:
            note = f"\"{' '.join(words)}\" ile eşleşen bulamadım; genel sonuçları gösteriyorum. "
    if any(k in q for k in URGENT) or any(k in q for k in WEEK):
        days = 7 if any(k in q for k in WEEK) else 15
        pool = notifier.urgent(pool, days, today)
        label.append(f"{days} gün içinde bitenler")
    elif not label:
        pool = matcher.match(pool, q)
        label.append("aramana uyanlar")
    if not any("içinde bitenler" in x for x in label):
        pool = sorted(pool, key=lambda o: o["deadline"])
    if not pool:
        return {"text": "Bununla eşleşen aktif ilan bulamadım. Farklı kelimelerle ya da \"staj\", \"burs\", \"yaklaşan\" gibi sorabilirsin.", "items": []}
    return {"text": f"{note}{len(pool)} ilan buldum ({', '.join(label)}). İlk {min(len(pool), LIMIT)} tanesi:", "items": _pack(pool)}
