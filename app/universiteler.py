"""Türkiye üniversiteleri listesi (data/universiteler.json). Profilde seçim ve topluluk eşleştirmesi için."""

import json
from pathlib import Path

from .textutil import fold

_YOL = Path(__file__).resolve().parent.parent / "data" / "universiteler.json"
try:
    LISTE = json.loads(_YOL.read_text(encoding="utf-8"))
except (OSError, ValueError):  # dosya yoksa site yine çalışır; alan serbest metin olur
    LISTE = []
_KANONIK = {fold(a): a for a in LISTE}


def kanonik(ad):
    """Yazılan adı listedeki yazımına çevirir ("trakya universitesi" -> "Trakya Üniversitesi"); bulunamazsa olduğu gibi döner."""
    ad = (ad or "").strip()
    return _KANONIK.get(fold(ad), ad)


def ayni(a, b):
    return bool(a) and bool(b) and fold(a) == fold(b)
