"""Veri masasında BEKLEYEN adayları siler; böylece  py scripts/gunluk.py  onları (artık daha uzun açıklamayla) yeniden toplar.
Yayınlanmış ilanlara ve işlenmiş (onaylanan/reddedilen) kayıtlara dokunmaz.   Kullanım:  py scripts/kuyruk_yenile.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import create_app  # noqa: E402
from app.db import get_db  # noqa: E402

app = create_app()
with app.app_context():
    db = get_db()
    n = db.execute("DELETE FROM veri_kuyrugu WHERE durum = 'bekliyor' AND tur IN ('aday', 'etkinlik_aday')").rowcount
    db.commit()
    print(f"{n} bekleyen aday silindi. Şimdi:  py scripts/gunluk.py")
