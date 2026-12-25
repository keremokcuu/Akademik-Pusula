"""Türkçe karakterlere duyarlı metin eşleme.

Eski kodda str.lower() kullanılıyordu: 'İktisat'.lower() -> 'i̇ktisat' (i + birleşik nokta),
bu yüzden 'iktisat' araması 'İktisat' içeren ilanları bulamıyordu. fold() büyük/küçük harf
ve Türkçe aksan farkını (ı/i, ş/s, ğ/g, ü/u, ö/o, ç/c) ortadan kaldırır.
"""

import re

_TABLE = str.maketrans(
    {
        "İ": "i", "I": "i", "ı": "i",
        "Ş": "s", "ş": "s",
        "Ğ": "g", "ğ": "g",
        "Ü": "u", "ü": "u",
        "Ö": "o", "ö": "o",
        "Ç": "c", "ç": "c",
    }
)


def fold(text):
    return str(text or "").translate(_TABLE).lower().strip()


def tokens(query, min_len=2):
    """'Hukuk, Tıp python' -> ['hukuk', 'tip', 'python']"""
    return [t for t in re.split(r"[,\s]+", fold(query)) if len(t) >= min_len]
