# Cuma'ya kadar yapılacaklar (hoca geri bildirimi, 7 adım)

Durum: ✅ yapıldı · 🔧 sizin bilgisayarınızda yapılacak (sebep yazıyor)

| # | Adım | Durum | Nasıl |
|---|------|-------|-------|
| 1 | Repo tam, temiz, testler geçiyor | 🔧 | Bu klasörü GitHub klasörünüze kopyalayın → `git_gonder.bat "Projenin tamami"` (Göknil ve Kerem ayrı ayrı commit atsın). Sonra boş klasöre `git clone` + `py -m venv .venv` + `pip install -r requirements.txt` + `py -m unittest discover -s tests` → "158 tests OK" çıktısını README'deki sayıyla karşılaştırın. |
| 2 | AI ölçümü (Groq + Gemini) | 🔧 anahtar gerekir | `.env`'e anahtarları koyun → `py scripts/olcum_asistan.py` → `py scripts/olcum_uygun.py` → `py scripts/olcum_rapor.py`. Kural tabanlı ve gizlilik ölçümü hazır. İsterseniz `data/olcum/isaretler.json` ile 5-10 profil için elle "uygun ilan" etiketi ekleyin. |
| 3 | ≥10 kaynak, ≥3 üniversite (Trakya) | 🔧 internet gerekir | `docs/KAYNAK_ADAYLARI.md` içindeki adresleri `py scripts/uni_kaynak_test.py "<liste adresi>" "<ortak parça>"` ile deneyin; çalışanı json'a ekleyin. |
| 4 | Bir haftalık toplama günlüğü | 🔧 7 gün gerekir | `SEED_DEMO=0` yapın, her gün `py scripts/gunluk.py`; 7. günde `py scripts/toplama_istatistik.py`. Kuyruktaki adayları `/yonetim/veri`'de onaylayın/red nedeniyle reddedin. |
| 5 | ≥30 gerçek ilan | 🔧 | Şu an 10 kayıt var. Resmî sayfalardan doğrulayıp `data/gercek_ilanlar.json`'a ekleyin, sonra `py scripts/ilan_ekle.py`. |
| 6 | Öneriden sapmalar | ✅ taslak | `docs/SAPMALAR.md` — gerçek nedenlerinizle uyuşmayanı düzeltin. |
| 7 | Final rapor | ✅ iskelet | `docs/FINAL_RAPOR.docx` — köşeli parantezli yerleri doldurun. |

Her an: `py scripts/teslim_kontrol.py` eksikleri sayar.

Önerilen takvim: Çar → 1, 3 (kaynakları deneme), 4'ü başlat · Per → 2, 5 · Cum → rapor, son clone testi, teslim.
Not: 4. adım 7 gün ister; Cuma'ya kadar 7 gün kalmadığından günlüğü şimdi başlatın ve hocaya "günlük N gün" diye dürüstçe yazın.
