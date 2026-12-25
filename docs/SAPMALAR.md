# Öneri raporundan sapmalar ve gerekçeleri

| Konu | Öneri raporunda | Teslimde | Gerekçe |
|---|---|---|---|
| Proje adı | Fırsat Pusulası | **Akademik Pusula** | Hedef kitle üniversite öğrencileri olunca "akademik" adı kitleyi daha doğru anlattı; "Fırsat Pusulası" ilk sürümlerin adıydı (veritabanı dosyası adında kaldı). |
| Hedef kitle | Lise, ön lisans ve lisans öğrencileri | Üniversite öğrencileri | Staj, burs ve Erasmus gibi fırsatların çoğu üniversite öğrencisine yönelik; lise düzeyi için veri ve doğrulama kapasitemiz yok. Kapsamı daraltmak ölçüm ve veri kalitesini artırdı. |
| Kütüphaneler | BeautifulSoup + Requests | Python standart kütüphanesi (`urllib`, `html.parser`, `xml.etree`) | Toplayıcı yalnızca bağlantı ve başlık/metin ayıklıyor; bunun için ek bağımlılık gerekmedi. Kurulumu sadeleştirdi (üç paket). Karmaşık sayfalar için BeautifulSoup eklenebilir (gelecek çalışma). |
| Eşleştirme | Yüzde tabanlı uyum skoru | Bölüm eşleştirmesi (`matcher.py`) + LLM ile seçim ve gerekçe ("Sana uygun ilanlar") | Yüzde skoru için elimizde geçerli bir ağırlık/etiket verisi yoktu; uydurma bir yüzde yanıltıcı olurdu. LLM'in yalnızca doğrulanmış ilan numaraları arasından gerekçeli seçim yapması daha açıklanabilir. Bu tercihin doğruluğu `scripts/olcum_uygun.py` ile ölçülür. |
| Kapsam | Toplama + listeleme + eşleştirme | Ek olarak: topluluklar, yorumlar, belge yükleme, bülten, koyu tema, kapak görselleri, Program Takvimi | Bu eklemeler hocanın uyarısı doğrultusunda **durduruldu**; kalan süre veri, ölçüm ve belgelemeye ayrıldı. Belge yükleme yalnızca şifreleme anahtarı tanımlıysa açıktır. |
| Veritabanı | SQLite (Supabase geçişi ileride) | SQLite | `schema_postgres.sql` hazır ama bağlı değil; ders kapsamında gelecek çalışma. |
| Veri | Otomatik toplanan gerçek ilanlar | Elle doğrulanmış gerçek ilanlar + toplayıcı adayları | Otomatik toplama onay kuyruğundan geçer (yanlış tarihle ilan yayınlamamak için). Sayılar ve oranlar `olcum_sonuclari/TOPLAMA.md` içinde. |
| LLM sağlayıcıları | Groq → Gemini zinciri | Yalnızca Gemini kullanıldı ve ölçüldü; Groq desteği kodda hazır, kapalı | Groq anahtarı bu teslimde kullanılmadı; Groq ölçülmediği için tablolarda "ölçülmedi" yazıldı. Ücretsiz Gemini kotası (günlük/dakikalık sınır, zaman zaman 503) ölçüm süresini uzattı. |
