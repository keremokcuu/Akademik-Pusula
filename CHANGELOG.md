# Değişiklik günlüğü

Bu dosya eski README'nin sürüm notlarını içerir (kronolojik, sıralı eklemeler). Güncel kullanım için README.md'ye bakın.

## Eski README (arşiv)

Üniversite öğrencileri için staj, burs, yarışma ve etkinlikleri tek yerde toplayan Flask uygulaması.

## Çalıştırma (Windows)

```
cd akademik-pusula
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # SECRET_KEY değerini doldurun
python run.py               # http://127.0.0.1:5000
```

İlk açılışta veritabanı kalıcı veri klasöründe (`AkademikPusula-Veri/firsat_pusulasi.db`) otomatik oluşturulur. `SEED_DEMO=1` ise ve tablolar boşsa
`data/demo_*.json` içindeki **örnek** kayıtlar yüklenir (sitede "Örnek veri" uyarısı görünür).
Gerçek veriye geçerken `.env` içinde `SEED_DEMO=0` yapın.

Testler: `python -m unittest discover -s tests -v`

## Klasör yapısı

```
run.py                  giriş noktası (create_app)
config.py               ayarlar (.env'den okunur)
app/
  __init__.py           uygulama fabrikası, hata sayfaları
  db.py                 bağlantı, şema kurulumu, demo veri yükleme
  repository.py         TÜM SQL burada
  security.py           CSRF + güvenlik başlıkları
  textutil.py           Türkçe duyarlı arama (İ/ı, ş, ğ ...)
  services/             matcher.py (arama/eşleştirme), notifier.py (son tarih)
  blueprints/           public.py (sayfalar), auth.py (kayıt/giriş)
database/               schema.sql (SQLite), schema_postgres.sql (Supabase, henüz bağlı değil)
data/                   demo_opportunities.json, demo_events.json (ÖRNEK veri)
templates/ static/      arayüz (kategori.html, index.html, ...)
tests/                  birim ve yol testleri
legacy/                 eski dosyalar (çalışmıyor, referans için duruyor)
```

## Yeni şemada neler değişti

- Tek şema (`database/schema.sql`). Eski `add_data.py` / `add_avents.py` her çalışmada tabloyu **siliyordu**; artık
  hiçbir betik tablo silmez. Yeni kayıtlar `INSERT OR IGNORE` ile eklenir.
- `opportunities` tablosuna `link`, `source_url`, `verified_at`, `is_demo` eklendi (sütun sırası şablonlar için korundu).
- TC kimlik ve telefon artık toplanmıyor. Parola hash olarak saklanıyor. Not ortalaması isteğe bağlı.
- Süresi dolan ilanlar listelerden çıkar, `/gecmis` sayfasında arşivlenir; yaklaşan etkinlik yoksa `?gecmis=1` ile görülür.
- Bugünün tarihi artık koda gömülü değil (`date.today()`).
- Arama Türkçe karakterlere duyarlı: "iktisat" yazınca "İktisat" bulunur.
- `SECRET_KEY` ve `debug` ayarları koddan `.env`'e taşındı; tüm POST formlarında CSRF koruması var.

## Supabase (PostgreSQL) geçişi

`database/schema_postgres.sql` hazır ama uygulamaya bağlı değil ve test edilmedi. Geçiş adımları:

1. Supabase projesi açın, SQL Editor'da `schema_postgres.sql` dosyasını çalıştırın.
2. `app/db.py` ve `app/repository.py` dosyalarını PostgreSQL için güncelleyin (`psycopg` veya SQLAlchemy;
   `?` yer tutucuları `%s` olur, `executescript` ve `PRAGMA` kalkar). Route'lara ve şablonlara dokunmak gerekmez.
3. Bağlantı dizesini `.env` içinde `DATABASE_URL` olarak tutun; **service role anahtarını asla istemciye vermeyin**.
4. Hesapları kendi tablonuzda mı tutacaksınız, Supabase Auth mı kullanacaksınız, geçmeden karar verin.

## Bilinen eksikler

- "Kaydedilenler" hâlâ tarayıcıda (localStorage); hesaba bağlanması Faz 1'de.
- Ana sayfadaki "SON DAKİKA" şeridi şablonda sabit yazılı (TÜBİTAK 2209-A/B); gerçek veriye bağlanmalı.
- Giriş denemelerine hız sınırı yok; yayından önce eklenmeli.
- Şablonlar Tailwind'i CDN'den alıyor; yayında derlenmiş CSS'e geçmek daha hızlı olur.
- `legacy/` altındaki dosyalar eski şemaya bağlı; yeni uygulamanın parçası değil.

## Yeni: detay sayfaları ve Profilim

- **Tarih biçimi:** Tüm "Son gün" alanları GG.AA.YYYY görünür (`tarih` filtresi + `static/tr.js`).
- **İlan / etkinlik detayı:** `/ilan/<id>`, `/etkinlik/<id>` — açıklama, kalan gün, hazırlık listesi, başvuru adımları, bilgi durumu, benzer ilanlar.
- **Kariyer Rehberi & Blog:** `/rehber`, `/rehber/<slug>`; **SSS:** `/sss`, `/sss/<slug>`. İçerik `app/content.py` içinde, yeni yazı eklemek için oraya girdi eklemek yeterli.
- **Profilim:** `/profil` — üniversite, bölüm, sınıf, not ortalaması ve belge yükleme (CV, öğrenci belgesi, transkript, sertifika, diğer). PDF/PNG/JPG/DOCX, dosya başına 5 MB, kullanıcı başına 20 belge; içerik imzası kontrol edilir, dosyalar yalnızca sahibine indirilir.
- **Not:** Belgeler şimdilik `AkademikPusula-Veri/uploads/` altında **şifrelenmeden** diskte durur. Canlıya çıkmadan önce Supabase Storage (özel bucket) + yedekleme planı gerekir.

## Faz 2: güvenilirlik, topluluk ve toplayıcı
- **Rozet:** İlan sayfasında Örnek veri / Resmî kaynak doğrulandı / Topluluk onaylı / Doğrulanmadı (kaynak linki, `verified_at` ve `kaynak_turu`'na göre; 45 günden eski kontrol "eski" uyarısı alır).
- **İlan gönder:** `/ilan-gonder` (giriş gerekir; en çok 5 onay bekleyen). Yönetici `/yonetim`'de onaylar/reddeder. Yönetici olmak için `.env` içine `ADMIN_EMAILS=sizin@eposta.com` yazın ve o e-postayla kayıt olun.
- **Toplayıcı:** `data/sources.json` içine `[{"name": "Kurum", "url": "https://.../rss", "kategori": "Burs & Eğitim"}]` yazın, sonra `python scripts/topla.py`. Yalnızca metninde son başvuru tarihi bulunan ve süresi geçmemiş kayıtlar eklenir; aynı başlık+tarih veya aynı link ikinci kez eklenmez. Günde bir kez çalıştırın (Windows Görev Zamanlayıcı / cron).
- Var olan veritabanları açılışta otomatik güncellenir (`kaynak_turu` sütunu eklenir), veri silinmez.

## Faz 1-4 tamamlayıcılar (son sürüm)
- **Parola sıfırlama:** `/sifremi-unuttum`. SMTP ayarlı değilse link sunucu konsoluna yazılır (geliştirmede işinizi görür). Link 1 saat geçerli, tek kullanımlık; hesap var/yok aynı yanıt; saatte en çok 3 istek.
- **Bülten:** Profilim'de kutu işaretlenirse; `python scripts/bulten.py` (önce `--dry-run` ile deneyin) günde bir çalıştırılır. Her e-postada çıkış linki var.
- **Belge şifreleme:** `.env` içine `DOC_KEY` yazarsanız yeni yüklenen belgeler diskte şifrelenir (eski belgeler olduğu gibi kalır ve açılmaya devam eder). Anahtarı kaybetmeyin.
- **Uygunluk:** İlanlarda `min_gpa` (not ortalaması şartı) varsa profildeki ortalamayla karşılaştırılır. Toplayıcılar metinden otomatik çıkarır; ilan gönderiminde alan isteğe bağlıdır.
- **Toplayıcılar:** RSS + HTML (`"type": "html"`; robots.txt'e uyar, 1 sn bekler). **İlan yükleme/demo silme:** `scripts/ilan_ekle.py`.
- **Yorumlar:** ilan sayfasında; saatte 5 yorum sınırı, 3 farklı şikayette otomatik gizleme, yönetim sayfasında moderasyon.
- **Asistan:** `/asistan` Gemini anahtarı varsa yapay zekâ, yoksa kural tabanlı çalışır (ilanlar + SSS/rehber bağlantıları). Sorun olursa `python scripts/asistan_test.py` nedenini söyler.
- **Testler:** `python -m unittest discover -s tests` (61 test).

## Arayüz notları (son düzenleme)
- Tüm liste sayfalarında (Tüm Fırsatlar, Staj, Burs, Yarışma & TEKNOFEST, Geçmiş) arama + alan filtresi; geçmiş hariç "kalan süre" filtresi. Staj'da ayrıca bölüm listesi.
- Geçmiş İlanlar sayfasında "Başvur" düğmesi yoktur ("Süresi doldu" yazar).
- Etkinlikler sayfasında arama ve tür filtresi var. Örnek etkinliklerin tarihi geçtiyse açılışta 8 hafta ileri alınır (sayfa boş kalmasın); gerçek etkinlikleri `data/gercek_etkinlikler.json` ile `python scripts/ilan_ekle.py` yükler.
- Yan menü Keşfet / Benim İçin / Topluluk & Bilgi olarak gruplandı; "Tüm Fırsatlar" alt kategorileri ilgili sayfada otomatik açık gelir.

## Arayüz
Düzen iki parçalı: üstte logo, arama, Kaydedilenler ve kullanıcı menüsü; solda bölümlü yan menü (Fırsatlar, Keşfet, Hesabım; mobilde açılır çekmece). Emoji yok; simgeler `templates/_icons.html` içindeki SVG makrosundan gelir.

## Gerçek veri hattı (yeni)
Ayrıntılı kullanım: **`VERI_REHBERI.md`**. Kısaca:
- **Program kataloğu** (`data/programs.json`, 17 program): her yıl tekrar eden büyük programlar. Uygulama açılışta senkronlar.
- **Günlük betik:** `python scripts/gunluk.py`. Toplayıcıları çalıştırır, program sayfalarını izler (değişince uyarır), açılma ayı gelen programı hatırlatır, ölü linkleri ve 45 gündür doğrulanmamış ilanları bulur. Kuyrukta iş varsa yöneticiye özet e-postası atar.
- **Veri masası** (`/yonetim/veri`): tüm uyarılar burada; yayınla / tarihi güncelle / hâlâ geçerli / kaldır / yok say. Hiçbir şey onaysız yayınlanmaz (`sources.json`'da `"otomatik": true` denmedikçe).
- **Program Takvimi** (`/programlar`): öğrenciler programları ay ay görür, "Açılınca haber ver" ile takibe alır; yönetici yeni dönemi yayınlayınca e-posta gider.
- `scripts/topla.py` artık bulduklarını doğrudan yayınlamaz, kuyruğa "aday" olarak düşürür.
- "Yayından kaldır" ilanı silmez, `status = 'Kaldırıldı'` yapar; listelerden ve arşivden düşer.
- `data/gercek_ilanlar.json` kayıtlarına `"program": "slug"` eklenebilir; `scripts/ilan_ekle.py` ilanı programa bağlar.
- Testler: 86.

## Tasarım: ortak düzen ve koyu tema (yeni)
- **Ortak `<head>`:** `templates/_head.html`. Tailwind, yazı tipi, favicon, açıklama etiketi ve tema betiği tek yerde. Bütün sayfalar bunu kullanır.
- **Ortak footer:** `templates/_footer.html` (eski ana sayfa footer'ı) artık tüm sayfalarda var. İletişim adresi `.env`'deki `CONTACT_EMAIL`'den gelir.
- **Giriş, kayıt, şifre, bülten ve hata sayfaları** ortak düzene taşındı (üst menü, yan menü, footer, koyu tema). Ortak form parçaları `templates/_form.html` içinde.
- **Koyu tema:** üst menüdeki ay/güneş düğmesi. Tercih tarayıcıda saklanır; ilk ziyarette işletim sisteminin ayarı kullanılır.
  Renkler `static/theme.css` ile çevrilir. Bu dosyayı **`python scripts/tema_css.py`** üretir: şablonlardaki renk sınıflarını tarar ve koyu karşılıklarını yazar.
  Şablona yeni bir renk sınıfı eklerseniz betiği tekrar çalıştırın. Unutulursa test paketi uyarır.
  Koyu temada değişmemesi gereken bir öğe için Tailwind'in köşeli parantezli rengini kullanın (örn. `bg-[#ffffff]`).
- **Ana sayfa:** "Son dakika" şeridi artık son günü en yakın gerçek ilanı gösterir. Kurgu "başarı hikayesi" alıntısı yerine Program Takvimi çağrısı geldi. Her karttaki sabit "Popüler" etiketi kaldırıldı. "Kariyer Alanınızı Seçin" kartlarına simge eklendi.
- Kullanılmayan `templates/footer.html` silindi. Testler: 90.

## Asistan sekmesi ve yeni sol menü (yeni)
- **Asistan sekmesi:** her sayfada sağ kenarda (`templates/_asistan_widget.html`). Tıklayınca sohbet paneli açılır; Esc ya da X ile kapanır. Konuşma ve panelin açık olması sayfa değişince korunur (sekme kapanana kadar). Hazır sorular: yaklaşan burslar, yazılım stajı, bu hafta bitenler, bana uygun ilanlar. Ortak mantık `static/asistan.js`; `/asistan` sayfası da aynı kodu kullanır.
- **Asistan daha iyi anlıyor:** "bu hafta" 7 günlük pencere; "hukuk bursu" gibi sorgularda kategori + kelime birlikte daraltılır; eşleşme yoksa bunu söyleyip genel sonuç verir.
- **Sol menü:** Ana Sayfa / Tüm Fırsatlar en üstte; ardından Fırsat türleri, Planla, Kaynaklar, Hesabım. Etkin sayfada solda renkli çizgi. Masaüstünde « düğmesiyle yalnızca simgelere daralır (tercih saklanır), mobilde çekmece.
- **Logo:** `static/akpus-logo.png` (saydam boşluğu kırpılmış) ve `static/akpus-ikon.png` (yalnızca pusula; daraltılmış menü, footer, favicon). Orijinal `akpus.png` duruyor.
- Testler: 93.

## Fotoğraflı ilanlar (yeni)
- **Otomatik kapak:** her ilan ve etkinlik kartının üstünde türüne göre renk + simge (Staj mavi, Burs yeşil, Yarışma turuncu, Proje mor, Eğitim camgöbeği, Etkinlik pembe). Kurallar `app/services/kapak.py`. İlan sayfasının başlığı da aynı renge bürünür.
- **Kurum rozeti:** programa bağlı ilanlarda kurumun kısa adı (`programs.json` → `kisaltma`). Gerçek logo için `static/logolar/<program-slug>.png` (svg/webp/jpg da olur) koyun; varsa rozetin yerine logo çıkar. Logoları kurumun resmî sitesinden alın.
- **İsteğe bağlı görsel:** yönetici ilan sayfasındaki "Kapak görseli" kutusundan yükler/değiştirir/kaldırır; öğrenciler ilan gönderirken ekleyebilir (onayda ilana geçer, redde silinir). Görseller Pillow ile doğrulanır, 1200×630'a kırpılır, EXIF silinerek JPEG olarak yeniden kaydedilir; `AkademikPusula-Veri/gorseller/` altında durur, `/gorsel/<ad>` ile sunulur. Yalnızca kullanım hakkı olan görselleri yükleyin.
- Yeni bağımlılık: `Pillow` (`pip install -r requirements.txt`). Veritabanı açılışta kendiliğinden güncellenir.
- Testler: 98.

## Öğrenci Toplulukları (yeni)
- `/topluluklar`: kampüs paylaşım akışı (etkinlik, proje/takım çağrısı, duyuru) + topluluk listesi (ad, üniversite, alan filtresi).
- **Kurma:** giriş yapan öğrenci `/topluluk/kur` ile kurar ve yöneticisi olur; site yöneticisi `/yonetim`'den onaylayana kadar yalnızca kurana görünür. Onay/redde kurucuya e-posta gider. Kişi başı en çok 2 bekleyen topluluk.
- **Topluluk sayfası:** katıl/ayrıl, üyeler, yöneticiler paylaşım yapar (tarih, yer, bağlantı, afiş) ve üyeleri yönetici yapabilir; topluluk yöneticisiz kalamaz.
- **Paylaşım sayfası:** herkes yorum yazar (saatte 5), "Katılacağım / İlgileniyorum / Faydalı"; 3 farklı şikayette içerik gizlenir, karar `/yonetim` "Kampüs şikayetleri"nde.
- **Yalnızca kendi bölümünde görünür:** topluluk içerikleri ana sayfada, Etkinlikler'de ya da ilan listelerinde çıkmaz.
- **Örnek veri:** `data/demo_topluluklar.json` (5 topluluk, 6 paylaşım, yorumlar). `SEED_DEMO=1` iken topluluk tablosu boşsa yüklenir, "Örnek" etiketiyle görünür; örnek kişiler giriş yapamaz. `python scripts/ilan_ekle.py --demo-sil` demo ilanlarla birlikte bunları da siler.
- Testler: 107.

## Yapay zekâ asistanı (Google Gemini) (yeni)
**Kurulum:** https://aistudio.google.com/apikey adresinden ücretsiz API anahtarı alın, `.env` içine `GEMINI_API_KEY=...` yazın, uygulamayı yeniden başlatın. Anahtar yoksa asistan eskisi gibi kural tabanlı çalışır.
- **Nasıl çalışır:** soru + son 6 mesaj, soruyla ilgili en fazla 12 aktif ilan, Program Takvimi ve site bilgisi (sayfalar, SSS, rehber başlıkları) ile birlikte Gemini'ye gider. Gemini JSON döner; yalnızca bağlamda verilen ilan id'leri bağlantıya dönüşür, uydurma ilan çıkamaz. Kod: `app/services/ai_asistan.py`.
- **Yedek:** anahtar yoksa, Gemini hata verirse ya da günlük sınır dolarsa kural tabanlı asistan cevap verir.
- **Sınırlar:** kişi (ya da IP) başına `ASISTAN_KISI_GUNLUK` (30), site geneli `ASISTAN_TOPLAM_GUNLUK` (800) yanıt/gün. Ücretsiz kota modele göre değişir; güncel sınırı AI Studio'da görüp buna göre ayarlayın.
- **Gizlilik:** ücretsiz kotada Google istem/yanıtları ürün geliştirmek için kullanabilir. Bu yüzden ad, e-posta, not ortalaması gönderilmez; mesajdaki e-posta/telefon/TC/IBAN kalıpları gönderilmeden silinir; panelde ve KVKK metninde kullanıcı uyarılır. Daha sıkı gizlilik için ücretli kotaya geçilebilir (ücretli kotada veriler ürün geliştirmede kullanılmaz).
- **Model:** `GEMINI_MODEL` (varsayılan `gemini-3.5-flash-lite`; bulunamazsa ya da yavaşsa gemini-3.8-flash ve gemini-3.5-flash denenir). Önizleme ("preview") modelleri yayında kullanmayın.
- Anahtar yalnızca sunucuda durur; tarayıcıya hiç gönderilmez.
- Testler: 113.

## Bölüm filtresi (yeni)
- Staj sayfasındaki bölüm kutusu artık aranabilir: yazdıkça 16 gruptaki 250 bölüm süzülür (Türkçe harf duyarsız), oklar/Enter/Esc ile kullanılır; listede olmayan bir kelime yazıp Enter'a basınca o kelimeyle aranır. Kod: `templates/_bolum_sec.html`, `static/bolum_sec.js`.
- Liste `data/bolumler.json` içinde (grup + bölüm + anahtar kelimeler). Yeni bölüm eklemek için ilgili gruba bir satır ekleyin.
- Eşleşme (`app/services/bolumler.py`): ilan metninde bölümün anahtar kelimesi geçerse, ilan "Tüm Bölümler" diyorsa ya da etiketinde bölümün grubu geçiyorsa (örn. "Mühendislik") ilan gösterilir. Eski bağlantılar (`/stajlar?bolum=bilgisayar`) çalışmaya devam eder.
- Testler: 116.


## Kalıcı veri klasörü (hesaplar ve ayarlar kaybolmaz)

Veritabanı, yüklenen dosyalar ve `.env` proje klasörünün **dışında** durur:

- Windows: `C:\Users\<kullanıcı adınız>\AkademikPusula-Veri\`
- macOS / Linux: `~/AkademikPusula-Veri/`

Projeyi yeni bir zip ile değiştirdiğinizde bu klasöre dokunulmaz; hesaplarınız, ilanlarınız ve ayarlarınız kalır.
İlk çalıştırmada eski `instance/firsat_pusulasi.db` ve proje klasöründeki `.env` buraya bir kereye mahsus kopyalanır
(var olan dosyaların üzerine yazılmaz). Ayarları değiştirmek için bu klasördeki `.env`'yi düzenleyin. Başka bir yer
isterseniz `AP_VERI_DIR` ortam değişkenini ayarlayın. Yedek almak için bu klasörü kopyalamanız yeterlidir.

## Son düzeltmeler (yönetim, koyu tema, asistan)
- **İlan düzenleme (yönetici):** `/yonetim/ilanlar` — arama, durum sekmeleri (aktif, geçmiş, doğrulanmamış, örnek, kaldırılan), her ilan için Düzenle / Kaldır / Geri al. İlan detayında yöneticiye "İlanı düzenle" düğmesi çıkar. Aynı başlık+tarih çakışması engellenir.
- **.env:** `config.py` kendi `.env` okuyucusuna sahip (python-dotenv gerekmez). Sunucu açılışında `[Akademik Pusula] .env: ...` satırı hangi dosyaların okunduğunu yazar.
- **Koyu tema:** kart/sayfa zemini ayrıştı, düğme ve "Son Gün" rozeti kontrastları düzeltildi (`python scripts/tema_css.py` ile yeniden üretilir).
- **Asistan:** model bulunamazsa (404) yedek modele düşer; yapay zekâ cevap vermediğinde sohbet kutusu bunu belirtir; "CV nasıl hazırlanır?" gibi site sorularına SSS/rehber bağlantısıyla cevap verir.

## Üniversite seçimi, topluluk filtresi, yapay zekâlı öneriler
- **Üniversite listesi:** `data/universiteler.json` (~210 devlet/vakıf/KKTC üniversitesi). Kayıt, profil ve topluluk kurma formlarında yazarken öneri çıkar; listedeki adla eşleşirse yazım düzeltilir ("trakya universitesi" -> "Trakya Üniversitesi"). Listede yoksa serbest metin kabul edilir.
- **Topluluklar:** giriş yapmış ve üniversitesi olan kullanıcı `/topluluklar` sayfasını kendi üniversitesinin topluluklarıyla görür; "Tüm üniversiteleri gör" bağlantısı vardır.
- **Sana uygun ilanlar:** Gemini, bölüm + sınıfa göre en fazla 8 ilan seçer ve her biri için kısa gerekçe yazar. Ad, e-posta, üniversite ve not ortalaması Gemini'ye gönderilmez; not şartını tutmayan ilanlar önceden elenir. Listede olmayan id'ler atılır. Sonuç 6 saat önbelleğe alınır (kota harcanmaz). Gemini yoksa/hata verirse eski bölüm eşleştirmesi gösterilir ve sayfada belirtilir.
- **Geçmiş ilanlar:** süresi dolan ilanda artık "Kritik" yerine "Süresi doldu" yazar (tarih UTC yerine yerel saatle okunuyor).

## Groq ve genel sohbet
- **Asistan artık genel sorulara da cevap verir** (ders, kod, kariyer, genel bilgi). İlan/burs/tarih söylerken yine yalnızca sitedeki ilanlardan konuşur; listede olmayan ilan numaraları atılır.
- **Sağlayıcılar:** `.env` içinde `GROQ_API_KEY` ve/veya `GEMINI_API_KEY`. Varsayılan sıra `ASISTAN_SIRA=groq,gemini`; biri hata verirse ya da modeli kaldırılmışsa sıradakine, hepsi başarısızsa kural tabanlı asistana düşülür. "Sana uygun ilanlar" da aynı zinciri kullanır.
- Groq anahtarı: console.groq.com -> API Keys. Kontrol için `python scripts/asistan_test.py`.
- KVKK sayfasında yapay zekâ bölümü, asistan açıkken kullanılan servislerin adıyla otomatik görünür.

## Web scraping (veri toplama)

`data/sources.json` içindeki kaynaklar `python scripts/topla.py` (ya da günlük `python scripts/gunluk.py`) ile taranır.
Bulunanlar **otomatik yayınlanmaz**; `/yonetim/veri` kuyruğuna "aday" olarak düşer, yönetici onaylar.

Kaynak örneği (HTML duyuru sayfası):

    {"name": "TÜBİTAK Duyurular", "type": "html", "url": "https://tubitak.gov.tr/tr/duyuru",
     "link_contains": "/tr/duyuru/", "kategori": "Burs & Devlet Desteği", "max": 15,
     "haric": ["sonuç", "belli oldu"], "etiketler": "TÜBİTAK, Destek"}

RSS kaynağında `type` yazılmaz, `url` RSS adresidir. `haric`: başlığında bu sözcükler geçen duyurular atlanır.
Toplayıcı robots.txt'e uyar, istekler arasında 1 sn bekler, son başvuru tarihi bulamadığı duyuruyu almaz.
Yeni kaynak eklerken önce `python scripts/topla.py` çıktısındaki "atlandı" satırlarına bakın.

## Üniversite etkinlikleri (toplayıcı)

Her üniversitenin sitesi farklı olduğu için kaynaklar tek tek eklenir: `data/universite_kaynaklari.json`

    [{"universite": "Trakya Üniversitesi", "url": "https://.../etkinlikler", "link_contains": "/etkinlik", "max": 15}]

Eklemeden önce denemek için: `py scripts/uni_kaynak_test.py "<liste adresi>" "<link parçası>"` (hiçbir şey kaydetmez;
bulunan etkinlikleri, atlananları ve nedenlerini gösterir, sonuç iyiyse eklenecek satırı yazar).
`py scripts/topla.py` (ya da `gunluk.py`) bu dosyayı da tarar. Bulunanlar `/yonetim/veri` kuyruğuna
"Üniversite etkinliği adayı" olarak düşer; onaylanınca Etkinlikler sayfasında, yer olarak üniversite adıyla görünür.
Etkinlik günü güvenle bulunamayan ya da geçmiş duyurular alınmaz.
