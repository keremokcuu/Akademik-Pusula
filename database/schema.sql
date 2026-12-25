-- Akademik Pusula şeması (SQLite). Tek kaynak: eski add_data.py / database.py çakışması bu dosyayla bitti.
-- Sütun SIRASI şablonlar (opp[0]..opp[6]) için sabittir: id, title, kategori, deadline, status, tags, description.
-- Yeni sütunlar yalnızca sona eklenir.

CREATE TABLE IF NOT EXISTS opportunities (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    kategori    TEXT NOT NULL DEFAULT '',
    deadline    TEXT NOT NULL,                 -- YYYY-MM-DD
    status      TEXT NOT NULL DEFAULT 'Açık',
    tags        TEXT NOT NULL DEFAULT '',      -- virgülle ayrılmış (Faz 3'te tags tablosuna taşınır)
    description TEXT NOT NULL DEFAULT '',
    link        TEXT NOT NULL DEFAULT '',      -- resmi başvuru sayfası
    source_url  TEXT NOT NULL DEFAULT '',      -- ilanın alındığı sayfa
    verified_at TEXT,                          -- en son ne zaman doğrulandı
    is_demo     INTEGER NOT NULL DEFAULT 0,    -- 1 = örnek veri, gerçek ilan değil
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    min_gpa     REAL,                          -- ilanın istediği en düşük not ortalaması (4'lük), yoksa NULL
    kaynak_turu TEXT NOT NULL DEFAULT '',      -- '' | resmi (resmi kaynaktan toplandı) | topluluk (gönderildi, yönetici onayladı)
    UNIQUE (title, deadline)
);

CREATE TABLE IF NOT EXISTS events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    category    TEXT NOT NULL DEFAULT '',
    date        TEXT NOT NULL,                 -- YYYY-MM-DD
    location    TEXT NOT NULL DEFAULT '',
    tags        TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    link        TEXT NOT NULL DEFAULT '',
    is_demo     INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (title, date)
);

-- TC kimlik ve telefon KVKK gereği kaldırıldı; not ortalaması isteğe bağlı.
CREATE TABLE IF NOT EXISTS users (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    ad_soyad   TEXT NOT NULL,
    email      TEXT NOT NULL UNIQUE,
    sifre      TEXT NOT NULL,                  -- parola HASH'i, düz metin değil
    universite TEXT NOT NULL DEFAULT '',
    bolum      TEXT NOT NULL DEFAULT '',
    sinif      TEXT NOT NULL DEFAULT '',
    gpa        REAL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    bulten     INTEGER NOT NULL DEFAULT 0      -- 1 = e-posta bülteni için izin verdi (varsayılan kapalı)
);

CREATE INDEX IF NOT EXISTS idx_opportunities_deadline ON opportunities (deadline);
CREATE INDEX IF NOT EXISTS idx_events_date ON events (date);

-- Profil belgeleri (CV, öğrenci belgesi, transkript, sertifika). Dosyaların kendisi diskte, burada yalnızca kayıtları var.
CREATE TABLE IF NOT EXISTS user_documents (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    tur         TEXT NOT NULL,                 -- cv | ogrenci_belgesi | transkript | sertifika | diger
    orijinal_ad TEXT NOT NULL,                 -- kullanıcının gördüğü dosya adı
    dosya_adi   TEXT NOT NULL UNIQUE,          -- diskteki rastgele ad
    boyut       INTEGER NOT NULL,
    yuklenme    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_user_documents_user ON user_documents (user_id);

-- Faz 1: başvuru takibi ve kaydedilenler (hesaba bağlı)
CREATE TABLE IF NOT EXISTS applications (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    opp_id      INTEGER NOT NULL REFERENCES opportunities (id) ON DELETE CASCADE,
    durum       TEXT NOT NULL DEFAULT 'ilgileniyorum',  -- ilgileniyorum|hazirlaniyorum|basvurdum|sonuc_bekliyor|kabul|red
    notu        TEXT NOT NULL DEFAULT '',
    hatirlatma  TEXT NOT NULL DEFAULT '',               -- YYYY-MM-DD veya boş
    guncelleme  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, opp_id)
);
CREATE TABLE IF NOT EXISTS saved_opportunities (
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    opp_id  INTEGER NOT NULL REFERENCES opportunities (id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, opp_id)
);

-- Faz 2: topluluk ilan gönderimleri (yönetici onayı bekler)
CREATE TABLE IF NOT EXISTS submissions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    title       TEXT NOT NULL,
    kategori    TEXT NOT NULL,
    deadline    TEXT NOT NULL,
    link        TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    tags        TEXT NOT NULL DEFAULT '',
    min_gpa     REAL,
    durum       TEXT NOT NULL DEFAULT 'bekliyor',   -- bekliyor | onaylandi | reddedildi
    red_nedeni  TEXT NOT NULL DEFAULT '',
    opp_id      INTEGER REFERENCES opportunities (id) ON DELETE SET NULL,
    olusturma   TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_submissions_durum ON submissions (durum);

-- Faz 1/3: parola sıfırlama, bülten tercihi, not ortalaması şartı
CREATE TABLE IF NOT EXISTS password_resets (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,          -- token'ın SHA-256'sı; düz token yalnızca e-postadaki linkte
    expires_at TEXT NOT NULL                  -- ISO zaman, UTC
);

-- Faz 4: topluluk yorumları (şikayet + moderasyon)
CREATE TABLE IF NOT EXISTS comments (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    opp_id    INTEGER NOT NULL REFERENCES opportunities (id) ON DELETE CASCADE,
    user_id   INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    body      TEXT NOT NULL,
    gizli     INTEGER NOT NULL DEFAULT 0,          -- 1 = yayından kaldırıldı (şikayet eşiği veya yönetici)
    olusturma TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_comments_opp ON comments (opp_id);
CREATE TABLE IF NOT EXISTS comment_reports (
    comment_id INTEGER NOT NULL REFERENCES comments (id) ON DELETE CASCADE,
    user_id    INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    PRIMARY KEY (comment_id, user_id)               -- aynı kişi bir yorumu bir kez şikayet edebilir
);

-- Veri hattı: tekrar eden programlar kataloğu, "açılınca haber ver" takibi ve yönetici inceleme kuyruğu.
-- Büyük programların çoğu (TÜBİTAK, KYK, TEKNOFEST ...) her yıl aynı aylarda açılır. Katalog bu programları ve
-- resmî sayfalarını tutar; nöbetçi (scripts/gunluk.py) sayfalar değişince yöneticiyi uyarır.
CREATE TABLE IF NOT EXISTS programs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    slug        TEXT NOT NULL UNIQUE,              -- data/programs.json'daki kalıcı anahtar
    ad          TEXT NOT NULL,
    kurum       TEXT NOT NULL DEFAULT '',
    kategori    TEXT NOT NULL DEFAULT '',          -- ilan yayınlanırken kullanılır (örn. "Burs & Devlet Desteği")
    resmi_url   TEXT NOT NULL DEFAULT '',          -- öğrencinin gideceği resmî sayfa
    izle_url    TEXT NOT NULL DEFAULT '',          -- nöbetçinin kontrol ettiği sayfa (boşsa izlenmez)
    aylar       TEXT NOT NULL DEFAULT '',          -- genelde açık olduğu aylar, virgülle: "10,11"
    tahmini     INTEGER NOT NULL DEFAULT 0,        -- 1 = aylar resmî takvimden değil, tahmin
    etiketler   TEXT NOT NULL DEFAULT '',
    aciklama    TEXT NOT NULL DEFAULT '',
    sayfa_hash  TEXT NOT NULL DEFAULT '',          -- izlenen sayfanın son içerik özeti
    son_kontrol TEXT,
    son_degisim TEXT,
    hata_sayisi INTEGER NOT NULL DEFAULT 0         -- art arda erişilemeyen kontrol sayısı
);

CREATE TABLE IF NOT EXISTS program_takip (
    user_id    INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    program_id INTEGER NOT NULL REFERENCES programs (id) ON DELETE CASCADE,
    olusturma  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, program_id)
);

CREATE TABLE IF NOT EXISTS veri_kuyrugu (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    tur        TEXT NOT NULL,     -- aday | degisti | beklenen | erisilemiyor | olu_link | eski
    anahtar    TEXT NOT NULL UNIQUE,  -- aynı uyarının tekrar tekrar düşmemesi için
    baslik     TEXT NOT NULL DEFAULT '',
    link       TEXT NOT NULL DEFAULT '',
    veri       TEXT NOT NULL DEFAULT '{}',        -- JSON: önerilen tarih, özet, kaynak ...
    opp_id     INTEGER REFERENCES opportunities (id) ON DELETE CASCADE,
    program_id INTEGER REFERENCES programs (id) ON DELETE CASCADE,
    durum      TEXT NOT NULL DEFAULT 'bekliyor',  -- bekliyor | islendi | yoksayildi
    olusturma  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_kuyruk_durum ON veri_kuyrugu (durum, tur);

-- Öğrenci toplulukları: öğrenciler üniversiteleri adına topluluk kurar (yönetici onayıyla), etkinlik / proje çağrısı /
-- duyuru paylaşır; diğer öğrenciler yorum yapar ve "katılacağım / ilgileniyorum" der.
CREATE TABLE IF NOT EXISTS communities (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    slug       TEXT NOT NULL UNIQUE,
    ad         TEXT NOT NULL,
    universite TEXT NOT NULL,
    kategori   TEXT NOT NULL DEFAULT 'Diğer',
    aciklama   TEXT NOT NULL DEFAULT '',
    kurucu_id  INTEGER REFERENCES users (id) ON DELETE SET NULL,
    durum      TEXT NOT NULL DEFAULT 'bekliyor',   -- bekliyor | onaylandi | reddedildi
    red_nedeni TEXT NOT NULL DEFAULT '',
    olusturma  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_communities_durum ON communities (durum);

CREATE TABLE IF NOT EXISTS community_members (
    community_id INTEGER NOT NULL REFERENCES communities (id) ON DELETE CASCADE,
    user_id      INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    rol          TEXT NOT NULL DEFAULT 'uye',       -- uye | yonetici (gönderi paylaşabilir)
    katilma      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (community_id, user_id)
);

CREATE TABLE IF NOT EXISTS community_posts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    community_id INTEGER NOT NULL REFERENCES communities (id) ON DELETE CASCADE,
    user_id      INTEGER REFERENCES users (id) ON DELETE SET NULL,
    tur          TEXT NOT NULL,                     -- etkinlik | proje | duyuru
    baslik       TEXT NOT NULL,
    icerik       TEXT NOT NULL DEFAULT '',
    tarih        TEXT NOT NULL DEFAULT '',          -- etkinlik günü / proje son başvuru (YYYY-MM-DD), duyuruda boş
    yer          TEXT NOT NULL DEFAULT '',          -- etkinlik yeri ya da "Çevrim içi"
    link         TEXT NOT NULL DEFAULT '',
    gorsel       TEXT NOT NULL DEFAULT '',
    gizli        INTEGER NOT NULL DEFAULT 0,        -- şikayet eşiği ya da yönetici
    olusturma    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_posts_community ON community_posts (community_id);

CREATE TABLE IF NOT EXISTS post_comments (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id   INTEGER NOT NULL REFERENCES community_posts (id) ON DELETE CASCADE,
    user_id   INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    body      TEXT NOT NULL,
    gizli     INTEGER NOT NULL DEFAULT 0,
    olusturma TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_post_comments_post ON post_comments (post_id);

CREATE TABLE IF NOT EXISTS post_interest (
    post_id INTEGER NOT NULL REFERENCES community_posts (id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    PRIMARY KEY (post_id, user_id)
);

CREATE TABLE IF NOT EXISTS post_reports (
    hedef    TEXT NOT NULL,                         -- gonderi | yorum
    hedef_id INTEGER NOT NULL,
    user_id  INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    PRIMARY KEY (hedef, hedef_id, user_id)
);

-- Yapay zekâ asistanı günlük kullanım sayacı (ücretsiz Gemini kotasını korumak için). anahtar: u:<id> | ip:<adres> | toplam
CREATE TABLE IF NOT EXISTS asistan_kullanim (
    anahtar TEXT NOT NULL,
    gun     TEXT NOT NULL,
    sayi    INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (anahtar, gun)
);
