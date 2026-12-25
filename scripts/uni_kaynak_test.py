"""Bir üniversite etkinlik sayfasını DENEMEK için (hiçbir şey kaydetmez):

    py scripts/uni_kaynak_test.py "https://ornek.edu.tr/etkinlikler" "/etkinlik"

1. argüman: etkinlik/duyuru LİSTESİ sayfasının adresi
2. argüman: etkinlik sayfalarının adreslerinde ortak geçen parça (listedeki bir etkinliğe tıklayıp adrese bakın)
Çıktıda bulunan etkinlikler ve atlananların nedenleri görünür. Sonuç iyiyse satırı data/universite_kaynaklari.json'a ekleyin.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.collectors import etkinlik  # noqa: E402

if len(sys.argv) < 3:
    sys.exit(__doc__)
src = {"universite": "Deneme", "url": sys.argv[1], "link_contains": sys.argv[2], "max": 10}
try:
    ok, skipped = etkinlik.collect(src, pause=0.5)
except Exception as exc:  # noqa: BLE001
    sys.exit(f"Sayfa açılamadı: {exc}")
print(f"\n{len(ok)} etkinlik bulundu, {len(skipped)} atlandı\n")
for e in ok:
    print(f"  + {e['date']}  {e['title'][:70]}")
for t, why in skipped[:10]:
    print(f"  - {t[:60]}  ({why})")
if ok:
    print("\ndata/universite_kaynaklari.json'a eklenecek satır:")
    print(json.dumps({"universite": "<ÜNİVERSİTE ADI>", "url": src["url"], "link_contains": src["link_contains"], "max": 15},
                     ensure_ascii=False))
