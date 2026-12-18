# Akademik Pusula — Yol Haritası

> Hedef kitle: tüm fakülte ve bölümlerden üniversite öğrencileri.
> Amaç: staj, burs, yarışma ve etkinlikleri tek yerde toplayıp kişiye göre sıralamak, başvuruyu takip ettirmek.
> Ayrıntılı mimari ve diyagramlar: Claude'daki "Akademik Pusula — Mimari ve Yol Haritası" belgesi.

Her faz bir **kapıyla** biter; kapı geçilmeden sonraki faza girilmez. Süreler 2–3 kişilik ekip için yaklaşık tahmindir.

## Faz 0 · Temizlik — yapıldı ✅
- [x] Tek şema, tablo silmeyen veri yükleme
- [x] TC kimlik ve telefon kaldırıldı, parola hash'li
- [x] `SECRET_KEY` ve debug `.env`'e taşındı, CSRF eklendi
- [x] Flask paket yapısı (`app/`, blueprint, repository), eski dosyalar `legacy/`
- [x] Demo veri `is_demo` ile işaretli, sitede uyarı gösteriliyor
- [x] Süresi dolanlar gizleniyor; **Geçmiş** arşivi sayfası
- [x] Test altyapısı

Kapı 1: TC kaldırıldı, tek şema ✅

## Faz 1 · Sağlam MVP (~3 hafta)
- [ ] **Veritabanı: Supabase PostgreSQL** (HESAP/ANAHTAR GEREKİYOR) (`schema_postgres.sql` hazır, bağlantı yazılacak)
- [x] **Başvuru takibi**: ilgileniyorum / hazırlanıyorum / başvurdum / sonuç bekliyor / kabul / red + not + hatırlatma
- [x] Kaydedilenlerin hesaba bağlanması (localStorage yerine)
- [x] Giriş denemelerine hız sınırı + parola sıfırlama (kod hazır; gerçek e-posta için SMTP ayarı gerekir)
- [ ] Gerçek ilanlarla demo verinin değiştirilmesi (araç hazır: `scripts/ilan_ekle.py`; ilanların elle doğrulanması ekibe ait)

Kapı 2: demo kayıt yok, her ilanda resmi link, süresi dolanlar aktif listede görünmüyor

## Faz 2 · Veri toplama ve güven (4–6 hafta)
- [x] RSS/Atom toplayıcı + tekilleştirme (`scripts/topla.py`, kaynaklar `data/sources.json`). Açık: gerçek kaynak adreslerinin girilmesi
- [x] **Veri hattı**: program kataloğu (`data/programs.json`) + sayfa nöbetçisi + açılma ayı hatırlatması + ölü link / eski ilan kontrolü + yönetici veri masası (`/yonetim/veri`) + günlük betik (`scripts/gunluk.py`). Bkz. `VERI_REHBERI.md`
- [x] **Program Takvimi** (`/programlar`) ve "Açılınca haber ver" e-posta takibi
- [ ] Kataloğu 17'den 100+ programa büyütmek; `sources.json`'a 10+ kariyer merkezi / vakıf kaynağı eklemek (ekip işi)
- [ ] `gunluk.py`'yi sunucuda zamanlamak (yayına çıkınca)
- [x] **Güvenilirlik rozeti**: Resmi kaynak doğrulandı / Topluluk onaylı / Doğrulanmadı (kaynak linki + `verified_at`'e dayalı)
- [x] Topluluk ilan gönderim formu + yönetici onayı (`/ilan-gonder`, `/yonetim`)

Kapı 3: her ilanda link, en az bir kaynaktan otomatik toplama

## Faz 3 · Kişiselleştirme (3–4 hafta)
- [x] **Uygunluk eşleştirme**: bölüm ve not ortalaması (/sana-uygun, ilan sayfasında "Sana uygun mu?"). Sınıf/bölüm şartları ilanlarda yapılandırılmış değil, açık
- [x] **Profilde belgeler**: yükleme, sahibine özel indirme, isteğe bağlı şifreleme (DOC_KEY), KVKK metni (/kvkk). Açık: Supabase Storage + yedekleme, KVKK metninin hukuken gözden geçirilmesi
- [~] **Başvuru asistanı**: eksik belge kontrol listesi yapıldı; CV/motivasyon mektubu taslağı yazımı yok (yapay zekâ servisi gerekir)
- [x] E-posta bülteni (izinli, tek tıkla çıkış; `scripts/bulten.py`). Açık: Telegram botu

Kapı 4: belgeler korumalı, abonelikten tek tıkla çıkış

## Faz 4 · Topluluk ve büyüme
- [x] **Topluluk yorumları** (şikayet ve moderasyon ile)
- [ ] **Takım arkadaşı bulma** (TEKNOFEST ve hackathon ilanlarında; telefon yerine uygulama içi mesaj)
- [~] **Chatbot**: kural tabanlı asistan yapıldı (/asistan, yalnızca veritabanımızdaki ilanlar); sorular sorup profil çıkaran yapay zekâ sürümü açık
- [ ] Tam metin arama, mobil (PWA), kullanım ölçümü

## Güncelleme
Tamamlandı: detay sayfaları, rehber/blog/SSS sayfaları, Profilim ve belge yükleme, GG.AA.YYYY tarih biçimi.
Faz 1'de tamamlandı: başvuru takibi (/basvurularim), hesaba bağlı kaydedilenler, giriş hız sınırı.
Faz 1'de açık: Supabase bağlantısı (hesap/anahtar gerekir), parola sıfırlama (e-posta gerekir), gerçek ilan verisi.

Faz 2'de tamamlandı: güvenilirlik rozeti, topluluk gönderimi + yönetici onayı, RSS toplayıcı. Açık: gerçek kaynak listesi ve demo verinin kaldırılması.

- [x] Üst menülü profesyonel düzen, emojisiz simge seti (koyu tema kaldırıldı)
