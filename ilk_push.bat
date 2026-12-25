@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
echo === 1/7 Git hazirlaniyor ===
if not exist .git git init
git branch -M main
git remote remove origin >nul 2>&1
git remote add origin https://github.com/keremokcuu/Akademik-Pusula.git
git config user.name "Kerem Okçu"
set /p EPOSTA=GitHub hesabinin e-postasi: 
git config user.email "%EPOSTA%"
echo === 2/7 Dosyalar ekleniyor ===
git add -A
echo === 3/7 GUVENLIK KONTROLU ===
git ls-files | findstr /i /r "^\.env$ ^legacy/ \.db$ \.venv" >nul
if %errorlevel%==0 (
  echo HATA: .env / legacy / .db / .venv Git'e girmis gorunuyor. Gonderilmiyor!
  git ls-files | findstr /i /r "^\.env$ ^legacy/ \.db$ \.venv"
  pause
  exit /b 1
)
echo Temiz: .env, legacy, .db, .venv yok.
git commit -m "Akademik Pusula: son teslim (olcumler, 24 aktif gercek ilan, toplama hatti, sifreli belge yukleme, dokumantasyon)"
echo === 4/7 GitHub'daki eski icerikle birlestiriliyor ===
git pull origin main --allow-unrelated-histories -X ours --no-edit
echo === 5/7 legacy klasoru Git'ten kaldiriliyor ===
git rm -r --cached --ignore-unmatch legacy
git commit -m "legacy klasoru depodan kaldirildi" 
echo === 6/7 Gonderiliyor ===
git push -u origin main
if errorlevel 1 (
  echo GONDERME BASARISIZ. Yukaridaki hata mesajinin ekran goruntusunu at.
  pause
  exit /b 1
)
echo === 7/7 Temiz klon testi (birkac dakika surer) ===
set TEST=%TEMP%\akpus-temiz-test
if exist "%TEST%" rmdir /s /q "%TEST%"
git clone https://github.com/keremokcuu/Akademik-Pusula.git "%TEST%"
cd /d "%TEST%"
py -m venv .venv
call .venv\Scripts\activate.bat
pip install -r requirements.txt -q
py -m unittest discover -s tests 2>&1 | findstr /r "Ran OK FAILED"
echo.
echo BITTI. Yukaridaki "Ran ... tests" ve "OK" satirlarinin ekran goruntusunu at.
pause
