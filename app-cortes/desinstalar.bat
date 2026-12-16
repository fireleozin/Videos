@echo off
setlocal EnableExtensions
chcp 65001 >nul
title Desinstalar o Estudio de Cortes
rem roda a partir de uma copia fora da pasta do app (senao o Windows nao deixa apagar a pasta)
set "RAIZ=%~dp0"
if "%RAIZ:~-1%"=="\" set "RAIZ=%RAIZ:~0,-1%"
if /I not "%~1"=="--copia" (
  copy /y "%~f0" "%TEMP%\desinstalar_estudio.bat" >nul
  start "" "%TEMP%\desinstalar_estudio.bat" --copia "%RAIZ%"
  exit /b 0
)
set "RAIZ=%~2"
if not exist "%RAIZ%\app\cortes_app" (echo Nao achei o Estudio de Cortes em %RAIZ%. & pause & exit /b 1)
echo.
echo  Desinstalar o Estudio de Cortes de %RAIZ%
echo.
choice /C SN /M "Tem certeza"
if errorlevel 2 exit /b 0
curl -s -m 5 http://127.0.0.1:8765/api/sistema 2>nul | findstr /C:"credencial_ok" >nul && (
  echo.
  echo  Feche o app antes: icone perto do relogio do Windows ^> Sair. Depois abra este arquivo de novo.
  pause
  exit /b 1
)
set "GUARDAR=N"
if exist "%RAIZ%\app\dados\lotes" (
  echo.
  echo  Quer guardar os lotes e os videos prontos? Eles vao para %RAIZ%_guardado\dados
  choice /C SN /M "Guardar"
  if not errorlevel 2 set "GUARDAR=S"
)
if "%GUARDAR%"=="S" (
  if exist "%RAIZ%_guardado\dados" (
    echo.
    echo  Ja existe %RAIZ%_guardado\dados. Renomeie ou mova essa pasta e abra este arquivo de novo.
    pause
    exit /b 1
  )
  mkdir "%RAIZ%_guardado" 2>nul
  move "%RAIZ%\app\dados" "%RAIZ%_guardado\dados" >nul
  if not exist "%RAIZ%_guardado\dados" (
    echo.
    echo  Nao consegui guardar os lotes ^(algum arquivo esta em uso^). Nada foi apagado.
    echo  Feche o app, reinicie o PC se precisar, e abra este arquivo de novo.
    pause
    exit /b 1
  )
)
powershell -NoProfile -Command "$s=New-Object -ComObject WScript.Shell; foreach($p in @($s.SpecialFolders('Desktop'),$s.SpecialFolders('Programs'),$s.SpecialFolders('Startup'))){ Get-ChildItem -LiteralPath $p -Filter 'Est*dio de Cortes.lnk' -ErrorAction SilentlyContinue | Remove-Item -ErrorAction SilentlyContinue }; Remove-Item -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\EstudioDeCortes' -Recurse -ErrorAction SilentlyContinue"
cd /d "%TEMP%"
rmdir /s /q "%RAIZ%"
echo.
if exist "%RAIZ%" (echo  Alguns arquivos estavam em uso e ficaram em %RAIZ%. Reinicie o PC e apague a pasta.) else (echo  Estudio de Cortes desinstalado.)
echo.
pause
(goto) 2>nul & del "%~f0"
