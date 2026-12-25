
---

## 📋 Final Rapor Özeti (Son Teslim — 25 Aralık 2026)

> Bu bölüm, Hafta-5 geri bildirimindeki "Son teslim" yol haritasına verdiğimiz yanıtın özetidir. Tam rapor: `docs/FINAL_RAPOR.docx`. Tüm sayılar `olcum_sonuclari/` klasöründeki dosyalardan ve `py scripts/teslim_kontrol.py` çıktısından alınmıştır; komutlar çalıştırılarak yeniden üretilebilir.

### 1. Ne yaptık, ne yapamadık (özet tablo)

| Hedef | Sonuç | Durum |
|---|---|---|
| Git'e tüm dosyalar, `.gitignore`, `.env.example`, temiz klon testi | Yüklendi; `.env`, `legacy/`, `*.db` depoda yok | ✅ |
| Eski veritabanı / `legacy` temizliği | Depodan kaldırıldı | ✅ |
| Asistan için 30 soruluk test | Kural tabanlı ve Gemini ölçüldü; Groq kodda hazır, bu teslimde **kapalı ve ölçülmedi** | ✅ / ⚪ |
| "Sana uygun" ölçümü (8 profil) | Eski eşleştirme ve Gemini ölçüldü (aşağıda) | ✅ |
| Belge yüklemede şifreleme | Zorunlu (`DOC_KEY` yoksa yükleme kapalı) | ✅ |
| ≥ 30 gerçek ilan, `SEED_DEMO=0` | **31 gerçek ilan** (24 aktif + 7 süresi dolmuş arşiv) | ✅ |
| ≥ 3 üniversite kaynağı (Trakya dahil) | **5 üniversite** (Trakya, İTÜ, ODTÜ, Hacettepe, Ege) | ✅ |
| ≥ 10 kaynak | **3 ilan kaynağı** (TÜBİTAK, TEKNOFEST, Youthall) + 5 üniversite | ❌ kısmen |
| 7 günlük günlük toplama tablosu | **1 gün** toplandı; kalan günler Ocak 2027'de sürecek | ❌ kısmen |

### 2. Ölçümler (2026-12-25)

**Asistan — 30 soru**

| Yöntem | İlan kesinliği | Anma@6 | Site soruları doğru | Cevapsızda ilan uydurmama | "Bilmiyorum" diyen | Uydurma ilan | Yanlış tarih | Ort. süre |
|---|---|---|---|---|---|---|---|---|
| Kural tabanlı | 0,71 | 0,83 | 1/8 | 0/6 | 2/6 | 0 | 0 | — |
| Gemini (`gemini-3.5-flash-lite`) | **0,84** | 0,63 | **3/8** | **6/6** | **6/6** | 0 | 0 | 2,99 sn |
| Groq | ölçülmedi (bilerek) | | | | | | | |

Yorum: Gemini, ilanları daha isabetli seçiyor ve cevabı olmayan sorularda uydurma yapmak yerine "bilmiyorum" diyor (6/6). Kural tabanlı yöntem ise daha fazla ilanı hatırlıyor (Anma@6) ama cevapsız sorularda hiç "bilmiyorum" diyemiyor. İki yöntemde de uydurma ilan ve yanlış tarih görülmedi.

**"Sana uygun ilanlar" — 8 profil, 24 aktif gerçek ilan**

| Yöntem | Kesinlik@5 | Anma@8 | Boş dönen profil | Hata |
|---|---|---|---|---|
| Eski bölüm eşleştirmesi | 0,70 | 0,20 | 2/8 | 0 |
| Gemini | 0,63 | 0,42 | 0/8 boş | 2 profilde HTTP 503 ("model yoğun") |
| Groq | ölçülmedi | | | |

Yorum: Gemini bu ölçümde kesinlikte (0,63 < 0,70) eski eşleştirmeyi geçemedi; fakat uygun ilanların çok daha büyük kısmını buldu (Anma@8 0,42 > 0,20) ve eski yöntemin boş döndüğü profillere öneri üretebildi. İki profilde sonuç, Gemini servisinin geçici yoğunluk hatası (503) yüzünden alınamadı; bu bir model hatası değil, dış servis kesintisidir. Referans etiketleri (`data/olcum/isaretler.json`) yapay zekâ yardımıyla hazırlanmış taslaktır; ekip tarafından gözden geçirilmelidir ⚠️ *(teslimden önce kontrol edip bu cümleyi güncelleyin)*. Toplama hattından gelen ilanlar etiketlenmediği için "uygun değil" sayılmıştır; bu da kesinliği olduğundan düşük gösterebilir.

**Gizlilik maskeleme:** 21 farklı yazım biçimi denendi, **0 sızıntı**.

### 3. Veri ve toplama

- **Gerçek ilan:** 31 kayıt — 24 aktif, 7 süresi dolmuş (arşiv). Aktif ilanların her biri ekip tarafından resmî/ilk kaynaktan kontrol edilmiştir. Demo veri kapalıdır (`SEED_DEMO=0`).
- **Toplama hattı:** RSS/HTML/etkinlik toplayıcıları → `veri_kuyrugu` → yönetici onayı. Otomatik yayın yoktur; her aday insan onayından geçer.
- **Bir günlük toplama (25.12.2026):** 25 aday, 7 yayınlanan, 18 yok sayılan. Yok sayılanların tamamında red nedeni "Yanlış tarih" olarak kayıtlıdır; bu, red nedeni seçicisinin varsayılan değeridir ve gerçek nedenin her zaman tarih olduğunu göstermez. Sonraki günlerde neden bilinçli seçilecektir.
- **Çalışmayan kaynaklar ve nedenleri:** YTB, Ulusal Ajans, Vehbi Koç Vakfı, Erasmus+ Gençlik (404), Bereket Vakfı (410), İŞKUR (sertifika zinciri güvenilmeyen kök — SSL doğrulaması kapatılmadı), Sabancı Vakfı (TLS el sıkışma hatası), TEV ve Türkiye Bursları (sayfada tarihli ilan çıkmadı).
- **Neden 30'un altında aktif ilan?** Aralık sonu, ilan arayışı için düşük sezondur: burs dönemlerinin çoğu Ekim–Kasım'da kapanır, şirket staj ve Erasmus başvuruları Ocak–Mart'ta açılır. Toplama bu dönemde yeniden çalıştırılacaktır.

### 4. Sınırlılıklar (dürüst liste)

1. Hedeflenen 10 kaynağa ve 7 günlük toplamaya ulaşılamadı (3 kaynak, 1 gün).
2. Aktif ilan sayısı 24'te kaldı; 31'e arşivle ulaşıldı.
3. Pilot kullanıcı testi yapılmadı.
4. Groq ölçülmedi; "Groq ile karşılaştırma" bu teslimde yoktur.
5. "Sana uygun" ölçümünde 2 Gemini çağrısı servis yoğunluğu nedeniyle sonuçsuz kaldı; ölçüm tekrar edildiğinde rakamlar değişebilir (model çıktısı her çalıştırmada aynı olmaz).
6. Asistan ölçümü tekrarlanabilirlik için örnek ilanlarla, "sana uygun" ölçümü gerçek ilanlarla yapıldı.
7. Referans etiketleri küçük bir profil kümesine (8) dayanır; sonuçlar istatistiksel genelleme değil, yön göstericidir.

### 5. Gizlilik ve KVKK notu

- Yüklenen belgeler Fernet ile şifrelenir; anahtar (`DOC_KEY`) yoksa yükleme kapalıdır.
- Yapay zekâya giden metinlerde ad, e-posta, telefon gibi kişisel veriler önce maskelenir (21 örnekte 0 sızıntı).
- Ücretsiz API katmanlarında gönderilen içeriğin sağlayıcı tarafından hizmet geliştirme amacıyla işlenebileceği bildirilmektedir; bu nedenle kişisel veri hiçbir koşulda modele gönderilmez ⚠️ *(sağlayıcının güncel koşullarını teslimden önce doğrulayın)*.

### 6. Yapay zekâ araç kullanımı beyanı

- **Üründe:** Gemini (`gemini-3.5-flash-lite`, 25.12.2026'da ölçüldü) asistan ve "sana uygun" önerilerinde kullanılır; Groq kodda desteklenir ama bu teslimde kapalıdır.
- **Geliştirme sürecinde:** Kod, test, belge taslakları ve ölçüm betikleri Claude (Anthropic) ile yardımlı hazırlanmıştır; ilan kayıtları ve ölçüm sonuçları ekip tarafından kontrol edilmiştir.

### 7. Literatürle karşılaştırma

> ✍️ *Ekip tarafından yazılacak:* Kumar vd. (2022) ve Seveso vd. (2021) çalışmaları okunduktan sonra, sistemimizin yaklaşımı (kural + LLM tabanlı öneri, insan onaylı toplama) ile bu çalışmaların yöntemleri karşılaştırılacak. Kumar vd.'nin yöntemi bizim yöntemimiz olarak sunulmayacaktır.

### 8. Görev dağılımı

> ✍️ *Ekip tarafından doldurulacak:* Göknil Övünbay — … · Kerem Okçu — … (her öğrenci kendi GitHub hesabından commit atar.)
