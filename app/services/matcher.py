"""Arama ve etiket eşleştirme (eski matcher.py'nin yeni şemaya uyarlanmış hali).

Faz 3'te profil bilgisiyle (bölüm, sınıf, not ortalaması) "uygunluk skoru" buraya eklenecek.
"""

from ..textutil import fold, tokens

ALL_FIELDS = ("title", "kategori", "tags", "description")


def haystack(opp, fields=ALL_FIELDS):
    return fold(" ".join(str(opp[f] or "") for f in fields))


def match(opps, query):
    """Sorgudaki kelimelerden en az biri geçen ilanları, çok eşleşen önce olacak şekilde döndürür."""
    toks = tokens(query)
    if not toks:
        return list(opps)
    scored = []
    for opp in opps:
        text = haystack(opp)
        hits = sum(1 for t in toks if t in text)
        if hits:
            scored.append((hits / len(toks), opp["deadline"], opp))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [o for _, _, o in scored]


def contains_any(opps, keywords, fields=ALL_FIELDS):
    keys = [fold(k) for k in keywords]
    return [o for o in opps if any(k in haystack(o, fields) for k in keys)]


def similar(opps, target, limit=3):
    """Aynı kategoride olan ve ortak etiketi bulunan ilanlar (kendisi hariç)."""
    def tag_set(o):
        return {fold(t) for t in str(o["tags"] or "").split(",") if fold(t)}

    base_tags = tag_set(target)
    scored = []
    for o in opps:
        if o["id"] == target["id"]:
            continue
        score = len(base_tags & tag_set(o)) * 2 + (1 if fold(o["kategori"]) == fold(target["kategori"]) else 0)
        if score:
            scored.append((-score, o["deadline"], o))
    scored.sort(key=lambda x: (x[0], x[1]))
    return [o for _, _, o in scored[:limit]]


def eligibility(opp, user):
    """Profil bilgisine göre ilanın şartları: ('uygun'|'sart_tutmuyor'|'bilinmiyor', açıklama). Kesin karar değildir."""
    need = opp["min_gpa"] if "min_gpa" in opp.keys() else None
    if need is None:
        return ("bilinmiyor", "İlanın not ortalaması şartı kayıtlı değil; resmî duyuruyu kontrol et.")
    if user is None:
        return ("bilinmiyor", f"En az {need:.2f} not ortalaması isteniyor. Giriş yapıp profilini doldurursan karşılaştırırız.")
    if user["gpa"] is None:
        return ("bilinmiyor", f"En az {need:.2f} not ortalaması isteniyor. Profiline not ortalamanı girersen karşılaştırırız.")
    if user["gpa"] >= need:
        return ("uygun", f"Not ortalaması şartını sağlıyorsun (istenen {need:.2f}, senin {user['gpa']:.2f}).")
    return ("sart_tutmuyor", f"En az {need:.2f} not ortalaması isteniyor, profilindeki {user['gpa']:.2f}. Diğer şartlar için resmî duyuruya bak.")


def for_user(opps, user, limit=30):
    """Profildeki bölüm kelimelerine göre sıralı [(ilan, neden)] ; not ortalaması şartını tutmayanlar elenir."""
    toks = tokens(user["bolum"] or "")
    out = []
    for o in opps:
        if eligibility(o, user)[0] == "sart_tutmuyor":
            continue
        text = haystack(o)
        hits = [t for t in toks if t in text]
        if hits:
            out.append((-len(hits), o["deadline"], o, "Bölümünle eşleşen: " + ", ".join(hits)))
    out.sort(key=lambda x: (x[0], x[1]))
    return [(o, why) for _, _, o, why in out[:limit]]
