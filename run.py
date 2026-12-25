from config import VERI_DIR, kalici_hazirla

# Veritabanı ve .env proje klasörünün dışında, kalıcı klasörde tutulur (config.py).
# İlk çalıştırmada eski instance/ veritabanı ve proje klasöründeki .env oraya kopyalanır.
_tasinan = kalici_hazirla()
if _tasinan:
    print(f"[Akademik Pusula] Kalıcı klasöre kopyalandı: {', '.join(_tasinan)} -> {VERI_DIR}")
print(f"[Akademik Pusula] Veriler ve ayarlar burada: {VERI_DIR}")

from app import create_app  # noqa: E402

app = create_app()

if __name__ == "__main__":
    # debug yalnızca FLASK_DEBUG=1 ise açılır (config.py).
    app.run(debug=app.config["DEBUG"])
