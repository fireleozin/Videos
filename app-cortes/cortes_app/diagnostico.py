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
import unicodedata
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
    # contas das redes: Google, Meta e TikTok
    (re.compile(r"\bGOCSPX-[A-Za-z0-9_\-]{8,}"), "[segredo-google]"),
    (re.compile(r"\bya29\.[A-Za-z0-9_\-.]{8,}"), "[acesso-google]"),
    (re.compile(r"\b1//0[A-Za-z0-9_\-]{8,}"), "[acesso-google]"),
    (re.compile(r"\bEAA[A-Za-z0-9]{12,}"), "[acesso-meta]"),
    (re.compile(r"\b(?:act|rft)\.[A-Za-z0-9_\-!.*%]{12,}"), "[acesso-tiktok]"),
    (re.compile(r"(?i)\b(authorization)\b[\"']?\s*[:=]\s*[\"']?(?:(?:bearer|oauth|basic)\s+)?[^\s\"',}]+"), r"\1=[oculto]"),
    (re.compile(r"(?i)\b(bearer|oauth)\s+[A-Za-z0-9._~+/=\-]{12,}"), r"\1 [oculto]"),
    (re.compile(r"(?i)\b((?:client|app)_?secret|code_verifier|(?:access|refresh|id)_token|fb_exchange_token|appsecret_proof|upload_id"
                r"|token_(?:renovar|acesso|pagina|sessao))\b([\"']?\s*[:=]\s*[\"']?)[^\s\"'&,}]+"), r"\1\2[oculto]"),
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
    try:                                   # 1.7.2: tudo o que está no arquivo protegido (voz, GitHub...)
        from . import segredos
        guardados = segredos.valores_para_redigir()
    except Exception:  # noqa: BLE001
        guardados = []
    for segredo in [chave, os.environ.get("ANTHROPIC_API_KEY", ""), os.environ.get("GITHUB_TOKEN", ""), *guardados]:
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
        from . import servidor   # noqa: PLC0415
        out.append(f"Ícone perto do relógio: {servidor.BANDEJA['situacao'] or 'sem informação'}")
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
        "=== Diagnóstico do Destaq ===",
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


# ---------------------------------------------------------------- anexos do relato (prints, áudio, vídeo curto...)
MAX_ANEXOS = 6
LIMITE_IMAGEM = 10 * 1024 * 1024
LIMITE_OUTRO = 25 * 1024 * 1024
LIMITE_TOTAL = 60 * 1024 * 1024
MANTER_RELATOS = 30
EXT_IMAGEM = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
EXT_OUTROS = {
    # vídeo curto e áudio (celular, GoPro, gravador do Windows, WhatsApp)
    ".mp4", ".mov", ".m4v", ".webm", ".mkv", ".3gp", ".m4a", ".mp3", ".wav", ".opus", ".ogg", ".oga", ".3ga",
    ".amr", ".aac", ".flac", ".weba", ".wma",
    # texto, registro, documento e pacote
    ".txt", ".log", ".json", ".csv", ".srt", ".pdf", ".zip",
}
EXT_PERMITIDAS = EXT_IMAGEM | EXT_OUTROS
_RESERVADOS = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$", *(f"COM{i}" for i in range(10)),
               *(f"LPT{i}" for i in range(10)), "COM¹", "COM²", "COM³", "LPT¹", "LPT²", "LPT³"}
_RE_ID_RELATO = re.compile(r"relato_\d{8}_\d{6}(?:_\d{1,3})?")


class ErroRelato(Exception):
    """Anexo recusado (tipo, tamanho, quantidade): a mensagem vai como está para a tela."""

    def __init__(self, msg: str, status: int = 400):
        super().__init__(msg)
        self.status = status


def _mb(n: int) -> str:
    return f"{n / (1024 * 1024):.0f} MB" if n >= 1024 * 1024 else f"{max(1, round(n / 1024))} KB"


def nome_seguro(nome: str, padrao: str = "anexo") -> str:
    """Nome de arquivo que o Windows aceita e que não sai da pasta: sem caminho (/ ou \\), sem <>:"|?*, caracteres
    de controle nem de formatação invisíveis (categoria Unicode Cf, ex.: U+202E, que inverte o texto e disfarça
    "gpj.exe" como "exe.jpg"), sem ponto/espaço no começo ou no fim, sem nomes reservados (CON, NUL, COM1...) e com
    no máximo 80 caracteres (a extensão é mantida). Só extensão (".png") vira "anexo.png"; "foto." fica "foto",
    sem extensão (e tipo_anexo recusa)."""
    n = re.split(r"[\\/]", str(nome or ""))[-1]
    n = "".join(ch for ch in n if unicodedata.category(ch) != "Cf")
    n = re.sub(r'[\x00-\x1f\x7f<>:"|?*]', "_", n)
    n = re.sub(r"\s+", " ", n).strip().rstrip(". ")
    # a extensão é procurada ANTES de tirar os pontos do começo (".png" = só extensão, não um nome "png")
    ponto = n.rfind(".")
    ext = n[ponto:] if ponto >= 0 else ""
    if ext and (" " in ext or len(ext) < 2):
        ext = ""
    base = n[: len(n) - len(ext)] if ext else n
    base = base.strip(". ")
    if not base or set(base) <= {"_", ".", " "}:        # ".png" sozinho, só caracteres inválidos
        base = padrao
    ext = ext.lower()[:10]
    if base.split(".")[0].strip().upper() in _RESERVADOS:
        base = "_" + base
    base = base[: max(1, 80 - len(ext))].rstrip(". ")
    return (base or padrao) + ext


def tipo_anexo(nome: str) -> str:
    """'imagem' ou 'arquivo'; ErroRelato se a extensão não for aceita."""
    ext = os.path.splitext(nome)[1].lower()
    if ext in EXT_IMAGEM:
        return "imagem"
    if ext in EXT_OUTROS:
        return "arquivo"
    raise ErroRelato(f"“{nome}” não pode ir junto: tipo {ext or 'sem extensão'} não aceito. Mande print (PNG, JPG), "
                     "vídeo ou áudio curto, TXT, LOG, PDF ou ZIP.", 415)


def limite_de(nome: str) -> int:
    return LIMITE_IMAGEM if tipo_anexo(nome) == "imagem" else LIMITE_OUTRO


def validar_anexos(itens: list) -> None:
    """itens: [(nome, tamanho_ou_None)]. Confere quantidade, tipo e tamanho ANTES de gravar qualquer coisa."""
    if len(itens) > MAX_ANEXOS:
        raise ErroRelato(f"No máximo {MAX_ANEXOS} anexos por relato (vieram {len(itens)}).")
    total = 0
    for nome, tam in itens:
        lim = limite_de(nome)
        if isinstance(tam, int):
            if tam > lim:
                raise ErroRelato(f"“{nome}” tem {_mb(tam)}: o máximo é {_mb(lim)} "
                                 f"({'imagem' if lim == LIMITE_IMAGEM else 'vídeo, áudio ou outro arquivo'}).", 413)
            total += tam
    if total > LIMITE_TOTAL:
        raise ErroRelato(f"Os anexos somam {_mb(total)}: o máximo é {_mb(LIMITE_TOTAL)} por relato.", 413)


def pasta_relatos() -> Path:
    return config.DADOS / "relatos"


def pasta_do_relato(rid: str) -> Path | None:
    """Pasta de um relato pelo id (relato_AAAAMMDD_HHMMSS), só dentro de dados/relatos; None se não existir."""
    if not _RE_ID_RELATO.fullmatch(str(rid or "")):
        return None
    base = pasta_relatos().resolve()
    p = (base / rid).resolve()
    return p if p.parent == base and p.is_dir() else None


def _limpar_relatos(pasta: Path, manter: int = MANTER_RELATOS) -> None:
    """Guarda os `manter` relatos mais novos: pastas novas (com relato.txt e .zip), .zip e .txt soltos do formato
    antigo contam juntos. O nome tem a data, então a ordem alfabética é a ordem de criação."""
    import shutil
    grupos: dict[str, list[Path]] = {}
    for p in pasta.glob("relato_*"):
        chave = p.stem if p.is_file() else p.name
        if not _RE_ID_RELATO.fullmatch(chave) or (p.is_file() and p.suffix.lower() not in (".txt", ".zip")):
            continue
        grupos.setdefault(chave, []).append(p)
    def ordem(k: str):
        partes = k.split("_")
        return (partes[1], partes[2], int(partes[3]) if len(partes) > 3 else 1)
    for chave in sorted(grupos, key=ordem)[:-manter] if manter > 0 else []:
        for p in grupos[chave]:
            try:
                shutil.rmtree(p) if p.is_dir() else p.unlink()
            except OSError:
                pass


def salvar_relato(descricao: str, versao: str = "", anexos: list | None = None) -> dict:
    """"Relatar problema": grava dados/relatos/relato_AAAAMMDD_HHMMSS/ com relato.txt (o que a pessoa escreveu + o
    diagnóstico, tudo redigido), anexos/ (prints e arquivos que ela mandou, como vieram) e relato_….zip com tudo,
    fácil de mandar por WhatsApp ou e-mail. anexos: [(nome_original, arquivo_aberto_em_binario)].
    Devolve {id, arquivo, nome, texto, pasta, zip, anexos}. Fica no D: (pasta do app), nunca no C:."""
    import shutil
    import zipfile
    anexos = list(anexos or [])
    nomes = [nome_seguro(n) for n, _ in anexos]
    validar_anexos([(n, _tamanho(f)) for n, (_, f) in zip(nomes, anexos)])
    desc = redigir(str(descricao or "").strip()[:4000])
    diag = montar(versao)["texto"]
    base = pasta_relatos()
    base.mkdir(parents=True, exist_ok=True)
    # 1.6.3: o id é reservado criando a pasta (mkdir sem exist_ok é atômico): dois relatos no mesmo segundo nunca
    # ficam com a mesma pasta, e cada pedido só apaga (em caso de erro) a pasta que ELE criou
    carimbo = time.strftime("relato_%Y%m%d_%H%M%S")
    pasta = None
    for n in range(1, 1000):                       # _RE_ID_RELATO aceita sufixo de até 3 dígitos
        rid = carimbo if n == 1 else f"{carimbo}_{n}"
        if (base / f"{rid}.txt").exists() or (base / f"{rid}.zip").exists():   # relato antigo (arquivo solto)
            continue
        try:
            (base / rid).mkdir(exist_ok=False)
        except FileExistsError:
            continue
        except OSError as e:
            if getattr(e, "errno", None) == 28:
                raise ErroRelato("Não consegui salvar o relato: o disco do app está cheio.", 507) from e
            raise ErroRelato(f"Não consegui salvar o relato ({type(e).__name__}). Tente de novo.", 500) from e
        pasta = base / rid
        break
    if pasta is None:
        raise ErroRelato("Muitos relatos no mesmo segundo. Espere um instante e tente de novo.", 503)
    gravados: list[dict] = []
    try:
        (pasta / "anexos").mkdir()
        usados: set[str] = set()
        total = 0
        for nome, (_, arq) in zip(nomes, anexos):
            final, k = nome, 2
            while final.lower() in usados:
                b, e = os.path.splitext(nome)
                final, k = f"{b}_{k}{e}", k + 1
            usados.add(final.lower())
            lim, tam = limite_de(final), 0
            with open(pasta / "anexos" / final, "wb") as out:
                while True:
                    bloco = arq.read(1024 * 1024)
                    if not bloco:
                        break
                    tam += len(bloco)
                    total += len(bloco)
                    if tam > lim:
                        raise ErroRelato(f"“{final}” passou de {_mb(lim)}.", 413)
                    if total > LIMITE_TOTAL:
                        raise ErroRelato(f"Os anexos passaram de {_mb(LIMITE_TOTAL)} por relato.", 413)
                    out.write(bloco)
            if tam == 0:
                raise ErroRelato(f"“{final}” veio vazio. Anexe de novo.")
            gravados.append({"nome": final, "bytes": tam, "tipo": tipo_anexo(final)})
        if gravados:
            lista = "\n".join(f"- anexos/{a['nome']} ({_mb(a['bytes'])})" for a in gravados)
            bloco_anexos = f"\n\n--- Anexos ({len(gravados)}) ---\n{lista}\n(Os anexos estão na pasta {rid} e no {rid}.zip.)"
        else:
            bloco_anexos = "\n\n--- Anexos ---\n(nenhum)"
        texto = ("=== Relato de problema ===\n" + (desc or "(sem descrição)") + bloco_anexos + "\n\n" + diag)
        if not gravados:
            (pasta / "anexos").rmdir()
        config.gravar_atomico(pasta / "relato.txt", texto)
        tmp_zip = pasta / f"{rid}.zip.tmp"
        with zipfile.ZipFile(tmp_zip, "w") as z:
            z.write(pasta / "relato.txt", f"{rid}/relato.txt", compress_type=zipfile.ZIP_DEFLATED)
            for a in gravados:                     # prints e mídia já vêm comprimidos: só guarda
                comp = zipfile.ZIP_DEFLATED if a["nome"].lower().endswith((".txt", ".log", ".json", ".csv", ".srt",
                                                                            ".bmp", ".wav")) else zipfile.ZIP_STORED
                z.write(pasta / "anexos" / a["nome"], f"{rid}/anexos/{a['nome']}", compress_type=comp)
        os.replace(tmp_zip, pasta / f"{rid}.zip")
    except ErroRelato:
        shutil.rmtree(pasta, ignore_errors=True)
        raise
    except OSError as e:
        shutil.rmtree(pasta, ignore_errors=True)
        if getattr(e, "errno", None) == 28:
            raise ErroRelato("Não consegui salvar o relato: o disco do app está cheio.", 507) from e
        raise ErroRelato(f"Não consegui salvar o relato ({type(e).__name__}). Tente de novo.", 500) from e
    _limpar_relatos(base)
    return {"id": rid, "arquivo": str(pasta / "relato.txt"), "nome": rid, "texto": texto, "pasta": str(pasta),
            "zip": f"{rid}.zip", "anexos": gravados}


def _tamanho(f) -> int | None:
    """Tamanho de um arquivo aberto (sem ler): None se não der para saber (aí a cópia confere bloco a bloco)."""
    try:
        pos = f.tell()
        f.seek(0, os.SEEK_END)
        fim = f.tell()
        f.seek(pos)
        return fim - pos
    except (AttributeError, OSError, ValueError):
        return None
