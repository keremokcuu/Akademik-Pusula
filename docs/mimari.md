# Akademik Pusula: Mimari

## Katmanlar
```mermaid
flowchart TD
    Tarayici["Tarayıcı<br/>(Jinja şablonları, Tailwind, JavaScript)"] --> BP["Blueprint'ler (app/blueprints)<br/>public · auth · account · tracking · community · comments · kampus · veri"]
    BP --> SV["Servisler (app/services)<br/>matcher · notifier · assistant · ai_asistan · trust · pipeline · watcher · linkcheck · digest"]
    SV --> RP["repository.py<br/>(tüm SQL burada)"]
    BP --> RP
    RP --> DB[("SQLite<br/>AkademikPusula-Veri/firsat_pusulasi.db")]
    SV -- "HTTPS" --> LLM["Gemini (Groq desteği hazır, kapalı)<br/>(yedek: kural tabanlı)"]
    TOP["Toplayıcılar (app/collectors)<br/>rss · htmlpage · etkinlik · dates"] --> PL["pipeline.py"]
    PL --> KUY[("veri_kuyrugu<br/>(aday)")]
    KUY --> YON["Yönetici: /yonetim/veri<br/>onayla / yok say (neden)"]
    YON --> RP
    BET["scripts/: topla, gunluk, ilan_ekle, olcum_*"] --> TOP
    BET --> RP
```

## Veri akışı: bir ilanın yayına çıkışı
1. `scripts/topla.py`, `data/sources.json` ve `data/universite_kaynaklari.json` içindeki kaynakları tarar (`robots.txt`'e uyar, 1 sn bekler).
2. Toplayıcı, sayfada **son başvuru tarihini** (etkinlikte etkinlik gününü) arar; bulamazsa duyuruyu almaz.
3. `pipeline.ingest` bulunanı `veri_kuyrugu` tablosuna "aday" olarak yazar (`otomatik: true` verilmedikçe yayınlamaz); aynı link ikinci kez önerilmez.
4. Yönetici `/yonetim/veri` sayfasında linki açıp kontrol eder: yayınlar ya da neden seçerek yok sayar.
5. Yayındaki ilanlar için `linkcheck` ölü linkleri, `watcher` program sayfalarındaki değişimi izler; sorunlar kuyruğa düşer.

## Modüller
| Modül | Görev |
|---|---|
| `app/__init__.py` | `create_app`: ayarlar, veritabanı, blueprint'ler, şablon filtreleri |
| `app/db.py`, `database/schema.sql` | SQLite bağlantısı, tablolar, örnek veri, program kataloğu eşitleme |
| `app/repository.py` | Bütün sorgular (kullanıcı, ilan, etkinlik, takip, kuyruk, yapay zekâ kullanım sayacı) |
| `app/security.py` | CSRF, giriş denemesi sınırı, güvenli yönlendirme |
| `app/services/matcher.py` | Metin eşleştirme, bölüm eşleştirmesi, not ortalaması uygunluğu |
| `app/services/ai_asistan.py` | Groq/Gemini istemcileri, kişisel veri maskeleme, asistan ve "Sana uygun" istemleri, yanıt doğrulama |
| `app/services/assistant.py` | Kural tabanlı asistan (yedek) |
| `app/services/trust.py` | Güvenilirlik rozeti (kaynak + doğrulama tarihi) |
| `app/services/pipeline.py`, `watcher.py`, `linkcheck.py`, `digest.py` | Veri hattı: kuyruk, sayfa nöbetçisi, link kontrolü, yönetici özeti |
| `app/collectors/*` | RSS, HTML duyuru listesi, üniversite etkinlikleri, tarih ayıklama |
| `app/blueprints/*` | Sayfalar ve formlar (kategori, ilan detayı, profil, topluluklar, yönetim) |

## Veritabanı
Ana tablolar: `users`, `opportunities`, `events`, `programs`, `applications` (başvuru takibi), `saved_opportunities`, `user_documents`,
`submissions` (kullanıcı ilan önerileri), `communities` ve topluluk tabloları, `comments`, `veri_kuyrugu`, `asistan_kullanim` (yapay zekâ günlük sayacı), `password_resets`. Şema: `database/schema.sql`.
`database/schema_postgres.sql` (Supabase) hazırdır ancak uygulamaya bağlı ve test edilmiş değildir.

## Yapay zekâ akışı
```mermaid
sequenceDiagram
    participant K as Kullanıcı
    participant S as /asistan/sor
    participant M as ai_asistan
    participant L as Groq / Gemini
    K->>S: soru (en fazla 500 karakter)
    S->>S: günlük sınır kontrolü, GPA uymayan ilanları ele
    S->>M: yanitla(soru, ilanlar)
    M->>M: temizle() → e-posta/telefon/TC/IBAN/kart maskele
    M->>L: sistem istemi + bağlam (en fazla 12 ilan) + soru
    L-->>M: {"metin", "ilan_idleri"}
    M->>M: bağlamda olmayan ilan numarasını at, markdown'ı temizle
    M-->>S: metin + gerçek ilanlar
    Note over S,M: Hata olursa kural tabanlı assistant.answer()
```
