@echo off
chcp 65001 >nul
REM Tek komutla sirayla: ilan yukle, toplama, Gemini olcumu (kota hatasinda 3 kez bekleyip tekrar dener), ozet, kontrol.
REM Kullanim (proje klasorunde):  hepsini_calistir.bat
echo === 1/6 Gercek ilanlar yukleniyor ===
py scripts/ilan_ekle.py --demo-sil
py scripts/ilan_ekle.py
echo === 2/6 Toplama (gunluk) ===
py scripts/gunluk.py
echo === 3/6 Gemini asistan olcumu ===
for %%i in (1 2 3) do (
  py scripts/olcum_asistan.py --saglayici gemini --bekle 8 --devam
  echo [deneme %%i bitti, kota hatasi varsa 10 dk beklenir]
  if %%i LSS 3 timeout /t 600 /nobreak
)
echo === 4/6 Sana uygun olcumu ===
py scripts/olcum_uygun.py --bekle 8
echo === 5/6 Ozet ve toplama istatistigi ===
py scripts/olcum_rapor.py
py scripts/toplama_istatistik.py
echo === 6/6 Kontrol ===
py scripts/teslim_kontrol.py
echo.
echo BITTI. Simdi /yonetim/veri sayfasinda adaylari onaylayin, sonra git_gonder.bat calistirin.
