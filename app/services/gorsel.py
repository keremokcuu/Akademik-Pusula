"""İlan kapak görselleri ve kurum logoları.

Yüklenen görsel olduğu gibi saklanmaz: Pillow ile açılıp doğrulanır, 1200x630 (sosyal medya kapağı oranı) ortadan
kırpılır ve JPEG olarak YENİDEN kodlanır. Böylece EXIF (konum vb.) silinir, görsel kılığındaki zararlı dosyalar
elenir ve sayfalar hafif kalır. Dosyalar kalıcı veri klasöründe (gorseller/) rastgele adla durur, /gorsel/<ad> ile sunulur.

Kurum logoları: static/logolar/<program-slug>.png|svg|webp|jpg dosyası varsa kartlarda ve ilan sayfasında
gösterilir; yoksa programs.json'daki "kisaltma" (TÜBİTAK, KYK ...) yazılı bir rozet çıkar.
"""

import io
import re
import secrets
from pathlib import Path

from flask import current_app, url_for

MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 40_000_000          # çok büyük (bomba) görselleri reddet
MIN_SIDE = 300                   # bulanık küçük görselleri kabul etme
OUT_SIZE = (1200, 630)
NAME_RE = re.compile(r"^[0-9a-f]{32}\.jpg$")
LOGO_EXTS = (".svg", ".png", ".webp", ".jpg")


class GorselHatasi(ValueError):
    pass


def folder():
    p = Path(current_app.config["GORSEL_DIR"])
    p.mkdir(parents=True, exist_ok=True)
    return p


def process(data):
    """Ham dosya baytları -> kaydedilen dosyanın adı. Uygun değilse GorselHatasi (Türkçe mesajla)."""
    from PIL import Image, ImageOps, UnidentifiedImageError

    if not data:
        raise GorselHatasi("Dosya boş görünüyor.")
    if len(data) > MAX_BYTES:
        raise GorselHatasi("Görsel 5 MB'tan büyük olamaz.")
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    try:
        with Image.open(io.BytesIO(data)) as probe:
            if probe.format not in ("JPEG", "PNG", "WEBP"):
                raise GorselHatasi("Yalnızca JPG, PNG veya WEBP görseller yüklenebilir.")
            probe.verify()
        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img)  # telefon fotoğrafları yan durmasın
        img.load()
    except GorselHatasi:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError):
        raise GorselHatasi("Dosya geçerli bir görsel değil.") from None
    if min(img.size) < MIN_SIDE:
        raise GorselHatasi(f"Görsel en az {MIN_SIDE} piksel genişlik ve yükseklikte olmalı.")
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.getchannel("A"))
        img = bg
    else:
        img = img.convert("RGB")
    img = ImageOps.fit(img, OUT_SIZE, Image.LANCZOS, centering=(0.5, 0.5))
    name = secrets.token_hex(16) + ".jpg"
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=82, optimize=True, progressive=True)
    (folder() / name).write_bytes(buf.getvalue())
    return name


def delete(name):
    if name and NAME_RE.match(name):
        try:
            (folder() / name).unlink(missing_ok=True)
        except PermissionError:  # Windows: dosya o an başka işlemde açık; ilanla bağı zaten koptu, artık dosya zararsız
            pass


def url(name):
    return url_for("veri.gorsel", name=name) if name and NAME_RE.match(name) else ""


def logo_url(slug):
    """static/logolar/<slug>.* varsa adresi, yoksa ''."""
    if not slug or not re.match(r"^[a-z0-9-]+$", slug):
        return ""
    base = Path(current_app.static_folder) / "logolar"
    for ext in LOGO_EXTS:
        if (base / f"{slug}{ext}").exists():
            return url_for("static", filename=f"logolar/{slug}{ext}")
    return ""
