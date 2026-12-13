@echo off
setlocal EnableExtensions
chcp 65001 >nul
title Estudio de Cortes - instalar / atualizar
set "RAIZ=%~dp0"
if "%RAIZ:~-1%"=="\" set "RAIZ=%RAIZ:~0,-1%"
if "%RAIZ:~2%"=="" (
  echo.
  echo  Nao instale na raiz do disco. Crie uma pasta, por exemplo D:\CortesApp, e coloque este arquivo nela.
  echo.
  pause
  exit /b 1
)
if /I "%RAIZ:~0,2%"=="C:" if not exist "%RAIZ%\aceito_disco_c.txt" (
  echo.
  echo  ATENCAO: esta pasta esta no disco C:.
  echo  O recomendado e usar outro disco, por exemplo D:\CortesApp, porque o app ocupa varios GB.
  echo  Se este PC nao tiver outro disco, pode instalar no C: mesmo.
  echo.
  choice /C SN /M "Instalar mesmo assim no disco C"
  if errorlevel 2 exit /b 1
  echo ok> "%RAIZ%\aceito_disco_c.txt"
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

set "RAMO=claude/viral-shorts-cuts-y1hbv5"
set "CODIGO=https://codeload.github.com/fireleozin/Videos/zip/refs/heads/%RAMO%"

echo.
echo ===== Estudio de Cortes: instalando em %RAIZ% =====
echo (tudo fica nesta pasta; nada vai para o disco C:)
echo.

netstat -ano | findstr /R /C:"127.0.0.1:8765 .*LISTENING" >nul 2>nul && (
  echo.
  echo  O Estudio de Cortes esta aberto. Feche a janela preta do app antes de atualizar e abra este arquivo de novo.
  echo.
  pause
  exit /b 1
)
where curl >nul 2>nul || (echo Este Windows nao tem o curl. Atualize o Windows 10/11 e tente de novo. & pause & exit /b 1)

echo [1/5] Baixando o programa...
if exist "%RAIZ%\tmp\codigo" rmdir /s /q "%RAIZ%\tmp\codigo"
mkdir "%RAIZ%\tmp\codigo"
curl -L --fail --retry 3 -o "%RAIZ%\tmp\codigo.zip" "%CODIGO%" || (echo Falha ao baixar o programa. Confira a internet. & pause & exit /b 1)
tar -xf "%RAIZ%\tmp\codigo.zip" -C "%RAIZ%\tmp\codigo" || (echo Falha ao abrir o pacote. & pause & exit /b 1)
set "ORIGEM="
for /d %%D in ("%RAIZ%\tmp\codigo\*") do set "ORIGEM=%%D\app-cortes"
if not exist "%ORIGEM%\cortes_app" (echo Pacote do programa incompleto. & pause & exit /b 1)
rem dados, marca e regras.md da usuaria nunca sao sobrescritos
robocopy "%ORIGEM%" "%RAIZ%\app" /E /XD dados marca node_modules /XF regras.md /NFL /NDL /NJH /NJS /NP >nul
if not exist "%RAIZ%\app\regras.md" copy /y "%ORIGEM%\regras.md" "%RAIZ%\app\regras.md" >nul
rem o instalar.bat novo so troca no fim (o Windows le o .bat enquanto ele roda)
copy /y "%ORIGEM%\instalar.bat" "%RAIZ%\instalar.novo" >nul 2>nul
copy /y "%ORIGEM%\iniciar.bat" "%RAIZ%\Abrir Estudio de Cortes.bat" >nul
copy /y "%ORIGEM%\entrar_claude.bat" "%RAIZ%\Entrar no Claude.bat" >nul
rmdir /s /q "%RAIZ%\tmp\codigo"
del /q "%RAIZ%\tmp\codigo.zip"

echo [2/5] Preparando o Python (fica em %RAIZ%\python)...
if not exist "%RAIZ%\ferramentas\uv\uv.exe" (
  curl -L --fail --retry 3 -o "%RAIZ%\tmp\uv.zip" "https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip" || (echo Falha ao baixar o uv. & pause & exit /b 1)
  mkdir "%RAIZ%\ferramentas\uv" 2>nul
  tar -xf "%RAIZ%\tmp\uv.zip" -C "%RAIZ%\ferramentas\uv"
  del /q "%RAIZ%\tmp\uv.zip"
)
uv python install 3.12 || (echo Falha ao instalar o Python. & pause & exit /b 1)
if not exist "%RAIZ%\venv\Scripts\python.exe" uv venv "%RAIZ%\venv" --python 3.12 || (echo Falha ao criar o ambiente. & pause & exit /b 1)

echo [3/5] Instalando as bibliotecas (pode levar alguns minutos)...
uv pip install --python "%RAIZ%\venv\Scripts\python.exe" -r "%RAIZ%\app\requirements.txt" || (echo Falha ao instalar as bibliotecas. & pause & exit /b 1)

echo [4/5] Baixando FFmpeg, Claude Code e o modelo de transcricao...
pushd "%RAIZ%\app"
"%RAIZ%\venv\Scripts\python.exe" -m cortes_app.instalador "%RAIZ%" || (popd & echo Falha nas ferramentas. & pause & exit /b 1)
popd

echo [5/5] Pronto!
echo.
echo  - Para abrir o app: clique duas vezes em "Abrir Estudio de Cortes.bat" (nesta pasta).
echo  - Para usar sua assinatura do Claude: abra "Entrar no Claude.bat" uma vez e faca o login.
echo  - Para atualizar no futuro: abra este instalar.bat de novo (seus lotes e configuracoes ficam).
echo.
if exist "%RAIZ%\instalar.novo" (
  move /y "%RAIZ%\instalar.novo" "%RAIZ%\instalar.bat" >nul
  pause
  exit /b 0
)
pause
