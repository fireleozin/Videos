"""Abre o Estúdio de Cortes como um programa normal: sem janela preta, com ícone perto do relógio do Windows.

Atalho da Área de Trabalho / Menu Iniciar:  <RAIZ>\\venv\\Scripts\\pythonw.exe -m cortes_app.inicio
(pasta de trabalho <RAIZ>\\app). Também funciona com python.exe (útil para ver erros).

- Prepara as mesmas variáveis de ambiente que o iniciar.bat (regra 0: tudo no disco do app, nada no C:).
- Uma instância só: se o app já está aberto, só mostra a janela.
- Ícone na bandeja: Abrir, Verificar atualizações, Sair.
- Fechar a janela fecha o app (a página manda um sinal a cada 20 s). Se houver vídeo sendo processado, o app
  avisa e só fecha quando terminar.
"""
import os
import sys
import threading
import time
from pathlib import Path

APP = Path(__file__).resolve().parent.parent          # <RAIZ>\app
RAIZ = APP.parent
PORTA = 8765
SEM_SINAL_S = 600            # sem sinal da página por 10 min (aba dormindo, janela fechada sem aviso): fecha
SEM_SINAL_FECHOU_S = 20      # a página avisou que fechou (pagehide): fecha em ~20 s se ela não voltar


def preparar_ambiente() -> None:
    """Mesmo ambiente do iniciar.bat. Se o app foi aberto pelo .bat, as variáveis já vêm prontas."""
    r = str(RAIZ)
    env = os.environ
    for var, orig in (("USERPROFILE", "CORTES_PERFIL_ORIGINAL"), ("APPDATA", "CORTES_APPDATA_ORIGINAL"),
                      ("LOCALAPPDATA", "CORTES_LOCALAPPDATA_ORIGINAL")):
        if not env.get(orig) and env.get(var):
            env[orig] = env[var]
    valores = {
        "TEMP": rf"{r}\tmp", "TMP": rf"{r}\tmp",
        "UV_CACHE_DIR": rf"{r}\cache\uv", "UV_PYTHON_INSTALL_DIR": rf"{r}\python",
        "UV_PYTHON_PREFERENCE": "only-managed", "UV_PYTHON_INSTALL_REGISTRY": "0", "UV_PYTHON_INSTALL_BIN": "0",
        "UV_PYTHON_BIN_DIR": rf"{r}\python\bin", "UV_TOOL_DIR": rf"{r}\cache\uv-tools",
        "DISABLE_AUTOUPDATER": "1", "PIP_CACHE_DIR": rf"{r}\cache\pip",
        "HF_HOME": rf"{r}\cache\huggingface", "HF_HUB_DISABLE_XET": "1", "HF_HUB_DISABLE_SYMLINKS_WARNING": "1",
        "HF_HUB_DISABLE_TELEMETRY": "1", "HF_HUB_VERBOSITY": "error", "XDG_CACHE_HOME": rf"{r}\cache",
        "DENO_DIR": rf"{r}\cache\deno", "CLAUDE_CONFIG_DIR": rf"{r}\claude-config",
        "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1",
        "USERPROFILE": rf"{r}\perfil", "APPDATA": rf"{r}\perfil\AppData\Roaming",
        "LOCALAPPDATA": rf"{r}\perfil\AppData\Local",
    }
    if os.name != "nt":           # fora do Windows (testes): não mexe no perfil
        for k in ("USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP"):
            valores.pop(k)
    env.update(valores)
    extras = [rf"{r}\venv\Scripts", rf"{r}\ferramentas\ffmpeg\bin", rf"{r}\ferramentas\claude",
              rf"{r}\ferramentas\deepfilter", rf"{r}\ferramentas\uv"]
    if os.name == "nt":
        env["PATH"] = os.pathsep.join(extras + [env.get("PATH", "")])
        for p in ("tmp", "cache", r"perfil\AppData\Roaming", r"perfil\AppData\Local", "claude-config", "ferramentas"):
            (RAIZ / p).mkdir(parents=True, exist_ok=True)


def preparar_log() -> Path:
    """Sem console (pythonw), stdout/stderr são None: tudo vai para dados/app.log (que vira app.log.1 se crescer)."""
    log = APP / "dados" / "app.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    try:
        if log.exists() and log.stat().st_size > 5 * 1024 * 1024:
            os.replace(log, log.with_suffix(".log.1"))
    except OSError:
        pass
    if sys.stdout is None or sys.stderr is None or "pythonw" in Path(sys.executable).name.lower():
        f = open(log, "a", encoding="utf-8", buffering=1)          # noqa: SIM115 (fica aberto até o fim)
        sys.stdout = sys.stderr = f
    print(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} abrindo o Estúdio de Cortes =====", flush=True)
    return log


def aviso(texto: str, titulo: str = "Estúdio de Cortes", pergunta: bool = False) -> bool:
    """Caixa de mensagem do Windows (sem depender de nada instalado). Devolve True se clicou Sim/OK."""
    print(f"[aviso] {texto}", flush=True)
    if os.name != "nt" or os.environ.get("CORTES_ATUALIZANDO"):    # o atualizador está conferindo: sem caixas
        return True
    import ctypes
    flags = (0x04 | 0x20) if pergunta else 0x40                     # Sim/Não + pergunta | só OK + informação
    r = ctypes.windll.user32.MessageBoxW(None, texto, titulo, flags | 0x10000)   # 0x10000 = em primeiro plano
    return r in (1, 6)


def _saude(timeout: float = 1.5) -> dict | None:
    import json
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORTA}/api/saude", timeout=timeout) as r:
            d = json.loads(r.read().decode("utf-8"))
            return d if d.get("app") == "estudio-de-cortes" else None
    except Exception:
        return None


def _porta_ocupada() -> bool:
    import socket
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", PORTA)) == 0


def _mutex_unico() -> bool:
    """True se esta é a única instância abrindo agora (evita dois cliques seguidos abrirem dois apps)."""
    if os.name != "nt":
        return True
    import ctypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    _mutex_unico.handle = k.CreateMutexW(None, False, "Local\\EstudioDeCortes")
    return ctypes.get_last_error() != 183                          # 183 = ERROR_ALREADY_EXISTS


def _gravar_pid() -> None:
    """Logo no começo (antes dos imports pesados): o atualizador usa para fechar uma versão que não abriu."""
    import json
    try:
        criado = 0.0
        try:
            import psutil
            criado = psutil.Process().create_time()
        except Exception:
            pass
        arq = APP / "dados" / "app.pid"
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text(json.dumps({"pid": os.getpid(), "criado": criado}))
    except OSError:
        pass


def main() -> None:
    preparar_ambiente()
    log = preparar_log()
    unico = _mutex_unico()
    if not unico or _porta_ocupada():
        # já tem um Estúdio aberto (ou abrindo): só traz a janela
        for _ in range(60):
            if _saude():
                from cortes_app.janela import abrir_janela
                abrir_janela(f"http://127.0.0.1:{PORTA}")
                return
            time.sleep(0.5)
        if _porta_ocupada():
            aviso(f"Outro programa está usando a porta {PORTA}, que o Estúdio de Cortes precisa.\n\n"
                  "Feche esse programa (ou reinicie o PC) e abra o Estúdio de novo.")
        else:
            aviso("O Estúdio de Cortes ainda está terminando de fechar (ou ficou travado).\n\nEspere um minuto e "
                  "abra de novo. Se continuar assim, reinicie o PC.")
        return
    _gravar_pid()

    try:
        import uvicorn
        from cortes_app import config, servidor
    except Exception as e:      # instalação quebrada: avisa em vez de sumir em silêncio
        aviso(f"O Estúdio de Cortes não conseguiu abrir.\n\n{e}\n\nRode o instalar.bat da pasta {RAIZ} para "
              f"consertar. Detalhes no arquivo {log}.")
        raise

    config.garantir_pastas()
    servidor.preparar_inicio()                                         # referências, limpeza, atualizações
    srv = uvicorn.Server(uvicorn.Config(servidor.app, host="127.0.0.1", port=PORTA, log_level="warning",
                                        log_config=None))
    srv.install_signal_handlers = lambda: None                         # roda fora da thread principal
    fio = threading.Thread(target=srv.run, name="servidor", daemon=True)
    fio.start()
    for _ in range(120):
        if srv.started or not fio.is_alive():
            break
        time.sleep(0.25)
    if not srv.started:
        aviso(f"O Estúdio de Cortes não conseguiu abrir (o servidor interno não subiu).\n\nDetalhes em {log}.")
        return
    url = f"http://127.0.0.1:{PORTA}"
    servidor.abrir_janela(url)

    icone = None
    encerrando = threading.Event()

    def sair(_icone=None, _item=None, perguntar: bool = True):
        if perguntar and servidor.trabalho_ativo():
            if not aviso("Ainda tem coisa sendo processada (análise, vídeos ou download).\n\nSair mesmo assim? "
                         "Downloads param; o que já estava sendo analisado ou gerado termina sozinho em segundo "
                         "plano.", pergunta=True):
                return
        encerrando.set()
        srv.should_exit = True
        if icone is not None:
            icone.stop()

    servidor.ao_encerrar = lambda: sair(perguntar=False)               # usado pela atualização automática

    def vigiar():
        """Fecha quando a janela foi fechada (sem sinal da página) e não há nada processando."""
        avisou = False
        antes = time.monotonic()
        while not encerrando.is_set():
            time.sleep(5)
            agora = time.monotonic()
            if agora - antes > 30:              # o PC dormiu/hibernou: dá tempo para a página voltar a dar sinal
                servidor.marcar_sinal()
            antes = agora
            parado = time.time() - servidor.ultimo_sinal()
            limite = SEM_SINAL_FECHOU_S if servidor.pagina_fechou() else SEM_SINAL_S
            if parado < limite:
                avisou = False
                continue
            if servidor.trabalho_ativo():
                if not avisou and icone is not None:
                    try:
                        icone.notify("A janela foi fechada, mas ainda tem vídeo sendo processado. O app fecha "
                                     "sozinho quando terminar.", "Estúdio de Cortes")
                    except Exception:
                        pass
                    avisou = True
                continue
            print("janela fechada e nada processando: encerrando", flush=True)
            sair(perguntar=False)
            return

    threading.Thread(target=vigiar, name="vigia", daemon=True).start()

    try:
        import pystray
        from PIL import Image
        imagem = Image.open(Path(__file__).with_name("recursos") / "icone.png")
        menu = pystray.Menu(
            pystray.MenuItem("Abrir o Estúdio de Cortes", lambda *_: servidor.abrir_janela(url), default=True),
            pystray.MenuItem("Verificar atualizações", lambda *_: servidor.abrir_janela(url + "/configuracoes#atualizacoes")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Sair", sair),
        )
        icone = pystray.Icon("EstudioDeCortes", imagem, "Estúdio de Cortes", menu)
        icone.run()                                                    # bloqueia até "Sair"
    except Exception as e:                                             # sem bandeja: espera o servidor terminar
        print(f"sem ícone na bandeja ({e})", flush=True)
        while fio.is_alive() and not encerrando.is_set():
            time.sleep(1)
    srv.should_exit = True
    fio.join(timeout=15)
    print("Estúdio de Cortes fechado.", flush=True)
    if servidor.depois_de_fechar:
        servidor.depois_de_fechar()
    sys.stdout.flush()
    os._exit(0)          # não espera downloads em segundo plano (seriam horas com o processo escondido)


if __name__ == "__main__":
    main()
