"""HTML toplayıcı: RSS'i olmayan duyuru sayfalarından ilan toplar.

Kaynak: {"type": "html", "name": "...", "url": "<duyuru listesi sayfası>", "link_contains": "duyuru",
         "kategori": "Burs & Eğitim", "max": 15}
Listedeki, aynı siteye ait ve adresinde `link_contains` geçen bağlantılar tek tek açılır; sayfa metninde son başvuru
tarihi bulunabilirse ilan olarak alınır. robots.txt'e uyulur, istekler arasında bekleme yapılır.
"""

import re
import time
import urllib.robotparser
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

from .dates import find_deadline, find_min_gpa
from .rss import UA, fetch  # aynı User-Agent ve indirme yardımcısı


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)


class _Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "nav", "footer", "header"}

    def __init__(self):
        super().__init__()
        self.skip, self.parts, self.title, self.h1, self._in = 0, [], "", "", None

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        if tag in ("title", "h1") and not getattr(self, f"_{tag}_done", False):
            self._in = tag

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        if tag in ("title", "h1"):
            setattr(self, f"_{tag}_done", True)
            self._in = None

    def handle_data(self, data):
        if self._in == "title":
            self.title += data
        elif self._in == "h1":
            self.h1 += data
        if not self.skip:
            self.parts.append(data)


def decode(raw):
    for enc in ("utf-8", "cp1254"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def extract_links(page_html, base_url, contains):
    p = _Links()
    p.feed(page_html)
    host = urlparse(base_url).netloc.removeprefix("www.")
    seen, out = set(), []
    for href in p.links:
        url = urljoin(base_url, href.split("#")[0])
        if urlparse(url).scheme in ("http", "https") and urlparse(url).netloc.removeprefix("www.") == host and contains in url and url != base_url and url not in seen:
            seen.add(url)
            out.append(url)
    return out


def extract_page(page_html):
    p = _Text()
    p.feed(page_html)
    title = re.sub(r"\s+", " ", unescape(p.h1 or p.title)).strip()
    text = re.sub(r"\s+", " ", unescape(" ".join(p.parts))).strip()
    return title, text


def _robots(url, fetcher):
    """Sitenin robots.txt'ini bir kez okur; okunamazsa (yok/ağ hatası) kısıt yok sayılır. -> can_fetch(url) işlevi"""
    u = urlparse(url)
    rp = urllib.robotparser.RobotFileParser()
    try:
        rp.parse(decode(fetcher(f"{u.scheme}://{u.netloc}/robots.txt")).splitlines())
    except Exception:  # noqa: BLE001
        return lambda _url: True
    return lambda target: rp.can_fetch(UA, target)


def collect(source, fetcher=None, today=None, pause=1.0):
    """-> (kabul edilenler, atlananlar[(başlık/url, neden)])"""
    from datetime import date

    today = (today or date.today()).isoformat()
    fetcher = fetcher or fetch
    ok, skipped = [], []
    can_fetch = _robots(source["url"], fetcher)
    if not can_fetch(source["url"]):
        return ok, [(source["url"], "robots.txt izin vermiyor")]
    listing = decode(fetcher(source["url"]))
    for url in extract_links(listing, source["url"], source.get("link_contains", ""))[: int(source.get("max", 15))]:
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
        dl = find_deadline(title + " . " + text[:6000])
        if title and any(h.lower() in title.lower() for h in source.get("haric", [])):
            skipped.append((title, "hariç tutulan sözcük (ör. sonuç duyurusu)"))
        elif not title:
            skipped.append((url, "başlık yok"))
        elif not dl:
            skipped.append((title, "son başvuru tarihi bulunamadı"))
        elif dl < today:
            skipped.append((title, "süresi geçmiş"))
        else:
            ok.append({"title": title[:200], "kategori": source.get("kategori", "Fırsat"), "deadline": dl, "link": url,
                       "description": text[:4000], "source_url": source["url"], "min_gpa": find_min_gpa(title + " . " + text[:6000])})
    return ok, skipped
