"""Atualização dentro do app.

O repositório tem um `versao.json` com a versão "pronta para usar" e o COMMIT exato dela:
    {"versao": "1.1.0", "commit": "<sha completo>", "data": "2026-12-13", "novidades": ["...", "..."]}
O app só oferece o que está nesse arquivo (nunca a ponta do branch, que pode ter trabalho pela metade) e baixa o
zip daquele commit.

1.7.2: ao lado do versao.json fica o `versao.sig` (assinatura Ed25519; desenho em assinatura.py). Com as chaves
públicas preenchidas em assinatura.CHAVES_PUBLICAS, versão nova sem assinatura válida NÃO é oferecida para instalar
(mensagem clara na tela); o manifesto assinado vai para o atualizador, que confere o zip baixado antes de trocar
qualquer arquivo. Modo de recuperação (alguém preso numa versão): rodar o instalar.bat à mão (LEIAME › "Atualização
assinada"), que baixa a versão do versao.json sem esta conferência. Quem troca os arquivos é o `atualizador.py`, rodando fora do app (com o Python base, não o do
venv), depois que o app fecha; se algo der errado, ele volta para a versão anterior sozinho.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import assinatura, config

REPO = "fireleozin/Videos"
RAMO = "claude/viral-shorts-cuts-y1hbv5"
URL_VERSAO = f"https://raw.githubusercontent.com/{REPO}/{RAMO}/app-cortes/versao.json"
RAIZ = config.BASE.parent
ARQ_INSTALADA = RAIZ / "versao_instalada.json"
ARQ_RESULTADO = config.DADOS / "ultima_atualizacao.json"
ARQ_CHAVE = RAIZ / "github_token.txt"        # ANTIGO (texto puro; o instalar.bat ainda grava): migra para segredos.py
URL_API_VERSAO = f"https://api.github.com/repos/{REPO}/contents/app-cortes/versao.json?ref={RAMO}"
URL_SIG = f"https://raw.githubusercontent.com/{REPO}/{RAMO}/app-cortes/versao.sig"
URL_API_SIG = f"https://api.github.com/repos/{REPO}/contents/app-cortes/versao.sig?ref={RAMO}"
_cache: dict = {"quando": 0.0, "dados": None, "vence_em_dias": None, "sig": None}


def chave() -> str:
    """Chave de leitura do GitHub. 1.7.2: fica no arquivo protegido (segredos.py); o github_token.txt em texto puro
    (instalar.bat ou versão antiga) vale até a migração levá-lo para lá."""
    try:
        legado = ARQ_CHAVE.read_text(encoding="utf-8-sig").strip()     # -sig: arquivo salvo pelo Bloco de Notas
    except OSError:
        legado = ""
    if legado:
        return legado
    from . import segredos
    return str(segredos.ler_ou_vazio(segredos.GITHUB, "") or "").strip()


def testar_chave(valor: str) -> tuple:
    """(ok, erro, eh_erro_da_chave) sem gravar nada: só uma chave que funciona substitui a guardada."""
    req = urllib.request.Request(URL_API_VERSAO, headers={"User-Agent": "EstudioDeCortes",
                                                          "Accept": "application/vnd.github.raw"})
    req.add_unredirected_header("Authorization", f"Bearer {valor.strip()}")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            json.loads(r.read().decode("utf-8"))
            _cache["vence_em_dias"] = _vence_em_dias(r.headers.get("github-authentication-token-expiration"))
        return True, None, False
    except urllib.error.HTTPError as e:
        if e.code == 401:
            return False, "Essa chave está errada ou já venceu. Gere outra no GitHub.", True
        if e.code in (403, 404):
            return False, "Essa chave não tem acesso ao repositório do app (marque o repositório Videos e Contents: Read-only).", True
        return False, f"O GitHub respondeu {e.code}. Tente de novo em alguns minutos.", False
    except Exception:
        return False, "Sem internet agora: não deu para testar a chave.", False


def salvar_chave(valor: str) -> None:
    from . import segredos
    valor = (valor or "").strip()
    segredos.definir(segredos.GITHUB, valor or None)       # levanta ErroSegredos se o Windows recusar
    if ARQ_CHAVE.exists():
        segredos._apagar_texto_puro(ARQ_CHAVE)
    _cache.update(quando=0.0, dados=None, vence_em_dias=None)


def _pedido(url: str, accept: str = "application/vnd.github.raw") -> urllib.request.Request:
    req = urllib.request.Request(url, headers={"User-Agent": "EstudioDeCortes", "Accept": accept,
                                               "X-GitHub-Api-Version": "2022-11-28"})
    c = chave()
    if c:
        req.add_unredirected_header("Authorization", f"Bearer {c}")   # nunca vai junto num redirecionamento
    return req


def _vence_em_dias(cabecalho: str | None) -> int | None:
    """Cabeçalho github-authentication-token-expiration: '2027-12-13 12:00:00 UTC'."""
    if not cabecalho:
        return None
    try:
        import datetime as _dt
        fim = _dt.datetime.strptime(cabecalho.replace(" UTC", "").strip()[:19], "%Y-%m-%d %H:%M:%S")
        return max(0, (fim - _dt.datetime.utcnow()).days)
    except ValueError:
        return None


ARQ_VERSAO_LOCAL = config.BASE / "versao.json"     # vem junto com o código (o mesmo do repositório)


def instalada() -> dict:
    """Versão instalada. Sem o versao_instalada.json (instalação feita sem a versão "pronta", arquivo apagado ou
    estragado), usa o versao.json que veio com o próprio código; só sem os dois fica 0.0.0. (Bug 8 da 1.6.2.2: o
    app se achava 0.0.0, oferecia a "atualização" para a mesma versão e mostrava as novidades de novo.)"""
    for arq in (ARQ_INSTALADA, ARQ_VERSAO_LOCAL):
        try:
            dados = json.loads(arq.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        if isinstance(dados, dict) and str(dados.get("versao") or "").strip():
            if arq is ARQ_VERSAO_LOCAL:
                dados = {"versao": dados["versao"], "commit": ""}   # o commit do zip não é conhecido aqui
            return dados
    return {"versao": "0.0.0", "commit": ""}


def _num(v: str) -> tuple:
    try:
        return tuple(int(x) for x in str(v).strip().split("."))
    except ValueError:
        return (0,)


def verificar(forcar: bool = False) -> dict:
    """Compara a versão instalada com a do GitHub (guarda a resposta por 2 min)."""
    atual = instalada()
    if forcar or not _cache["dados"] or time.time() - _cache["quando"] > 120:          # 1.6.2.2: confere a cada 2 min (antes 30)
        tem_chave = bool(chave())
        try:
            # com chave: API do GitHub (funciona com o repositório privado); sem chave: endereço público
            req = _pedido(URL_API_VERSAO) if tem_chave else _pedido(URL_VERSAO + f"?t={int(time.time())}")
            with urllib.request.urlopen(req, timeout=15) as r:
                _cache["dados"] = json.loads(r.read().decode("utf-8"))
                _cache["quando"] = time.time()
                _cache["vence_em_dias"] = _vence_em_dias(r.headers.get("github-authentication-token-expiration"))
            _cache["sig"] = _baixar_sig(tem_chave)
        except urllib.error.HTTPError as e:
            if e.code == 401:
                msg = "A chave do GitHub está errada ou venceu. Crie outra e cole em Configurações › Atualizações."
            elif e.code in (403, 404) and tem_chave:
                msg = "Esta chave do GitHub não tem acesso ao repositório do app. Confira se marcou o repositório certo."
            elif e.code == 404:
                msg = "Para receber atualizações, cole a chave do GitHub em Configurações › Atualizações."
            else:
                msg = f"Não consegui verificar agora (GitHub respondeu {e.code}). Tente mais tarde."
            return {"atual": atual.get("versao"), "disponivel": None, "ha_nova": False, "erro": msg,
                    "tem_chave": tem_chave, "chave_ok": False if e.code in (401, 403, 404) and tem_chave else None}
        except Exception:
            return {"atual": atual.get("versao"), "disponivel": None, "ha_nova": False, "tem_chave": tem_chave,
                    "chave_ok": None, "erro": "Não consegui verificar agora. Confira a internet e tente de novo."}
    remoto = _cache["dados"] or {}
    ha_nova = bool(remoto.get("commit")) and _num(remoto.get("versao", "0")) > _num(atual.get("versao", "0"))
    conf = _conferir_sig(remoto) if ha_nova else None
    bloqueada = erro_sig = None
    if conf is not None and not conf["ok"]:
        ha_nova = False
        if conf["estado"] == "sem_rede":
            # 1.7.2 (B2): não deu para baixar a assinatura: não é "bloqueada por segurança", é "tente mais tarde"
            erro_sig = _msg_bloqueada(remoto.get("versao"), conf)
        else:
            bloqueada = remoto.get("versao")
            erro_sig = _msg_bloqueada(bloqueada, conf)
    resultado = None
    try:
        resultado = json.loads(ARQ_RESULTADO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    return {"atual": atual.get("versao"), "disponivel": remoto.get("versao"), "ha_nova": ha_nova,
            "novidades": remoto.get("novidades", []) if ha_nova else [], "data": remoto.get("data"),
            "ultima": resultado, "erro": erro_sig,
            "tem_chave": bool(chave()), "chave_ok": True if chave() else None,
            "chave_vence_em_dias": _cache.get("vence_em_dias"),
            "assinatura": None if conf is None else {"estado": conf["estado"], "chave": conf["chave"],
                                                      "motivo": conf["motivo"]},
            "bloqueada": bloqueada}


def _msg_bloqueada(versao, conf: dict) -> str:
    if conf.get("estado") == "sem_rede":
        return (f"A versão {versao} apareceu, mas não consegui verificar a assinatura dela agora (internet ou GitHub "
                "fora do ar). Nada foi instalado; tente mais tarde.")
    return (f"A versão {versao} apareceu, mas não passou na conferência de segurança ({conf['motivo']}). "
            "Por segurança, o app não instala. Avise quem te passou o app; se precisar instalar mesmo assim, "
            "use o modo de recuperação (instalar.bat), sabendo de onde ele veio.")


#: 1.7.2 (B2): o versao.sig não pôde ser BAIXADO (rede, GitHub fora, 5xx, 401/403): não dá para dizer que a versão
#: está sem assinatura. Nada é instalado e a tela diz "não consegui verificar agora", não "não passou na segurança".
SIG_SEM_REDE = {"_sem_rede": True}


def _baixar_sig(tem_chave: bool):
    """versao.sig ao lado do versao.json. None = não existe (404: a conferência diz "ausente"); SIG_SEM_REDE = não
    consegui baixar agora; arquivo que não é JSON = {"_estragado": True} (a conferência diz "invalida")."""
    try:
        req = _pedido(URL_API_SIG) if tem_chave else _pedido(URL_SIG + f"?t={int(time.time())}")
        with urllib.request.urlopen(req, timeout=15) as r:
            bruto = r.read(64 * 1024)
    except urllib.error.HTTPError as e:
        return None if e.code == 404 else SIG_SEM_REDE
    except Exception:  # noqa: BLE001 - rede, tempo esgotado, conexão cortada
        return SIG_SEM_REDE
    try:
        d = json.loads(bruto.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return {"_estragado": True}
    return d if isinstance(d, dict) and d else None


def _conferir_sig(remoto: dict) -> dict:
    """assinatura.conferir com o versao.sig guardado; sig que não deu para baixar vira o estado "sem_rede" (não ok)
    quando a conferência está ligada."""
    sig = _cache.get("sig")
    if sig is SIG_SEM_REDE:
        conf = assinatura.conferir(remoto, None)
        if not conf["ok"]:
            return dict(conf, estado="sem_rede",
                        motivo="não consegui baixar o arquivo de assinatura (internet ou GitHub fora do ar)")
        return conf
    return assinatura.conferir(remoto, sig)


def python_base() -> str:
    """Python fora do venv (o venv pode ser atualizado; seus arquivos não podem estar em uso)."""
    base = Path(getattr(sys, "_base_executable", "") or sys.executable)
    w = base.with_name("pythonw.exe")
    return str(w if os.name == "nt" and w.exists() else base)


def iniciar(porta: int) -> dict:
    """Prepara e dispara o atualizador. Quem chama deve fechar o app logo depois."""
    info = verificar(forcar=True)
    if not info.get("ha_nova"):
        raise RuntimeError(info.get("erro") or "Você já está na versão mais nova.")
    remoto = _cache["dados"]
    conf = _conferir_sig(remoto)
    if not conf["ok"]:                     # (verificar já esconde; conferido de novo aqui por segurança)
        raise RuntimeError(_msg_bloqueada(remoto.get("versao"), conf))
    tmp = RAIZ / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    script = tmp / "atualizador.py"
    shutil.copy2(Path(__file__).with_name("atualizador.py"), script)    # roda a cópia: o original vai ser trocado
    args = [python_base(), "-I", str(script), "--raiz", str(RAIZ), "--commit", remoto["commit"],
            "--versao", remoto["versao"], "--de", instalada().get("versao", "?"), "--pid", str(os.getpid()),
            "--porta", str(porta), "--repo", REPO]
    if conf.get("manifesto"):              # 1.7.2: o atualizador confere o zip baixado contra o manifesto assinado
        args += ["--manifesto", conf["manifesto"]]
    flags = 0x00000008 | 0x00000200 | 0x08000000 if os.name == "nt" else 0   # DETACHED | NEW_GROUP | NO_WINDOW
    env = dict(os.environ)
    if chave():
        env["CORTES_GH_TOKEN"] = chave()          # pelo ambiente, não pela linha de comando (não aparece em listas)
    subprocess.Popen(args, cwd=str(tmp), creationflags=flags, close_fds=True, env=env,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                     start_new_session=(os.name != "nt"))
    return {"ok": True, "versao": remoto["versao"]}
