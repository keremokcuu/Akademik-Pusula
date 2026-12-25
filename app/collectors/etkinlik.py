"""Üniversite etkinlik toplayıcı: bir üniversitenin etkinlik/duyuru listesi sayfasından etkinlikleri toplar.

Kaynak: {"universite": "Trakya Üniversitesi", "url": "<etkinlik listesi>", "link_contains": "/etkinlik", "max": 15,
         "haric": ["sonuç"], "kategori": "Üniversite Etkinliği"}
İlan toplayıcıdan farkı: aranan tarih "son başvuru" değil etkinliğin kendi günüdür; geçmiş etkinlikler atlanır.
Etkinlik gününü güvenle bulamadığı duyuruyu almaz (yanlış tarih yayınlamaktansa eksik bırakmak daha güvenli).
"""

import time
from datetime import date

from .dates import find_event_date
from .htmlpage import _robots, decode, extract_links, extract_page
from .rss import fetch


def collect(source, fetcher=None, today=None, pause=1.0):
    """-> (kabul edilenler, atlananlar[(başlık/url, neden)])"""
    today = today or date.today()
    fetcher = fetcher or fetch
    ok, skipped = [], []
    can_fetch = _robots(source["url"], fetcher)
    if not can_fetch(source["url"]):
        return ok, [(source["url"], "robots.txt izin vermiyor")]
    listing = decode(fetcher(source["url"]))
    links = extract_links(listing, source["url"], source.get("link_contains", ""))
    if not links:
        return ok, [(source["url"], "listede link_contains'e uyan bağlantı bulunamadı")]
    uni = source.get("universite", "")
    for url in links[: int(source.get("max", 15))]:
        if not can_fetch(url):
            skipped.append((url, "robots.txt izin vermiyor"))
            continue
        try:
            title, text = extract_page(decode(fetcher(url)))
        except Exception as exc:  # noqa: BLE001
            skipped.append((url, f"açılamadı: {exc}"))
            continue
        finally:
            if pause:
                time.sleep(pause)
        if not title:
            skipped.append((url, "başlık yok"))
            continue
        if any(h.lower() in title.lower() for h in source.get("haric", [])):
            skipped.append((title, "hariç tutulan sözcük"))
            continue
        d = find_event_date(title + " . " + text[:6000], today)
        if not d:
            skipped.append((title, "etkinlik tarihi bulunamadı ya da geçmiş"))
            continue
        ok.append({"title": title[:200], "date": d, "link": url, "description": text[:4000], "location": uni,
                   "kategori": source.get("kategori", "Üniversite Etkinliği"), "universite": uni,
                   "source_url": source["url"]})
    return ok, skipped
