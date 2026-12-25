@echo off
REM Projeyi GitHub'a tam olarak gonderir. Cift tiklamayin; VS Code terminalinde:  git_gonder.bat "commit mesaji"
REM Her uye KENDI bilgisayarinda/hesabinda calistirmali (hoca commit gecmisine bakacak).
if not exist .git (
  echo Once klasoru klonlayin ya da git init + git remote add origin https://github.com/keremokcuu/Akademik-Pusula.git
  exit /b 1
)
git rm -r --cached legacy 2>nul
git rm --cached .env 2>nul
git add -A
git status --short
git commit -m %1
git push origin main
