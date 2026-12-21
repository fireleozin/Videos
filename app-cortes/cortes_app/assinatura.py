"""Atualização assinada (Ed25519) — 1.7.2.

O QUE É ASSINADO (o app confere ANTES de instalar; o atualizador confere de novo o que baixou):
    Destaq-atualizacao-v1
    versao: 1.7.3
    commit: <sha do commit da versão, como está no versao.json>
    manifesto: <SHA-256 do manifesto da pasta app-cortes/ NAQUELE commit>
    versao_json: <SHA-256 do versao.json em forma canônica>

- "manifesto": uma linha "<sha256 do arquivo>  <caminho relativo a app-cortes/>\\n" por arquivo, em ordem de caminho
  (bytes UTF-8), e o SHA-256 do texto todo. O script de publicação (scripts/assinar_versao.py) monta a partir do git
  (o commit exato) e o atualizador monta a partir do zip baixado e extraído, ANTES de trocar qualquer arquivo. Por que
  não o SHA-256 do zip: o GitHub não garante que o zip de um commit saia sempre com os mesmos bytes (já mudou antes);
  o conteúdo dos arquivos, sim. Assim nada depende de onde o zip veio: GitHub, espelho, outro canal de download.
- "versao_json": json.dumps(dados, sort_keys=True, ensure_ascii=False, separators=(",", ":")). Cobre as novidades
  mostradas na tela e a data, além da versão e do commit (que também vêm em linhas próprias).
- Versão + commit amarrados impedem servir uma versão antiga assinada como se fosse nova; o app ainda só oferece
  versões maiores que a instalada.

CHAVES: o app conhece as PÚBLICAS (principal e reserva). As privadas nunca entram no repositório (que é público):
ficam num arquivo fora dele (scripts/gerar_chaves.py). Se a principal se perder ou vazar, a próxima versão sai
assinada pela reserva e já traz um novo par em CHAVES_PUBLICAS.

POR QUE Ed25519 EM PYTHON PURO (RFC 8032, seção 6) e não a biblioteca `cryptography`: o atualizador roda com o Python
base, só com a biblioteca padrão (o venv está sendo trocado), e a primeira versão que verifica chega por um atualizador
que não sabe nada disso; uma biblioteca nova a mais no requirements seria mais um ponto de falha justamente na
atualização. Verificar uma assinatura usa só dados públicos (não há segredo para vazar por tempo de execução), leva
alguns milissegundos e é testado com os vetores da própria RFC (tests/unit/test_172_assinatura.py). Assinar e gerar
chave também funcionam aqui (os scripts usam), sempre no PC de quem publica, nunca no app.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path

# ------------------------------------------------------------------------------------------------ chaves públicas
# TODO(publicação da 1.7.2): cole aqui as chaves PÚBLICAS impressas por scripts/gerar_chaves.py (base64, 44 letras).
# Ordem: (principal, reserva). Enquanto estiver vazio, a verificação fica DESLIGADA (o app atualiza como antes e a tela
# diz "sem verificação"): isso evita que um esquecimento deixe todo mundo preso numa versão. O scripts/assinar_versao.py
# se recusa a assinar um commit cujo app não traga a chave pública que confere a assinatura.
CHAVES_PUBLICAS: tuple = (
    "1RJOnydr8n74bNcWc+kAb0cgltPrdnSDX9qgd9BRl1k=",  # principal (21/12/2026)
    "/xDj8fH3cntgnV7G//cW0gTeHDW/eJmP59FmxTkv0k4=",  # reserva (a privada fica guardada fora do PC)
)
NOMES_CHAVES = ("principal", "reserva")
CABECALHO = "Destaq-atualizacao-v1"
FORMATO_SIG = "destaq-versao-sig"


def verificacao_ativa(chaves=None) -> bool:
    return bool(CHAVES_PUBLICAS if chaves is None else chaves)


# ------------------------------------------------------------------------------------------------ Ed25519 (RFC 8032)
_P = 2 ** 255 - 19
_L = 2 ** 252 + 27742317777372353535851937790883648493


def _inv(x: int) -> int:
    return pow(x, _P - 2, _P)


_D = -121665 * _inv(121666) % _P
_RAIZ_M1 = pow(2, (_P - 1) // 4, _P)


def _soma(a: tuple, b: tuple) -> tuple:
    x1, y1, z1, t1 = a
    x2, y2, z2, t2 = b
    aa = (y1 - x1) * (y2 - x2) % _P
    bb = (y1 + x1) * (y2 + x2) % _P
    cc = 2 * t1 * t2 * _D % _P
    dd = 2 * z1 * z2 % _P
    e, f, g, h = bb - aa, dd - cc, dd + cc, bb + aa
    return (e * f % _P, g * h % _P, f * g % _P, e * h % _P)


def _mult(s: int, ponto: tuple) -> tuple:
    q = (0, 1, 1, 0)
    while s > 0:
        if s & 1:
            q = _soma(q, ponto)
        ponto = _soma(ponto, ponto)
        s >>= 1
    return q


def _iguais(a: tuple, b: tuple) -> bool:
    return (a[0] * b[2] - b[0] * a[2]) % _P == 0 and (a[1] * b[2] - b[1] * a[2]) % _P == 0


def _recupera_x(y: int, sinal: int):
    if y >= _P:
        return None
    x2 = (y * y - 1) * _inv(_D * y * y + 1) % _P
    if x2 == 0:
        return None if sinal else 0
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P != 0:
        x = x * _RAIZ_M1 % _P
    if (x * x - x2) % _P != 0:
        return None
    if (x & 1) != sinal:
        x = _P - x
    return x


_GY = 4 * _inv(5) % _P
_GX = _recupera_x(_GY, 0)
_G = (_GX, _GY, 1, _GX * _GY % _P)


def _comprime(ponto: tuple) -> bytes:
    zi = _inv(ponto[2])
    x, y = ponto[0] * zi % _P, ponto[1] * zi % _P
    return int.to_bytes(y | ((x & 1) << 255), 32, "little")


def _descomprime(b: bytes):
    if len(b) != 32:
        return None
    y = int.from_bytes(b, "little")
    sinal = y >> 255
    y &= (1 << 255) - 1
    x = _recupera_x(y, sinal)
    return None if x is None else (x, y, 1, x * y % _P)


def _h(dados: bytes) -> int:
    return int.from_bytes(hashlib.sha512(dados).digest(), "little") % _L


def _expande(semente: bytes) -> tuple:
    if len(semente) != 32:
        raise ValueError("a chave privada Ed25519 tem 32 bytes")
    h = hashlib.sha512(semente).digest()
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def publica_de(semente: bytes) -> bytes:
    a, _ = _expande(semente)
    return _comprime(_mult(a, _G))


def assinar(semente: bytes, mensagem: bytes) -> bytes:
    """Assinatura Ed25519 (64 bytes). Só nos scripts de publicação, no PC de quem publica."""
    a, prefixo = _expande(semente)
    pub = _comprime(_mult(a, _G))
    r = _h(prefixo + mensagem)
    rb = _comprime(_mult(r, _G))
    s = (r + _h(rb + pub + mensagem) * a) % _L
    return rb + int.to_bytes(s, 32, "little")


def verificar(publica: bytes, mensagem: bytes, assinatura_: bytes) -> bool:
    """True se a assinatura confere (RFC 8032 5.1.7, com as checagens de tamanho, ponto válido e S < L)."""
    if len(publica) != 32 or len(assinatura_) != 64:
        return False
    a = _descomprime(publica)
    if a is None:
        return False
    rb = assinatura_[:32]
    r = _descomprime(rb)
    if r is None:
        return False
    s = int.from_bytes(assinatura_[32:], "little")
    if s >= _L:
        return False
    h = _h(rb + publica + mensagem)
    return _iguais(_mult(s, _G), _soma(r, _mult(h, a)))


# ------------------------------------------------------------------------------------------------ mensagem canônica
def versao_json_sha256(dados: dict) -> str:
    texto = json.dumps(dados, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def mensagem(versao: str, commit: str, manifesto: str, vj_sha: str) -> bytes:
    return (f"{CABECALHO}\nversao: {str(versao).strip()}\ncommit: {str(commit).strip().lower()}\n"
            f"manifesto: {str(manifesto).strip().lower()}\nversao_json: {str(vj_sha).strip().lower()}\n").encode("utf-8")


def _linhas_manifesto(itens) -> str:
    """itens: [(caminho_relativo_posix, sha256_hex)] -> texto canônico."""
    return "".join(f"{sha}  {cam}\n" for cam, sha in sorted(itens, key=lambda x: x[0].encode("utf-8")))


def manifesto_de_itens(itens) -> str:
    return hashlib.sha256(_linhas_manifesto(itens).encode("utf-8")).hexdigest()


def manifesto_de_pasta(pasta: Path) -> str:
    """SHA-256 do manifesto de todos os arquivos de `pasta` (o app-cortes/ extraído do zip)."""
    pasta = Path(pasta)
    itens = []
    for raiz, _dirs, arquivos in os.walk(pasta):
        for nome in arquivos:
            arq = Path(raiz) / nome
            h = hashlib.sha256()
            with open(arq, "rb") as f:
                for bloco in iter(lambda: f.read(1024 * 1024), b""):
                    h.update(bloco)
            itens.append((arq.relative_to(pasta).as_posix(), h.hexdigest()))
    return manifesto_de_itens(itens)


# ------------------------------------------------------------------------------------------------ versao.sig
def montar_sig(versao_json: dict, manifesto: str, semente: bytes, nome_chave: str = "principal") -> dict:
    vj = versao_json_sha256(versao_json)
    msg = mensagem(versao_json["versao"], versao_json["commit"], manifesto, vj)
    return {"formato": FORMATO_SIG, "v": 1, "versao": versao_json["versao"], "commit": versao_json["commit"],
            "manifesto": manifesto, "versao_json": vj, "chave": nome_chave,
            "publica": base64.b64encode(publica_de(semente)).decode("ascii"),
            "assinatura": base64.b64encode(assinar(semente, msg)).decode("ascii")}


def conferir(versao_json: dict, sig, chaves=None) -> dict:
    """Confere o versao.sig contra o versao.json baixado. Devolve
    {"ok": bool, "estado": "ok"|"ausente"|"invalida"|"desligada", "chave": "principal"|"reserva"|None,
     "manifesto": sha|None, "motivo": texto}. Nunca levanta."""
    chaves = CHAVES_PUBLICAS if chaves is None else tuple(chaves)
    if not chaves:
        return {"ok": True, "estado": "desligada", "chave": None, "manifesto": None,
                "motivo": "verificação de assinatura ainda não ativada nesta versão do app"}
    if not isinstance(sig, dict) or not sig:
        return {"ok": False, "estado": "ausente", "chave": None, "manifesto": None,
                "motivo": "a versão nova veio sem o arquivo de assinatura (versao.sig)"}
    try:
        if sig.get("formato") != FORMATO_SIG:
            raise ValueError("formato")
        if str(sig.get("versao")) != str(versao_json.get("versao")) or \
                str(sig.get("commit", "")).lower() != str(versao_json.get("commit", "")).lower():
            return {"ok": False, "estado": "invalida", "chave": None, "manifesto": None,
                    "motivo": "a assinatura é de outra versão (versão ou commit não batem)"}
        vj = versao_json_sha256(versao_json)
        if str(sig.get("versao_json", "")).lower() != vj:
            return {"ok": False, "estado": "invalida", "chave": None, "manifesto": None,
                    "motivo": "o versao.json foi alterado depois de assinado"}
        manifesto = str(sig.get("manifesto") or "").lower()
        if len(manifesto) != 64 or any(c not in "0123456789abcdef" for c in manifesto):
            raise ValueError("manifesto")
        assinatura_ = base64.b64decode(str(sig.get("assinatura") or ""), validate=True)
    except (ValueError, TypeError, AttributeError):
        return {"ok": False, "estado": "invalida", "chave": None, "manifesto": None,
                "motivo": "o arquivo de assinatura está estragado"}
    msg = mensagem(versao_json["versao"], versao_json["commit"], manifesto, vj)
    for i, pub in enumerate(chaves):
        try:
            pb = base64.b64decode(pub, validate=True)
        except (ValueError, TypeError):
            continue
        if verificar(pb, msg, assinatura_):
            return {"ok": True, "estado": "ok", "chave": NOMES_CHAVES[i] if i < len(NOMES_CHAVES) else f"chave {i + 1}",
                    "manifesto": manifesto, "motivo": ""}
    return {"ok": False, "estado": "invalida", "chave": None, "manifesto": None,
            "motivo": "a assinatura não confere com nenhuma chave do Destaq"}
