# Kaynak adayları (HENÜZ TEST EDİLMEDİ — buradan erişim yoktu)

Her birini `py scripts/uni_kaynak_test.py "<adres>" "<ortak parça>"` ile deneyin. Çıktıda etkinlik tarihleri düzgün çıkıyorsa
`data/universite_kaynaklari.json` (üniversite) ya da `data/sources.json` (ilan kaynağı) içine ekleyin. Çıkmayanı eklemeyin.

## Üniversite etkinlik/duyuru sayfaları
- Trakya Üniversitesi: https://www.trakya.edu.tr (ana sayfadaki "Duyurular/Etkinlikler" bağlantısına tıklayıp liste adresini alın; yaklaşık ortak parça `/haber` veya `/duyuru`). Trakya bir etkinlik takvimini PDF olarak da yayımlıyor, HTML liste sayfası daha uygun.
- Trakya Üniversitesi İngilizce site (haber listesi): https://www-en.trakya.edu.tr/news_cats/news
- Trakya Üniversiteler Birliği üyeleri (Kırklareli Üniv., Tekirdağ Namık Kemal Üniv.) — aynı yöntem.
- İstediğiniz 2 büyük üniversite (ör. ODTÜ, İTÜ, Boğaziçi): "etkinlikler" sayfasının adresi.

## İlan/duyuru kaynakları (sources.json'a "type": "html" veya "rss")
- İŞKUR Ulusal Staj Programı duyuruları: https://ulusalstajprogrami.iskur.gov.tr
- TEKNOFEST duyurular: https://www.teknofest.org
- Ulusal Ajans (Erasmus+/ESC): https://www.ua.gov.tr/duyurular
- Avrupa Gençlik Portalı (ESC fırsatları): https://youth.europa.eu/solidarity/opportunities_en
- KYK / GSB duyuruları, YÖK duyuruları, YTB duyuruları (https://www.ytb.gov.tr)
- Kariyer/başvuru siteleri: Youthall (https://www.youthall.com), Techcareer hackathon listesi (https://www.techcareer.net/hackathon)
- Vakıf bursları: TEV, Sabancı Vakfı, Bereket Vakfı, Koç Vakfı duyuru sayfaları

Kuralı unutmayın: kaynak sitenin kullanım şartlarını/robots.txt'ini kontrol edin; yalnızca başlık+özet+bağlantı alıyoruz.
