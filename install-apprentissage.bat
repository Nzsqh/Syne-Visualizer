@echo off
cd /d "%~dp0"
echo Installation de la synchro apprise (PyTorch, environ 4 Go)...
python -m venv .learn-env
".learn-env\Scripts\python.exe" -m pip install --upgrade pip
".learn-env\Scripts\python.exe" -m pip install torch==2.7.1 torchaudio==2.7.1 --index-url https://download.pytorch.org/whl/cu126
".learn-env\Scripts\python.exe" -m pip install numpy
echo.
echo Termine. Relance Syne Visualizer.
pause
