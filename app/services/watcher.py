"""Sayfa nöbetçisi: katalogdaki programların resmî sayfalarını kontrol eder.

Her programın izlenen sayfası indirilir, ana metni çıkarılır ve özeti (hash) saklanır. Özet değişirse kuyruğa
"degisti" uyarısı düşer: yeni çağrı açılmış, tarih uzatılmış ya da sonuçlar ilan edilmiş olabilir. Uyarıda sayfada
bulunan gelecek tarihler ve "başvuru" geçen kısım gösterilir; yönetici bir dakikada karar verir.
Ayrıca programın genelde açıldığı ay geldiyse ve açık dönem yoksa "beklenen" hatırlatması düşer.
"""

import hashlib
import re
from datetime import date

from .. import repository as repo
from ..collectors.dates import MONTHS, find_deadline
from ..collectors.htmlpage import _robots, decode, extract_page
from ..collectors.rss import fetch
from ..textutil import fold

ERROR_LIMIT = 3  # art arda bu kadar erişilemezse yöneticiye bildirilir
_TIME = re.compile(r"\b\d{1,2}[:.]\d{2}(?:[:.]\d{2})?\b")  # saat gibi her gün değişen parçalar özete girmesin
_NUM_DATE = re.compile(r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b")
_TXT_DATE = re.compile(r"\b(\d{1,2})\s+(" + "|".join(MONTHS) + r")\s+(\d{4})\b")


def fingerprint(text, today=None):
    """Sayfa metninin kararlı özeti: boşluklar, saatler ve bugünün tarihi çıkarılır (sitedeki saat/tarih göstergesi
    her gün değişmesin diye)."""
    t = fold(text)
    t = _TIME.sub(" ", t)
    d = today or date.today()
    for s in (d.strftime("%d.%m.%Y"), d.strftime("%d/%m/%Y"), f"{d.day} {list(MONTHS)[d.month - 1]} {d.year}"):
        t = t.replace(s, " ")
    t = re.sub(r"\s+", " ", t).strip()
    return hashlib.sha256(t.encode("utf-8")).hexdigest()


def future_dates(text, today=None, limit=6):
    """Metindeki bugünden sonraki tarihler (sıralı, tekrarsız)."""
    today = today or date.today()
    t = fold(text)
    found = set()
    for d, m, y in _NUM_DATE.findall(t):
        found.add((y, m, d))
    for d, mname, y in _TXT_DATE.findall(t):
        found.add((y, MONTHS[mname], d))
    out = []
    for y, m, d in found:
        try:
            dt = date(int(y), int(m), int(d))
        except ValueError:
            continue
        if dt >= today:
            out.append(dt.isoformat())
    return sorted(out)[:limit]


def snippet(text, width=320):
    """'Başvuru' geçen ilk yerin çevresi (yoksa metnin başı)."""
    m = re.search(r"(?i)ba[şs]vuru|son g[üu]n|deadline", text)
    start = max(0, m.start() - 80) if m else 0
    return text[start:start + width].strip()


def _window_start(months, month):
    """aylar=[10,11], ay=11 -> 10 (aynı başvuru penceresinin ilk ayı)."""
    start = month
    while (start - 2) % 12 + 1 in months and (start - 2) % 12 + 1 != month:
        start = (start - 2) % 12 + 1
    return start


def check_program(program, fetcher=None, today=None):
    """Tek programı kontrol eder. -> 'ilk' | 'ayni' | 'degisti' | 'hata'"""
    today = today or date.today()
    fetcher = fetcher or fetch
    try:
        if not _robots(program["izle_url"], fetcher)(program["izle_url"]):
            raise PermissionError("robots.txt izin vermiyor")
        title, text = extract_page(decode(fetcher(program["izle_url"])))
    except Exception:  # noqa: BLE001 - ağ/HTTP hatası
        repo.update_program_check(program["id"], hata=True)
        if program["hata_sayisi"] + 1 >= ERROR_LIMIT:
            repo.queue_add("erisilemiyor", f"erisilemiyor:{program['id']}:{today.strftime('%Y-%m')}", program["ad"],
                           program["izle_url"], {"hata": program["hata_sayisi"] + 1}, program_id=program["id"])
        return "hata"
    h = fingerprint(title + " " + text, today)
    if not program["sayfa_hash"]:
        repo.update_program_check(program["id"], h)
        return "ilk"
    if h == program["sayfa_hash"]:
        repo.update_program_check(program["id"], h)
        return "ayni"
    repo.update_program_check(program["id"], h, degisti=True)
    oneri = find_deadline(title + " . " + text[:8000])
    repo.queue_add(
        "degisti", f"degisti:{program['id']}:{h[:16]}", program["ad"], program["izle_url"],
        {"oneri": oneri if oneri and oneri >= today.isoformat() else None,
         "tarihler": future_dates(text, today), "ozet": snippet(text),
         "acik_id": repo.open_cycle_id(program["id"], today.isoformat())},
        program_id=program["id"],
    )
    return "degisti"


def expected_reminders(today=None):
    """Genelde bu ay açılan ama sitede açık dönemi olmayan programlar için hatırlatma. -> eklenen sayısı"""
    today = today or date.today()
    added = 0
    for p in repo.list_programs():
        months = [int(a) for a in p["aylar"].split(",") if a.strip()]
        if today.month not in months or p["acik_id"]:
            continue
        start = _window_start(months, today.month)
        added += repo.queue_add(
            "beklenen", f"beklenen:{p['id']}:{today.year}-{start}", p["ad"], p["resmi_url"],
            {"aylar": months, "tahmini": bool(p["tahmini"]), "son_donem": p["son_donem"]}, program_id=p["id"],
        ) is not None
    return added


def run(fetcher=None, today=None, pause=1.0):
    """Tüm izlenen programları kontrol eder. -> {'ilk': n, 'ayni': n, 'degisti': n, 'hata': n, 'beklenen': n}"""
    import time

    stats = {"ilk": 0, "ayni": 0, "degisti": 0, "hata": 0}
    for i, p in enumerate(repo.watched_programs()):
        if i and pause:
            time.sleep(pause)
        stats[check_program(p, fetcher, today)] += 1
    stats["beklenen"] = expected_reminders(today)
    return stats
