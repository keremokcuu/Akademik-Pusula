# Gerçek veri: nasıl toplanır, nasıl güncel tutulur

Her ilanı tek tek yakalamaya çalışmak bitmeyen bir iştir. Bu yüzden sistem üç katmanlı ve **"makine bulur, insan onaylar"**
ilkesiyle çalışır. Hedef: günde **10-15 dakika** yönetici emeğiyle siteyi güncel tutmak.

| Katman | Ne yakalar | Nasıl | Nerede |
|---|---|---|---|
| 1. Program kataloğu | Her yıl tekrar eden büyük programlar (TÜBİTAK, KYK, TEKNOFEST, Ulusal Staj, vakıf bursları...) | Resmî sayfa her gün kontrol edilir; değişince ve açılma ayı gelince uyarı düşer | `data/programs.json` |
| 2. Akış toplayıcılar | Uzun kuyruk: üniversite kariyer merkezleri, vakıf/şirket duyuruları | RSS veya HTML duyuru sayfası; son başvuru tarihi bulunan duyurular aday olur | `data/sources.json` |
| 3. Topluluk | Kimsenin izlemediği fırsatlar | Öğrenciler `/ilan-gonder` ile gönderir | `/yonetim` |

Bakım tarafı da otomatik: süresi dolan ilan listeden kendiliğinden düşer; linki ölen ve 45 günden uzun süredir doğrulanmayan
ilanlar kuyruğa gelir. Hiçbir adım ilan silmez; "Yayından kaldır" ilanı gizler, takip eden öğrencilerin kaydı durur.

## Günlük rutin

1. Sunucuda (ya da bilgisayarda) günde bir kez çalışır: `python scripts/gunluk.py`
2. Kuyrukta iş varsa `ADMIN_EMAILS` adreslerine özet e-postası gelir.
3. `/yonetim/veri` sayfasını aç. Her kartta linki yeni sekmede aç, kontrol et, tek tıkla karar ver:

| Uyarı | Anlamı | Ne yapılır |
|---|---|---|
| Program sayfası değişti | Yeni çağrı, süre uzatma ya da sonuç duyurusu olabilir. Sayfada bulunan tarihler önerilir | Yeni dönemse **yayınla** (takipçilere e-posta gider). Süre uzadıysa **tarihi güncelle**. Önemsizse **yok say** |
| Açılması beklenen program | Genelde bu ay açılıyor ama sitede açık dönem yok | Resmî sayfaya bak. Açıldıysa yayınla, açılmadıysa yok say |
| Toplayıcıdan yeni aday | RSS/HTML kaynağında son tarihli bir duyuru bulundu | Başlığı ve açıklamayı düzeltip yayınla ya da yok say |
| Çalışmayan link | Link art arda 2 kontrolde açılmadı | Hâlâ geçerli / yeni link / yayından kaldır |
| Uzun süredir doğrulanmadı | 45 gündür kimse bakmadı | Hâlâ geçerli / güncelle / kaldır |
| İzlenen sayfaya ulaşılamıyor | Adres değişmiş ya da site botu engelliyor | `programs.json`'da `izle_url`'yi düzelt ya da boş bırak |

Yok sayılan bir uyarı bir daha gelmez. Sayfa yeniden değişirse yeni bir uyarı düşer.

## Zamanlama

**Windows (Görev Zamanlayıcı):** Eylem: `C:\...\akademik-pusula\.venv\Scripts\python.exe`, bağımsız değişken:
`scripts\gunluk.py`, başlangıç klasörü: proje klasörü. Tetikleyici: her gün 07:00.

**Linux sunucu (cron):** `0 7 * * * cd /srv/akademik-pusula && .venv/bin/python scripts/gunluk.py >> instance/gunluk.log 2>&1`

Tek adımı denemek için: `python scripts/gunluk.py --sadece izle` (ya da `topla`, `link`, `eski`).
İlk çalıştırmada nöbetçi her sayfanın ilk halini kaydeder, uyarı üretmez. Erişilemeyen adresler 3. denemeden sonra bildirilir.

## Program eklemek (`data/programs.json`)

```json
{
  "slug": "kalici-kisa-ad",
  "ad": "Programın adı",
  "kurum": "Kurum",
  "kategori": "Burs & Vakıf",
  "resmi_url": "https://öğrencinin-gideceği-sayfa",
  "izle_url": "https://tarihlerin-yazdığı-sayfa (boş = izleme yok)",
  "aylar": [9, 10],
  "tahmini": false,
  "etiketler": "Burs, Vakıf",
  "aciklama": "Kısa açıklama; ilan yayınlanırken açıklama boş bırakılırsa bu kullanılır."
}
```

- `izle_url` için mümkünse **başvuru tarihlerinin yazdığı alt sayfayı** seçin (ana sayfa her gün değişir, boş yere uyarı üretir).
- `aylar`: geçmiş yıllarda başvurunun açık olduğu aylar. Resmî takvimden doğrulamadıysanız `"tahmini": true` yazın; sitede "(tahmini)" görünür.
- `slug`'ı sonradan değiştirmeyin (takip eden kullanıcılar ona bağlı).
- Uygulama açılışta ve günlük betikte dosyayı okur. Silinen program veritabanından silinmez.

**Büyütme önerisi:** Kataloğu 17 programdan 100+ programa çıkarmak en yüksek getirili iştir. Kaynak fikirleri:
TÜBİTAK BİDEB'in tüm lisans/lisansüstü programları, büyük vakıflar (Vehbi Koç, Sabancı, TEV, Darüşşafaka mezun bursları vb.),
bakanlık staj programları, büyük şirketlerin "yetenek/stajyer" programları, uluslararası burslar (Fulbright, DAAD, Erasmus Mundus). Türkiye Bursları yabancı öğrenciler içindir; hedef kitleye uymaz.

## Kaynak eklemek (`data/sources.json`)

```json
[
  {"name": "X Üniversitesi Kariyer Merkezi", "url": "https://kariyer.x.edu.tr/rss", "kategori": "Staj & Özel"},
  {"type": "html", "name": "Y Vakfı Duyurular", "url": "https://y.org.tr/duyurular", "link_contains": "/duyuru/",
   "kategori": "Burs & Vakıf", "max": 15}
]
```

- RSS adresini bulmak için duyuru sayfasının kaynak kodunda `rss` / `feed` / `atom` arayın. Yoksa `"type": "html"` kullanın;
  `link_contains`, duyuru linklerinde ortak geçen parça olmalı.
- Toplayıcı yalnızca metninde **son başvuru tarihi** bulunan ve süresi geçmemiş duyuruları alır.
- `"otomatik": true` yalnızca %100 güvendiğiniz resmî kaynaklar içindir (incelemeden yayınlar). Varsayılan: kuyruğa düşer.
- robots.txt'e uyulur, istekler arasında 1 sn beklenir. Toplu ilan sitelerinin içeriğini kopyalamayın; resmî kaynağa gidin.

## Öğrenci tarafı

- `/programlar` (Program Takvimi): 12 aylık takvim, şu an açık / yakında / diğer programlar.
- "Açılınca haber ver": yönetici o programın yeni dönemini yayınladığında öğrenciye e-posta gider.
  Böylece ilanı sitede henüz olmayan programlar bile kullanıcıya değer üretir.
