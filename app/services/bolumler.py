"""Bölüm listesi (data/bolumler.json) ve ilan-bölüm eşleştirmesi.

Bir ilan seçilen bölümle şu durumlarda eşleşir:
  - ilan metninde (başlık, etiket, açıklama, kategori) bölümün anahtar kelimelerinden biri geçiyorsa,
  - ilan "tüm bölümler" diyorsa,
  - ilanın etiket/kategorisinde bölümün grubunun anahtarı geçiyorsa (örn. "#Mühendislik" -> tüm mühendislikler).
Eski bağlantılar (/stajlar?bolum=bilgisayar) da çalışır: değer bölüm adı değilse anahtar kelime olarak aranır.
"""

import json
from functools import lru_cache

from config import BASE_DIR

from ..textutil import fold
from . import matcher

TUM = ("tum bolumler", "butun bolumler", "tum fakulteler", "her bolum")


@lru_cache(maxsize=1)
def _yukle():
    data = json.loads((BASE_DIR / "data" / "bolumler.json").read_text(encoding="utf-8"))
    gruplar, liste = [], []
    for g in data["gruplar"]:
        gk = tuple(fold(a) for a in g.get("anahtar", []))
        items = []
        for b in g["bolumler"]:
            anahtar = tuple(fold(a) for a in b.get("anahtar") or [b["ad"]])
            e = {"ad": b["ad"], "grup": g["grup"], "anahtar": anahtar, "grup_anahtar": gk}
            items.append(e)
            liste.append(e)
        gruplar.append({"grup": g["grup"], "bolumler": [i["ad"] for i in items]})
    return gruplar, liste


def gruplar():
    """Şablon için: [{"grup": "...", "bolumler": ["...", ...]}]"""
    return _yukle()[0]


def bul(deger):
    """URL'deki değeri bölüme çevirir (ad ya da eski anahtar kelime). Bulunamazsa None."""
    d = fold((deger or "").strip())
    if not d or d in ("tumu", "tum bolumler"):
        return None
    liste = _yukle()[1]
    for e in liste:
        if fold(e["ad"]) == d:
            return e
    for e in liste:
        if d in e["anahtar"]:
            return e
    return {"ad": deger.strip(), "grup": "", "anahtar": (d,), "grup_anahtar": ()}  # listede yoksa düz arama


def eslesir(opp, bolum):
    metin = matcher.haystack(opp, ("title", "tags", "description", "kategori"))
    if any(a in metin for a in bolum["anahtar"]) or any(t in metin for t in TUM):
        return True
    etiket = matcher.haystack(opp, ("tags", "kategori"))
    return any(a in etiket for a in bolum["grup_anahtar"])
