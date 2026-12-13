@echo off
setlocal EnableExtensions
chcp 65001 >nul
title Entrar no Claude (assinatura)
set "RAIZ=%~dp0"
if "%RAIZ:~-1%"=="\" set "RAIZ=%RAIZ:~0,-1%"
if exist "%RAIZ%\cortes_app" for %%I in ("%RAIZ%\..") do set "RAIZ=%%~fI"
if "%RAIZ:~2%"=="" (
  echo.
  echo  Nao instale na raiz do disco. Crie uma pasta, por exemplo D:\CortesApp, e coloque este arquivo nela.
  echo.
  pause
  exit /b 1
)
if /I "%RAIZ:~0,2%"=="C:" if not exist "%RAIZ%\aceito_disco_c.txt" (
  echo.
  echo  Esta pasta esta no disco C: e a instalacao nao foi confirmada para ele.
  echo  Abra o instalar.bat desta pasta primeiro.
  echo.
  pause
  exit /b 1
)
rem --- Regra 0: tudo do app no mesmo disco desta pasta (D:), nada no C: ---
set "TEMP=%RAIZ%\tmp"
set "TMP=%RAIZ%\tmp"
set "UV_CACHE_DIR=%RAIZ%\cache\uv"
set "UV_PYTHON_INSTALL_DIR=%RAIZ%\python"
set "UV_PYTHON_PREFERENCE=only-managed"
set "UV_PYTHON_INSTALL_REGISTRY=0"
set "UV_PYTHON_INSTALL_BIN=0"
set "UV_PYTHON_BIN_DIR=%RAIZ%\python\bin"
set "UV_TOOL_DIR=%RAIZ%\cache\uv-tools"
set "DISABLE_AUTOUPDATER=1"
set "PIP_CACHE_DIR=%RAIZ%\cache\pip"
set "HF_HOME=%RAIZ%\cache\huggingface"
set "HF_HUB_DISABLE_XET=1"
set "HF_HUB_DISABLE_SYMLINKS_WARNING=1"
set "HF_HUB_DISABLE_TELEMETRY=1"
set "HF_HUB_VERBOSITY=error"
set "XDG_CACHE_HOME=%RAIZ%\cache"
set "DENO_DIR=%RAIZ%\cache\deno"
set "CLAUDE_CONFIG_DIR=%RAIZ%\claude-config"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
if not defined CORTES_PERFIL_ORIGINAL set "CORTES_PERFIL_ORIGINAL=%USERPROFILE%"
if not defined CORTES_APPDATA_ORIGINAL set "CORTES_APPDATA_ORIGINAL=%APPDATA%"
if not defined CORTES_LOCALAPPDATA_ORIGINAL set "CORTES_LOCALAPPDATA_ORIGINAL=%LOCALAPPDATA%"
set "USERPROFILE=%RAIZ%\perfil"
set "APPDATA=%RAIZ%\perfil\AppData\Roaming"
set "LOCALAPPDATA=%RAIZ%\perfil\AppData\Local"
set "PATH=%RAIZ%\venv\Scripts;%RAIZ%\ferramentas\ffmpeg\bin;%RAIZ%\ferramentas\claude;%RAIZ%\ferramentas\deepfilter;%RAIZ%\ferramentas\uv;%PATH%"
for %%P in (tmp cache perfil\AppData\Roaming perfil\AppData\Local claude-config ferramentas) do if not exist "%RAIZ%\%%P" mkdir "%RAIZ%\%%P"

if not exist "%RAIZ%\ferramentas\claude\claude.exe" (echo O Claude Code ainda nao foi baixado. Abra o instalar.bat primeiro. & pause & exit /b 1)
echo.
echo  Vai abrir o Claude Code. Faca assim:
echo   1) Se perguntar o tema, aperte Enter.
echo   2) Escolha "Claude account with subscription" (sua assinatura) e aperte Enter.
echo   3) O navegador abre: entre na sua conta do Claude e clique em Autorizar.
echo   4) Quando aparecer a tela de conversa do Claude, digite /exit e aperte Enter.
echo  Depois disso o app passa a usar sua assinatura sozinho.
echo.
pause
cd /d "%RAIZ%\claude-config"
"%RAIZ%\ferramentas\claude\claude.exe"
echo.
echo  Pronto. Pode fechar esta janela.
pause
