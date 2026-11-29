@echo off
cd /d "%~dp0"
echo Installation de Syne Visualizer...
python -m pip install -r requirements.txt
echo.
echo Termine. Double-clique sur "Syne Visualizer.vbs" pour lancer.
pause
