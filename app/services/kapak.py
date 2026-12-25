"""İlan kartlarının otomatik kapağı: ilanın türüne göre renk geçişi + simge.

Görseli olmayan her ilan bu kapağı alır; böylece tüm kartlar fotoğraflıymış gibi tutarlı görünür ve ilan başına
görsel aramak gerekmez. Tür, kategori + başlıktaki anahtar kelimelerden bulunur (ilk eşleşen kazanır).
"""

from ..textutil import fold

# (anahtar kelimeler, tür adı, Tailwind renk geçişi, simge)
TURLER = [
    (("gonullu", "erasmus", "degisim", "dayanisma"), "Gönüllülük", "from-lime-500 via-green-600 to-emerald-700", "heart"),
    (("teknofest", "yarisma", "hackathon", "olimpiyat"), "Yarışma", "from-amber-500 via-orange-500 to-rose-600", "trophy"),
    (("staj", "intern", "yetenek programi"), "Staj", "from-sky-500 via-blue-600 to-indigo-700", "briefcase"),
    (("burs", "kredi"), "Burs", "from-emerald-500 via-teal-600 to-cyan-700", "cap"),
    (("proje", "arastirma", "ar-ge", "destek"), "Destek", "from-violet-500 via-purple-600 to-indigo-700", "star"),
    (("etkinlik", "zirve", "konferans", "seminer", "kariyer gunu", "atolye", "webinar"), "Etkinlik", "from-fuchsia-500 via-pink-600 to-rose-600", "calendar"),
    (("egitim", "kurs", "sertifika", "akademi", "bootcamp"), "Eğitim", "from-cyan-500 via-sky-600 to-blue-700", "book"),
]
VARSAYILAN = ("Fırsat", "from-slate-500 via-slate-600 to-slate-800", "folder")


def bilgi(kategori, title=""):
    """-> {"tur": "Staj", "renk": "from-... to-...", "ikon": "briefcase"}"""
    k = fold(kategori or "")
    t = fold(title or "")
    for words, tur, renk, ikon in TURLER:  # önce kategori, sonra başlık
        if any(w in k for w in words):
            return {"tur": tur, "renk": renk, "ikon": ikon}
    for words, tur, renk, ikon in TURLER:
        if any(w in t for w in words):
            return {"tur": tur, "renk": renk, "ikon": ikon}
    return {"tur": VARSAYILAN[0], "renk": VARSAYILAN[1], "ikon": VARSAYILAN[2]}


AVATAR_RENKLERI = ["from-teal-500 to-emerald-600", "from-sky-500 to-indigo-600", "from-violet-500 to-fuchsia-600",
                   "from-amber-500 to-orange-600", "from-rose-500 to-pink-600", "from-cyan-500 to-blue-600",
                   "from-lime-500 to-green-600", "from-indigo-500 to-purple-600"]


def avatar_renk(text):
    """Aynı ada her zaman aynı renk (topluluk avatarı ve kapak şeridi)."""
    return AVATAR_RENKLERI[sum(ord(ch) for ch in (text or "")) % len(AVATAR_RENKLERI)]


def bas_harfler(text):
    words = [w for w in (text or "").replace("&", " ").split() if w[:1].isalnum()]
    return "".join(w[0] for w in words[:2]).upper() or "?"
