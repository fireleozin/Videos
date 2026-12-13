@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === Instalando o app de cortes ===
where python >nul 2>nul || (echo Python nao encontrado. Instale o Python 3.12 em python.org marcando "Add python.exe to PATH". & pause & exit /b 1)
where ffmpeg >nul 2>nul || (echo Instalando FFmpeg... & winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements)
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
echo.
echo === Pronto! Agora abra o iniciar.bat ===
pause
