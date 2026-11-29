@echo off
setlocal
cd /d "%~dp0"
title Syne Visualizer - compilation
echo.
echo  ===  Syne Visualizer : compilation en .exe  ===
echo.

where python >nul 2>nul || (echo [ERREUR] Python est introuvable. Installe Python 3.11+ depuis python.org & pause & exit /b 1)

echo [1/4] Installation des dependances et de PyInstaller...
python -m pip install --upgrade pip >nul
python -m pip install -r requirements.txt pyinstaller || (echo [ERREUR] Installation des dependances impossible. & pause & exit /b 1)

echo [2/4] Creation de l'icone...
if not exist build mkdir build
python syne.py --make-icon build\syne.ico || (echo [ERREUR] Icone impossible a creer. & pause & exit /b 1)

echo [3/4] Compilation (1 a 3 minutes)...
python -m PyInstaller --noconfirm --clean --windowed ^
  --name "Syne Visualizer" ^
  --icon build\syne.ico ^
  --add-data "web;web" ^
  --add-data "align.py;." ^
  --collect-all winrt ^
  --collect-all pyaudiowpatch ^
  --collect-submodules webview ^
  --hidden-import pystray._win32 ^
  --exclude-module torch --exclude-module torchaudio --exclude-module matplotlib ^
  syne.py || (echo [ERREUR] La compilation a echoue. & pause & exit /b 1)

echo [4/4] Creation de l'archive a partager...
if not exist "dist\Syne Visualizer\lyrics" mkdir "dist\Syne Visualizer\lyrics"
copy /y LICENSE "dist\Syne Visualizer\" >nul
powershell -NoProfile -Command "Compress-Archive -Path 'dist\Syne Visualizer' -DestinationPath 'dist\SyneVisualizer-windows.zip' -Force"

echo.
echo  Termine !
echo   - Programme : dist\Syne Visualizer\Syne Visualizer.exe
echo   - Archive a partager (GitHub Releases) : dist\SyneVisualizer-windows.zip
echo.
pause
