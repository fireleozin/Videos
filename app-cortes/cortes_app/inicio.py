"""Abre o Destaq (antes "Estúdio de Cortes") como um programa normal: sem janela preta, com ícone perto do relógio do Windows.

Atalho da Área de Trabalho / Menu Iniciar:  <RAIZ>\\venv\\Scripts\\pythonw.exe -m cortes_app.inicio
(pasta de trabalho <RAIZ>\\app). Também funciona com python.exe (útil para ver erros).

- Prepara as mesmas variáveis de ambiente que o iniciar.bat (regra 0: tudo no disco do app, nada no C:).
- Uma instância só: se o app já está aberto, só mostra a janela.
- Ícone na bandeja: Abrir, Verificar atualizações, Sair.
- Fechar a janela fecha o app (a página manda um sinal a cada 20 s). Se houver vídeo sendo processado, o app
  avisa e só fecha quando terminar.
"""
import itertools
import os
import sys
import threading
import time
from pathlib import Path

APP = Path(__file__).resolve().parent.parent          # <RAIZ>\app
RAIZ = APP.parent
PORTA = 8765
SEM_SINAL_S = 600            # sem sinal da página por 10 min (aba dormindo, janela fechada sem aviso): fecha
IDADE_MIN_PRESO_S = 150     # 1.6.2: só um Estúdio aberto há mais tempo que isso pode ser tratado como preso
# a página avisou que fechou (pagehide): fecha se ela não voltar. 1.7.7: mais que os 20 s entre dois sinais da página; com 20 exatos,
# fechar uma de duas janelas podia desligar o app com a outra aberta
SEM_SINAL_FECHOU_S = 30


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
        # 1.4.1 (Regra 0): caches de modelos de voz/placas e de bibliotecas que gravariam no perfil (C:)
        "TORCH_HOME": rf"{r}\cache\torch", "NUMBA_CACHE_DIR": rf"{r}\cache\numba",
        "MPLCONFIGDIR": rf"{r}\cache\matplotlib",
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
    print(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} abrindo o Destaq =====", flush=True)
    return log


# reaberto pelo atualizador (CORTES_ATUALIZANDO): sem caixas e sem encerrar nada até o servidor subir. A variável
# é lida e TIRADA do ambiente no começo, para não valer a vida inteira do app nem passar aos processos filhos.
_SILENCIOSO = False


def aviso(texto: str, titulo: str = "Destaq", pergunta: bool = False) -> bool:
    """Caixa de mensagem do Windows (sem depender de nada instalado). Devolve True se clicou Sim/OK."""
    print(f"[aviso] {texto}", flush=True)
    if os.name != "nt" or _SILENCIOSO:                              # o atualizador está conferindo: sem caixas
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
    if os.name != "nt":                   # fora do Windows (testes): uma trava de arquivo faz o papel do mutex
        import fcntl
        arq = APP / "dados" / "app.lock"
        arq.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(arq, os.O_RDWR | os.O_CREAT)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            return False
        _mutex_unico.handle = fd
        return True
    import ctypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    h = k.CreateMutexW(None, False, "Local\\EstudioDeCortes")
    erro = ctypes.get_last_error()
    if not h:                                # ex.: erro 5, mutex de um Estúdio aberto como administrador
        print(f"não consegui criar o mutex (erro {erro})", flush=True)
        return False
    _mutex_unico.handle = h
    return erro != 183                          # 183 = ERROR_ALREADY_EXISTS


def _gravar_pid(fase: str = "abrindo") -> None:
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
        _gravar_pid.criado = criado
        # 1.6.2 (B1): atômico e com novas tentativas. Antes, um antivírus segurando o arquivo (logo depois de uma
        # atualização) fazia a gravação falhar em silêncio: ficava o pid do app ANTIGO e quem abria depois via a vaga
        # ocupada "sem dono" (o aviso de reiniciar o PC).
        tmp = arq.with_name(f"app.pid.{os.getpid()}.tmp")
        for i in range(8):
            try:
                tmp.write_text(json.dumps({"pid": os.getpid(), "criado": criado, "fase": fase}))
                os.replace(tmp, arq)
                return
            except OSError:
                time.sleep(0.25 * (i + 1))
        print("não consegui gravar o dados/app.pid", flush=True)
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
    except OSError:
        pass


def _dono_atual() -> tuple[list[int], float, str] | None:
    """O Estúdio que pegou a vaga por último (dados/app.pid é gravado logo depois de pegar o mutex), se ainda
    está vivo: ([o Python dele, o lançador do venv se houver], idade em s). Instâncias novas que só estão esperando
    a vez nunca gravam esse arquivo, então dois cliques seguidos não se confundem com um app travado."""
    import json
    try:
        import psutil
        d = json.loads((APP / "dados" / "app.pid").read_text(encoding="utf-8"))
        pid, criado = int(d.get("pid") or 0), float(d.get("criado") or 0)
        fase = str(d.get("fase") or "pronto")      # versões antigas não gravavam a fase
        if not pid or pid == os.getpid():
            return None
        p = psutil.Process(pid)
        if criado and abs(p.create_time() - criado) > 2:           # o Windows reaproveitou o número
            return None
        try:
            linha = " ".join(p.cmdline())
        except psutil.AccessDenied:          # aberto como administrador: a hora de criação bateu, então é ele
            linha = "cortes_app" if criado else ""
        if "cortes_app" not in linha or p.status() == psutil.STATUS_ZOMBIE:
            return None
        grupo = [pid]
        try:                                   # no Windows o venv\\Scripts\\pythonw.exe é um lançador (pai)
            pai = p.parent()
            if pai and "python" in pai.name().lower() and "cortes_app.inicio" in " ".join(pai.cmdline()):
                grupo.append(pai.pid)
        except Exception:
            pass
        return grupo, time.time() - p.create_time(), fase
    except Exception:
        return None


def _eh_inicio(cmdline: list) -> bool:
    """Linha de comando de um Estúdio aberto pelo atalho/.bat: `python[w] -m cortes_app.inicio`. Nunca o pipeline
    (vídeos/análises em segundo plano), o VoiceStudio nem outro Python do app."""
    partes = [str(x) for x in (cmdline or [])]
    for i, x in enumerate(partes[:-1]):
        if x == "-m" and partes[i + 1] == "cortes_app.inicio":
            return True
    return False


def _estudios_presos() -> tuple[list[list[int]], bool]:
    """1.6.2 (B1): outros Estúdios (`-m cortes_app.inicio`) do MESMO usuário, fora este processo, o lançador dele e
    os filhos dele. ([[python de verdade, lançador do venv?], ...], negado): negado=True quando havia um que o
    Windows não deixou ler (aberto como administrador)."""
    try:
        import psutil
    except Exception:  # noqa: BLE001
        return [], False
    eu = psutil.Process()
    try:
        meu_usuario = eu.username()
    except Exception:  # noqa: BLE001
        meu_usuario = None
    meus = {eu.pid}
    try:
        meus.add(eu.ppid())
        meus.update(c.pid for c in eu.children(recursive=True))
    except Exception:  # noqa: BLE001
        pass
    try:
        meu_inicio = eu.create_time()
    except Exception:  # noqa: BLE001
        meu_inicio = time.time()
    achados: dict = {}
    negado = False
    for p in psutil.process_iter(["pid", "name"]):
        try:
            if p.pid in meus or "python" not in (p.info.get("name") or "").lower():
                continue
            if not _eh_inicio(p.cmdline()):
                continue
            if meu_usuario is not None and p.username() != meu_usuario:
                continue
            if p.status() == psutil.STATUS_ZOMBIE:
                continue
            criado = p.create_time()
            # outro clique no atalho esperando a vez (como este) é novo: nunca é tratado como preso
            if criado >= meu_inicio - 1 or time.time() - criado < IDADE_MIN_PRESO_S:
                continue
            achados[p.pid] = p.ppid()
        except psutil.AccessDenied:
            negado = True
        except Exception:  # noqa: BLE001  (o processo sumiu no meio)
            continue
    grupos = []
    for pid, pai in achados.items():
        if pai in achados:              # é o filho de um lançador: entra junto com ele
            continue
        filhos = [f for f, pp in achados.items() if pp == pid]
        grupos.append(filhos + [pid])   # o Python de verdade primeiro, depois o lançador
    return grupos, negado


def _vivo(pid: int) -> bool:
    try:
        import psutil
        return psutil.pid_exists(pid) and psutil.Process(pid).status() != psutil.STATUS_ZOMBIE
    except Exception:
        return False


def _fechar_presas(instancias: list[list[int]]) -> bool:
    return _fechar_presas_motivo(instancias)[0]


def _fechar_presas_motivo(instancias: list[list[int]]) -> tuple[bool, bool]:
    """Encerra só o Estúdio travado: o Python de verdade e depois o lançador dele, um por um, sem /T (vídeo ou
    análise rodando em segundo plano são processos à parte e continuam)."""
    import subprocess
    pids = [pid for inst in instancias for pid in inst]
    negado = False
    for pid in pids:
        print(f"encerrando o Estúdio travado (pid {pid})", flush=True)
        try:
            if os.name == "nt":
                r = subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True, timeout=15,
                                   creationflags=0x08000000)
                saida = (r.stdout or b"") + (r.stderr or b"")
                if r.returncode != 0 and (b"negado" in saida.lower() or b"denied" in saida.lower()):
                    negado = True
            else:
                os.kill(pid, 9)
        except PermissionError:
            negado = True
        except Exception as e:
            print(f"  não consegui encerrar {pid}: {e}", flush=True)
    fim = time.time() + 10
    while time.time() < fim and any(_vivo(p) for p in pids):
        time.sleep(0.3)
    ok = not any(_vivo(p) for p in pids)
    return ok, (negado and not ok)


def _soltar_mutex(nome: str = "handle") -> None:
    h = getattr(_mutex_unico, nome, None)
    if h:
        try:
            if os.name == "nt":
                import ctypes
                ctypes.WinDLL("kernel32").CloseHandle(h)
            else:
                os.close(h)
        except OSError:
            pass
    setattr(_mutex_unico, nome, None)


_TEXTO_ADMIN = ("O Destaq que está preso foi aberto como administrador, e eu não tenho permissão para "
               "fechar ele.\n\nAbra o Gerenciador de Tarefas (Ctrl+Shift+Esc), procure “Python” ou “pythonw”, "
               "clique em Finalizar tarefa e abra o Destaq de novo. Ou reinicie o PC.\n\nDa próxima vez, abra o "
               "Destaq pelo atalho normal (sem “Executar como administrador”).")


def _so_eu_recupero() -> bool:
    """Dois cliques com um Estúdio travado: só um dos novos pergunta e encerra; o outro só espera."""
    if os.name != "nt":
        return True
    import ctypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    _mutex_unico.recuperando = k.CreateMutexW(None, False, "Local\\EstudioDeCortes.recuperando")
    return ctypes.get_last_error() != 183


def _ja_aberto() -> bool:
    """Já existe um Estúdio (ou um abrindo). Traz a janela dele e devolve True; ou consegue a vaga (o mutex) e
    devolve False para este abrir. Se o dono da vaga travou, oferece fechar ele.
    Quem espera NÃO segura o mutex: só tenta pegá-lo a cada volta. Assim dois cliques seguidos não ficam um
    esperando o outro, e quem encerra o travado consegue abrir logo depois."""
    import random
    from cortes_app.janela import abrir_janela
    _soltar_mutex()
    inicio = time.time()
    falhas = 0
    recupero = None
    try:
        while True:
            if _saude(timeout=5 if falhas else 1.5):
                abrir_janela(f"http://127.0.0.1:{PORTA}")
                return True
            falhas += 1
            if _mutex_unico():                            # a vaga ficou livre: este abre
                for _ in range(30):                        # o servidor antigo pode levar uns segundos a soltar a porta
                    if not _porta_ocupada():
                        return False
                    time.sleep(0.5)
                _soltar_mutex()
                aviso(f"Outro programa está usando a porta {PORTA}, que o Destaq precisa.\n\n"
                      "Feche esse programa (ou reinicie o PC) e abra o Destaq de novo.")
                return True
            _soltar_mutex()
            dono = _dono_atual()
            esperou = time.time() - inicio
            # o dono ainda está abrindo (outro clique, ou o PC lento logo depois de ligar): não é travamento
            if dono and (dono[1] < 45 or (dono[2] == "abrindo" and dono[1] < 180)):
                if esperou > 180:
                    aviso("O Destaq está demorando para abrir. Espere mais um pouco; se não abrir, "
                          "reinicie o PC.")
                    return True
            elif esperou >= 12 and falhas >= 3:
                if _SILENCIOSO:                           # reaberto pelo atualizador: quem decide é o atualizador
                    return True
                if not dono:
                    if esperou > 45:
                        if _saude(timeout=15):            # só estava ocupado (vídeo, fila da noite): abre a janela
                            abrir_janela(f"http://127.0.0.1:{PORTA}")
                            return True
                        presos, negado = _estudios_presos()
                        print(f"vaga ocupada sem dono conhecido; Estúdios achados: {presos} (negado={negado})",
                              flush=True)
                        if presos:
                            if recupero is None:
                                recupero = _so_eu_recupero()
                            if not recupero:
                                if esperou > 120:
                                    return True
                                time.sleep(1.5 + random.random())
                                continue
                            if not aviso("O Destaq que estava aberto está preso e não responde.\n\n"
                                         "Fechar o Destaq preso e abrir de novo? (Vídeos ou análises rodando em "
                                         "segundo plano continuam.)", pergunta=True):
                                return True
                            ok, sem_permissao = _fechar_presas_motivo(presos)
                            if not ok:
                                aviso(_TEXTO_ADMIN if sem_permissao else
                                      "Não consegui fechar o Destaq preso. Reinicie o PC e abra de novo.")
                                return True
                            continue                      # na próxima volta pega a vaga
                        aviso(_TEXTO_ADMIN if negado else
                              "O Destaq não responde e não achei o programa dele aberto.\n\n"
                              "Reinicie o PC e abra de novo.")
                        return True
                else:
                    if recupero is None:
                        recupero = _so_eu_recupero()
                    if recupero:
                        if not aviso("O Destaq que estava aberto travou e não responde.\n\nFechar ele e "
                                     "abrir de novo? (Vídeos ou análises rodando em segundo plano continuam.)",
                                     pergunta=True):
                            return True
                        if _saude(timeout=15):            # respondeu na última conferida: não fecha nada
                            abrir_janela(f"http://127.0.0.1:{PORTA}")
                            return True
                        ok, sem_permissao = _fechar_presas_motivo([dono[0]])
                        if not ok:
                            aviso(_TEXTO_ADMIN if sem_permissao else
                                  "Não consegui fechar o Destaq travado. Reinicie o PC e abra de novo.")
                            return True
                        continue                          # na próxima volta pega a vaga
                    if esperou > 120:                     # outro clique está cuidando disso e demorou demais
                        return True
            time.sleep(1.5 + random.random())             # desencontra dois cliques tentando a vaga juntos
    finally:
        _soltar_mutex("recuperando")


def _trocar_nome_antigo(silencioso: bool = False) -> None:
    """1.7.0 (Estúdio de Cortes → Destaq), a cada abertura e sem atrasar a janela: troca o atalho da Inicializar
    (se a opção estava ligada) e o "Abrir Estudio de Cortes.bat" pelo "Abrir Destaq.bat". O antigo só sai depois que
    o novo existe. Os atalhos da Área de Trabalho e do Menu Iniciar são trocados pelo instalador (--atalhos).

    `silencioso` (aberto pelo atualizador, CORTES_ATUALIZANDO): o atalho da Inicializar NÃO é trocado agora. Se esta
    versão não responder, o atualizador volta para a anterior (1.6.3), que só conhece o "Estúdio de Cortes.lnk": a
    opção apareceria desligada e o app abriria com o Windows sem a pessoa saber desligar. Fica para a próxima
    abertura normal. O .bat troca já: o "Abrir Destaq.bat" só chama o app da pasta, seja qual for a versão."""
    if silencioso:
        print("[nome novo] aberto pelo atualizador: atalho da Inicializar fica para a próxima abertura", flush=True)
    else:
        try:
            from cortes_app import abrir_com_windows
            if abrir_com_windows.migrar():
                print("atalho da Inicializar trocado para Destaq", flush=True)
        except Exception as e:
            print(f"[nome novo] atalho da Inicializar: {e}", flush=True)
    try:
        from cortes_app import instalador
        if (RAIZ / instalador.BAT_ANTIGO).exists():
            instalador.trocar_bat(RAIZ)
    except Exception as e:
        print(f"[nome novo] .bat: {e}", flush=True)


def _abrir_e_fechar_antigas(url: str, servidor) -> None:
    """1.7.7: depois de atualizar ficavam duas janelas, a de antes e a nova. O aviso de "fechei" da antiga não pode desligar o app."""
    from cortes_app import janela
    n = janela.trocar_janela(url)
    if n:
        print(f"fechei {n} janela(s) de antes", flush=True)
        for _ in range(3):
            time.sleep(2)
            servidor.marcar_sinal()


def _fechar_janela_se_pedido(servidor) -> None:
    """1.8.0: só quando a PESSOA mandou fechar (menu ou ícone). Na atualização o app também encerra, mas a janela fica, mostrando o andamento."""
    if servidor.fechar_janela:
        from cortes_app import janela
        janela.fechar_todas()


def main() -> None:
    global _SILENCIOSO
    _SILENCIOSO = bool(os.environ.pop("CORTES_ATUALIZANDO", None))
    preparar_ambiente()
    log = preparar_log()
    unico = _mutex_unico()
    if not unico or _porta_ocupada():
        if _ja_aberto():
            return
        # _ja_aberto devolveu False: este processo está com a vaga (mutex) e a porta livre; abre normalmente
    _gravar_pid()

    try:
        import uvicorn
        from cortes_app import config, servidor
    except Exception as e:      # instalação quebrada: avisa em vez de sumir em silêncio
        aviso(f"O Destaq não conseguiu abrir.\n\n{e}\n\nRode o instalar.bat da pasta {RAIZ} para "
              f"consertar. Detalhes no arquivo {log}.")
        raise

    config.garantir_pastas()
    threading.Thread(target=_trocar_nome_antigo, args=(_SILENCIOSO,), name="nome-novo", daemon=True).start()
    if "--ao-ligar" in sys.argv[1:]:          # 1.6.2: aberto pela pasta Inicializar do Windows (fila da noite)
        from cortes_app import fila
        fila.ABERTO_AO_LIGAR = True
    # 1.7.2 (A1): CORTES_ATUALIZANDO já saiu do ambiente (pop acima): passa o que foi lido antes, senão a espera
    # de 3 min para migrar as chaves (volta segura para a versão anterior) nunca acontecia
    servidor.preparar_inicio(atualizando=_SILENCIOSO)                  # referências, limpeza, atualizações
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
        aviso(f"O Destaq não conseguiu abrir (o servidor interno não subiu).\n\nDetalhes em {log}.")
        return
    url = f"http://127.0.0.1:{PORTA}"
    _gravar_pid("pronto")                                               # quem abrir depois sabe que este subiu
    _SILENCIOSO = False                                                # subiu: daqui em diante as perguntas valem
    threading.Thread(target=_abrir_e_fechar_antigas, args=(url, servidor), name="janela", daemon=True).start()

    icone = None
    encerrando = threading.Event()
    trava_fim = threading.Lock()
    fios_fim: list = []

    def finalizar():
        """Fecha de verdade, uma vez só, mesmo se o ícone da bandeja não devolver o controle. Sem isso o
        processo ficava vivo (sem servidor) e o próximo clique no atalho dava 'ainda está terminando de fechar'."""
        if not trava_fim.acquire(blocking=False):
            return
        try:
            _fechar_janela_se_pedido(servidor)
            srv.should_exit = True
            fio.join(timeout=15)
            print("Destaq fechado.", flush=True)
            if servidor.depois_de_fechar:
                servidor.depois_de_fechar()                            # ex.: abrir o atualizador
            _soltar_mutex()
            sys.stdout.flush()
        except BaseException as e:                                     # ex.: log no disco cheio
            try:
                print(f"erro ao terminar de fechar: {e}", flush=True)
            except BaseException:
                pass
        finally:
            os._exit(0)  # sempre: não espera downloads em segundo plano (seriam horas com o processo escondido)

    def sair(_icone=None, _item=None, perguntar: bool = True):
        if perguntar and servidor.trabalho_ativo():
            if not aviso("Ainda tem coisa sendo processada (análise, vídeos ou download).\n\nSair mesmo assim? "
                         "Downloads param; o que já estava sendo analisado ou gerado termina sozinho em segundo "
                         "plano.", pergunta=True):
                return
        elif perguntar and servidor.posts_marcados():
            if not aviso("Tem vídeo agendado para o Instagram, e ele só sai com o Destaq aberto.\n\nSair mesmo assim?", pergunta=True):
                return
        if perguntar:                      # "Sair" do ícone perto do relógio
            servidor.fechar_janela = True
        encerrando.set()
        srv.should_exit = True
        t = threading.Thread(target=finalizar, name="finalizar", daemon=True)   # sai mesmo se a bandeja travar
        t.start()                                                      # antes de entrar na lista: quem espera usa join
        fios_fim.append(t)
        if icone is not None:
            try:
                icone.stop()
            except Exception as e:
                print(f"bandeja não fechou ({e})", flush=True)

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
            if servidor.manter_aberto():
                if not avisou and icone is not None:
                    try:
                        icone.notify("A janela foi fechada, mas ainda tem vídeo sendo processado. O app fecha "
                                     "sozinho quando terminar." if servidor.trabalho_ativo() else
                                     "A janela foi fechada. O app continua aberto (perto do relógio) porque tem vídeo agendado "
                                     "para o Instagram." if servidor.posts_marcados() else
                                     "A janela foi fechada. O app continua aberto (perto do relógio) para a fila "
                                     "da noite.", "Destaq")
                    except Exception:
                        pass
                    avisou = True
                continue
            print("janela fechada e nada processando: encerrando", flush=True)
            sair(perguntar=False)
            return

    threading.Thread(target=vigiar, name="vigia", daemon=True).start()

    def criou(ic) -> None:
        nonlocal icone
        icone = ic

    from . import bandeja
    # 1.7.6: logo depois de ligar o PC (ou com a barra de tarefas reiniciando) o Windows recusa o ícone: tenta de novo
    for espera in itertools.chain((3, 10, 30), itertools.repeat(60)):
        try:
            bandeja.rodar(abrir=lambda: servidor.abrir_janela(url), sair=sair, ao_criar=criou,
                          atualizacoes=lambda: servidor.abrir_janela(url + "/configuracoes#atualizacoes"),
                          ao_aparecer=lambda: servidor.BANDEJA.update(situacao="aparece perto do relógio"))
            break                                                      # só volta depois do "Sair"
        except Exception as e:
            servidor.BANDEJA["situacao"] = f"não apareceu: {type(e).__name__}: {e}"
            print(f"sem ícone na bandeja ({type(e).__name__}: {e})", flush=True)
            icone = None
            if encerrando.wait(espera) or not fio.is_alive():
                break
    for t in fios_fim:                 # o "sair" já começou a fechar: espera ele (que termina com os._exit)
        t.join()
    finalizar()


if __name__ == "__main__":
    main()
