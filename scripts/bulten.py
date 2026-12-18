"""Yaklaşan son gün bülteni:  python scripts/bulten.py [--dry-run]   (günde bir kez çalıştırın)

Yalnızca profilinde bülteni açan kullanıcılara gider. --dry-run e-posta göndermez, içeriği ekrana yazar.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402
from app.services import digest  # noqa: E402

if __name__ == "__main__":
    n = digest.send_all(create_app(), dry_run="--dry-run" in sys.argv)
    print(f"{n} kullanıcı için bülten hazırlandı.")
