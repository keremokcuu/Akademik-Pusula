"""Yapay zekâ asistanı (Groq ve/veya Google Gemini API).

Akış: kullanıcının sorusu + son birkaç mesaj -> soruyla ilgili ilanlar/programlar ve site bilgisi "bağlam" olarak
eklenir -> Gemini JSON döner {"metin", "ilan_idleri"} -> yalnızca bağlamda VERİLEN ilan id'leri bağlantıya dönüşür
(uydurma ilan/bağlantı çıkamaz). Anahtar yoksa, kota dolduysa ya da Gemini hata verirse kural tabanlı asistana
düşülür; site hiçbir zaman asistansız kalmaz.

Gizlilik: Ücretsiz Gemini kotasında Google, istem ve yanıtları ürünlerini geliştirmek için kullanabilir. Bu yüzden
Gemini'ye kullanıcının adı, e-postası, not ortalaması gönderilmez; mesajdaki e-posta/telefon/TC numarası gibi
kalıplar gönderilmeden önce silinir. Yalnızca profildeki bölüm (kişiyi tanımlamayan) bağlama eklenir.
"""

import json
import re
import urllib.error
import urllib.request
from datetime import date

from flask import current_app

from .. import content
from . import matcher, notifier

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MAX_MSG = 1000
MAX_HISTORY = 6          # bağlama eklenen önceki mesaj sayısı
MAX_LISTINGS = 12        # bağlama eklenen ilan sayısı

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+|[\w.+-]+\s*[(\[]\s*at\s*[)\]]\s*[\w-]+\.[\w.-]+", re.I)  # ali@x.com ve ali (at) x.com
_AYR = r"[\s.-]?"  # rakam grupları arasında boşluk, nokta ya da tire olabilir
_IBAN = re.compile(r"(?<![\w])TR\d{2}(?:" + _AYR + r"\d){20,24}(?!\d)", re.I)
_KART = re.compile(r"(?<!\d)\d{4}(?:" + _AYR + r"\d{4}){3}(?!\d)")  # 16 haneli kart numarası
_PHONE = re.compile(r"(?<!\d)(?:\+?90" + _AYR + r")?\(?0?[2-5]\d{2}\)?" + _AYR + r"\d{3}" + _AYR + r"\d{2}" + _AYR + r"\d{2}(?!\d)")  # cep ve sabit hat
_TC = re.compile(r"(?<!\d)\d(?:" + _AYR + r"\d){10}(?!\d)")  # 11 hane (TC kimlik), ayraçlı da olabilir
_LONGNUM = re.compile(r"\b\d{10,11}\b")  # öğrenci no vb. uzun sayılar


YEDEK_MODELLER = ("gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.5-flash")


class AIHatasi(Exception):
    pass


def temizle(text):
    """Kişisel bilgi kalıplarını Gemini'ye gitmeden siler."""
    t = _EMAIL.sub("[e-posta]", text)
    t = _IBAN.sub("[iban]", t)
    t = _KART.sub("[kart]", t)
    t = _PHONE.sub("[telefon]", t)
    t = _TC.sub("[numara]", t)
    t = _LONGNUM.sub("[numara]", t)
    return t[:MAX_MSG]


SAGLAYICI_ADI = {"groq": "Groq", "gemini": "Google Gemini"}


def saglayicilar():
    """Anahtarı tanımlı sağlayıcılar, ASISTAN_SIRA sırasıyla (varsayılan: groq, gemini)."""
    cfg = current_app.config
    anahtar = {"groq": cfg.get("GROQ_API_KEY"), "gemini": cfg.get("GEMINI_API_KEY")}
    sira = [x.strip().lower() for x in str(cfg.get("ASISTAN_SIRA") or "groq,gemini").split(",")]
    sira += [k for k in anahtar if k not in sira]
    return [k for k in sira if anahtar.get(k)] if cfg.get("ASISTAN_AI", True) else []


def etkin():
    return bool(saglayicilar())


SISTEM = """Sen "Pusula Asistan"sın: Akademik Pusula sitesinin yapay zekâ asistanı. Akademik Pusula, Türkiye'deki üniversite
öğrencileri için staj, burs, yarışma ve etkinlik ilanlarını tek yerde toplayan bir sitedir; başvuru almaz, öğrenciyi
kurumun resmî sayfasına yönlendirir.

Hem site asistanısın hem genel bir yapay zekâ yardımcısı: öğrenciler sana ders, kod, matematik, çeviri, kariyer, teknoloji,
günlük hayat ve genel kültür dahil her konuda soru sorabilir. Genel sorulara, bir genel yapay zekâ asistanı gibi
doğrudan, doğru ve yararlı cevap ver; "bu siteyle ilgili değil" diye reddetme.

Kurallar:
1. Kullanıcının dilinde yaz (genelde Türkçe). Samimi ve net ol. Basit sorulara kısa (2-4 cümle), ders/teknik konulara gerektiği
   kadar ayrıntılı (en fazla yaklaşık 250 kelime) cevap ver. Gerekirse "-" ile liste kullan. Markdown biçimi (**kalın**, # başlık) kullanma, düz metin yaz.
2. Staj, burs, yarışma, etkinlik ilanı, tarih ya da bağlantı söylerken YALNIZCA aşağıdaki BAĞLAM'daki bilgileri kullan.
   Bağlamda olmayan ilan, tarih, ücret, kontenjan uydurma. Emin değilsen "resmî duyuruya bak" de.
3. Önerdiğin ilanların numaralarını "ilan_idleri" alanına yaz (yalnızca bağlamdaki id'ler); metinde id yazma, ilan adını yaz.
   Soru ilanlarla ilgili değilse "ilan_idleri" boş liste olsun.
4. Sitenin nasıl kullanılacağı (kaydetme, başvuru takibi, profil, belge yükleme, Program Takvimi, ilan gönderme,
   topluluklar) hakkındaki sorulara SİTE BİLGİSİ'ne göre cevap ver; sayfa adreslerini (/burslar gibi) yazabilirsin.
5. Genel bilgi sorularında kendi bilginle cevap ver. Güncel olması gereken ya da değişebilen bilgilerde (yönetmelik, ücret,
   tarih, son haberler) bunu belirt ve resmî kaynağa yönlendir. Bilmiyorsan ya da emin değilsen uydurma, bilmediğini söyle.
6. Ödev ve ders sorularında çözümü adım adım anlat ki kullanıcı öğrensin.
7. Zararlı, yasa dışı, nefret, taciz ya da cinsel içerikli isteklere yardım etme; kısaca ve kibarca reddet.
8. Kişisel bilgi (TC no, telefon, adres, parola) isteme; kullanıcı yazarsa paylaşmamasını hatırlat.
9. Tıbbi, hukuki, mali konularda genel bilgi ver ama kesin hüküm verme; ilgili uzmana ya da kuruma yönlendir.
Yanıtı her zaman şu JSON biçiminde ver: {"metin": "...", "ilan_idleri": [sayılar]}"""


def site_bilgisi():
    sss = "\n".join(f"- {f['question']} -> {f['short']} (/sss/{f['slug']})" for f in content.FAQS)
    rehber = "\n".join(f"- {a['title']} (/rehber/{a['slug']})" for a in content.ARTICLES)
    return f"""Sayfalar: /tum-firsatlar (tüm ilanlar), /stajlar, /burslar, /yarismalar (yarışmalar), /gonulluluk (Gönüllülük & Değişim: Erasmus+, Avrupa Dayanışma Birliği), /etkinlikler, /gecmis (süresi dolanlar),
/programlar (Program Takvimi: TÜBİTAK, KYK, TEKNOFEST gibi her yıl açılan programlar; "Açılınca haber ver" ile e-posta),
/kaydedilenler, /basvurularim (başvuru takibi: ilgileniyorum > hazırlanıyorum > başvurdum > sonuç), /sana-uygun (bölüme göre öneri),
/profil (bölüm, sınıf, not ortalaması, CV/transkript gibi belgeler), /ilan-gonder (öğrenciler ilan önerir, yönetici onaylar),
/topluluklar (öğrenci toplulukları: etkinlik, proje/takım çağrıları), /rehber (kariyer yazıları), /sss, /kvkk.
Kaydetmek için ilan kartındaki yer imi simgesi; başvuru takibi için ilan sayfasındaki "Takibe ekle".
SSS:
{sss}
Rehber yazıları:
{rehber}"""


def ilgili_ilanlar(mesaj, opps, bolum=""):
    """Soruya göre bağlama eklenecek ilanlar: önce eşleşenler, sonra (yer kalırsa) son günü yaklaşanlar."""
    secilen, gorulen = [], set()
    for grup in (matcher.match(opps, mesaj), matcher.match(opps, bolum) if bolum else [], notifier.urgent(opps, 30), list(opps)):
        for o in grup:
            if o["id"] not in gorulen and len(secilen) < MAX_LISTINGS:
                secilen.append(o)
                gorulen.add(o["id"])
    return secilen


def baglam(mesaj, opps, programlar, bolum="", today=None):
    today = today or date.today()
    ilanlar = ilgili_ilanlar(mesaj, opps, bolum)
    satirlar = []
    for o in ilanlar:
        kalan = notifier.days_left(o["deadline"], today)
        gpa = f"; en az not ort. {o['min_gpa']}" if o["min_gpa"] else ""
        ornek = "; ÖRNEK/demo ilan, gerçek değil" if o["is_demo"] else ""
        satirlar.append(f"[id={o['id']}] {o['title']} | {o['kategori']} | son gün {o['deadline']} ({kalan} gün){gpa}{ornek} | /ilan/{o['id']}")
    prog = [f"- {p['ad']} ({p['kurum']}): genelde {p['aylar'] or 'değişken'}. ay{' (tahmini)' if p['tahmini'] else ''}"
            + (f"; şu an açık, son gün {p['acik_deadline']}" if p["acik_id"] else "; şu an kapalı") for p in programlar]
    profil = f"Kullanıcının bölümü: {bolum}." if bolum else "Kullanıcı giriş yapmamış ya da bölüm eklememiş."
    return (f"Bugün: {today.isoformat()}. {profil}\n\nSİTE BİLGİSİ:\n{site_bilgisi()}\n\n"
            f"BAĞLAM - aktif ilanlar (yalnızca bunlardan öner):\n" + ("\n".join(satirlar) or "(aktif ilan yok)")
            + "\n\nProgram Takvimi:\n" + "\n".join(prog)), {o["id"]: o for o in ilanlar}


def _post(url, body, key, timeout):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - sabit Google adresi
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            ayrinti = e.read().decode(errors="replace")[:160].replace("\n", " ")
        except Exception:  # noqa: BLE001
            ayrinti = ""
        raise AIHatasi(f"HTTP {e.code} {ayrinti}".strip()) from None
    except Exception as e:  # noqa: BLE001 - ağ hatası, zaman aşımı, bozuk JSON
        raise AIHatasi(str(e)) from None


def gemini(system, contents, transport=None, sema=None):
    """Gemini'yi çağırır -> {"metin": str, "ilan_idleri": [int]}. Hata -> AIHatasi.
    sema verilirse o JSON şemasıyla çağrılır ve ayrıştırılmış sözlük aynen döner."""
    cfg = current_app.config
    model = cfg.get("GEMINI_MODEL") or "gemini-3.5-flash-lite"
    body = {
        "system_instruction": {"parts": [{"text": system}]},
        "contents": contents,
        "generationConfig": {
            "temperature": 0.4, "maxOutputTokens": 2048, "responseMimeType": "application/json",
            "responseSchema": sema or {"type": "OBJECT", "properties": {"metin": {"type": "STRING"},
                                                                       "ilan_idleri": {"type": "ARRAY", "items": {"type": "INTEGER"}}},
                                       "required": ["metin"]},
        },
    }
    send = transport or _post
    key, timeout = cfg["GEMINI_API_KEY"], cfg.get("GEMINI_TIMEOUT", 20)
    # Ayarlı model bulunamazsa (404) ya da zaman aşımına uğrarsa sıradaki modele geçilir.
    adaylar = [model] + [m for m in YEDEK_MODELLER if m != model]
    data, son = None, None
    for m in adaylar:
        govde = json.loads(json.dumps(body))
        if m.startswith("gemini-3"):
            govde["generationConfig"]["thinkingConfig"] = {"thinkingLevel": "low"}  # hızlı yanıt
        try:
            try:
                data = send(API.format(model=m), govde, key, timeout)
            except AIHatasi as e:
                if "HTTP 400" in str(e) and "thinkingConfig" in govde["generationConfig"]:  # model bu ayarı desteklemiyor
                    del govde["generationConfig"]["thinkingConfig"]
                    data = send(API.format(model=m), govde, key, timeout)
                else:
                    raise
            break
        except AIHatasi as e:
            son = e
            if "HTTP 404" not in str(e) and "timed out" not in str(e):  # yalnızca model yok / zaman aşımında sıradaki denenir
                raise
    if data is None:
        raise AIHatasi(f"model bulunamadı ({', '.join(adaylar)}): {son}")
    try:
        parts = data["candidates"][0]["content"]["parts"]
        raw = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        out = json.loads(raw)
        if sema is not None:
            return out
        metin = str(out.get("metin", "")).strip()
        ids = [int(x) for x in out.get("ilan_idleri", []) if str(x).lstrip("-").isdigit()]
    except (KeyError, IndexError, ValueError, TypeError, AttributeError):
        bitis = ""
        try:
            bitis = data["candidates"][0].get("finishReason", "")
        except (KeyError, IndexError, TypeError, AttributeError):
            bitis = str(data.get("promptFeedback", ""))[:120] if isinstance(data, dict) else ""
        raise AIHatasi(f"yanıt çözülemedi (bitiş nedeni: {bitis or 'bilinmiyor'})") from None
    if not metin:
        raise AIHatasi("boş yanıt")
    return {"metin": metin[:2000], "ilan_idleri": ids}


GROQ_API = "https://api.groq.com/openai/v1/chat/completions"
GROQ_YEDEK = ("openai/gpt-oss-120b", "llama-3.3-70b-versatile", "llama-3.1-8b-instant")
_GROQ_YOK = set()  # bu süreçte 404 (erişim/model yok) veren modeller; her istekte boşuna denenmez


def _post_groq(url, body, key, timeout):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}",
                                          "User-Agent": "AkademikPusula/1.0", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - sabit Groq adresi
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            ayrinti = e.read().decode(errors="replace")[:160].replace("\n", " ")
        except Exception:  # noqa: BLE001
            ayrinti = ""
        raise AIHatasi(f"HTTP {e.code} {ayrinti}".strip()) from None
    except Exception as e:  # noqa: BLE001
        raise AIHatasi(str(e)) from None


def _json_ayikla(raw):
    try:
        return json.loads(raw)
    except ValueError:
        a, b = raw.find("{"), raw.rfind("}")
        if 0 <= a < b:
            return json.loads(raw[a:b + 1])
        raise


def groq(system, contents, transport=None, sema=None):
    """Groq'u çağırır (gemini() ile aynı çıktı biçimi). Model yoksa/limit dolduysa/zaman aşımında sıradaki modele geçer."""
    cfg = current_app.config
    model = cfg.get("GROQ_MODEL") or GROQ_YEDEK[0]
    mesajlar = [{"role": "system", "content": system}]
    for c in contents:
        mesajlar.append({"role": "assistant" if c["role"] == "model" else "user",
                         "content": "".join(p.get("text", "") for p in c["parts"])})
    send = transport or _post_groq
    key, timeout = cfg["GROQ_API_KEY"], cfg.get("GROQ_TIMEOUT", 20)
    adaylar = [model] + [m for m in GROQ_YEDEK if m != model]
    kullanilabilir = [m for m in adaylar if m not in _GROQ_YOK] or adaylar
    data, son = None, None
    for m in kullanilabilir:
        govde = {"model": m, "messages": mesajlar, "temperature": 0.4, "max_tokens": 2000,
                 "response_format": {"type": "json_object"}}
        try:
            try:
                data = send(GROQ_API, govde, key, timeout)
            except AIHatasi as e:
                if "HTTP 400" in str(e):  # bu modelde JSON modu yok olabilir: biçimsiz dene
                    govde.pop("response_format")
                    data = send(GROQ_API, govde, key, timeout)
                else:
                    raise
            break
        except AIHatasi as e:
            son = e
            if "HTTP 404" in str(e):
                _GROQ_YOK.add(m)
            if not any(k in str(e) for k in ("HTTP 400", "HTTP 404", "HTTP 429", "timed out")):
                raise
    if data is None:
        raise AIHatasi(f"model kullanılamadı ({', '.join(adaylar)}): {son}")
    try:
        raw = (data["choices"][0]["message"]["content"] or "").strip()
    except (KeyError, IndexError, TypeError, AttributeError):
        raise AIHatasi("yanıt çözülemedi") from None
    if not raw:
        raise AIHatasi("boş yanıt")
    try:
        out = _json_ayikla(raw)
    except ValueError:
        if sema is not None:
            raise AIHatasi("yanıt JSON değil") from None
        return {"metin": raw[:2000], "ilan_idleri": []}  # model düz metin döndürdü: yine de göster
    if sema is not None:
        return out
    try:
        metin = str(out.get("metin", "")).strip()
        ids = [int(x) for x in out.get("ilan_idleri", []) if str(x).lstrip("-").isdigit()]
    except (AttributeError, TypeError, ValueError):
        raise AIHatasi("yanıt çözülemedi") from None
    if not metin:
        raise AIHatasi("boş yanıt")
    return {"metin": metin[:2000], "ilan_idleri": ids}


def uret(system, contents, sema=None, gemini_transport=None):
    """Sağlayıcıları sırayla dener -> (sağlayıcı adı, sonuç). Hepsi başarısızsa AIHatasi."""
    hatalar = []
    for ad in saglayicilar():
        try:
            if ad == "gemini":
                return ad, gemini(system, contents, gemini_transport or current_app.extensions.get("gemini_transport"), sema)
            return ad, groq(system, contents, current_app.extensions.get("groq_transport"), sema)
        except AIHatasi as e:
            hatalar.append(f"{ad}: {e}")
            current_app.logger.warning("Yapay zekâ sağlayıcısı başarısız (%s): %s", ad, e)
    raise AIHatasi("; ".join(hatalar) or "etkin yapay zekâ sağlayıcısı yok")


def duz_metin(metin):
    """Sohbet kutusu düz metin gösterir: model yine de **kalın** ya da # başlık yazdıysa işaretleri siler."""
    metin = re.sub(r"\*\*(.+?)\*\*", r"\1", metin, flags=re.S)
    return re.sub(r"(?m)^\s{0,3}#{1,6}\s*", "", metin).strip()


def yanitla(mesaj, gecmis, opps, programlar, bolum="", transport=None):
    """-> {"text", "items"} ; hata olursa AIHatasi (çağıran kural tabanlıya düşer)."""
    temiz = temizle(mesaj)
    ctx, ilan_map = baglam(temiz, opps, programlar, bolum)
    contents = []
    for m in gecmis[-MAX_HISTORY:]:
        rol = "model" if m.get("rol") == "asistan" else "user"
        metin = temizle(str(m.get("metin", "")))
        if metin:
            contents.append({"role": rol, "parts": [{"text": metin}]})
    contents.append({"role": "user", "parts": [{"text": temiz}]})
    saglayici, out = uret(SISTEM + "\n\n" + ctx, contents, gemini_transport=transport)
    items = []
    for i in out["ilan_idleri"]:
        o = ilan_map.get(i)  # bağlamda olmayan id = uydurma; atılır
        if o and o["id"] not in [x["id"] for x in items]:
            items.append({"id": o["id"], "title": o["title"], "deadline": o["deadline"], "kategori": o["kategori"]})
    return {"text": duz_metin(out["metin"]), "items": items[:6], "saglayici": saglayici}


# --- "Sana uygun ilanlar": profile göre yapay zekâ sıralaması ------------------------------

UYGUN_SISTEM = """Sen Akademik Pusula'nın öneri motorusun. Bir üniversite öğrencisinin bölümüne ve sınıfına göre, aşağıdaki
aktif ilanlar arasından ona EN UYGUN olanları seçersin.

Kurallar:
1. YALNIZCA listedeki id'leri kullan. Listede olmayan ilan, tarih, şart ya da ücret uydurma.
2. En fazla 8 ilan seç; en uygundan başla. Bölümüyle doğrudan ilgili olanlar önce gelir. Bölümü ne olursa olsun
   herkese açık genel burs/staj/program ilanları da uygunsa seçilebilir.
3. Her ilan için Türkçe, tek cümlelik, somut bir "neden" yaz (örn. "Bilişim bölümüne yönelik yazılım stajı").
   "Tarih, kontenjan, şart" gibi bilgileri listede yoksa söyleme.
4. Uygun ilan yoksa "oneriler" boş liste olsun ve "ozet"te bunu kısaca belirt.
5. "ozet": öğrenciye 1-2 cümlelik genel not (en fazla 40 kelime).
Yanıtı şu JSON biçiminde ver: {"ozet": "...", "oneriler": [{"id": sayı, "neden": "..."}]}"""

UYGUN_SEMA = {"type": "OBJECT", "properties": {
    "ozet": {"type": "STRING"},
    "oneriler": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
        "id": {"type": "INTEGER"}, "neden": {"type": "STRING"}}, "required": ["id", "neden"]}}},
    "required": ["oneriler"]}
UYGUN_HAVUZ = 80


def uygun_ilanlar(user, opps, transport=None, today=None):
    """-> {"items": [(ilan, neden)], "ozet": str}. Hata -> AIHatasi.
    Gemini'ye yalnızca bölüm ve sınıf gider; ad, e-posta, üniversite ve not ortalaması gitmez.
    Not ortalaması şartını tutmayan ilanlar daha gönderilmeden burada elenir."""
    today = today or date.today()
    havuz = [o for o in opps if matcher.eligibility(o, user)[0] != "sart_tutmuyor"]
    havuz = sorted(havuz, key=lambda o: o["deadline"])[:UYGUN_HAVUZ]
    if not havuz:
        return {"items": [], "ozet": ""}
    satirlar = []
    for o in havuz:
        etiket = f" | etiket: {o['tags']}" if o["tags"] else ""
        ornek = " | ÖRNEK/demo ilan" if o["is_demo"] else ""
        satirlar.append(f"[id={o['id']}] {o['title']} | {o['kategori']}{etiket} | son gün {o['deadline']}"
                        f" ({notifier.days_left(o['deadline'], today)} gün){ornek}")
    sinif = (user["sinif"] or "").strip()
    profil = f"Öğrencinin bölümü: {temizle((user['bolum'] or '').strip())[:100]}. Sınıfı: {sinif or 'belirtmemiş'}."
    metin = f"Bugün: {today.isoformat()}. {profil}\n\nAKTİF İLANLAR:\n" + "\n".join(satirlar)
    _, out = uret(UYGUN_SISTEM, [{"role": "user", "parts": [{"text": metin}]}], sema=UYGUN_SEMA, gemini_transport=transport)
    harita = {o["id"]: o for o in havuz}
    items, gorulen = [], set()
    ham = out.get("oneriler", []) if isinstance(out, dict) else []
    for r in ham if isinstance(ham, list) else []:
        try:
            i = int(r.get("id"))
        except (TypeError, ValueError, AttributeError):
            continue
        o = harita.get(i)  # listede olmayan id = uydurma; atılır
        if o and i not in gorulen:
            gorulen.add(i)
            items.append((o, str(r.get("neden", "")).strip()[:200]))
    return {"items": items[:8], "ozet": str(out.get("ozet", "")).strip()[:300] if isinstance(out, dict) else ""}
