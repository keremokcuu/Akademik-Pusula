-- Supabase (PostgreSQL) için AYNI şemanın karşılığı. HENÜZ UYGULAMAYA BAĞLI DEĞİL ve test edilmedi:
-- Supabase SQL Editor'da çalıştırmadan önce gözden geçirin. Geçiş adımları README.md'de.

CREATE TABLE IF NOT EXISTS opportunities (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title       TEXT NOT NULL,
    kategori    TEXT NOT NULL DEFAULT '',
    deadline    DATE NOT NULL,
    status      TEXT NOT NULL DEFAULT 'Açık',
    tags        TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    link        TEXT NOT NULL DEFAULT '',
    source_url  TEXT NOT NULL DEFAULT '',
    verified_at TIMESTAMPTZ,
    is_demo     BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (title, deadline)
);

CREATE TABLE IF NOT EXISTS events (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title       TEXT NOT NULL,
    category    TEXT NOT NULL DEFAULT '',
    date        DATE NOT NULL,
    location    TEXT NOT NULL DEFAULT '',
    tags        TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    link        TEXT NOT NULL DEFAULT '',
    is_demo     BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (title, date)
);

-- Kendi giriş sisteminiz yerine Supabase Auth kullanırsanız bu tablo yerine auth.users + profiles kullanılır.
CREATE TABLE IF NOT EXISTS users (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ad_soyad   TEXT NOT NULL,
    email      TEXT NOT NULL UNIQUE,
    sifre      TEXT NOT NULL,
    universite TEXT NOT NULL DEFAULT '',
    bolum      TEXT NOT NULL DEFAULT '',
    sinif      TEXT NOT NULL DEFAULT '',
    gpa        NUMERIC(3,2),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_opportunities_deadline ON opportunities (deadline);
CREATE INDEX IF NOT EXISTS idx_events_date ON events (date);

-- Supabase'de tablolar varsayılan olarak API'ye açıktır; Row Level Security'yi mutlaka açın.
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE opportunities ENABLE ROW LEVEL SECURITY;
ALTER TABLE events ENABLE ROW LEVEL SECURITY;
CREATE POLICY "ilanlar herkese okunur" ON opportunities FOR SELECT USING (true);
CREATE POLICY "etkinlikler herkese okunur" ON events FOR SELECT USING (true);
-- users için politika eklenmedi: yalnızca sunucu (service role) erişebilir.

-- Profil belgeleri. Dosyalar için Supabase Storage'da ÖZEL bir kova kullanın; burada yalnızca kayıt tutulur.
CREATE TABLE IF NOT EXISTS user_documents (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    tur         TEXT NOT NULL,
    orijinal_ad TEXT NOT NULL,
    dosya_adi   TEXT NOT NULL UNIQUE,
    boyut       INTEGER NOT NULL,
    yuklenme    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_user_documents_user ON user_documents (user_id);
ALTER TABLE user_documents ENABLE ROW LEVEL SECURITY;

-- Faz 1: başvuru takibi ve kaydedilenler (hesaba bağlı)
CREATE TABLE IF NOT EXISTS applications (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    opp_id      BIGINT NOT NULL REFERENCES opportunities (id) ON DELETE CASCADE,
    durum       TEXT NOT NULL DEFAULT 'ilgileniyorum',  -- ilgileniyorum|hazirlaniyorum|basvurdum|sonuc_bekliyor|kabul|red
    notu        TEXT NOT NULL DEFAULT '',
    hatirlatma  TEXT NOT NULL DEFAULT '',               -- YYYY-MM-DD veya boş
    guncelleme  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, opp_id)
);
CREATE TABLE IF NOT EXISTS saved_opportunities (
    user_id BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    opp_id  BIGINT NOT NULL REFERENCES opportunities (id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, opp_id)
);
ALTER TABLE applications ENABLE ROW LEVEL SECURITY;
ALTER TABLE saved_opportunities ENABLE ROW LEVEL SECURITY;

-- Faz 2: topluluk ilan gönderimleri (yönetici onayı bekler)
CREATE TABLE IF NOT EXISTS submissions (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    title       TEXT NOT NULL,
    kategori    TEXT NOT NULL,
    deadline    TEXT NOT NULL,
    link        TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    tags        TEXT NOT NULL DEFAULT '',
    durum       TEXT NOT NULL DEFAULT 'bekliyor',   -- bekliyor | onaylandi | reddedildi
    red_nedeni  TEXT NOT NULL DEFAULT '',
    opp_id      BIGINT REFERENCES opportunities (id) ON DELETE SET NULL,
    olusturma   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_submissions_durum ON submissions (durum);
ALTER TABLE submissions ENABLE ROW LEVEL SECURITY;
-- opportunities tablosuna: ALTER TABLE opportunities ADD COLUMN IF NOT EXISTS kaynak_turu TEXT NOT NULL DEFAULT '';
ALTER TABLE users ADD COLUMN IF NOT EXISTS bulten INTEGER NOT NULL DEFAULT 0;
ALTER TABLE opportunities ADD COLUMN IF NOT EXISTS min_gpa REAL;
CREATE TABLE IF NOT EXISTS password_resets (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id    BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL
);
ALTER TABLE password_resets ENABLE ROW LEVEL SECURITY;
ALTER TABLE submissions ADD COLUMN IF NOT EXISTS min_gpa REAL;

-- Faz 4: topluluk yorumları (şikayet + moderasyon)
CREATE TABLE IF NOT EXISTS comments (
    id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    opp_id    BIGINT NOT NULL REFERENCES opportunities (id) ON DELETE CASCADE,
    user_id   BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    body      TEXT NOT NULL,
    gizli     INTEGER NOT NULL DEFAULT 0,          -- 1 = yayından kaldırıldı (şikayet eşiği veya yönetici)
    olusturma TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_comments_opp ON comments (opp_id);
CREATE TABLE IF NOT EXISTS comment_reports (
    comment_id BIGINT NOT NULL REFERENCES comments (id) ON DELETE CASCADE,
    user_id    BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    PRIMARY KEY (comment_id, user_id)               -- aynı kişi bir yorumu bir kez şikayet edebilir
);
ALTER TABLE comments ENABLE ROW LEVEL SECURITY;
ALTER TABLE comment_reports ENABLE ROW LEVEL SECURITY;

-- Veri hattı (SQLite şemasıyla aynı; ayrıntılı açıklamalar database/schema.sql içinde)
ALTER TABLE opportunities ADD COLUMN IF NOT EXISTS link_hata INTEGER NOT NULL DEFAULT 0;
CREATE TABLE IF NOT EXISTS programs (
    id          BIGSERIAL PRIMARY KEY,
    slug        TEXT NOT NULL UNIQUE,
    ad          TEXT NOT NULL,
    kurum       TEXT NOT NULL DEFAULT '',
    kategori    TEXT NOT NULL DEFAULT '',
    resmi_url   TEXT NOT NULL DEFAULT '',
    izle_url    TEXT NOT NULL DEFAULT '',
    aylar       TEXT NOT NULL DEFAULT '',
    tahmini     INTEGER NOT NULL DEFAULT 0,
    etiketler   TEXT NOT NULL DEFAULT '',
    aciklama    TEXT NOT NULL DEFAULT '',
    sayfa_hash  TEXT NOT NULL DEFAULT '',
    son_kontrol DATE,
    son_degisim DATE,
    hata_sayisi INTEGER NOT NULL DEFAULT 0
);
ALTER TABLE opportunities ADD COLUMN IF NOT EXISTS program_id BIGINT REFERENCES programs (id) ON DELETE SET NULL;
CREATE TABLE IF NOT EXISTS program_takip (
    user_id    BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    program_id BIGINT NOT NULL REFERENCES programs (id) ON DELETE CASCADE,
    olusturma  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, program_id)
);
CREATE TABLE IF NOT EXISTS veri_kuyrugu (
    id         BIGSERIAL PRIMARY KEY,
    tur        TEXT NOT NULL,
    anahtar    TEXT NOT NULL UNIQUE,
    baslik     TEXT NOT NULL DEFAULT '',
    link       TEXT NOT NULL DEFAULT '',
    veri       JSONB NOT NULL DEFAULT '{}',
    opp_id     BIGINT REFERENCES opportunities (id) ON DELETE CASCADE,
    program_id BIGINT REFERENCES programs (id) ON DELETE CASCADE,
    durum      TEXT NOT NULL DEFAULT 'bekliyor',
    olusturma  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_kuyruk_durum ON veri_kuyrugu (durum, tur);

-- Fotoğraflı ilanlar
ALTER TABLE opportunities ADD COLUMN IF NOT EXISTS gorsel TEXT NOT NULL DEFAULT '';
ALTER TABLE submissions ADD COLUMN IF NOT EXISTS gorsel TEXT NOT NULL DEFAULT '';
ALTER TABLE programs ADD COLUMN IF NOT EXISTS kisaltma TEXT NOT NULL DEFAULT '';

-- Öğrenci toplulukları: tablolar database/schema.sql içindekilerle aynıdır (communities, community_members, community_posts,
-- post_comments, post_interest, post_reports); PostgreSQL'e geçerken INTEGER PRIMARY KEY AUTOINCREMENT -> BIGSERIAL PRIMARY KEY.
ALTER TABLE users ADD COLUMN IF NOT EXISTS is_demo INTEGER NOT NULL DEFAULT 0;
