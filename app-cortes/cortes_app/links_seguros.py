"""Links que vão para o yt-dlp (e outros baixadores) sem virar opção de linha de comando.

Um "link" que começa com "-" (ex.: "--config-locations=regras.md", "--exec ...") seria lido pelo yt-dlp como opção
e pode rodar um comando. Por isso:
- só entram links http(s) de tamanho razoável, sem espaço nem caractere de controle (`link_valido`/`limpar_links`),
  na criação de referência, na importação do pacote do canal e na leitura (defesa em profundidade);
- TODA chamada ao yt-dlp passa "--" antes dos links (`conferir_args`): depois dele o yt-dlp não lê mais opções.
"""
from __future__ import annotations

import re

MAX_LINK = 2048
MAX_LINKS = 20
_LINK = re.compile(r"^https?://[^\s\x00-\x1f\x7f\"'<>\\^`{|}]+$", re.I)
_BUSCA = re.compile(r"^ytsearch\d{0,2}:[^\x00-\x1f\x7f]{1,160}$")


def link_valido(u) -> bool:
    return isinstance(u, str) and 10 <= len(u) <= MAX_LINK and bool(_LINK.fullmatch(u))


def limpar_links(lista, maximo: int = MAX_LINKS) -> list:
    """Só os links http(s) válidos, sem repetir, até `maximo`."""
    out = []
    for u in lista if isinstance(lista, list) else []:
        u = u.strip() if isinstance(u, str) else u
        if link_valido(u) and u not in out:
            out.append(u)
        if len(out) >= maximo:
            break
    return out


def caminho_de_rede(c) -> bool:
    """Caminho UNC/de rede (\\\\servidor\\pasta, //servidor/pasta, \\\\?\\UNC\\...): abrir um desses faz o Windows mandar o hash
    NTLM da conta para o servidor. O app só trabalha com discos do próprio PC."""
    t = str(c or "").strip().strip('"')
    return t[:2] in ("\\\\", "//", "\\/", "/\\") or t.lower().startswith(("\\\\?\\unc", "file:"))


CHAVES_CAMINHO = ("caminho", "arquivo", "pasta", "path", "origem", "destino")


def conferir_args(args: list) -> list:
    """Confere os argumentos de uma chamada ao yt-dlp: tem de haver "--" e tudo depois dele tem de ser link http(s)
    (ou uma busca "ytsearchN:..."). Levanta ValueError; devolve a lista em str."""
    args = [str(a) for a in args]
    if "--" not in args:
        raise ValueError("chamada do yt-dlp sem '--' antes dos links")
    alvos = args[args.index("--") + 1:]
    if not alvos:
        raise ValueError("chamada do yt-dlp sem link")
    for a in alvos:
        if not (link_valido(a) or _BUSCA.fullmatch(a)):
            raise ValueError(f"link recusado: {a[:80]!r}")
    return args
