"""Kariyer rehberi yazıları, sıkça sorulan sorular ve ilan hazırlık listesi.

Metinler genel bilgilendirmedir; belirli bir kurumun şartlarını yerine geçmez. İlanın resmi duyurusu her zaman önceliklidir.
Bölümler: (başlık, [paragraf | ("liste", [maddeler])]).
"""

from .textutil import fold

# --------------------------------------------------------------------------- yazılar

ARTICLES = [
    {
        "slug": "cv-hazirlama",
        "title": "Staj Başvurularında Öne Çıkacak Etkili CV Nasıl Hazırlanır?",
        "badge": "CV Hazırlama",
        "color": "teal",
        "minutes": 6,
        "summary": "İK uzmanlarının ilk incelemede dikkat ettiği anahtar kelimeler, proje eklemeleri ve yapı taşları.",
        "intro": "Staj başvurusunda CV'niz çoğu zaman sizi tanıtan ilk ve bazen tek belgedir. Bir CV'yi ilk okuyan kişi, kısa sürede "
                 "\"bu aday ilanın istediği kişiye benziyor mu?\" sorusunun cevabını arar. Amaç her şeyi anlatmak değil, doğru şeyleri "
                 "kolay bulunur hâle getirmektir.",
        "sections": [
            ("Önce ilanı okuyun, sonra CV'yi düzenleyin", [
                "Her başvuru için aynı CV'yi göndermek yerine ilanda geçen becerileri ve görevleri not edin. Gerçekten sahip olduklarınızı, "
                "ilandaki kelimelerle ve öne çıkacak sırayla yazın. Sahip olmadığınız bir beceriyi eklemeyin; mülakatta sorulduğunda "
                "açıklayamamak aleyhinize olur.",
            ]),
            ("CV'nin temel yapısı", [
                ("liste", [
                    "İletişim: ad soyad, e-posta, telefon, şehir; varsa GitHub, LinkedIn veya portfolyo bağlantısı.",
                    "Kısa özet (2–3 cümle): bölümünüz, sınıfınız ve hangi alanda staj aradığınız.",
                    "Eğitim: üniversite, bölüm, sınıf; not ortalaması yüksekse eklenebilir.",
                    "Projeler: öğrenci için çoğu zaman en güçlü bölümdür.",
                    "Deneyim: staj, gönüllülük, kulüp görevleri, yarışmalar.",
                    "Beceriler: araçlar, diller, yazılımlar; seviyeleriyle birlikte dürüstçe.",
                    "Sertifika ve ödüller: ilanla ilgili olanlar.",
                ]),
                "Bir sayfa çoğu stajyer adayı için yeterlidir. Sığmıyorsa en az ilgili olanı çıkarın.",
            ]),
            ("Projeleri nasıl yazmalı?", [
                "\"X projesinde çalıştım\" yerine ne yaptığınızı, hangi araçlarla yaptığınızı ve ortaya ne çıktığını yazın. "
                "Rakam verebiliyorsanız verin, uyduramıyorsanız niteleyici bir sonuç yazın.",
                ("liste", [
                    "Zayıf: \"Web sitesi geliştirdim.\"",
                    "Güçlü: \"Flask ve SQLite ile ilan takip sitesi geliştirdim; arama ve son tarih filtreleri ekledim.\"",
                ]),
                "Projenin bağlantısını (GitHub, demo, rapor) eklemeyi unutmayın. Teknik olmayan bölümlerde de aynı mantık geçerlidir: "
                "tez, saha çalışması, sunum, dava dosyası analizi gibi somut çıktıları yazın.",
            ]),
            ("Sık yapılan hatalar", [
                ("liste", [
                    "Yazım hataları ve tutarsız biçim (farklı yazı tipleri, karışık tarih biçimleri).",
                    "Genel ifadeler: \"takım çalışmasına yatkın, öğrenmeye açık\" gibi kanıtsız cümleler.",
                    "Gereksiz kişisel bilgi: TC kimlik numarası, tam ev adresi, aile bilgisi CV'de yer almamalı.",
                    "Dosya adının \"cv_son_son2.pdf\" olması; \"Ad_Soyad_CV.pdf\" daha düzgündür.",
                    "Fotoğraf kullanımı: ilan istemiyorsa zorunlu değildir.",
                ]),
            ]),
            ("Göndermeden önce kontrol listesi", [
                ("liste", [
                    "İlanın istediği 3–4 anahtar beceri CV'de görünüyor mu?",
                    "Bağlantılar açılıyor mu?",
                    "PDF olarak kaydedildi mi ve telefonda açıldığında düzgün görünüyor mu?",
                    "Başkasına okutup 30 saniyede ne anladığını sordunuz mu?",
                ]),
                "Hazırladığınız CV'yi Profilim sayfasından yükleyip saklayabilirsiniz; ilan sayfalarındaki hazırlık listesi hangi belgelerinizin yüklü olduğunu gösterir.",
            ]),
        ],
    },
    {
        "slug": "teknik-mulakat",
        "title": "Teknik Mülakatlarda Sık Karşılaşılan Sorular ve Cevap Yaklaşımları",
        "badge": "Mülakat Taktikleri",
        "color": "amber",
        "minutes": 8,
        "summary": "Yazılım, mühendislik ve idari pozisyonlardaki mülakatlarda heyecanınızı yenme ve doğru sunum teknikleri.",
        "intro": "Mülakat, bilginizin yanında nasıl düşündüğünüzü ve iletişim kurduğunuzu da gösterir. Aşağıdaki sorular farklı alanlarda "
                 "sık karşılaşılan türlerdir; hazır cevap ezberlemek yerine her biri için kendi örneğinizi hazırlamanız daha işe yarar.",
        "sections": [
            ("Mülakat türleri", [
                ("liste", [
                    "Tanışma görüşmesi: motivasyon ve iletişim; çoğunlukla İK ile yapılır.",
                    "Teknik görüşme: alanınıza özgü sorular, proje inceleme, bazen canlı problem çözme.",
                    "Vaka veya görev: kısa bir ödev ya da vaka analizi.",
                    "Yönetici görüşmesi: ekibe uyum, beklentiler, çalışma düzeni.",
                ]),
            ]),
            ("\"Kendinizden bahseder misiniz?\"", [
                "Hayat hikâyenizi anlatmayın. Üç parçalı kısa bir akış kurun: şu an neredesiniz (bölüm, sınıf), neleri yaptınız "
                "(1–2 proje veya deneyim), neden bu ilana başvurdunuz. Süre olarak bir buçuk dakikayı geçmemeye çalışın.",
            ]),
            ("\"Neden bu kurum ve bu staj?\"", [
                "Kurumun ne yaptığını, ürünlerini veya projelerini önceden okuyun ve ilanın görev tanımıyla kendi ilginizi bağlayın. "
                "\"Büyük bir şirket olduğu için\" yerine somut bir neden verin.",
            ]),
            ("\"Bir projenizi anlatın\"", [
                "Problem, sizin rolünüz, aldığınız kararlar ve sonuç sırasıyla anlatın. En çok sorulacak kısım \"neden böyle yaptınız?\" "
                "olduğundan alternatiflerinizi ve tercih nedeninizi bilin. Başkasıyla yaptığınız işte hangi kısmın sizin olduğunu net söyleyin.",
            ]),
            ("Teknik sorulara yaklaşım", [
                ("liste", [
                    "Soruyu kendi cümlelerinizle tekrar edin; anlamadığınız yeri sorun.",
                    "Düşüncenizi sesli aktarın; cevabı bilmeseniz bile yaklaşımınız değerlendirilir.",
                    "Önce basit çözümü söyleyin, sonra geliştirin.",
                    "Bilmiyorsanız dürüstçe söyleyin ve nasıl öğreneceğinizi anlatın; tahminle uydurmayın.",
                ]),
            ]),
            ("\"Zayıf yönünüz nedir?\"", [
                "Gerçek ama işi engellemeyen bir noktayı seçin ve üzerinde nasıl çalıştığınızı örnekleyin. \"Mükemmeliyetçiyim\" gibi "
                "klişeler çoğu zaman inandırıcı bulunmaz.",
            ]),
            ("Sizin sormanız gerekenler", [
                ("liste", [
                    "Stajyerin ilk haftalarda yapacağı işler neler?",
                    "Stajı kim yönlendirecek, geri bildirim nasıl verilecek?",
                    "Staj sonunda nasıl bir çıktı veya sunum bekleniyor?",
                ]),
            ]),
            ("Mülakat günü", [
                "Bağlantıyı, adresi ve saati bir gün önce kontrol edin; çevrim içiyse kamera, mikrofon ve internetinizi deneyin. "
                "Görüşmeden sonra kısa bir teşekkür e-postası göndermek iyi bir izlenim bırakır.",
            ]),
        ],
    },
    {
        "slug": "teknik-ingilizce",
        "title": "Üniversite Öğrencileri İçin Teknik İngilizce Geliştirme Rehberi",
        "badge": "Yabancı Dil",
        "color": "indigo",
        "minutes": 6,
        "summary": "Makale okuma alışkanlıkları ve uluslararası mülakatlar için dil barajını aşma yolları.",
        "intro": "Teknik İngilizce, genel konuşma İngilizcesinden farklıdır: dokümantasyon okur, hata mesajlarını anlar, e-posta yazar "
                 "ve kendi işinizi anlatırsınız. Bu yüzden hedef \"her şeyi bilmek\" değil, alanınızdaki metinleri rahat okuyup kısa ve net yazabilmektir.",
        "sections": [
            ("Okuma ile başlayın", [
                "Alanınızdaki resmî dokümantasyon, ders kitabı bölümleri ve makale özetleri en iyi başlangıçtır. Bilmediğiniz her kelimeye "
                "bakmak yerine önce bağlamdan tahmin edin; yalnızca anlamı değiştiren kelimelere bakın.",
                ("liste", [
                    "Her hafta 1–2 makale özeti veya dokümantasyon sayfası okuyun.",
                    "Hata mesajlarını çevirmeden önce İngilizce okumaya çalışın.",
                    "Alanınızla ilgili bir blog veya haber bültenine abone olun.",
                ]),
            ]),
            ("Kelime defteri tutun", [
                "Alanınıza özgü kelimeleri cümle içinde kaydedin (yalnızca çeviriyle değil). Haftada bir gözden geçirmek, "
                "tek seferde çok kelime çalışmaktan daha kalıcıdır.",
            ]),
            ("Yazma pratiği", [
                ("liste", [
                    "Projelerinizin README dosyasını İngilizce yazın.",
                    "Commit mesajlarını ve kod yorumlarını İngilizce yazmayı deneyin.",
                    "Kısa e-posta şablonları hazırlayın: başvuru, teşekkür, soru sorma.",
                ]),
            ]),
            ("Konuşma ve dinleme", [
                "Alanınızla ilgili konferans konuşmalarını altyazılı izleyin, sonra altyazısız tekrar deneyin. Kendi projenizi "
                "iki dakikada İngilizce anlatıp ses kaydı almak, mülakat için pratik bir alıştırmadır.",
            ]),
            ("Uluslararası mülakata hazırlık", [
                ("liste", [
                    "Kendinizi tanıtma, projenizi anlatma ve \"neden bu pozisyon\" cevaplarınızı yazıp prova edin.",
                    "Anlamadığınız soruyu tekrar istemek normaldir: \"Could you rephrase that, please?\"",
                    "Cevabı bilmediğinizde düşündüğünüzü söyleyin: \"Let me think about that for a moment.\"",
                ]),
            ]),
            ("Basit bir haftalık plan", [
                ("liste", [
                    "Haftada 3 gün 20 dakika okuma",
                    "Haftada 2 gün 10 dakika kelime tekrarı",
                    "Haftada 1 gün yazma veya konuşma alıştırması",
                ]),
                "Düzenli olmak, uzun ama seyrek çalışmaktan daha etkilidir.",
            ]),
        ],
    },
]

ARTICLE_BY_SLUG = {a["slug"]: a for a in ARTICLES}

# --------------------------------------------------------------------------- SSS

FAQS = [
    {
        "slug": "akademik-pusula-nedir",
        "question": "Akademik Pusula nedir ve kimler için tasarlanmıştır?",
        "short": "Mühendislikten hukuka, tıptan iktisata kadar üniversite öğrencilerinin staj, burs, yarışma, gönüllülük ve etkinliklere tek yerden ulaşmasını sağlayan öğrenci platformudur.",
        "sections": [
            ("Ne yapar?", [
                "Akademik Pusula; staj, burs, yarışma ve üniversite etkinliklerini tek yerde toplar, son başvuru tarihine göre sıralar ve "
                "bölümünüze göre aramanızı kolaylaştırır.",
            ]),
            ("Kimler kullanabilir?", [
                "Tüm fakülte ve bölümlerden lisans, ön lisans ve lisansüstü öğrenciler. Yazılım öğrencileri için olduğu kadar hukuk, tıp, "
                "iktisat, mimarlık, psikoloji ve iletişim öğrencileri için de ilanlar bulunur.",
            ]),
            ("Başvuru alır mı?", [
                "Hayır. Platform başvuru almaz; sizi ilgili kurumun resmî başvuru sayfasına yönlendirir. Başvuru ve sonuç süreci tamamen o kurumdadır.",
            ]),
        ],
    },
    {
        "slug": "staj-sigortasi",
        "question": "Staj ilanlarına başvuru yaparken sigortam üniversite tarafından mı karşılanıyor?",
        "short": "Zorunlu staj yapan öğrencilerin iş kazası ve meslek hastalığı sigortası genel olarak üniversiteleri tarafından yapılır; ayrıntılar üniversiteye göre değişir.",
        "sections": [
            ("Genel bilgi", [
                "Zorunlu staj yapan öğrenciler için iş kazası ve meslek hastalığı sigortası işlemleri genel olarak üniversite tarafından yürütülür. "
                "Ancak belge süreci, ücret durumu ve süre; üniversiteye, bölüme ve staj türüne göre farklılık gösterebilir.",
            ]),
            ("Staja başlamadan önce", [
                ("liste", [
                    "Bölümünüzün staj komisyonundan veya üniversitenizin kariyer/staj biriminden güncel yönergeyi isteyin.",
                    "Staj başvuru ve kabul formunu onaylatmadan işe başlamayın; sigorta girişi için genellikle gerekir.",
                    "Staj yapacağınız kurumla ücret ve çalışma saatlerini yazılı olarak netleştirin.",
                ]),
            ]),
            ("İsteğe bağlı (gönüllü) staj", [
                "Zorunlu olmayan staj için kurallar farklı olabilir. Böyle bir staj yapacaksanız sigorta konusunu başlamadan önce yazılı olarak sorun.",
            ]),
            ("Önemli not", [
                "Bu bilgi genel bilgilendirmedir, hukuki danışmanlık değildir. Kesin cevap için üniversitenizin staj birimine başvurun.",
            ]),
        ],
    },
    {
        "slug": "ilanlari-kaydetme",
        "question": "Beğendiğim ve ilgilendiğim ilanları daha sonra nerede bulabilirim?",
        "short": "İlan kartlarının sağ üst köşesindeki kaydet butonuna basarak sol menüdeki \"Kaydedilenler\" sekmesinden tüm favorilerinize ulaşabilirsiniz.",
        "sections": [
            ("Nasıl kaydedilir?", [
                "İlan kartındaki veya ilan detay sayfasındaki kaydet (yer imi) butonuna basın. Sol menüdeki Kaydedilenler sayısı güncellenir.",
            ]),
            ("Nerede tutulur?", [
                "Kaydedilenler şu an kullandığınız tarayıcıda saklanır. Tarayıcı verilerini temizlerseniz veya başka bir cihaz kullanırsanız "
                "görünmeyebilir. Kaydedilenlerin hesabınıza bağlanması planlanıyor.",
            ]),
            ("Süresi dolan ilan ne olur?", [
                "Son başvuru tarihi geçen ilanlar ana listelerden kalkar ve Geçmiş İlanlar sayfasında görünür.",
            ]),
        ],
    },
    {
        "slug": "ilanlar-nereden",
        "question": "İlanlar nereden geliyor, güvenilir mi?",
        "short": "Şu an sitedeki kayıtlar örnek (demo) veridir; resmî kaynaklardan toplanan gerçek ilanlara geçiş planlanıyor.",
        "sections": [
            ("Şu anki durum", [
                "Sitedeki ilanlar henüz örnek veridir ve sayfanın üstünde bu uyarı görünür. Başvurmadan önce mutlaka kurumun resmî duyurusunu kontrol edin.",
            ]),
            ("Planlanan", [
                ("liste", [
                    "Resmî duyuru sayfalarından ve RSS kaynaklarından otomatik toplama",
                    "Her ilanda resmî bağlantı ve son doğrulama tarihi",
                    "Güvenilirlik rozeti: resmî kaynak doğrulandı / doğrulanmadı",
                ]),
            ]),
            ("Her zaman geçerli kural", [
                "Bir ilan için son söz, ilanı yayınlayan kurumun kendi sayfasıdır. Ücret, şartlar ve son tarih orada değişmiş olabilir.",
            ]),
        ],
    },
    {
        "slug": "basvuru-nasil-yapilir",
        "question": "İlana nasıl başvururum?",
        "short": "İlan detay sayfasındaki resmî başvuru bağlantısı sizi kurumun kendi sayfasına götürür; başvuru orada yapılır.",
        "sections": [
            ("Adım adım", [
                ("liste", [
                    "İlana tıklayıp detay sayfasını açın ve son başvuru tarihine bakın.",
                    "Şartları ve istenen belgeleri okuyun; sayfadaki hazırlık listesi size yol gösterir.",
                    "Belgelerinizi hazırlayın (Profilim sayfasında saklayabilirsiniz).",
                    "Resmî başvuru bağlantısından kurumun sayfasına gidin ve formu doldurun.",
                    "Başvuru onayını (e-posta, ekran görüntüsü) saklayın.",
                ]),
            ]),
            ("Bağlantı yoksa", [
                "Bazı ilanlarda henüz resmî bağlantı eklenmemiş olabilir; detay sayfası bunu belirtir. Bu durumda ilan başlığındaki kurumun internet sitesinden duyuruyu arayın.",
            ]),
        ],
    },
    {
        "slug": "belgelerim-guvenli-mi",
        "question": "Profilime yüklediğim belgeler (CV, öğrenci belgesi) güvende mi?",
        "short": "Belgeleriniz başka kullanıcılara gösterilmez, ilanlara otomatik gönderilmez ve istediğiniz zaman silebilirsiniz.",
        "sections": [
            ("Kim görebilir?", [
                "Yüklediğiniz belgeleri yalnızca siz indirebilirsiniz. Başka kullanıcılara gösterilmez ve herhangi bir kuruma otomatik gönderilmez.",
            ]),
            ("Hangi belgeler yüklenebilir?", [
                "CV, öğrenci belgesi, transkript, sertifika ve diğer belgeler; PDF, PNG, JPG veya DOCX biçiminde, dosya başına en fazla 5 MB.",
            ]),
            ("Ne yüklemeyin", [
                "Kimlik kartı, TC kimlik numarası içeren belgeler veya ilanın istemediği hassas belgeler. Gerekmedikçe kişisel veri yüklemeyin.",
            ]),
            ("Silme hakkı", [
                "Profilim sayfasından her belgeyi tek tek silebilir, hesabınızı sildiğinizde tüm belgeleriniz de silinir.",
            ]),
        ],
    },
    {
        "slug": "hangi-bilgileri-istiyoruz",
        "question": "Kayıt olurken hangi bilgilerimi istiyorsunuz?",
        "short": "Ad soyad, e-posta ve şifre zorunludur; üniversite, bölüm, sınıf ve not ortalaması isteğe bağlıdır.",
        "sections": [
            ("Zorunlu", [
                "Ad soyad, e-posta adresi ve şifre. Şifreniz düz metin olarak değil, geri döndürülemeyen bir özet (hash) olarak saklanır.",
            ]),
            ("İsteğe bağlı", [
                "Üniversite, bölüm, sınıf ve not ortalaması. Bu bilgiler ilanları size göre sıralamak ve not ortalaması şartı olan burslarla eşleştirmek içindir.",
            ]),
            ("İstemediklerimiz", [
                "TC kimlik numarası ve telefon numarası istenmez.",
            ]),
            ("Hesabı silmek", [
                "Profilim sayfasının en altından hesabınızı ve yüklediğiniz tüm belgeleri silebilirsiniz.",
            ]),
        ],
    },
    {
        "slug": "suresi-dolan-ilanlar",
        "question": "Son başvuru tarihi geçen ilanlar ne oluyor?",
        "short": "Ana listelerden kalkar ve Geçmiş İlanlar sayfasında arşivlenir.",
        "sections": [
            ("Arşiv", [
                "Süresi dolan ilanlar silinmez; Geçmiş İlanlar sayfasında durur. Aynı programın bir sonraki dönemini tahmin etmek için de işe yarar.",
            ]),
            ("Tarih biçimi", [
                "Tüm tarihler gün.ay.yıl biçiminde gösterilir (örn. 05.10.2026). Son başvuru günü dahil olmak üzere o günün sonuna kadar başvuru yapılabilir "
                "varsayımıyla listelenir; kurumun saat bilgisi farklıysa resmî duyuru geçerlidir.",
            ]),
        ],
    },
]

FAQ_BY_SLUG = {f["slug"]: f for f in FAQS}

# --------------------------------------------------------------------------- hazırlık listesi

DOC_LABELS = {
    "cv": "CV",
    "ogrenci_belgesi": "Öğrenci belgesi",
    "transkript": "Transkript",
    "sertifika": "Sertifika",
    "diger": "Diğer",
}

_STAJ = [
    ("Güncel CV", "cv"),
    ("Öğrenci belgesi", "ogrenci_belgesi"),
    ("Transkript (istenirse)", "transkript"),
    ("Niyet / motivasyon mektubu (istenirse)", None),
    ("Proje veya portfolyo bağlantısı", None),
]
_BURS = [
    ("Öğrenci belgesi", "ogrenci_belgesi"),
    ("Transkript", "transkript"),
    ("Güncel CV", "cv"),
    ("Burs şartlarında istenen ek belgeler (resmî duyuruya bakın)", None),
]
_YARISMA = [
    ("Takım üyelerinin listesi ve öğrenci belgeleri", "ogrenci_belgesi"),
    ("Proje özeti veya fikir dosyası", None),
    ("Varsa önceki başarı ve sertifikalar", "sertifika"),
]
_GENEL = [
    ("Öğrenci belgesi", "ogrenci_belgesi"),
    ("Güncel CV", "cv"),
    ("İlanın istediği ek belgeler (resmî duyuruya bakın)", None),
]


def checklist_for(opp):
    """İlanın türüne göre GENEL öneri listesi: [(etiket, belge_türü | None)]. Resmî duyuru her zaman önceliklidir."""
    text = fold(f"{opp['kategori']} {opp['title']}")
    if "burs" in text:
        return _BURS
    if "staj" in text:
        return _STAJ
    if any(k in text for k in ("teknofest", "yarisma", "hackathon", "olimpiyat")):
        return _YARISMA
    return _GENEL


# Başvuru takibi durumları (sıra önemli: kanban sütunları bu sırayla gösterilir)
STATUSES = [
    ("ilgileniyorum", "İlgileniyorum"),
    ("hazirlaniyorum", "Hazırlanıyorum"),
    ("basvurdum", "Başvurdum"),
    ("sonuc_bekliyor", "Sonuç bekliyor"),
    ("kabul", "Kabul edildi"),
    ("red", "Reddedildi"),
]
STATUS_LABELS = dict(STATUSES)


# KVKK aydınlatma metni (taslak: yayına almadan önce ekibiniz ve gerekirse bir hukukçu gözden geçirmeli)
KVKK = [
    ("Hangi verileri işliyoruz?", [("liste", [
        "Hesap bilgileri: ad soyad, e-posta, parola (yalnızca geri döndürülemez özeti saklanır).",
        "İsteğe bağlı profil bilgileri: üniversite, bölüm, sınıf, not ortalaması.",
        "Yüklediğiniz belgeler: CV, öğrenci belgesi, transkript, sertifika gibi dosyalar.",
        "Başvuru takibi notlarınız, kaydettiğiniz ilanlar ve hatırlatma tarihleriniz.",
        "T.C. kimlik numarası ve telefon numarası istenmez ve saklanmaz.",
    ])]),
    ("Neden işliyoruz?", [
        "Size uygun ilanları göstermek, başvuru sürecinizi takip etmenize yardım etmek, belgelerinizi başvuru için hazır tutmak ve (izin verdiyseniz) yaklaşan son günleri e-postayla hatırlatmak için.",
        "Verileriniz reklam amacıyla kullanılmaz, üçüncü kişilere satılmaz veya paylaşılmaz.",
    ]),
    ("Belgeleriniz nasıl korunur?", [
        "Belgeler yalnızca hesabınıza bağlıdır; başka kullanıcılar göremez, yalnızca siz indirebilirsiniz. Sistem yöneticisi, sunucuda dosyaların bulunduğu klasöre erişebilir; bu yüzden belgeler (anahtar tanımlıysa) şifrelenmiş olarak saklanır.",
        "Parolanız düz metin olarak saklanmaz.",
    ]),
    ("Asistan ve yapay zekâ", [
        "Asistana yazdığınız mesajlar, yapay zekâ özelliği açıksa yanıt üretmek için Google Gemini API'sine gönderilir. Adınız, e-postanız ve not ortalamanız gönderilmez; mesajınızdaki e-posta, telefon ve kimlik numarası gibi bilgiler gönderilmeden önce silinir. Bölümünüz, size uygun ilan önermek için eklenebilir.",
        "Ücretsiz kullanımda Google bu mesajları ürünlerini geliştirmek için kullanabilir. Bu yüzden asistana kişisel veya gizli bilgi yazmayın.",
    ]),
    ("Ne kadar süre saklarız?", [
        "Hesabınız açık kaldığı sürece. Profilim sayfasındaki \"Hesabı sil\" ile hesabınızı ve yüklediğiniz tüm belgeleri istediğiniz an kalıcı olarak silebilirsiniz.",
    ]),
    ("Haklarınız", [("liste", [
        "Verilerinizin işlenip işlenmediğini öğrenme ve bilgi talep etme,",
        "Yanlış verilerin düzeltilmesini isteme (profil sayfasından kendiniz de düzeltebilirsiniz),",
        "Verilerinizin silinmesini veya yok edilmesini isteme,",
        "6698 sayılı KVKK'nın 11. maddesindeki diğer haklar.",
    ])]),
]
