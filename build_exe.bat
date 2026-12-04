@echo off
cd /d "%~dp0"
"%~dp0.venv\Scripts\pyinstaller.exe" --noconfirm --clean --onefile --windowed --name "3D_Devis" --icon="app\ui\icon.ico" --add-data "app\ui;app\ui" main.py
echo.
echo Compilation terminee : dist\3D_Devis.exe
pause
