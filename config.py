"""Uygulama ayarları. Gizli değerler .env dosyasından / ortam değişkenlerinden okunur."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# KALICI VERİ KLASÖRÜ: veritabanı, yüklenen dosyalar ve .env proje klasörünün DIŞINDA durur.
# Böylece projeyi yeni bir zip ile değiştirdiğinizde hesaplarınız ve ayarlarınız kaybolmaz.
# Varsayılan: kullanıcı klasörünüzde "AkademikPusula-Veri" (Windows: C:\Users\<ad>\AkademikPusula-Veri).
# Başka bir yer isterseniz AP_VERI_DIR ortam değişkenini ayarlayın.
VERI_DIR = Path(os.environ.get("AP_VERI_DIR") or (Path.home() / "AkademikPusula-Veri"))

def _env_yukle(yol):
    """Basit .env okuyucu: AD=değer satırları, # yorumlar, tırnaklı değerler. python-dotenv'e GEREK YOKTUR
    (paket yanlış Python'a kurulunca .env sessizce okunmuyordu; ADMIN_EMAILS ve GEMINI_API_KEY boş kalıyordu).
    Ortamda zaten tanımlı bir değişkenin üzerine yazmaz."""
    try:
        satirlar = Path(yol).read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return False
    for satir in satirlar:
        satir = satir.strip()
        if not satir or satir.startswith("#") or "=" not in satir:
            continue
        ad, deger = satir.split("=", 1)
        ad, deger = ad.strip(), deger.strip()
        if deger[:1] in ("\"", "'") and deger.find(deger[0], 1) > 0:
            deger = deger[1:deger.find(deger[0], 1)]
        elif " #" in deger:
            deger = deger.split(" #", 1)[0].rstrip()
        if ad:
            os.environ.setdefault(ad, deger)
    return True


# Önce proje klasöründeki .env (varsa), sonra kalıcı klasördeki .env okunur; aynı ayar ikisinde de varsa
# proje klasöründeki geçerli olur.
ENV_YUKLENDI = [str(y) for y in (BASE_DIR / ".env", VERI_DIR / ".env") if _env_yukle(y)]


def kalici_hazirla(veri_dir=None, proje_dir=None):
    """Kalıcı veri klasörünü oluşturur ve eski kurulumdan bir kereye mahsus taşır.

    - Proje klasöründe .env varsa ve kalıcı klasörde yoksa kopyalar.
    - Eski instance/ veritabanı ve dosyaları varsa ve kalıcı klasörde veritabanı yoksa kopyalar.
    Hiçbir şeyi silmez, var olan kalıcı dosyaların üzerine yazmaz.
    """
    import shutil

    veri_dir = Path(veri_dir or VERI_DIR)
    proje_dir = Path(proje_dir or BASE_DIR)
    veri_dir.mkdir(parents=True, exist_ok=True)
    yapilan = []
    if (proje_dir / ".env").is_file() and not (veri_dir / ".env").exists():
        shutil.copy2(proje_dir / ".env", veri_dir / ".env")
        yapilan.append(".env")
    eski = proje_dir / "instance"
    if (eski / "firsat_pusulasi.db").is_file() and not (veri_dir / "firsat_pusulasi.db").exists():
        shutil.copy2(eski / "firsat_pusulasi.db", veri_dir / "firsat_pusulasi.db")
        yapilan.append("veritabanı")
        for klasor in ("uploads", "gorseller"):
            if (eski / klasor).is_dir() and not (veri_dir / klasor).exists():
                shutil.copytree(eski / klasor, veri_dir / klasor)
    return yapilan


class Config:
    # Canlıda mutlaka FLASK_DEBUG=0 kalmalı (debug=True uzaktan kod çalıştırmaya açık bir konsol açar).
    DEBUG = os.environ.get("FLASK_DEBUG", "0") == "1"

    # Boş bırakılırsa create_app() her başlatmada rastgele bir anahtar üretir (oturumlar yeniden başlatmada düşer).
    SECRET_KEY = os.environ.get("SECRET_KEY")

    DATABASE_PATH = os.environ.get(
        "DATABASE_PATH", str(VERI_DIR / "firsat_pusulasi.db")
    )

    # Yüklenen belgeler (CV, öğrenci belgesi ...). Kalıcı veri klasöründe durur, Git'e girmez.
    UPLOAD_DIR = os.environ.get("UPLOAD_DIR", str(VERI_DIR / "uploads"))
    # İlan kapak görselleri (herkese açık; yeniden kodlanmış JPEG). Kalıcı veri klasöründe durur.
    GORSEL_DIR = os.environ.get("GORSEL_DIR", str(VERI_DIR / "gorseller"))
    MAX_CONTENT_LENGTH = 6 * 1024 * 1024  # istek başına üst sınır (dosya sınırı 5 MB)

    # 1 ise veritabanı boşken data/demo_*.json içindeki ÖRNEK kayıtlar yüklenir.
    SEED_DEMO = os.environ.get("SEED_DEMO", "1") == "1"

    # Yönetici e-postaları (virgülle ayrılmış). Bu hesaplar /yonetim'de topluluk ilanlarını onaylar.
    ADMIN_EMAILS = [e.strip().lower() for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip()]

    # E-posta (parola sıfırlama, bülten). SMTP_HOST boşsa e-postalar gönderilmez, sunucu konsoluna yazılır.
    SMTP_HOST = os.environ.get("SMTP_HOST", "")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
    SMTP_USER = os.environ.get("SMTP_USER", "")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
    MAIL_FROM = os.environ.get("MAIL_FROM", "Akademik Pusula <noreply@localhost>")
    SITE_URL = os.environ.get("SITE_URL", "http://127.0.0.1:5000").rstrip("/")

    # KVKK metninde gösterilen iletişim e-postası (veri sorumlusu).
    CONTACT_EMAIL = os.environ.get("CONTACT_EMAIL", "")

    # Belgeleri diskte şifrelemek için anahtar (Fernet). Boşsa belgeler şifrelenmeden saklanır.
    DOC_KEY = os.environ.get("DOC_KEY", "")

    # Yapay zekâ asistanı (Google Gemini). Anahtar yoksa asistan kural tabanlı çalışır.
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    GEMINI_TIMEOUT = int(os.environ.get("GEMINI_TIMEOUT", "25"))
    # Groq (çok hızlı, OpenAI uyumlu). Anahtar varsa sohbette önce Groq, sonra Gemini denenir (ASISTAN_SIRA ile değişir).
    GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
    GROQ_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
    GROQ_TIMEOUT = int(os.environ.get("GROQ_TIMEOUT", "20"))
    ASISTAN_SIRA = os.environ.get("ASISTAN_SIRA", "groq,gemini")
    ASISTAN_AI = os.environ.get("ASISTAN_AI", "1") == "1"
    ASISTAN_KISI_GUNLUK = int(os.environ.get("ASISTAN_KISI_GUNLUK", "30"))      # kişi (ya da IP) başına günlük yapay zekâ yanıtı
    ASISTAN_TOPLAM_GUNLUK = int(os.environ.get("ASISTAN_TOPLAM_GUNLUK", "800"))  # site geneli; ücretsiz kotayı aşmamak için

    # "Kritik ilan" olarak sayılacak gün sayısı (ana sayfa).
    CRITICAL_DAYS = 15

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    # HTTPS ile yayına çıkınca COOKIE_SECURE=1 yapın.
    SESSION_COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "0") == "1"
