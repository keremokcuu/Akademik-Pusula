# Akademik Pusula

Türkiye'deki üniversite öğrencileri için staj, burs, yarışma, etkinlik ve gönüllülük/değişim (Erasmus+, Avrupa Dayanışma Birliği)
fırsatlarını **tek yerde** toplayan, son başvuru tarihlerini takip ettiren ve profile göre sıralayan bir web uygulaması.
BST Akademi (BST207-209) dönem projesi — Göknil Övünbay, Kerem Okçu.

## İçindekiler
1. [Neler yapıyor](#neler-yapıyor)
2. [Kurulum ve çalıştırma](#kurulum-ve-çalıştırma)
3. [Testler](#testler)
4. [Mimari](#mimari) (ayrıntı: `docs/mimari.md`)
5. [Yapay zekâ bileşeni ve ölçümü](#yapay-zekâ-bileşeni-ve-ölçümü)
6. [Veri toplama (web scraping)](#veri-toplama-web-scraping)
7. [Gizlilik ve güvenlik](#gizlilik-ve-güvenlik)
8. [Sınırlılıklar](#sınırlılıklar)
9. [Görev dağılımı ve yapay zekâ kullanım beyanı](#görev-dağılımı-ve-yapay-zekâ-kullanım-beyanı)
10. Diğer belgeler: `ROADMAP.md`, `VERI_REHBERI.md`, `docs/SAPMALAR.md`, `CHANGELOG.md`

## Neler yapıyor
- **Beş kategori:** Staj, Burs (devlet desteği dahil), Yarışma, Etkinlikler, Gönüllülük & Değişim.
- Kategori sayfalarında arama ve filtre, ilan ve etkinlik detayı, kaydetme, **başvuru takibi** (ilgileniyorum → hazırlanıyorum → başvurdum → sonuç).
- **Güvenilirlik:** her ilanda resmî kaynak bağlantısı, doğrulama tarihi ve rozet; süresi geçenler arşive düşer; ölü link kontrolü.
- **Program Takvimi:** TÜBİTAK, KYK, TEKNOFEST gibi her yıl açılan programlar, "açılınca haber ver" e-postası.
- **Kişiselleştirme:** profildeki üniversite, bölüm, sınıf ve not ortalamasına göre "Sana uygun ilanlar"; üniversiteye göre öğrenci toplulukları.
- **Asistan:** site içi sohbet (Gemini → kural tabanlı yedek; Groq desteği kodda hazır ama bu teslimde kapalı ve ölçülmedi).
- **Yönetici paneli:** ilan onayı/düzenleme, veri masası (toplayıcı adayları, ölü linkler), kullanıcı ilanı onayı.
- Koyu tema, KVKK metni, belge yükleme (şifreli), bülten.

## Kurulum ve çalıştırma
Gereken: Python 3.11+ (Windows'ta `py`, Linux/Mac'te `python3`).

```
git clone https://github.com/keremokcuu/Akademik-Pusula.git
cd Akademik-Pusula
py -m venv .venv
.venv\Scripts\activate            # Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env            # Linux/Mac: cp .env.example .env
```
`.env` dosyasını doldurun (aşağıdaki tablo). Sonra:
```
py run.py                         # http://127.0.0.1:5000
```
| Değişken | Açıklama |
|---|---|
| `SECRET_KEY` | Oturum imzası; `python -c "import secrets; print(secrets.token_hex(32))"` |
| `DOC_KEY` | Belge şifreleme anahtarı (Fernet). **Boşsa belge yükleme kapalıdır.** `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
| `ADMIN_EMAILS` | Yönetici e-postaları; önce bu e-postayla kayıt olun |
| `SEED_DEMO` | `1`: boş veritabanına **örnek** ilanlar yükler (sitede uyarı çıkar). Gerçek kullanımda `0` |
| `GROQ_API_KEY`, `GEMINI_API_KEY` | İsteğe bağlı; yoksa asistan kural tabanlı çalışır |
| `SMTP_*`, `MAIL_FROM`, `SITE_URL` | E-posta (isteğe bağlı) |

`.env` ve kalıcı veri klasörü (`~/AkademikPusula-Veri`: veritabanı, yüklenen belgeler) Git'e **eklenmez** (`.gitignore`).
Gerçek ilanları yüklemek için `python scripts/ilan_ekle.py` (`data/gercek_ilanlar.json`).

## Testler
```
python -m unittest discover -s tests
```
**Son durum: 158 test, hepsi geçiyor** (23.12.2026, Python 3.13, temiz klasörde). Testler her seferinde geçici veritabanı kullanır;
örnek ilanların tarihleri bugüne göre kaydırıldığı için sonuçlar takvime bağlı değildir.
Kapsam: kayıt/giriş/CSRF, kategori ve filtre sayfaları, yönetici işlemleri, belge yükleme ve şifreleme, veri toplayıcılar
(sahte web sayfalarıyla), yapay zekâ sağlayıcı zinciri ve hata durumları, gizlilik maskelemesi.

## Mimari
Flask uygulama fabrikası (`app/__init__.py`) → blueprint'ler (`app/blueprints/`) → servisler (`app/services/`) → `repository.py` (tüm SQL) → SQLite.
Toplayıcılar (`app/collectors/`) ve betikler (`scripts/`) aynı repository katmanını kullanır. Diyagram ve modül tablosu: **`docs/mimari.md`**.

```
app/            create_app, db, repository, security, content, universiteler
  blueprints/   public, auth, account, tracking, community, comments, kampus, veri
  services/     ai_asistan, assistant, matcher, notifier, pipeline, watcher, linkcheck, digest, trust, kapak, ...
  collectors/   rss, htmlpage, etkinlik, dates
data/           gercek_ilanlar.json, demo_*.json, programs.json, sources.json, universite_kaynaklari.json, universiteler.json, olcum/
database/       schema.sql (SQLite), schema_postgres.sql (hazır, bağlı değil)
scripts/        ilan_ekle, topla, gunluk, asistan_test, olcum_*.py
templates/ static/ tests/ docs/ olcum_sonuclari/
```

## Yapay zekâ bileşeni ve ölçümü
- **Asistan** (`app/services/ai_asistan.py`): bu teslimde Gemini, olmazsa kural tabanlı (`assistant.py`). Groq (`openai/gpt-oss-120b`) desteği kodda mevcut; `GROQ_API_KEY` tanımlanırsa Gemini'den önce denenir (ölçülmedi).
  Model yalnızca bağlamda verilen ilan numaralarını döndürebilir; bağlamda olmayan numara atılır. Kişisel veri maskelenir.
- **Sana uygun ilanlar:** yalnızca bölüm ve sınıf modele gider; not ortalaması şartını tutmayan ilanlar daha gönderilmeden elenir.
  Öneri raporundaki "yüzde uyum skoru", LLM'in seçip gerekçe yazdığı bir sıralamaya dönüştü (gerekçe: `docs/SAPMALAR.md`).
- **Ölçüm araçları** (tekrarlanabilir; örnek ilanlar bugüne göre kaydırılır, anahtarı olmayan sağlayıcı atlanır):

| Betik | Ne ölçer |
|---|---|
| `python scripts/olcum_asistan.py` | 30 soru (16 ilan, 8 site, 6 sitede cevabı olmayan): kural / Groq / Gemini; kesinlik, anma, uydurma ilan, yanlış tarih, "bilmiyorum" |
| `python scripts/olcum_uygun.py` | 8 profil: eski bölüm eşleştirmesi / Groq / Gemini; Kesinlik@5, Anma@8 |
| `python scripts/olcum_gizlilik.py` | 21 farklı yazım biçiminde e-posta/telefon/TC/IBAN/kart maskeleme |
| `python scripts/olcum_rapor.py` | `olcum_sonuclari/OZET.md` özet tablosu |

  Test setleri `data/olcum/` altında, ham cevaplar ve puanlar `olcum_sonuclari/` altındadır. Ölçüm tarihi ve model adı çıktıya yazılır.
  **Mevcut sonuçlar:** bkz. `olcum_sonuclari/OZET.md`. Gemini sütunu betik çalıştırıldıkça dolar; Groq bu teslimde kullanılmadığı için ölçülmedi.
  Ölçüm sırasında gizlilik maskelemesinde 21 örnekten 8'inde sızıntı bulundu (noktalı telefon, sabit hat, boşluklu TC, noktalı IBAN,
  kart numarası, "(at)" yazımlı e-posta); düzeltildi, ilgili test eklendi.

## Veri toplama (web scraping)
Toplayıcılar yalnızca **aday** üretir; yönetici onaylamadan hiçbir şey yayınlanmaz. `robots.txt`'e uyulur, istekler arası 1 sn beklenir,
son başvuru (etkinlikte etkinlik günü) bulunamayan duyuru alınmaz.
- `data/sources.json`: ilan kaynakları (RSS ya da HTML duyuru listesi); `haric` alanı sonuç duyurularını eler.
- `data/universite_kaynaklari.json`: üniversite etkinlik sayfaları. Denemek için: `python scripts/uni_kaynak_test.py "<liste adresi>" "<link parçası>"`.
- Çalıştırma: `python scripts/topla.py` (ya da günlük `python scripts/gunluk.py`). İncelemek için `/yonetim/veri`.
- Toplama istatistikleri: `python scripts/toplama_istatistik.py` (aşağıdaki "toplama günlüğü" tablosunu üretir).
Kullanılan yöntem: Python standart kütüphanesi (`urllib`, `html.parser`, `xml`); BeautifulSoup/Requests kullanılmadı (gerekçe: `docs/SAPMALAR.md`).

## Gizlilik ve güvenlik
Toplanan veri: ad, e-posta, üniversite, bölüm, sınıf, isteğe bağlı not ortalaması ve belgeler. TC kimlik ve telefon **toplanmaz**.
Parolalar hash'lenir; CSRF koruması; giriş denemelerine sınır; yüklenen dosyalarda imza kontrolü; belgeler yalnızca sahibine indirilir
ve **Fernet ile şifreli saklanır** (`DOC_KEY` yoksa yükleme kapalıdır). Yapay zekâ sağlayıcılarına giden metin maskelenir.
Ücretsiz API kotalarında sağlayıcı istemleri ürün geliştirmede kullanabilir; bu nedenle asistana kişisel bilgi yazılmaması uyarısı vardır (KVKK sayfasında da yazar).

## Sınırlılıklar
- Otomatik toplayıcı gerçek sitelerde yalnızca sınırlı sayıda kaynakla denendi (güncel sayı için `data/sources.json`); JavaScript ile yüklenen sayfalar taranamaz.
- Yapay zekâ yanıtları hatalı olabilir; ilan bilgileri resmî sayfadan doğrulanmalıdır. Asistan internet ve API anahtarı gerektirir.
- Yalnızca Türkçe; mobil uygulama yok; SQLite yüksek eşzamanlı kullanım için uygun değil. `schema_postgres.sql` hazır ama bağlı ve test edilmiş değildir (gelecek çalışma).
- Gerçek kullanıcı pilotu yapılmadı.

## Görev dağılımı ve yapay zekâ kullanım beyanı
| Kişi | Rol | Katkı |
|---|---|---|
| Göknil Övünbay | Proje yürütme, içerik ve test | Fikir, kategori ve özellik kararları, gerçek ilan verisi, elle test |
| Kerem Okçu | Geliştirme ve test | Kurulum/çalıştırma, ayarlar ve anahtar yönetimi, elle test ve hata bildirimi, GitHub deposu |

*(Tablo, proje rapor formundaki beyanla aynıdır; sunumda her üye kendi modülünü anlatabilmelidir.)*

**Yapay zekâ kullanımı:** Kodun büyük bölümü Claude (Anthropic) ile birlikte yazıldı; planlama, hata ayıklama, test ve dokümantasyonda yardım alındı.
Ürün kararlarını ekip verdi. Ürünün içinde Gemini modeli sohbet ve ilan sıralamada kullanılır (Groq desteği hazır, kapalı). Teknik ayrıntı: "AI Teknik Eki" (proje raporu ekinde).

---

## ğŸ“‹ Final Rapor Ã–zeti (Son Teslim â€” 25 AralÄ±k 2026)

> Bu bÃ¶lÃ¼m, Hafta-5 geri bildirimindeki "Son teslim" yol haritasÄ±na verdiÄŸimiz yanÄ±tÄ±n Ã¶zetidir. Tam rapor: `docs/FINAL_RAPOR.docx`. TÃ¼m sayÄ±lar `olcum_sonuclari/` klasÃ¶rÃ¼ndeki dosyalardan ve `py scripts/teslim_kontrol.py` Ã§Ä±ktÄ±sÄ±ndan alÄ±nmÄ±ÅŸtÄ±r; komutlar Ã§alÄ±ÅŸtÄ±rÄ±larak yeniden Ã¼retilebilir.

### 1. Ne yaptÄ±k, ne yapamadÄ±k (Ã¶zet tablo)

| Hedef | SonuÃ§ | Durum |
|---|---|---|
| Git'e tÃ¼m dosyalar, `.gitignore`, `.env.example`, temiz klon testi | YÃ¼klendi; `.env`, `legacy/`, `*.db` depoda yok | âœ… |
| Eski veritabanÄ± / `legacy` temizliÄŸi | Depodan kaldÄ±rÄ±ldÄ± | âœ… |
| Asistan iÃ§in 30 soruluk test | Kural tabanlÄ± ve Gemini Ã¶lÃ§Ã¼ldÃ¼; Groq kodda hazÄ±r, bu teslimde **kapalÄ± ve Ã¶lÃ§Ã¼lmedi** | âœ… / âšª |
| "Sana uygun" Ã¶lÃ§Ã¼mÃ¼ (8 profil) | Eski eÅŸleÅŸtirme ve Gemini Ã¶lÃ§Ã¼ldÃ¼ (aÅŸaÄŸÄ±da) | âœ… |
| Belge yÃ¼klemede ÅŸifreleme | Zorunlu (`DOC_KEY` yoksa yÃ¼kleme kapalÄ±) | âœ… |
| â‰¥ 30 gerÃ§ek ilan, `SEED_DEMO=0` | **31 gerÃ§ek ilan** (24 aktif + 7 sÃ¼resi dolmuÅŸ arÅŸiv) | âœ… |
| â‰¥ 3 Ã¼niversite kaynaÄŸÄ± (Trakya dahil) | **5 Ã¼niversite** (Trakya, Ä°TÃœ, ODTÃœ, Hacettepe, Ege) | âœ… |
| â‰¥ 10 kaynak | **3 ilan kaynaÄŸÄ±** (TÃœBÄ°TAK, TEKNOFEST, Youthall) + 5 Ã¼niversite | âŒ kÄ±smen |
| 7 gÃ¼nlÃ¼k gÃ¼nlÃ¼k toplama tablosu | **1 gÃ¼n** toplandÄ±; kalan gÃ¼nler Ocak 2027'de sÃ¼recek | âŒ kÄ±smen |

### 2. Ã–lÃ§Ã¼mler (2026-12-25)

**Asistan â€” 30 soru**

| YÃ¶ntem | Ä°lan kesinliÄŸi | Anma@6 | Site sorularÄ± doÄŸru | CevapsÄ±zda ilan uydurmama | "Bilmiyorum" diyen | Uydurma ilan | YanlÄ±ÅŸ tarih | Ort. sÃ¼re |
|---|---|---|---|---|---|---|---|---|
| Kural tabanlÄ± | 0,71 | 0,83 | 1/8 | 0/6 | 2/6 | 0 | 0 | â€” |
| Gemini (`gemini-3.5-flash-lite`) | **0,84** | 0,63 | **3/8** | **6/6** | **6/6** | 0 | 0 | 2,99 sn |
| Groq | Ã¶lÃ§Ã¼lmedi (bilerek) | | | | | | | |

Yorum: Gemini, ilanlarÄ± daha isabetli seÃ§iyor ve cevabÄ± olmayan sorularda uydurma yapmak yerine "bilmiyorum" diyor (6/6). Kural tabanlÄ± yÃ¶ntem ise daha fazla ilanÄ± hatÄ±rlÄ±yor (Anma@6) ama cevapsÄ±z sorularda hiÃ§ "bilmiyorum" diyemiyor. Ä°ki yÃ¶ntemde de uydurma ilan ve yanlÄ±ÅŸ tarih gÃ¶rÃ¼lmedi.

**"Sana uygun ilanlar" â€” 8 profil, 24 aktif gerÃ§ek ilan**

| YÃ¶ntem | Kesinlik@5 | Anma@8 | BoÅŸ dÃ¶nen profil | Hata |
|---|---|---|---|---|
| Eski bÃ¶lÃ¼m eÅŸleÅŸtirmesi | 0,70 | 0,20 | 2/8 | 0 |
| Gemini | 0,63 | 0,42 | 0/8 boÅŸ | 2 profilde HTTP 503 ("model yoÄŸun") |
| Groq | Ã¶lÃ§Ã¼lmedi | | | |

Yorum: Gemini bu Ã¶lÃ§Ã¼mde kesinlikte (0,63 < 0,70) eski eÅŸleÅŸtirmeyi geÃ§emedi; fakat uygun ilanlarÄ±n Ã§ok daha bÃ¼yÃ¼k kÄ±smÄ±nÄ± buldu (Anma@8 0,42 > 0,20) ve eski yÃ¶ntemin boÅŸ dÃ¶ndÃ¼ÄŸÃ¼ profillere Ã¶neri Ã¼retebildi. Ä°ki profilde sonuÃ§, Gemini servisinin geÃ§ici yoÄŸunluk hatasÄ± (503) yÃ¼zÃ¼nden alÄ±namadÄ±; bu bir model hatasÄ± deÄŸil, dÄ±ÅŸ servis kesintisidir. Referans etiketleri (`data/olcum/isaretler.json`) yapay zekÃ¢ yardÄ±mÄ±yla hazÄ±rlanmÄ±ÅŸ taslaktÄ±r; ekip tarafÄ±ndan gÃ¶zden geÃ§irilmelidir âš ï¸ *(teslimden Ã¶nce kontrol edip bu cÃ¼mleyi gÃ¼ncelleyin)*. Toplama hattÄ±ndan gelen ilanlar etiketlenmediÄŸi iÃ§in "uygun deÄŸil" sayÄ±lmÄ±ÅŸtÄ±r; bu da kesinliÄŸi olduÄŸundan dÃ¼ÅŸÃ¼k gÃ¶sterebilir.

**Gizlilik maskeleme:** 21 farklÄ± yazÄ±m biÃ§imi denendi, **0 sÄ±zÄ±ntÄ±**.

### 3. Veri ve toplama

- **GerÃ§ek ilan:** 31 kayÄ±t â€” 24 aktif, 7 sÃ¼resi dolmuÅŸ (arÅŸiv). Aktif ilanlarÄ±n her biri ekip tarafÄ±ndan resmÃ®/ilk kaynaktan kontrol edilmiÅŸtir. Demo veri kapalÄ±dÄ±r (`SEED_DEMO=0`).
- **Toplama hattÄ±:** RSS/HTML/etkinlik toplayÄ±cÄ±larÄ± â†’ `veri_kuyrugu` â†’ yÃ¶netici onayÄ±. Otomatik yayÄ±n yoktur; her aday insan onayÄ±ndan geÃ§er.
- **Bir gÃ¼nlÃ¼k toplama (25.12.2026):** 25 aday, 7 yayÄ±nlanan, 18 yok sayÄ±lan. Yok sayÄ±lanlarÄ±n tamamÄ±nda red nedeni "YanlÄ±ÅŸ tarih" olarak kayÄ±tlÄ±dÄ±r; bu, red nedeni seÃ§icisinin varsayÄ±lan deÄŸeridir ve gerÃ§ek nedenin her zaman tarih olduÄŸunu gÃ¶stermez. Sonraki gÃ¼nlerde neden bilinÃ§li seÃ§ilecektir.
- **Ã‡alÄ±ÅŸmayan kaynaklar ve nedenleri:** YTB, Ulusal Ajans, Vehbi KoÃ§ VakfÄ±, Erasmus+ GenÃ§lik (404), Bereket VakfÄ± (410), Ä°ÅKUR (sertifika zinciri gÃ¼venilmeyen kÃ¶k â€” SSL doÄŸrulamasÄ± kapatÄ±lmadÄ±), SabancÄ± VakfÄ± (TLS el sÄ±kÄ±ÅŸma hatasÄ±), TEV ve TÃ¼rkiye BurslarÄ± (sayfada tarihli ilan Ã§Ä±kmadÄ±).
- **Neden 30'un altÄ±nda aktif ilan?** AralÄ±k sonu, ilan arayÄ±ÅŸÄ± iÃ§in dÃ¼ÅŸÃ¼k sezondur: burs dÃ¶nemlerinin Ã§oÄŸu Ekimâ€“KasÄ±m'da kapanÄ±r, ÅŸirket staj ve Erasmus baÅŸvurularÄ± Ocakâ€“Mart'ta aÃ§Ä±lÄ±r. Toplama bu dÃ¶nemde yeniden Ã§alÄ±ÅŸtÄ±rÄ±lacaktÄ±r.

### 4. SÄ±nÄ±rlÄ±lÄ±klar (dÃ¼rÃ¼st liste)

1. Hedeflenen 10 kaynaÄŸa ve 7 gÃ¼nlÃ¼k toplamaya ulaÅŸÄ±lamadÄ± (3 kaynak, 1 gÃ¼n).
2. Aktif ilan sayÄ±sÄ± 24'te kaldÄ±; 31'e arÅŸivle ulaÅŸÄ±ldÄ±.
3. Pilot kullanÄ±cÄ± testi yapÄ±lmadÄ±.
4. Groq Ã¶lÃ§Ã¼lmedi; "Groq ile karÅŸÄ±laÅŸtÄ±rma" bu teslimde yoktur.
5. "Sana uygun" Ã¶lÃ§Ã¼mÃ¼nde 2 Gemini Ã§aÄŸrÄ±sÄ± servis yoÄŸunluÄŸu nedeniyle sonuÃ§suz kaldÄ±; Ã¶lÃ§Ã¼m tekrar edildiÄŸinde rakamlar deÄŸiÅŸebilir (model Ã§Ä±ktÄ±sÄ± her Ã§alÄ±ÅŸtÄ±rmada aynÄ± olmaz).
6. Asistan Ã¶lÃ§Ã¼mÃ¼ tekrarlanabilirlik iÃ§in Ã¶rnek ilanlarla, "sana uygun" Ã¶lÃ§Ã¼mÃ¼ gerÃ§ek ilanlarla yapÄ±ldÄ±.
7. Referans etiketleri kÃ¼Ã§Ã¼k bir profil kÃ¼mesine (8) dayanÄ±r; sonuÃ§lar istatistiksel genelleme deÄŸil, yÃ¶n gÃ¶stericidir.

### 5. Gizlilik ve KVKK notu

- YÃ¼klenen belgeler Fernet ile ÅŸifrelenir; anahtar (`DOC_KEY`) yoksa yÃ¼kleme kapalÄ±dÄ±r.
- Yapay zekÃ¢ya giden metinlerde ad, e-posta, telefon gibi kiÅŸisel veriler Ã¶nce maskelenir (21 Ã¶rnekte 0 sÄ±zÄ±ntÄ±).
- Ãœcretsiz API katmanlarÄ±nda gÃ¶nderilen iÃ§eriÄŸin saÄŸlayÄ±cÄ± tarafÄ±ndan hizmet geliÅŸtirme amacÄ±yla iÅŸlenebileceÄŸi bildirilmektedir; bu nedenle kiÅŸisel veri hiÃ§bir koÅŸulda modele gÃ¶nderilmez âš ï¸ *(saÄŸlayÄ±cÄ±nÄ±n gÃ¼ncel koÅŸullarÄ±nÄ± teslimden Ã¶nce doÄŸrulayÄ±n)*.

### 6. Yapay zekÃ¢ araÃ§ kullanÄ±mÄ± beyanÄ±

- **ÃœrÃ¼nde:** Gemini (`gemini-3.5-flash-lite`, 25.12.2026'da Ã¶lÃ§Ã¼ldÃ¼) asistan ve "sana uygun" Ã¶nerilerinde kullanÄ±lÄ±r; Groq kodda desteklenir ama bu teslimde kapalÄ±dÄ±r.
- **GeliÅŸtirme sÃ¼recinde:** Kod, test, belge taslaklarÄ± ve Ã¶lÃ§Ã¼m betikleri Claude (Anthropic) ile yardÄ±mlÄ± hazÄ±rlanmÄ±ÅŸtÄ±r; ilan kayÄ±tlarÄ± ve Ã¶lÃ§Ã¼m sonuÃ§larÄ± ekip tarafÄ±ndan kontrol edilmiÅŸtir.

### 7. LiteratÃ¼rle karÅŸÄ±laÅŸtÄ±rma

> âœï¸ *Ekip tarafÄ±ndan yazÄ±lacak:* Kumar vd. (2022) ve Seveso vd. (2021) Ã§alÄ±ÅŸmalarÄ± okunduktan sonra, sistemimizin yaklaÅŸÄ±mÄ± (kural + LLM tabanlÄ± Ã¶neri, insan onaylÄ± toplama) ile bu Ã§alÄ±ÅŸmalarÄ±n yÃ¶ntemleri karÅŸÄ±laÅŸtÄ±rÄ±lacak. Kumar vd.'nin yÃ¶ntemi bizim yÃ¶ntemimiz olarak sunulmayacaktÄ±r.

### 8. GÃ¶rev daÄŸÄ±lÄ±mÄ±

> âœï¸ *Ekip tarafÄ±ndan doldurulacak:* GÃ¶knil Ã–vÃ¼nbay â€” â€¦ Â· Kerem OkÃ§u â€” â€¦ (her Ã¶ÄŸrenci kendi GitHub hesabÄ±ndan commit atar.)
