"""Son başvuru tarihi hesapları (eski notifier.py'nin uyarlanmış hali)."""

from datetime import date, datetime


def days_left(deadline, today=None):
    """'2026-12-05' -> bugünden itibaren kalan gün; tarih bozuksa None."""
    try:
        d = datetime.strptime(str(deadline), "%Y-%m-%d").date()
    except ValueError:
        return None
    return (d - (today or date.today())).days


def urgent(opps, days=15, today=None):
    """Son tarihi 0..days gün içinde olanlar, en acil önce."""
    out = []
    for opp in opps:
        left = days_left(opp["deadline"], today)
        if left is not None and 0 <= left <= days:
            out.append((left, opp))
    out.sort(key=lambda x: x[0])
    return [o for _, o in out]
