"""RSS/Atom toplayıcı: data/sources.json'daki resmî kaynaklardan ilan toplar.

Yalnızca gelecekte son tarihi olan ve metninde son başvuru tarihi bulunabilen kayıtlar alınır;
tarihi bulunamayanlar atlanır (yanlış tarihli ilan yayınlamaktansa eksik bırakmak daha güvenli).
"""

import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date
from html import unescape

from .dates import find_deadline, find_min_gpa

# Windows'ta bazı kamu siteleri "CERTIFICATE_VERIFY_FAILED" verir (eksik ara sertifika). `pip install truststore`
# kuruluysa Python işletim sisteminin sertifika deposunu kullanır; sertifika doğrulaması KAPATILMAZ.
try:  # pragma: no cover
    import truststore

    truststore.inject_into_ssl()
except Exception:  # noqa: BLE001
    pass

NS = {"atom": "http://www.w3.org/2005/Atom"}
UA = "AkademikPusulaBot/1.0 (+ogrenci projesi)"


def _clean(t):
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", t or ""))).strip()


def fetch(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (kaynaklar yönetici tarafından sources.json'a yazılır)
        return r.read(2_000_000)


def parse(xml_bytes):
    """RSS 2.0 veya Atom -> [{title, link, text}]"""
    root = ET.fromstring(xml_bytes)
    items = []
    for it in root.iter("item"):
        items.append({"title": _clean(it.findtext("title")), "link": (it.findtext("link") or "").strip(),
                      "text": _clean(it.findtext("description")) + " " + _clean(it.findtext("{http://purl.org/rss/1.0/modules/content/}encoded"))})
    for e in root.findall("atom:entry", NS):
        link = e.find("atom:link", NS)
        items.append({"title": _clean(e.findtext("atom:title", namespaces=NS)),
                      "link": (link.get("href") if link is not None else "").strip(),
                      "text": _clean(e.findtext("atom:summary", namespaces=NS)) + " " + _clean(e.findtext("atom:content", namespaces=NS))})
    return items


def collect(source, xml_bytes=None, today=None):
    """source: {name, url, kategori}. -> (kabul edilenler, atlananlar[(başlık, neden)])"""
    today = today or date.today()
    ok, skipped = [], []
    for it in parse(xml_bytes if xml_bytes is not None else fetch(source["url"])):
        if not it["title"] or not it["link"].startswith(("http://", "https://")):
            skipped.append((it["title"] or "?", "başlık/link yok"))
            continue
        dl = find_deadline(it["title"] + " . " + it["text"])
        if any(h.lower() in it["title"].lower() for h in source.get("haric", [])):
            skipped.append((it["title"], "hariç tutulan sözcük (ör. sonuç duyurusu)"))
        elif not dl:
            skipped.append((it["title"], "son başvuru tarihi bulunamadı"))
        elif dl < today.isoformat():
            skipped.append((it["title"], "süresi geçmiş"))
        else:
            ok.append({"title": it["title"][:200], "kategori": source.get("kategori", "Fırsat"), "deadline": dl,
                       "link": it["link"], "description": it["text"][:4000] or it["title"], "source_url": source["url"],
                       "min_gpa": find_min_gpa(it["title"] + " . " + it["text"])})
    return ok, skipped
