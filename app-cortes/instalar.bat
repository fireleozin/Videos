@echo off
setlocal EnableExtensions
chcp 65001 >nul
title Destaq - instalar / atualizar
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
rem versao "pronta" (versao.json do repositorio aponta o commit exato); sem ela, usa a ponta do ramo
rem repositorio privado: a chave de leitura do GitHub fica em github_token.txt (uma por pessoa; nunca mostrar em print)
set "GHTOKEN="
if exist "%RAIZ%\github_token.txt" set /p GHTOKEN=<"%RAIZ%\github_token.txt"
set "VJ=%RAIZ%\tmp\versao.json"
where curl >nul 2>nul || (echo Este Windows nao tem o curl. Atualize o Windows 10/11 e tente de novo. & pause & exit /b 1)
:versao
if defined GHTOKEN for /f "tokens=1" %%T in ("%GHTOKEN%") do set "GHTOKEN=%%T"
set "VERSAO="
set "COMMIT="
set "HTTP=000"
set "CURLAUTH="
if defined GHTOKEN set CURLAUTH=-H "Authorization: Bearer %GHTOKEN%" -H "User-Agent: EstudioDeCortes"
set "URLVERSAO=https://raw.githubusercontent.com/fireleozin/Videos/%RAMO%/app-cortes/versao.json"
if defined GHTOKEN set "URLVERSAO=https://api.github.com/repos/fireleozin/Videos/contents/app-cortes/versao.json?ref=%RAMO%"
del /q "%VJ%" 2>nul
for /f %%C in ('curl -s -L %CURLAUTH% -H "Accept: application/vnd.github.raw" -o "%VJ%" -w "%%{http_code}" "%URLVERSAO%"') do set "HTTP=%%C"
if "%HTTP%"=="200" for /f "usebackq tokens=1,2" %%A in (`powershell -NoProfile -Command "try { $v = Get-Content -Raw -LiteralPath $env:VJ | ConvertFrom-Json; $v.versao + ' ' + $v.commit } catch { '' }"`) do (
  set "VERSAO=%%A"
  set "COMMIT=%%B"
)
if "%HTTP%"=="000" (
  echo.
  echo  Sem internet agora ^(nao consegui falar com o GitHub^). Confira a conexao e abra este instalador de novo.
  echo.
  pause
  exit /b 1
)
if defined COMMIT if defined GHTOKEN if not exist "%RAIZ%\github_token.txt" (
  >"%RAIZ%\github_token.txt" call echo %%GHTOKEN%%
)
if not defined COMMIT if defined GHTOKEN if not "%HTTP%"=="401" if not "%HTTP%"=="403" if not "%HTTP%"=="404" (
  echo.
  echo  O GitHub nao respondeu direito agora ^(codigo %HTTP%^). Sua chave continua guardada. Tente de novo mais tarde.
  echo.
  pause
  exit /b 1
)
if not defined COMMIT (
  if defined GHTOKEN (
    echo.
    echo  A chave do GitHub nao funcionou ^(errada, vencida ou sem acesso ao repositorio^). Vamos tentar outra.
    del /q "%RAIZ%\github_token.txt" 2>nul
    set "GHTOKEN="
  )
  echo.
  echo  O codigo do app fica num repositorio privado do GitHub. Cole aqui a chave de leitura que voce recebeu
  echo  ^(comeca com github_pat_^) e aperte Enter. Nao tire print desta tela.
  set /p "GHTOKEN=Chave: "
  if not defined GHTOKEN (
    echo  Sem a chave nao da para baixar o app. Feche e abra este instalador quando tiver a chave.
    pause
    exit /b 1
  )
  goto versao
)
set "CODIGO=https://codeload.github.com/fireleozin/Videos/zip/%COMMIT%"
if defined GHTOKEN set "CODIGO=https://api.github.com/repos/fireleozin/Videos/zipball/%COMMIT%"

echo.
echo ===== Destaq: instalando em %RAIZ% =====
echo (tudo fica nesta pasta; nada vai para o disco C:)
echo.

curl -s -m 5 http://127.0.0.1:8765/api/sistema 2>nul | findstr /C:"credencial_ok" >nul && (
  echo.
  echo  O Destaq ^(antigo Estudio de Cortes^) ainda esta rodando ^(as vezes escondido, terminando uma analise, um video ou as referencias^).
  echo  Se o app ja estiver instalado, atualize por dentro dele: Configuracoes ^> Atualizacoes.
  echo  Para fechar e usar este instalador:
  echo   - clique na setinha ao lado do relogio do Windows, no icone do Destaq, e escolha Sair;
  echo   - se ele abriu com uma janela preta, feche essa janela.
  echo  Depois abra este arquivo de novo.
  echo.
  pause
  exit /b 1
)
where curl >nul 2>nul || (echo Este Windows nao tem o curl. Atualize o Windows 10/11 e tente de novo. & pause & exit /b 1)

echo [1/6] Baixando o programa %VERSAO%...
if exist "%RAIZ%\tmp\codigo" rmdir /s /q "%RAIZ%\tmp\codigo"
mkdir "%RAIZ%\tmp\codigo"
curl -L --fail --retry 3 %CURLAUTH% -o "%RAIZ%\tmp\codigo.zip" "%CODIGO%" || (echo Falha ao baixar o programa. Confira a internet. & pause & exit /b 1)
set "GHTOKEN="
set "CURLAUTH="
tar -xf "%RAIZ%\tmp\codigo.zip" -C "%RAIZ%\tmp\codigo" || (echo Falha ao abrir o pacote. & pause & exit /b 1)
set "ORIGEM="
for /d %%D in ("%RAIZ%\tmp\codigo\*") do set "ORIGEM=%%D\app-cortes"
if not exist "%ORIGEM%\cortes_app" (echo Pacote do programa incompleto. & pause & exit /b 1)
rem dados, marca e regras.md da usuaria nunca sao sobrescritos
robocopy "%ORIGEM%" "%RAIZ%\app" /E /XD dados marca node_modules /XF regras.md /NFL /NDL /NJH /NJS /NP >nul
if not exist "%RAIZ%\app\regras.md" copy /y "%ORIGEM%\regras.md" "%RAIZ%\app\regras.md" >nul
rem 1.7.2: as referencias do Danilo sairam do app (vao no pacote do canal); o robocopy nao apaga as antigas
del /q "%RAIZ%\app\referencias_iniciais\danilo_*.json" >nul 2>nul
rem o instalar.bat novo so troca no fim (o Windows le o .bat enquanto ele roda)
copy /y "%ORIGEM%\instalar.bat" "%RAIZ%\instalar.novo" >nul 2>nul
copy /y "%ORIGEM%\iniciar.bat" "%RAIZ%\Abrir Destaq.bat" >nul
if exist "%RAIZ%\Abrir Destaq.bat" del /q "%RAIZ%\Abrir Estudio de Cortes.bat" 2>nul
copy /y "%ORIGEM%\entrar_claude.bat" "%RAIZ%\Entrar no Claude.bat" >nul
copy /y "%ORIGEM%\desinstalar.bat" "%RAIZ%\desinstalar.bat" >nul
rmdir /s /q "%RAIZ%\tmp\codigo"
del /q "%RAIZ%\tmp\codigo.zip"

echo [2/6] Preparando o Python (fica em %RAIZ%\python)...
if not exist "%RAIZ%\ferramentas\uv\uv.exe" (
  curl -L --fail --retry 3 -o "%RAIZ%\tmp\uv.zip" "https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip" || (echo Falha ao baixar o uv. & pause & exit /b 1)
  mkdir "%RAIZ%\ferramentas\uv" 2>nul
  tar -xf "%RAIZ%\tmp\uv.zip" -C "%RAIZ%\ferramentas\uv"
  del /q "%RAIZ%\tmp\uv.zip"
)
uv python install 3.12 || (echo Falha ao instalar o Python. & pause & exit /b 1)
if not exist "%RAIZ%\venv\Scripts\python.exe" uv venv "%RAIZ%\venv" --python 3.12 || (echo Falha ao criar o ambiente. & pause & exit /b 1)

echo [3/6] Instalando as bibliotecas (pode levar alguns minutos)...
uv pip install --python "%RAIZ%\venv\Scripts\python.exe" -r "%RAIZ%\app\requirements.txt" || (echo Falha ao instalar as bibliotecas. & pause & exit /b 1)

echo [4/6] Baixando FFmpeg, Claude Code e o modelo de transcricao...
pushd "%RAIZ%\app"
"%RAIZ%\venv\Scripts\python.exe" -m cortes_app.instalador "%RAIZ%" || (popd & echo Falha nas ferramentas. & pause & exit /b 1)
popd

echo [5/6] Criando o atalho "Destaq" (Area de Trabalho e Menu Iniciar)...
pushd "%RAIZ%\app"
"%RAIZ%\venv\Scripts\python.exe" -m cortes_app.instalador "%RAIZ%" --atalhos || echo    Nao consegui criar o atalho agora. O app abre pelo "Abrir Destaq.bat".
popd
if defined COMMIT (> "%RAIZ%\versao_instalada.json" echo {"versao":"%VERSAO%","commit":"%COMMIT%"})

echo [6/6] Login do Claude
if exist "%RAIZ%\claude-config\.credentials.json" (
  echo    Claude ja conectado.
) else (
  echo    Para usar a assinatura do Claude, entre com a sua conta. O navegador vai abrir: entre e clique em Autorizar.
  echo    ^(Quem vai usar a chave da API ou o modo Sem IA pode responder N; da para entrar depois pelo app.^)
  choice /C SN /M "   Entrar no Claude agora"
  if not errorlevel 2 (
    setlocal
    set "USERPROFILE=%CORTES_PERFIL_ORIGINAL%"
    set "APPDATA=%CORTES_APPDATA_ORIGINAL%"
    set "LOCALAPPDATA=%CORTES_LOCALAPPDATA_ORIGINAL%"
    set "ANTHROPIC_API_KEY="
    "%RAIZ%\ferramentas\claude\claude.exe" auth login --claudeai
    endlocal
  ) else (
    rem respondeu N: o app comeca no modo Sem IA; o Claude e um extra, liga depois em Configuracoes
    pushd "%RAIZ%\app"
    "%RAIZ%\venv\Scripts\python.exe" -c "from cortes_app import config as c; d = c.carregar(); d['acesso_claude'] = 'offline'; c.salvar(d)" >nul 2>&1
    popd
    echo    Combinado: o app comeca no modo Sem IA ^(gratis, tudo no seu PC^). Da para ligar o Claude depois em Configuracoes.
  )
)

echo.
echo  Pronto! O Destaq vai abrir agora.
echo  Das proximas vezes, abra pelo atalho "Destaq" na Area de Trabalho ou no Menu Iniciar.
echo  Atualizacoes: o proprio app avisa e atualiza (Configuracoes ^> Atualizacoes).
echo.
pushd "%RAIZ%\app"
start "" "%RAIZ%\venv\Scripts\pythonw.exe" -m cortes_app.inicio
popd
if exist "%RAIZ%\instalar.novo" (
  move /y "%RAIZ%\instalar.novo" "%RAIZ%\instalar.bat" >nul
  timeout /t 8 >nul
  exit /b 0
)
timeout /t 8 >nul
