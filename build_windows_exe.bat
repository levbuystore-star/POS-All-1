@echo off
title Build Nexora POS Windows EXE
echo Installing dependencies and PyInstaller...
pip install -r requirements.txt pyinstaller
echo Building standalone Nexora_POS.exe with custom icon...
pyinstaller --noconfirm --onefile --name Nexora_POS ^
  --icon="frontend/logo.ico" ^
  --add-data "frontend;frontend" ^
  --hidden-import "pymysql" ^
  --hidden-import "sqlalchemy.sql.default_comparator" ^
  desktop_launcher.py
echo.
echo Done! Your EXE is inside dist\Nexora_POS.exe
pause
