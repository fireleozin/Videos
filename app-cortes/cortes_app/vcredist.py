"""Visual C++ Redistributable (x64) da Microsoft: exigido pelos modelos de voz (Chatterbox, VoxCPM2) e pelo VoiceStudio
(o PyTorch e as bibliotecas deles usam vcruntime140.dll, vcruntime140_1.dll e msvcp140.dll do Windows).

REGRA 0 (nada no C:): este é o ÚNICO item que vai para o C: (exceção aprovada em 15/12, ver CLAUDE.md). São ~25 MB
e não tem como ficar em outro disco: o Windows instala esses arquivos no System32. O app sempre pede confirmação.
O instalador é baixado na pasta temporária do app (D:), conferido (assinatura digital válida da Microsoft
Corporation), rodado com /install /passive /norestart e apagado depois.

Fora do Windows tudo aqui é "não precisa" (os testes do Linux simulam o Windows trocando as funções _windows,
_dlls_faltando, _baixar, _assinatura e _rodar_instalador).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

from . import config

URL = "https://aka.ms/vs/17/release/vc_redist.x64.exe"
DLLS = ("vcruntime140.dll", "vcruntime140_1.dll", "msvcp140.dll")
CHAVE_REGISTRO = r"SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64"
TAMANHO_MB = 25
MAX_BYTES = 80 * 1024 * 1024           # o instalador tem ~25 MB: muito mais que isso não é ele
ASSINANTE = "Microsoft Corporation"
# 0 = instalado; 1638 = já tem uma versão igual ou mais nova; 3010 = instalado, o Windows pede reiniciar
CODIGOS_OK = {0: False, 1638: False, 3010: True}
CODIGOS_CANCELADO = {1602, 1223, -2147023673}    # a pessoa recusou a janela do Windows (controle de conta)
TIMEOUT = 15 * 60

MOTIVO = ("Os modelos de voz no PC (Chatterbox, VoxCPM2 e VoiceStudio) precisam de um componente pequeno e oficial "
          f"da Microsoft, o “Visual C++ Redistributable” (~{TAMANHO_MB} MB), que este PC ainda não tem.")
EXPLICACAO = (MOTIVO + " Ele é instalado pelo próprio Windows e fica no disco C: do Windows (é o único item fora da "
              "pasta do app). O app baixa direto da Microsoft, confere a assinatura "
              "digital e instala. Pode aparecer uma janela do Windows pedindo permissão: é só aceitar.")
SEM_ELE = ("O modelo de voz não foi instalado: sem o componente da Microsoft (Visual C++ Redistributable) ele não "
           "funciona neste PC. Quando quiser, clique em Instalar de novo e aceite o componente.")

# 1.6.1: a transcrição (ctranslate2) e o detector de placas (onnxruntime) também usam essas DLLs
MSG_DLL = ("Falta um componente do Windows (o “Visual C++” da Microsoft) para {o_que}. Na tela Hoje, clique em "
           "“Instalar” no aviso do componente da Microsoft e tente de novo.")


def mensagem_dll(erro: BaseException, o_que: str) -> str | None:
    """Mensagem simples quando o erro é de DLL que não carregou (falta o Visual C++); None se não parece ser isso."""
    txt = f"{type(erro).__name__}: {erro}".lower()
    parece = any(p in txt for p in ("dll load failed", ".dll", "vcruntime", "msvcp", "specified module could not be found",
                                    "módulo especificado", "winerror 126", "winerror 193"))
    if not parece and not (isinstance(erro, (OSError, ImportError)) and falta()):
        return None
    return MSG_DLL.format(o_que=o_que)


_trava = threading.Lock()
_estado = {"rodando": False, "etapa": "", "erro": None, "reiniciar": False, "codigo": None}


# ---------------------------------------------------------------- conferir
def _windows() -> bool:
    return os.name == "nt"


def _system32() -> Path:
    raiz = Path(os.environ.get("SystemRoot") or os.environ.get("windir") or r"C:\Windows")
    if sys.maxsize <= 2 ** 32 and (raiz / "Sysnative").is_dir():   # Python 32 bits: o System32 de verdade
        return raiz / "Sysnative"
    return raiz / "System32"


def _dlls_faltando() -> list:
    pasta = _system32()
    return [d for d in DLLS if not (pasta / d).is_file()]


def _registro() -> dict | None:
    """{"instalado": bool, "versao": str} da chave do registro, ou None se não existir."""
    try:
        import winreg  # noqa: PLC0415
    except ImportError:
        return None
    for extra in (getattr(winreg, "KEY_WOW64_64KEY", 0), getattr(winreg, "KEY_WOW64_32KEY", 0)):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, CHAVE_REGISTRO, 0, winreg.KEY_READ | extra) as k:
                inst = winreg.QueryValueEx(k, "Installed")[0]
                try:
                    versao = str(winreg.QueryValueEx(k, "Version")[0])
                except OSError:
                    versao = ""
                return {"instalado": int(inst) == 1, "versao": versao}
        except OSError:
            continue
    return None


def falta() -> bool:
    """True se for Windows e faltar alguma das DLLs no System32. Fora do Windows: sempre False (não precisa).
    Vale o que está no disco: o registro dizendo "instalado" sem as DLLs (instalação quebrada) conta como faltando."""
    if not _windows():
        return False
    try:
        return bool(_dlls_faltando())
    except OSError:
        return False          # não deu para olhar: não trava a instalação (o motor avisa se não abrir)


def estado() -> dict:
    with _trava:
        e = dict(_estado)
    windows = _windows()
    faltando = []
    if windows:
        try:
            faltando = _dlls_faltando()
        except OSError:
            faltando = []
    reg = _registro() if windows else None
    return {"windows": windows, "falta": bool(faltando), "faltando": faltando, "registro": reg,
            "tamanho_mb": TAMANHO_MB, "explicacao": EXPLICACAO, "sem_ele": SEM_ELE, **e}


# ---------------------------------------------------------------- instalar
def _pasta_tmp() -> Path:
    p = config.DADOS / "tmp" / "vcredist"          # Regra 0: o download fica no disco do app (D:)
    p.mkdir(parents=True, exist_ok=True)
    return p


def _host_ok(url: str) -> bool:
    h = (urllib.parse.urlsplit(url).hostname or "").lower()
    return h == "aka.ms" or h == "microsoft.com" or h.endswith(".microsoft.com")


def _baixar(destino: Path) -> None:
    parcial = destino.with_name(destino.name + ".parcial")
    try:
        _baixar_parcial(parcial)
    except BaseException:
        parcial.unlink(missing_ok=True)       # erro, internet caiu ou grande demais: não sobra lixo na pasta do app
        raise
    os.replace(parcial, destino)


def _baixar_parcial(parcial: Path) -> None:
    req = urllib.request.Request(URL, headers={"User-Agent": "EstudioDeCortes"})
    with urllib.request.urlopen(req, timeout=120) as r:
        if not _host_ok(r.geturl()):
            raise RuntimeError("o download foi desviado para um endereço que não é da Microsoft. Cancelado.")
        total = 0
        with open(parcial, "wb") as f:
            while True:
                bloco = r.read(1 << 20)
                if not bloco:
                    break
                total += len(bloco)
                if total > MAX_BYTES:
                    raise RuntimeError("o arquivo veio grande demais para ser o instalador da Microsoft. Cancelado.")
                f.write(bloco)
    if total < 1024 * 1024:
        raise RuntimeError("o arquivo veio pequeno demais (download incompleto). Tente de novo.")


def _powershell() -> str:
    achado = shutil.which("powershell") or shutil.which("powershell.exe")
    if achado:
        return achado
    return str(_system32() / "WindowsPowerShell" / "v1.0" / "powershell.exe")


def _env_ps(arquivo: Path) -> dict:
    env = dict(os.environ)
    env["CORTES_ARQ"] = str(arquivo)                       # o caminho vai pela variável: sem problema de aspas/acentos
    cache = _pasta_tmp() / "ps"
    cache.mkdir(exist_ok=True)
    env["PSModuleAnalysisCachePath"] = str(cache / "ModuleAnalysisCache")   # Regra 0: o cache do PowerShell no D:
    env["TEMP"] = env["TMP"] = str(_pasta_tmp())
    return env


def _assinatura(arquivo: Path) -> tuple:
    """(status, assinante) pelo Get-AuthenticodeSignature do Windows."""
    cmd = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
           "$s = Get-AuthenticodeSignature -LiteralPath $env:CORTES_ARQ; "
           "Write-Output ([string]$s.Status); "
           "if ($s.SignerCertificate) { Write-Output $s.SignerCertificate.Subject } else { Write-Output '' }")
    r = subprocess.run([_powershell(), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", cmd],
                       capture_output=True, timeout=120, env=_env_ps(arquivo),
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    linhas = [ln.strip() for ln in r.stdout.decode("utf-8", "replace").splitlines() if ln.strip()]
    return (linhas[0] if linhas else ""), (linhas[1] if len(linhas) > 1 else "")


def assinatura_ok(status: str, assinante: str) -> bool:
    """Só vale assinatura VÁLIDA cujo titular é a Microsoft Corporation (O=Microsoft Corporation no certificado)."""
    return status.strip().lower() == "valid" and ASSINANTE.lower() in (assinante or "").lower()


def _rodar_instalador(arquivo: Path, log: Path) -> int:
    """Roda o instalador (ele mesmo pede a permissão do Windows). Devolve o código de saída."""
    args = [str(arquivo), "/install", "/passive", "/norestart", "/log", str(log)]
    try:
        return subprocess.run(args, timeout=TIMEOUT, env=_env_ps(arquivo)).returncode
    except OSError as e:
        if getattr(e, "winerror", None) != 740:          # 740 = precisa de administrador: pede pelo Windows
            raise
    cmd = ("$p = Start-Process -FilePath $env:CORTES_ARQ -ArgumentList '/install','/passive','/norestart' "
           "-Verb RunAs -Wait -PassThru; exit $p.ExitCode")
    r = subprocess.run([_powershell(), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", cmd],
                       capture_output=True, timeout=TIMEOUT, env=_env_ps(arquivo),
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0 and b"cancel" in (r.stderr or b"").lower():
        return 1223
    return r.returncode


def _etapa(txt: str) -> None:
    with _trava:
        _estado["etapa"] = txt


def _instalar() -> None:
    arq = _pasta_tmp() / "vc_redist.x64.exe"
    erro, reiniciar, codigo = None, False, None
    try:
        _etapa("Baixando o componente da Microsoft (~25 MB)")
        arq.unlink(missing_ok=True)
        _baixar(arq)
        _etapa("Conferindo a assinatura digital da Microsoft")
        status, assinante = _assinatura(arq)
        if not assinatura_ok(status, assinante):
            raise RuntimeError("a assinatura digital do arquivo não é da Microsoft (ou não é válida), então ele não "
                               "foi instalado. Tente de novo mais tarde.")
        _etapa("Instalando (aceite a janela do Windows, se ela aparecer)")
        codigo = _rodar_instalador(arq, _pasta_tmp() / f"instalacao_{int(time.time())}.log")
        if codigo in CODIGOS_CANCELADO:
            raise RuntimeError("a instalação foi cancelada na janela do Windows. " + SEM_ELE.split(": ", 1)[1])
        if codigo not in CODIGOS_OK:
            raise RuntimeError(f"o instalador da Microsoft terminou com erro (código {codigo}).")
        reiniciar = CODIGOS_OK[codigo]
        if _dlls_faltando() and not reiniciar:
            raise RuntimeError("o instalador terminou, mas os arquivos ainda não apareceram no Windows. "
                               "Reinicie o PC e tente de novo.")
    except subprocess.TimeoutExpired:
        erro = "O instalador da Microsoft demorou demais e foi interrompido. Tente de novo."
    except Exception as e:  # noqa: BLE001
        msg = str(e) or type(e).__name__
        erro = "Não deu para instalar o componente da Microsoft: " + msg
    finally:
        try:
            arq.unlink(missing_ok=True)
        except OSError:
            pass
        with _trava:
            _estado.update(rodando=False, etapa="", erro=erro, reiniciar=reiniciar, codigo=codigo)


def instalar(confirmo: bool) -> dict:
    """Começa a instalação em segundo plano (só com a confirmação da pessoa). Devolve o estado."""
    if not confirmo:
        raise PermissionError("Confirme antes: o componente vai para o disco C:.")
    if not falta():
        with _trava:
            _estado.update(erro=None)
        return estado()
    with _trava:
        ja_rodando = _estado["rodando"]
        if not ja_rodando:
            _estado.update(rodando=True, etapa="Preparando", erro=None, reiniciar=False, codigo=None)
    if not ja_rodando:
        threading.Thread(target=_instalar, daemon=True, name="vcredist-instalar").start()
    return estado()


def esperar(timeout: float = TIMEOUT) -> dict:
    """Espera a instalação em andamento terminar (para testes e uso interno)."""
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        with _trava:
            if not _estado["rodando"]:
                break
        time.sleep(0.05)
    return estado()
