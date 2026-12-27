"""Chaves e tokens do app num arquivo PROTEGIDO dentro de dados/ (1.7.2).

Decisão da dona: arquivo protegido no D: (REGRA 0), NÃO o Gerenciador de Credenciais do Windows (que fica no C:).

O que fica aqui (nada disso vai para o GitHub, pacote do canal, log ou "Copiar diagnóstico"):
- "anthropic_api_key": a chave da API da Anthropic (antes em dados/config.json, em texto puro);
- "voz": o que era dados/voz/segredos.json (chave e login da ElevenLabs, endereço e chave do VoiceStudio);
- "github_token": a chave de leitura do GitHub (antes em <pasta do app>/github_token.txt).

Como protege: no Windows, DPAPI por usuário (CryptProtectData, via ctypes, sem biblioteca nova) com uma entropia fixa
do app. Só o MESMO usuário do Windows, neste PC, consegue abrir: copiar a pasta dados/ (backup, pen drive, "manda a
pasta pra eu ver") não leva as chaves legíveis. Fora do Windows (testes no Linux/CI) o arquivo fica no modo
"TESTE-INSEGURO" (só base64), claramente marcado, e o Windows se recusa a ler um arquivo nesse modo.

Gravação atômica (arquivo temporário + troca) e trava entre processos (o servidor e os processos do lote).
Se o Windows não conseguir abrir o arquivo (perfil trocado ou corrompido, PC formatado), o app avisa e pede para colar
a chave de novo; o resto do app (lotes, canais, configurações) continua igual.

Migração (``migrar``): na abertura do app, lê os segredos em texto puro, grava aqui, confere lendo de volta e só então
apaga os arquivos em texto puro (sem deixar cópia em texto).
"""
from __future__ import annotations

import base64
import json
import os
import threading
import time
from pathlib import Path

from . import config

NOME_ARQUIVO = "segredos.protegido"
FORMATO = "destaq-segredos"
MODO_DPAPI = "dpapi-usuario"
MODO_TESTE = "TESTE-INSEGURO (fora do Windows; não protege nada)"
#: entropia fixa do app: outro programa do mesmo usuário que chame a DPAPI sem ela não abre este arquivo por engano
ENTROPIA = b"Destaq/segredos/v1"

ANTHROPIC = "anthropic_api_key"
VOZ = "voz"
GITHUB = "github_token"

MSG_ILEGIVEL = ("Não consegui abrir as chaves guardadas neste PC (o Windows recusou: o usuário do Windows mudou, o "
                "perfil foi recriado ou o arquivo estragou). Cole a chave de novo; o resto do app continua igual.")
MSG_GRAVAR = ("Não consegui guardar a chave de forma protegida neste PC (o Windows recusou). Nada foi trocado. "
              "Tente de novo; se continuar, reinicie o Windows.")

MSG_PRESO = ("Não consegui abrir o arquivo das chaves agora: outro programa está usando (antivírus, backup ou "
             "sincronização da pasta). Nada foi trocado. Tente de novo em alguns segundos.")
#: 1.7.2 (B1): arquivo preso (antivírus, backup, OneDrive) não é arquivo estragado: tenta de novo antes de desistir
TENTATIVAS_LER = 5
ESPERA_LER = 0.3

_trava = threading.Lock()
_cache: dict = {"chave": None, "dados": None}
_estado: dict = {"erro": None, "migracao": None}


class ErroSegredos(RuntimeError):
    """O Windows não deixou abrir ou gravar o arquivo protegido. O texto NUNCA leva o segredo."""


class ErroArquivoPreso(ErroSegredos):
    """O arquivo existe mas não deu para LER agora (preso por outro programa, sem permissão momentânea). Ele NÃO é
    posto de lado: o conteúdo pode estar perfeito."""


def arquivo() -> Path:
    return config.DADOS / NOME_ARQUIVO


def modo() -> str:
    return MODO_DPAPI if os.name == "nt" else MODO_TESTE


# ---------------------------------------------------------------- DPAPI (só Windows)
def _dpapi(funcao: str, dados: bytes) -> bytes:
    import ctypes
    from ctypes import wintypes

    class _Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LocalFree.argtypes, kernel32.LocalFree.restype = [ctypes.c_void_p], ctypes.c_void_p
    f = getattr(crypt32, funcao)
    f.argtypes = [ctypes.POINTER(_Blob), ctypes.c_void_p, ctypes.POINTER(_Blob), ctypes.c_void_p, ctypes.c_void_p,
                  wintypes.DWORD, ctypes.POINTER(_Blob)]
    f.restype = wintypes.BOOL
    buf_in = ctypes.create_string_buffer(dados, len(dados))
    buf_ent = ctypes.create_string_buffer(ENTROPIA, len(ENTROPIA))
    entrada = _Blob(len(dados), ctypes.cast(buf_in, ctypes.POINTER(ctypes.c_char)))
    entropia = _Blob(len(ENTROPIA), ctypes.cast(buf_ent, ctypes.POINTER(ctypes.c_char)))
    saida = _Blob()
    CRYPTPROTECT_UI_FORBIDDEN = 0x1
    if not f(ctypes.byref(entrada), None, ctypes.byref(entropia), None, None, CRYPTPROTECT_UI_FORBIDDEN,
             ctypes.byref(saida)):
        raise ErroSegredos(f"DPAPI {funcao} falhou (código {ctypes.get_last_error()})")
    try:
        return ctypes.string_at(saida.pbData, saida.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(saida.pbData, ctypes.c_void_p))
        ctypes.memset(buf_in, 0, len(dados))


def _cifrar(claro: bytes) -> tuple:
    if os.name == "nt":
        return MODO_DPAPI, _dpapi("CryptProtectData", claro)
    return MODO_TESTE, claro                          # só testes/Linux: NÃO protege


def _decifrar(modo_arq: str, blob: bytes) -> bytes:
    if os.name == "nt":
        if modo_arq != MODO_DPAPI:
            raise ErroSegredos("arquivo de chaves em modo de teste no Windows")
        return _dpapi("CryptUnprotectData", blob)
    if modo_arq != MODO_TESTE:
        raise ErroSegredos("arquivo de chaves protegido pelo Windows: só abre no Windows")
    return blob


# ---------------------------------------------------------------- leitura e gravação
def _assinatura_arquivo(arq: Path):
    try:
        st = arq.stat()
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _ler_disco(usar_cache: bool = True) -> dict:
    """Tudo o que está guardado ({} sem arquivo). Levanta ErroSegredos se o arquivo existe e não abre."""
    arq = arquivo()
    marca = _assinatura_arquivo(arq)
    if marca is None:
        return {}
    if usar_cache and _cache["chave"] == (str(arq), marca) and isinstance(_cache["dados"], dict):
        return dict(_cache["dados"])
    texto = None
    for k in range(TENTATIVAS_LER):
        try:
            texto = arq.read_text(encoding="utf-8")
            break
        except FileNotFoundError:
            return {}                                     # sumiu entre o stat e a leitura: nada guardado
        except UnicodeDecodeError:
            raise ErroSegredos("arquivo de chaves ilegível (UnicodeDecodeError)") from None
        except OSError:
            if k == TENTATIVAS_LER - 1:
                raise ErroArquivoPreso(MSG_PRESO) from None
            time.sleep(ESPERA_LER)
    try:
        env = json.loads(texto)
        if not isinstance(env, dict) or env.get("formato") != FORMATO:
            raise ValueError("formato")
        claro = _decifrar(str(env.get("modo") or ""), base64.b64decode(str(env.get("dados") or ""), validate=True))
        dados = json.loads(claro.decode("utf-8"))
        if not isinstance(dados, dict):
            raise ValueError("conteúdo")
    except ErroSegredos:
        raise
    except (ValueError, UnicodeDecodeError) as e:      # formato estragado (a DPAPI que recusa já é ErroSegredos)
        raise ErroSegredos(f"arquivo de chaves ilegível ({type(e).__name__})") from None
    _cache.update(chave=(str(arq), marca), dados=dict(dados))
    return dict(dados)


def _gravar_disco(dados: dict) -> None:
    claro = json.dumps(dados, ensure_ascii=False, sort_keys=True).encode("utf-8")
    try:
        modo_arq, blob = _cifrar(claro)
    except ErroSegredos:
        raise ErroSegredos(MSG_GRAVAR) from None
    env = {"formato": FORMATO, "versao": 1, "modo": modo_arq,
           "aviso": ("Chaves do Destaq protegidas pelo Windows (só este usuário, neste PC). Não edite."
                     if modo_arq == MODO_DPAPI else "MODO DE TESTE: NÃO É SEGURO. Só para testes fora do Windows."),
           "dados": base64.b64encode(blob).decode("ascii")}
    config.gravar_atomico(arquivo(), json.dumps(env, ensure_ascii=False, indent=1))
    try:
        os.chmod(arquivo(), 0o600)            # Linux/macOS: só o dono lê
    except OSError:
        pass
    _cache.update(chave=None, dados=None)


def _tirar_ilegivel() -> None:
    """Arquivo que o Windows não abre mais: sai do caminho (continua cifrado; nunca vira texto) para a pessoa colar
    a chave de novo sem perder o resto do app."""
    arq = arquivo()
    if arq.exists():
        try:
            os.replace(arq, arq.with_name(f"{arq.name}.ilegivel-{time.strftime('%Y%m%d-%H%M%S')}"))
        except OSError:
            arq.unlink(missing_ok=True)


def _ler_para_gravar() -> dict:
    """Leitura antes de gravar. Só o arquivo que a DPAPI recusa ou que está fora do formato sai do caminho; o arquivo
    PRESO (OSError, mesmo depois de tentar de novo) faz a gravação falhar sem mexer em nada."""
    try:
        return _ler_disco(usar_cache=False)
    except ErroArquivoPreso:
        raise
    except ErroSegredos:
        _tirar_ilegivel()
        return {}


def _msg_erro(e: ErroSegredos) -> str:
    return MSG_PRESO if isinstance(e, ErroArquivoPreso) else MSG_ILEGIVEL


def ler(nome: str, padrao=None):
    """Um segredo (ou `padrao`). Levanta ErroSegredos se o arquivo não abre."""
    v = _ler_disco().get(nome)
    return padrao if v in (None, "", {}) else v


def ler_ou_vazio(nome: str, padrao=None):
    """Como `ler`, mas nunca levanta: arquivo ilegível vira `padrao` e fica anotado para a tela pedir a chave."""
    try:
        v = ler(nome, padrao)
        _estado["erro"] = None
        return v
    except ErroSegredos as e:
        _estado["erro"] = _msg_erro(e)
        return padrao


def definir(nome: str, valor) -> None:
    """Grava (ou apaga, com valor vazio/None) um segredo, conferindo que lê de volta. Arquivo ilegível: é posto de
    lado e começa um novo (a pessoa está colando a chave de novo)."""
    with _trava, config.trava(arquivo()):
        dados = _ler_para_gravar()     # preso: levanta ErroArquivoPreso sem tirar o arquivo do caminho
        if valor in (None, "", {}):
            dados.pop(nome, None)
        else:
            dados[nome] = valor
        _gravar_disco(dados)
        if _ler_disco(usar_cache=False).get(nome) != (None if valor in (None, "", {}) else valor):
            raise ErroSegredos(MSG_GRAVAR)
        _estado["erro"] = None


def atualizar(nome: str, funcao) -> None:
    """Ler-alterar-gravar sob a trava: valor = funcao(valor_atual)."""
    with _trava, config.trava(arquivo()):
        dados = _ler_para_gravar()     # preso: levanta ErroArquivoPreso sem tirar o arquivo do caminho
        novo = funcao(dados.get(nome))
        if novo in (None, "", {}):
            dados.pop(nome, None)
        else:
            dados[nome] = novo
        _gravar_disco(dados)
        _estado["erro"] = None


def final(valor) -> str:
    """Só os 4 últimos caracteres (para a pessoa reconhecer qual chave é). Chave curta: nada."""
    v = str(valor or "").strip()
    return v[-4:] if len(v) >= 12 else ""


def valores_para_redigir() -> list:
    """Todos os segredos guardados (para tirar de logs e do diagnóstico). Nunca levanta."""
    try:
        dados = _ler_disco()
    except ErroSegredos:
        return []
    out: list = []

    def junta(v, prof=0):
        if prof > 8:                                       # as contas das redes ficam mais fundo
            return
        if isinstance(v, str) and "\t" in v:              # 1.8.3: arquivo de cookies: cada valor, não só o texto inteiro
            out.extend(x.split("\t")[-1].strip() for x in v.splitlines() if x.count("\t") == 6 and len(x.split("\t")[-1].strip()) >= 12)
        elif isinstance(v, str) and len(v.strip()) >= 8:
            out.append(v.strip())
        elif isinstance(v, dict):
            for k, x in v.items():
                if any(p in str(k).lower() for p in ("chave", "token", "key", "segredo", "senha")):
                    junta(x, prof + 1)
                elif isinstance(x, dict):
                    junta(x, prof + 1)
    for v in dados.values():
        junta(v if isinstance(v, (dict, str)) else None)
    return sorted(set(out), key=len, reverse=True)


def estado() -> dict:
    """Para a tela e o diagnóstico: nada de segredo, só se o arquivo abre e em que modo."""
    try:
        _ler_disco()
        _estado["erro"] = None
    except ErroSegredos as e:
        _estado["erro"] = _msg_erro(e)
    return {"modo": modo(), "protegido": os.name == "nt", "erro": _estado["erro"], "migracao": _estado["migracao"]}


# ---------------------------------------------------------------- migração do texto puro
def _apagar_texto_puro(arq: Path) -> None:
    """Zera e apaga um arquivo que tinha segredo em texto puro (o zerar é o melhor que dá; SSD pode guardar cópia)."""
    try:
        tam = arq.stat().st_size
        with open(arq, "r+b") as f:
            f.write(b"\0" * tam)
            f.flush()
            os.fsync(f.fileno())
    except OSError:
        pass
    arq.unlink(missing_ok=True)


def _fontes_texto_puro() -> dict:
    """{nome: (valor, como_apagar)} do que ainda está em texto puro."""
    fontes: dict = {}
    # 1) config.json
    try:
        bruto = json.loads(config.CONFIG_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        bruto = None
    if isinstance(bruto, dict) and str(bruto.get(ANTHROPIC) or "").strip():
        fontes[ANTHROPIC] = (str(bruto[ANTHROPIC]).strip(), config.remover_chave_legada)
    # 2) dados/voz/segredos.json
    voz = config.DADOS / "voz" / "segredos.json"
    try:
        d = json.loads(voz.read_text(encoding="utf-8"))
        if isinstance(d, dict) and d:
            fontes[VOZ] = (d, lambda a=voz: _apagar_texto_puro(a))
        elif voz.exists():
            _apagar_texto_puro(voz)
    except (OSError, ValueError):
        pass
    # 3) github_token.txt (na pasta acima de app/, no mesmo disco)
    from . import atualizacao
    try:
        tok = atualizacao.ARQ_CHAVE.read_text(encoding="utf-8-sig").strip()
        if tok:
            fontes[GITHUB] = (tok, lambda a=atualizacao.ARQ_CHAVE: _apagar_texto_puro(a))
        elif atualizacao.ARQ_CHAVE.exists():
            atualizacao.ARQ_CHAVE.unlink(missing_ok=True)
    except OSError:
        pass
    return fontes


def migrar() -> dict:
    """Leva os segredos em texto puro para o arquivo protegido. Só apaga o texto puro DEPOIS de conferir que o
    arquivo protegido devolve exatamente o mesmo valor. Nunca levanta: devolve {"migrados": [...], "erro": ...}."""
    res: dict = {"migrados": [], "erro": None, "quando": time.time()}
    try:
        fontes = _fontes_texto_puro()
        if not fontes:
            _estado["migracao"] = res
            return res
        with _trava, config.trava(arquivo()):
            # ilegível: o texto puro é a cópia boa, recomeça a partir dele; preso: desiste sem apagar nada (o texto
            # puro continua valendo e a migração tenta de novo na próxima abertura)
            dados = _ler_para_gravar()
            for nome, (valor, _) in fontes.items():
                if nome == VOZ and isinstance(dados.get(VOZ), dict):
                    dados[VOZ] = dict(dados[VOZ], **valor)   # o texto puro é o mais novo (só existe antes de migrar)
                else:
                    dados[nome] = valor
            _gravar_disco(dados)
            conferido = _ler_disco(usar_cache=False)
        for nome, (valor, apagar) in fontes.items():
            if (conferido.get(nome) == valor) or (nome == VOZ and all(conferido.get(VOZ, {}).get(k) == v
                                                                     for k, v in valor.items())):
                apagar()
                res["migrados"].append(nome)
            else:
                res["erro"] = "conferência falhou"
    except ErroSegredos as e:
        res["erro"] = str(e)
    except Exception as e:  # noqa: BLE001 - nunca derruba a abertura do app; o texto puro continua valendo
        res["erro"] = type(e).__name__
    _estado["migracao"] = res
    return res
