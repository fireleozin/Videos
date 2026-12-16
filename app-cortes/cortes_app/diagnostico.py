"""G6: "Copiar diagnóstico" e "Relatar problema".

Monta um texto curto para colar num pedido de ajuda: versão, sistema, placa de vídeo/encoder, espaço livre no disco
do app, os últimos erros (dados/app.log e dados/eventos.jsonl) e o estado dos lotes.

Privacidade (o texto pode ir parar num grupo, num e-mail ou no GitHub, que é público): NUNCA leva chaves de API,
tokens, e-mails, nome de usuário do Windows, nomes de pessoas nem caminhos com a pasta do usuário. Tudo passa por
`redigir()` no fim, mesmo o que já parece limpo.
"""
import getpass
import json
import os
import platform
import re
import time
from pathlib import Path

from . import config

# ---------------------------------------------------------------- redação (tirar dados sensíveis)
_PADROES = [
    # chaves e tokens conhecidos
    (re.compile(r"sk-ant-[A-Za-z0-9_\-]{8,}"), "[chave-anthropic]"),
    (re.compile(r"sk-[A-Za-z0-9_\-]{16,}"), "[chave]"),
    (re.compile(r"\bsk_[A-Za-z0-9]{16,}"), "[chave-elevenlabs]"),           # chave da ElevenLabs (tela Voz)
    (re.compile(r"github_pat_[A-Za-z0-9_]{10,}"), "[token-github]"),
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{16,}"), "[token-github]"),
    (re.compile(r"AIza[0-9A-Za-z_\-]{20,}"), "[chave]"),
    (re.compile(r"(?i)\b(bearer|authorization|x-api-key|api[_-]?key|token|senha|password|secret)\b\s*[:=]\s*\S+"),
     r"\1=[oculto]"),
    (re.compile(r"(?i)([?&](?:key|token|sig|signature|access_token)=)[^&\s]+"), r"\1[oculto]"),
    # e-mail
    (re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"), "[e-mail]"),
    # pasta do usuário no Windows, macOS e Linux (C:\Users\Fulana\..., /home/fulana/...)
    (re.compile(r"(?i)([A-Z]:[\\/]+(?:Users|Usuários|Usuarios|Documents and Settings)[\\/]+)[^\\/\s\"']+"),
     r"\1[usuario]"),
    (re.compile(r"(/(?:home|Users)/)[^/\s\"']+"), r"\1[usuario]"),
    # longas sequências numéricas (CPF, telefone, cartão)
    (re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b"), "[numero]"),
    (re.compile(r"(?<!\d)(?:\+?55\s?)?\(?\d{2}\)?\s?9?\d{4}[-\s]?\d{4}(?!\d)"), "[telefone]"),
]


def _nomes_sensiveis() -> list:
    """Nome do usuário do Windows e nomes de pessoas que o app conhece (canal, @, nomes liberados)."""
    nomes = set()
    for fonte in (lambda: getpass.getuser(), lambda: os.environ.get("USERNAME", ""), lambda: os.environ.get("USER", ""),
                  lambda: Path.home().name):
        try:
            n = str(fonte() or "").strip()
        except Exception:  # noqa: BLE001
            n = ""
        if len(n) >= 3 and n.lower() not in ("root", "user", "admin", "usuario", "public"):
            nomes.add(n)
    try:
        cfg = config.carregar()
        for k in ("nome_canal", "arroba"):
            v = str(cfg.get(k) or "").strip().lstrip("@")
            if len(v) >= 3 and not config.nome_provisorio(v) and not config.arroba_provisoria(v):
                nomes.add(v)
        for c in cfg.get("canais") or []:
            for n in c.get("nomes_liberados") or []:
                if len(str(n)) >= 3:
                    nomes.add(str(n))
    except Exception:  # noqa: BLE001
        pass
    return sorted(nomes, key=len, reverse=True)


def redigir(texto: str, extras: list | None = None) -> str:
    """Tira chaves, tokens, e-mails, telefones/CPF, o nome do usuário e caminhos com a pasta do usuário."""
    t = str(texto or "")
    try:
        chave = str(config.carregar().get("anthropic_api_key") or "").strip()
    except Exception:  # noqa: BLE001
        chave = ""
    for segredo in [chave, os.environ.get("ANTHROPIC_API_KEY", ""), os.environ.get("GITHUB_TOKEN", "")]:
        if segredo and len(segredo) >= 8:
            t = t.replace(segredo, "[chave]")
    for rx, troca in _PADROES:
        t = rx.sub(troca, t)
    for n in list(extras or []) + _nomes_sensiveis():
        if n:
            t = re.sub(re.escape(n), "[nome]", t, flags=re.I)
    # a pasta do app pode estar dentro da pasta do usuário: fica só "<app>"
    try:
        base = str(config.BASE)
        if base and len(base) > 3:
            t = t.replace(base, "<app>").replace(base.replace("\\", "/"), "<app>")
    except Exception:  # noqa: BLE001
        pass
    return t


# ---------------------------------------------------------------- partes do relatório
def _ultimas_linhas(arq: Path, n: int = 400) -> list:
    try:
        with open(arq, "rb") as f:
            f.seek(0, 2)
            tam = f.tell()
            f.seek(max(0, tam - 200_000))
            return f.read().decode("utf-8", errors="replace").splitlines()[-n:]
    except OSError:
        return []


_ERRO = re.compile(r"(?i)traceback|error|erro|exception|falh|failed|não deu|nao deu")


def erros_do_log(limite: int = 15) -> list:
    """Últimas linhas com cara de erro do app.log (e app.log.1), sem repetir."""
    linhas = _ultimas_linhas(config.DADOS / "app.log.1", 200) + _ultimas_linhas(config.DADOS / "app.log", 400)
    vistos, out = set(), []
    for ln in reversed(linhas):
        ln = ln.strip()
        if not ln or not _ERRO.search(ln):
            continue
        chave = re.sub(r"\d+", "#", ln)[:160]
        if chave in vistos:
            continue
        vistos.add(chave)
        out.append(ln[:300])
        if len(out) >= limite:
            break
    return list(reversed(out))


def erros_dos_eventos(limite: int = 10) -> list:
    out = []
    for ln in reversed(_ultimas_linhas(config.DADOS / "eventos.jsonl", 400)):
        try:
            e = json.loads(ln)
        except ValueError:
            continue
        if e.get("nivel") == "erro":
            quando = time.strftime("%d/%m %H:%M", time.localtime(float(e.get("quando") or 0)))
            out.append(f"{quando} · {e.get('titulo', '')}: {str(e.get('texto', ''))[:200]}")
            if len(out) >= limite:
                break
    return list(reversed(out))


def estado_lotes(limite: int = 12) -> list:
    from . import pipeline
    out = []
    if not config.LOTES.exists():
        return out
    lotes = sorted(config.LOTES.glob("*/lote.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:limite]
    for p in lotes:
        lote = p.parent.name
        try:
            st = pipeline.status_real(lote)
            dados = pipeline.ler(lote, "lote.json", {}) or {}
            linha = (f"{lote[:17]} · {dados.get('modo', 'cortes')} · {st.get('etapa', '?')}"
                     f" ({int(float(st.get('progresso') or 0) * 100)}%) · avaliador {dados.get('avaliador') or '-'}"
                     f" · {len(dados.get('videos') or [])} vídeo(s)")
            if st.get("etapa") == "erro" and st.get("erro"):
                linha += f" · erro: {str(st['erro'])[:160]}"
            out.append(linha)
        except Exception as e:  # noqa: BLE001
            out.append(f"{lote[:17]} · não deu para ler ({type(e).__name__})")
    return out


def _disco() -> str:
    try:
        import psutil
        u = psutil.disk_usage(str(config.BASE))
        letra = (os.path.splitdrive(str(config.BASE))[0] or "/").upper()
        return f"{letra} {u.free / 1e9:.1f} GB livres de {u.total / 1e9:.1f} GB"
    except Exception as e:  # noqa: BLE001
        return f"não deu para medir ({type(e).__name__})"


def _gpu() -> str:
    if os.name != "nt":
        return "-"
    try:
        import subprocess
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "(Get-CimInstance Win32_VideoController).Name -join '; '"],
                           capture_output=True, text=True, timeout=8,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return (r.stdout or "").strip() or "-"
    except Exception:  # noqa: BLE001
        return "-"


def _pc() -> str:
    try:
        from . import placa_video
        hw = placa_video.hardware()
        return (f"{hw.get('processador')} · {hw.get('nucleos_fisicos')} núcleos físicos / {hw.get('nucleos')} lógicos"
                f" · {hw.get('ram_gb')} GB de memória")
    except Exception as e:  # noqa: BLE001
        return f"não deu para ler ({type(e).__name__})"


def _extras_162() -> list:
    """1.6.2: ficha do PC, o teste da placa de vídeo, o fim do app.log e do tmp/atualizacao.log (a dona ajuda o
    Danilo de longe com isto). Tudo passa pelo redigir() no fim, como o resto."""
    out = ["--- PC ---", f"Processador e memória: {_pc()}"]
    try:
        from . import fila, leve, placa_video
        t = placa_video.ultimo_teste()
        out.append(f"Modo PC leve: {'ligado' if leve.ligado() else 'desligado'} · placa no detector: "
                   f"{'ligada' if placa_video.ligado() else 'desligada'} · componente DirectML: "
                   f"{placa_video.instalado() or 'não instalado'}")
        if t:
            out += ["", "--- Teste da placa de vídeo ---", *placa_video.relatorio_texto(t).splitlines()[1:]]
        f = fila.para_tela()
        out += ["", "--- Fila da noite ---", f"Hora {f['hora']} · {len(f['itens'])} na fila · rodando: "
                f"{'sim' if f.get('rodando') else 'não'}" + (" · não terminou (app fechado na hora)" if f.get('retomar')
                                                             else "")]
    except Exception as e:  # noqa: BLE001
        out.append(f"(extras: {type(e).__name__})")
    out += ["", "--- Fim do app.log ---", *[ln[:300] for ln in _ultimas_linhas(config.DADOS / "app.log", 40)]]
    atual = config.BASE.parent / "tmp" / "atualizacao.log"
    linhas = _ultimas_linhas(atual, 30)
    out += ["", "--- Fim do tmp/atualizacao.log ---", *([ln[:300] for ln in linhas] or ["(nenhuma atualização)"]), ""]
    return out


def montar(versao: str = "") -> dict:
    """{texto, gerado_em}: o relatório pronto para copiar (já redigido)."""
    from . import midia
    cfg = config.carregar()
    try:
        enc = midia.escolher_encoder(cfg.get("encoder", "auto"))
    except Exception:  # noqa: BLE001
        enc = "?"
    modo = cfg.get("acesso_claude", "assinatura")
    partes = [
        "=== Diagnóstico do Estúdio de Cortes ===",
        f"Gerado em: {time.strftime('%d/%m/%Y %H:%M')}",
        f"Versão: {versao or '?'}",
        f"Sistema: {platform.system()} {platform.release()} ({platform.machine()}) · Python {platform.python_version()}",
        f"Placa de vídeo: {_gpu()} · encoder: {enc}",
        f"Disco do app: {_disco()}",
        f"Acesso ao Claude: {modo} · transcrição: {cfg.get('whisper_modelo', '?')}",
        f"Canais: {len(cfg.get('canais') or [])}",
        "",
        "--- Lotes recentes ---",
        *(estado_lotes() or ["(nenhum)"]),
        "",
        "--- Últimos erros (avisos do app) ---",
        *(erros_dos_eventos() or ["(nenhum)"]),
        "",
        "--- Últimos erros (app.log) ---",
        *(erros_do_log() or ["(nenhum)"]),
        "",
        *_extras_162(),
        "(Este texto não leva chaves, senhas, e-mails nem nomes: o app tira antes de copiar.)",
    ]
    return {"texto": redigir("\n".join(partes)), "gerado_em": time.time()}


def salvar_relato(descricao: str, versao: str = "") -> dict:
    """"Relatar problema": grava dados/relatos/relato_AAAAMMDD_HHMMSS.txt com o que a pessoa escreveu + o diagnóstico
    (tudo redigido). Devolve {arquivo, nome, texto}. O arquivo fica no D: (pasta do app), nunca no C:."""
    desc = redigir(str(descricao or "").strip()[:4000])
    diag = montar(versao)["texto"]
    texto = ("=== Relato de problema ===\n" + (desc or "(sem descrição)") + "\n\n" + diag)
    pasta = config.DADOS / "relatos"
    pasta.mkdir(parents=True, exist_ok=True)
    nome = time.strftime("relato_%Y%m%d_%H%M%S.txt")
    config.gravar_atomico(pasta / nome, texto)
    antigos = sorted(pasta.glob("relato_*.txt"))[:-30]      # guarda só os 30 últimos
    for a in antigos:
        try:
            a.unlink()
        except OSError:
            pass
    return {"arquivo": str(pasta / nome), "nome": nome, "texto": texto}
