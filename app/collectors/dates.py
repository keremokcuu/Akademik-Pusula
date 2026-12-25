"""Metinden 'son başvuru' tarihi çıkarma (Türkçe ay adları ve 31.12.2026 biçimi)."""

import re
from datetime import date

from ..textutil import fold

MONTHS = {"ocak": 1, "subat": 2, "mart": 3, "nisan": 4, "mayis": 5, "haziran": 6, "temmuz": 7,
          "agustos": 8, "eylul": 9, "ekim": 10, "kasim": 11, "aralik": 12}
_NUM = re.compile(r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b")
_TXT = re.compile(r"\b(\d{1,2})\s+(" + "|".join(MONTHS) + r")\s+(\d{4})\b")
_KEYS = ("son basvuru", "son gun", "basvuru tarihi", "son tarih", "deadline", "kadar")


def _mk(d, m, y):
    try:
        return date(int(y), int(m), int(d))
    except ValueError:
        return None


def find_deadline(text):
    """Metindeki tarihlerden 'son başvuru' ifadesine en yakın olanı döner (yoksa tek tarih varsa onu); bulamazsa None."""
    t = fold(text)
    found = []
    for m in _NUM.finditer(t):
        found.append((m.start(), _mk(m.group(1), m.group(2), m.group(3))))
    for m in _TXT.finditer(t):
        found.append((m.start(), _mk(m.group(1), MONTHS[m.group(2)], m.group(3))))
    found = [(p, d) for p, d in found if d]
    if not found:
        return None
    keyed = [(p, d) for p, d in found if any(k in t[max(0, p - 40):p + 5] for k in _KEYS)]
    if keyed:
        return keyed[-1][1].isoformat()
    return found[0][1].isoformat() if len(found) == 1 else None


_GPA = re.compile(r"(?:en az|asgari|minimum|min\.?)\s*(\d[.,]\d{1,2})|(\d[.,]\d{1,2})\s*(?:ve ustu|ve uzeri|\+)")


def find_min_gpa(text):
    """'ağırlıklı genel not ortalaması en az 3.00' -> 3.0 (4'lük sistem varsayılır; 100'lük ifadeler yok sayılır)."""
    t = fold(text)
    if "not ortalamasi" not in t and "ortalama" not in t and "gpa" not in t and "agno" not in t:
        return None
    for m in _GPA.finditer(t):
        try:
            v = float((m.group(1) or m.group(2)).replace(",", "."))
        except ValueError:
            continue
        if 1.0 <= v <= 4.0:
            return v
    return None


_EKEYS = ("tarih", "etkinlik", "zaman", "saat", "gun", "baslang", "yer ")


def find_event_date(text, today=None):
    """Etkinlik duyurusunun metninden ETKİNLİK gününü bulur (son başvuru değil). Yalnızca bugün ve sonrası döner.
    Önce 'tarih/saat/etkinlik/zaman' sözcüklerine yakın gelecek tarih; yoksa metinde tek bir gelecek tarih varsa o; yoksa None."""
    today = (today or date.today()).isoformat()
    t = fold(text)
    found = []
    for m in _NUM.finditer(t):
        found.append((m.start(), _mk(m.group(1), m.group(2), m.group(3))))
    for m in _TXT.finditer(t):
        found.append((m.start(), _mk(m.group(1), MONTHS[m.group(2)], m.group(3))))
    future = sorted((p, d.isoformat()) for p, d in found if d and d.isoformat() >= today)
    if not future:
        return None
    keyed = [(p, d) for p, d in future if any(k in t[max(0, p - 30):p + 3] for k in _EKEYS)
             and not any(k in t[max(0, p - 30):p + 3] for k in ("son basvuru", "basvuru tarihi", "son tarih"))]
    if keyed:
        return keyed[0][1]
    return future[0][1] if len({d for _, d in future}) == 1 else None
