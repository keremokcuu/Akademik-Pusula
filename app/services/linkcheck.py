"""Yayındaki ilanların bakımı: çalışmayan linkler ve uzun süredir doğrulanmamış ilanlar.

Süresi dolan ilanlar zaten listelerden kendiliğinden düşer (son gün sorgusu). Burada yakalananlar, son günü
gelmediği halde artık geçersiz olabilecek ilanlardır: sayfası kaldırılmış, adresi değişmiş, iptal edilmiş.
"""

import urllib.error
import urllib.request
from datetime import date, timedelta

from .. import repository as repo
from ..collectors.rss import UA

DEAD_AFTER = 2       # art arda bu kadar başarısız kontrolde kuyruğa düşer (tek seferlik kesintiler elenir)
STALE_DAYS = 45      # güvenilirlik rozetiyle aynı eşik
_OK_CODES = {401, 403, 405, 429}  # site bot isteğini reddediyor ama sayfa yerinde; ölü sayılmaz


def status_of(url, timeout=15):
    """HTTP durum kodu; ağ/DNS hatasında 0. Önce HEAD, desteklenmezse GET denenir."""
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(url, method=method, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - yalnızca yayındaki ilan linkleri
                return r.status
        except urllib.error.HTTPError as e:
            if method == "HEAD" and e.code in (403, 405, 501):
                continue
            return e.code
        except Exception:  # noqa: BLE001
            if method == "HEAD":
                continue
            return 0
    return 0


def is_alive(code):
    return 200 <= code < 400 or code in _OK_CODES


def check_links(checker=None, today=None):
    """-> {'kontrol': n, 'sorunlu': n, 'kuyruga': n}"""
    checker = checker or status_of
    stats = {"kontrol": 0, "sorunlu": 0, "kuyruga": 0}
    for o in repo.checkable_opportunities(today):
        code = checker(o["link"])
        stats["kontrol"] += 1
        if is_alive(code):
            if o["link_hata"]:
                repo.set_link_errors(o["id"], 0)
            continue
        stats["sorunlu"] += 1
        n = o["link_hata"] + 1
        repo.set_link_errors(o["id"], n)
        if n >= DEAD_AFTER:
            stats["kuyruga"] += repo.queue_add(
                "olu_link", f"olu_link:{o['id']}:{o['link']}", o["title"], o["link"],
                {"kod": code or "bağlantı kurulamadı", "deneme": n}, opp_id=o["id"],
            ) is not None
    return stats


def check_stale(today=None, days=STALE_DAYS):
    """Son doğrulaması `days` günden eski, hâlâ yayında olan ilanları yeniden kontrol için kuyruğa alır. -> eklenen"""
    today = today or date.today()
    before = (today - timedelta(days=days)).isoformat()
    added = 0
    for o in repo.stale_opportunities(before, today.isoformat()):
        added += repo.queue_add(
            "eski", f"eski:{o['id']}:{o['verified_at']}", o["title"], o["link"],
            {"verified_at": o["verified_at"], "deadline": o["deadline"]}, opp_id=o["id"],
        ) is not None
    return added
