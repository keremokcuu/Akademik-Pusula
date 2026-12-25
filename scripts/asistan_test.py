"""Yapay zekâ asistanı tanısı: python scripts/asistan_test.py
Anahtarın okunup okunmadığını ve Gemini'nin gerçekten cevap verip vermediğini (HTTP kodu dahil) gösterir."""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402
from app.services.ai_asistan import API, YEDEK_MODELLER  # noqa: E402

anahtar = getattr(config.Config, "GEMINI_API_KEY", "")
groq_anahtar = getattr(config.Config, "GROQ_API_KEY", "")
print(".env dosyaları:", config.ENV_YUKLENDI or "BULUNAMADI")
print("Sağlayıcı sırası:", config.Config.ASISTAN_SIRA, "| Groq anahtarı:", "var" if groq_anahtar else "yok", "| Gemini anahtarı:", "var" if anahtar else "yok")

if groq_anahtar:
    from app.services.ai_asistan import GROQ_API, GROQ_YEDEK  # noqa: E402
    groq_ok = False
    for model in [config.Config.GROQ_MODEL] + [m for m in GROQ_YEDEK if m != config.Config.GROQ_MODEL]:
        body = {"model": model, "messages": [{"role": "user", "content": "Sadece 'tamam' yaz."}], "max_tokens": 10}
        req = urllib.request.Request(GROQ_API, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "Authorization": f"Bearer {groq_anahtar}",
                                              "User-Agent": "AkademikPusula/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                print(f"[OK ] Groq {model}: HTTP {r.status} (anahtar ve model çalışıyor)")
                groq_ok = True
                break
        except urllib.error.HTTPError as e:
            ipucu = {400: "model kaldırılmış olabilir", 401: "anahtar geçersiz", 403: "anahtar yetkisiz/bölge kısıtlı",
                     404: "model adı yok", 429: "limit doldu"}.get(e.code, "")
            print(f"[HATA] Groq {model}: HTTP {e.code} {ipucu} {e.read().decode(errors='replace')[:160]}")
        except Exception as e:  # noqa: BLE001
            print(f"[HATA] Groq {model}: {e} (internet/güvenlik duvarı?)")
    if not anahtar:
        sys.exit(0 if groq_ok else 2)

if not anahtar:
    print("SONUÇ: GEMINI_API_KEY boş. https://aistudio.google.com/apikey adresinden anahtar alıp .env dosyasına\n"
          "GEMINI_API_KEY=anahtarın  satırını ekle (ya da GROQ_API_KEY=... için console.groq.com), sunucuyu yeniden başlat.")
    sys.exit(1)
print(f"Anahtar bulundu ({len(anahtar)} karakter, ilk 4: {anahtar[:4]}...)")
ilk = config.Config.GEMINI_MODEL
for model in [ilk] + [m for m in YEDEK_MODELLER if m != ilk]:
    body = {"contents": [{"role": "user", "parts": [{"text": "Sadece 'tamam' yaz."}]}]}
    req = urllib.request.Request(API.format(model=model), data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": anahtar})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            print(f"[OK ] {model}: HTTP {r.status} (anahtar ve model çalışıyor)")
            break
    except urllib.error.HTTPError as e:
        ipucu = {400: "istek/anahtar geçersiz", 403: "anahtar yetkisiz ya da bölge kısıtlı", 404: "model adı yok",
                 429: "kota doldu"}.get(e.code, "")
        print(f"[HATA] {model}: HTTP {e.code} {ipucu} {e.read().decode(errors='replace')[:200]}")
    except Exception as e:  # noqa: BLE001
        print(f"[HATA] {model}: {e} (internet/güvenlik duvarı?)")
else:
    sys.exit(2)

# 2. aşama: sitenin gerçek asistan çağrısı (uzun bağlam + JSON şeması). Asıl hata genelde burada görünür.
print("\nGerçek asistan çağrısı deneniyor (soru: 'CV nasıl hazırlanır?')...")
from app import create_app  # noqa: E402
from app import repository as repo  # noqa: E402
from app.services import ai_asistan  # noqa: E402

app = create_app()
with app.app_context():
    try:
        out = ai_asistan.yanitla("CV nasıl hazırlanır?", [], repo.active_opportunities(), repo.list_programs())
        print("[OK ] Asistan yanıtı:", out["text"][:300])
    except ai_asistan.AIHatasi as e:
        print("[HATA] Asistan çağrısı başarısız:", e)
        sys.exit(3)
