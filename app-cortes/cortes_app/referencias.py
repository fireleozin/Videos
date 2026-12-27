"""Referências de estilo: canais/vídeos modelo que o Claude estuda para orientar cortes e edição.

  python -m cortes_app.referencias <id>   analisa uma referência em segundo plano
"""
import base64
import json
import shutil
import os
import re
import subprocess
import sys
import time
import traceback
from pathlib import Path

from . import config, midia
from .links_seguros import conferir_args, limpar_links, link_valido
from .selecionar import chamar_claude

PASTA = config.DADOS / "referencias"
MAX_VIDEOS_CANAL = 5
MAX_MINUTOS = 10           # de vídeos longos, analisa só o começo

SCHEMA_GUIA = {
    "type": "object", "additionalProperties": False, "required": ["guia", "resumo"],
    "properties": {"guia": {"type": "string"}, "resumo": {"type": "string"}},
}

ANALISTA = """Você é um analista de estilo de vídeos para redes sociais. Você recebe dados de alguns vídeos de
um canal de referência: título, duração, ritmo de cortes medido, velocidade da fala, a transcrição do começo
e quadros do vídeo (mosaico). Escreva um GUIA DE ESTILO prático, em português, para um editor replicar esse
estilo no canal {canal}. Seções (markdown, curto e concreto):
## Gancho (como os vídeos começam nos primeiros segundos)
## Ritmo e cortes (duração média de plano, pausas, uso de zoom/jump cut)
## Duração e estrutura (como a história é contada, onde fica o clímax, como termina)
## Texto na tela e legendas (estilo, posição, cores, emojis), pelo que dá para ver nos quadros
## Enquadramento (rosto, tela dividida, câmera, B-roll)
## Títulos e descrições (padrões)
## O que copiar neste canal (5 a 8 regras objetivas que o editor deve seguir)
Baseie-se só no que os dados mostram; quando algo não der para saber, diga. "resumo": 1 frase."""


def analista(cfg: dict, rid: str) -> str:
    """Prompt do analista com o canal DONO da referência (nome e tipo), nunca um canal fixo."""
    from . import canais
    ref = next((r for r in listar() if r.get("id") == rid), {})
    cid = canais.canal_da_ref(ref, cfg)
    c = canais.canal(cfg, cid) or {}
    tipo = canais.TIPOS[canais.tipo(cfg, cid)]
    descr = f"“{c.get('nome') or cid}” ({tipo['nome'].lower()}: {tipo['descricao'][:1].lower()}{tipo['descricao'][1:].rstrip('.')})"
    return ANALISTA.replace("{canal}", descr)


def _status(rid: str, etapa: str, msg: str, erro: str = "", atual: int = 0, total: int = 0):
    config.gravar_atomico(PASTA / rid / "status.json", json.dumps(
        {"etapa": etapa, "mensagem": msg, "erro": erro, "atualizado": time.time(), "atual": atual, "total": total,
         "pid": os.getpid()}, ensure_ascii=False))


def listar() -> list:
    if not PASTA.exists():
        return []
    out = []
    for p in sorted(PASTA.iterdir()):
        f = p / "ref.json"
        if f.exists():
            r = json.loads(f.read_text(encoding="utf-8"))
            r["links"] = limpar_links(r.get("links"))
            st = p / "status.json"
            r["status"] = json.loads(st.read_text(encoding="utf-8")) if st.exists() else {}
            out.append(r)
    return out


def salvar(ref: dict) -> None:
    (PASTA / ref["id"]).mkdir(parents=True, exist_ok=True)
    dados = {k: v for k, v in ref.items() if k != "status"}
    dados["links"] = limpar_links(dados.get("links"))
    config.gravar_atomico(PASTA / ref["id"] / "ref.json", json.dumps(dados, ensure_ascii=False, indent=2))


def criar(nome: str, links: list, canal: str = "", tema: str = "") -> str:
    base = re.sub(r"[^a-z0-9]+", "_", nome.lower()).strip("_")[:30] or f"ref{int(time.time())}"
    rid, n = base, 2
    while (PASTA / rid).exists():
        rid, n = f"{base}_{n}", n + 1
    links = limpar_links(links)
    if not links:
        raise ValueError("Cole links começando com http:// ou https://.")
    if not canal:
        from . import canais
        canal = canais.canal_padrao(config.carregar())
    salvar({"id": rid, "nome": nome, "links": links, "ativa": True, "guia": "", "resumo": "", "canal": canal,
            "tema": tema, "videos": [], "criado": time.time()})
    _status(rid, "na_fila", "Aguardando análise")
    return rid


# ---------- fila: uma análise por vez (cada uma baixa vídeos e usa o processador e o Claude) ----------
FILA = PASTA / "fila.json"
TRAVA_FILA = PASTA / "fila.pid"


def _ler_fila() -> list:
    try:
        return [x for x in json.loads(FILA.read_text(encoding="utf-8")) if isinstance(x, str)]
    except (OSError, ValueError):
        return []


def _trabalhador_vivo() -> bool:
    try:
        d = json.loads(TRAVA_FILA.read_text(encoding="utf-8"))
        from .pipeline import processo_vivo
        return processo_vivo(d.get("pid"), d.get("criado"))
    except (OSError, ValueError):
        return False


def na_fila() -> list:
    return _ler_fila()


def iniciar_em_segundo_plano(rid: str) -> None:
    """Põe a referência na fila e garante que exista um (só um) processo analisando a fila."""
    PASTA.mkdir(parents=True, exist_ok=True)
    with config.trava(PASTA / "fila"):
        fila = _ler_fila()
        if rid not in fila:
            fila.append(rid)
        config.gravar_atomico(FILA, json.dumps(fila))
        if _trabalhador_vivo():
            return
        flags = (subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "CREATE_NO_WINDOW", 0)) if os.name == "nt" else 0
        env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        with open(PASTA / "fila_log.txt", "a", encoding="utf-8") as log:
            proc = subprocess.Popen([sys.executable, "-m", "cortes_app.referencias", "--fila"], cwd=str(config.BASE),
                                    stdout=log, stderr=subprocess.STDOUT, creationflags=flags, env=env)
        try:
            import psutil
            criado = psutil.Process(proc.pid).create_time()
        except Exception:
            criado = None
        config.gravar_atomico(TRAVA_FILA, json.dumps({"pid": proc.pid, "criado": criado}))


def retomar_fila() -> None:
    """Ao abrir o app: se o PC desligou no meio, a fila continua de onde parou."""
    fila = _ler_fila()
    if fila and not _trabalhador_vivo():
        iniciar_em_segundo_plano(fila[0])


def _preparar_processo_da_fila() -> None:
    """Prioridade baixa (não atrapalha um lote rodando) e o Windows não dorme enquanto a fila anda."""
    try:
        import psutil
        p = psutil.Process()
        p.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS if os.name == "nt" else 10)
    except Exception:
        pass
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)   # CONTINUOUS | SYSTEM_REQUIRED
        except Exception:
            pass


class ErroClaude(RuntimeError):
    """O Claude não respondeu (limite da assinatura, sem login, sem crédito): a fila inteira para."""


def trabalhar_fila() -> None:
    _preparar_processo_da_fila()
    while True:
        with config.trava(PASTA / "fila"):
            fila = _ler_fila()
            if not fila:
                TRAVA_FILA.unlink(missing_ok=True)
                return
            rid = fila[0]
        try:
            if (PASTA / rid / "ref.json").exists():
                analisar(rid)
        except Exception as e:
            print(traceback.format_exc(), flush=True)
            _status(rid, "erro", "Erro na análise da referência", str(e))
            if isinstance(e, ErroClaude):                          # problema no Claude: para a fila inteira
                with config.trava(PASTA / "fila"):
                    resto = [x for x in _ler_fila() if x != rid]
                    config.gravar_atomico(FILA, json.dumps([]))
                for outro in resto:
                    _status(outro, "erro", "Fila parada", "A fila parou porque o Claude não respondeu (veja a "
                            "primeira referência com erro). Clique em Tentar de novo quando ele voltar.")
                TRAVA_FILA.unlink(missing_ok=True)
                return
        finally:
            st = {}
            try:
                st = json.loads((PASTA / rid / "status.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
            if st.get("etapa") == "pronto":       # deu certo: os vídeos não servem mais (ficam os quadros e as medidas)
                for f in (PASTA / rid / "videos").glob("*"):
                    if f.suffix.lower() in (".mp4", ".webm", ".mkv", ".part", ".m4a") or ".part" in f.name:
                        f.unlink(missing_ok=True)
            with config.trava(PASTA / "fila"):
                config.gravar_atomico(FILA, json.dumps([x for x in _ler_fila() if x != rid]))


def semear() -> int:
    """Copia as referências que vêm com o app (referencias_iniciais/) para dados/, sem sobrescrever as existentes."""
    origem = config.BASE / "referencias_iniciais"
    n = 0
    for arq in sorted(origem.glob("*.json")) if origem.exists() else []:
        if arq.name.startswith("danilo_"):
            # 1.7.2: as referências do Danilo saíram do app (vão no pacote do canal dele). A atualização copia por
            # cima e não apaga arquivo velho: as que sobraram de uma instalação antiga nunca são semeadas
            try:
                arq.unlink()
            except OSError:
                pass
            continue
        try:
            ref = json.loads(arq.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        marca = PASTA / ".semeadas"
        ja = set(marca.read_text(encoding="utf-8").split()) if marca.exists() else set()
        if (PASTA / ref["id"] / "ref.json").exists() or ref["id"] in ja:
            continue                       # já existe, ou a usuária apagou: não volta sozinha
        PASTA.mkdir(parents=True, exist_ok=True)
        marca.write_text(" ".join(sorted(ja | {ref["id"]})), encoding="utf-8")
        ref["criado"] = time.time()
        salvar(ref)
        _status(ref["id"], "pronto", "Guia feito só com os títulos dos vídeos")
        n += 1
    return n


def guias_ativos(ids: list | None = None, canal: str | None = None) -> str:
    """Texto dos guias para incluir nas regras do Claude — SÓ referências do mesmo canal do lote."""
    from . import canais
    cfg = config.carregar()
    canal = canal or canais.canal_legado(cfg)
    refs = [r for r in listar() if r.get("guia") and canais.canal_da_ref(r, cfg) == canal
            and (r["id"] in ids if ids else r.get("ativa"))]
    if not refs:
        return ""
    return "\n\n=== REFERÊNCIAS DE ESTILO (replicar no que fizer sentido) ===\n" + "\n\n".join(
        f"--- Referência: {r['nome']} ---\n{r['guia']}" for r in refs)


# ---------- análise ----------
def _yt(args: list, timeout: int = 180, **kw):
    """yt-dlp com tempo máximo (sites que pedem verificação podem ficar tentando por muito tempo)."""
    cfg = config.carregar()
    extra = ["--extractor-args", "youtube:lang=pt"]
    if cfg.get("cookies_navegador"):
        extra += ["--cookies-from-browser", cfg["cookies_navegador"]]
    try:
        args = conferir_args(args)        # "--" antes dos links: um link nunca vira opção do yt-dlp
    except ValueError as e:
        return subprocess.CompletedProcess(args, 1, b"", f"ERROR: {e}".encode())
    from . import contas_sites
    from .memes import _PEDE_LOGIN
    from .pipeline import env_navegador

    def rodar(conta):
        # com a conta do app, nunca junto do login do navegador: o yt-dlp gravaria os cookies de todos os sites no arquivo dela
        antes = extra[:2] + conta if conta else extra
        with contas_sites.com_conta(antes + list(args)) as prontos:
            return subprocess.run([sys.executable, "-m", "yt_dlp"] + prontos, capture_output=True,
                                  timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                                  env=env_navegador() if cfg.get("cookies_navegador") and not conta else None, **kw)
    try:
        r = rodar([])
        conta = contas_sites.tentativa(args[-1])       # 1.8.3: a conta conectada só entra quando o site pede
        if r.returncode != 0 and conta and any(k in (r.stderr or b"").decode("utf-8", "replace").lower() for k in _PEDE_LOGIN):
            r = rodar(conta[0])
            contas_sites.anotar_uso(conta[0], r.returncode, (r.stderr or b"").decode("utf-8", "replace"))
        return r
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 1, b"", b"tempo esgotado")


def _site(url: str) -> str:
    u = url.lower()
    for chave, nome in (("instagram", "Instagram"), ("tiktok", "TikTok"), ("youtu", "YouTube"),
                        ("facebook", "Facebook"), ("kwai", "Kwai")):
        if chave in u:
            return nome
    return "outro site"


def _nome_perfil(link: str) -> str:
    m = re.search(r"(@[\w.\-]+)|instagram\.com/([\w.\-]+)", link)
    return (m.group(1) or "@" + m.group(2)) if m else _site(link)


def _mais_vistos_youtube(link: str) -> list:
    """Canal do YouTube: os vídeos MAIS VISTOS entre os ~60 mais recentes (3 longos + 3 Shorts), que são os que
    mostram o que funciona no canal, em vez dos 5 últimos."""
    base = re.sub(r"/(videos|shorts|streams|featured)/?$", "", link.rstrip("/"))
    escolhidos = []
    for aba, n in (("videos", 3), ("shorts", 3)):
        r = _yt(["--flat-playlist", "--playlist-end", "60", "--print", "%(view_count)s|%(url)s", "--", f"{base}/{aba}"],
                timeout=120)
        itens = []
        for linha in (r.stdout or b"").decode("utf-8", "replace").splitlines():
            v, _, u = linha.partition("|")
            if u.startswith("http"):
                itens.append((int(v) if v.isdigit() else 0, u))
        escolhidos += [u for _, u in sorted(itens, key=lambda x: -x[0])[:n]]
    return escolhidos


def _expandir(link: str) -> list:
    """Link de canal/perfil/playlist -> links dos vídeos (no YouTube, os mais vistos); link de vídeo -> ele mesmo."""
    if not link_valido(link):          # "--opção" ou caminho: nunca vai para o yt-dlp
        return []
    if re.search(r"youtube\.com/(@|c/|channel/|user/)", link) and "/watch" not in link:
        try:
            urls = _mais_vistos_youtube(link)
            if urls:
                return urls
        except Exception:
            pass
    r = _yt(["--flat-playlist", "--playlist-end", str(MAX_VIDEOS_CANAL), "-J", "--", link])
    if r.returncode != 0:
        return [link]
    d = json.loads(r.stdout or "{}")
    if d.get("_type") in ("playlist", "multi_video") and d.get("entries"):
        urls = []
        for e in d["entries"]:
            if e.get("_type") == "playlist" and e.get("url"):      # canal do YouTube: abas Vídeos/Shorts
                urls += _expandir(e["url"])
            elif e.get("url") or e.get("webpage_url"):
                urls.append(e.get("webpage_url") or e["url"])
            if len(urls) >= MAX_VIDEOS_CANAL:
                break
        return urls[:MAX_VIDEOS_CANAL]
    return [link]


def _cortes_por_minuto(arq: str, dur: float) -> float:
    r = subprocess.run([midia.FFMPEG, "-v", "info", "-i", arq, "-vf", "select='gt(scene,0.30)',showinfo",
                        "-an", "-f", "null", "-"], capture_output=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    n = r.stderr.decode("utf-8", "replace").count("pts_time:")
    return round(n / max(dur / 60, 0.1), 1)


def _mosaico(arq: str, dur: float, saida: Path) -> Path:
    janela = min(dur, 90)
    midia.rodar([midia.FFMPEG, "-v", "error", "-y", "-i", arq, "-t", f"{janela:.1f}",
                 *midia.vf_com_sdr(arq, f"fps=8/{janela:.2f},scale=240:-2,tile=4x2"), "-frames:v", "1", "-q:v", "4",
                 str(saida)])
    return saida


def analisar(rid: str) -> None:
    from . import transcrever
    ref = json.loads((PASTA / rid / "ref.json").read_text(encoding="utf-8"))
    ref["links"] = limpar_links(ref.get("links"))
    pasta = PASTA / rid / "videos"
    pasta.mkdir(parents=True, exist_ok=True)
    cfg = config.carregar()
    cfg_rapido = dict(cfg, whisper_modelo="small")

    _status(rid, "buscando", "Procurando os vídeos mais vistos de cada canal…")
    urls, origem = [], {}
    for l in ref["links"]:
        for u in _expandir(l.strip()):
            if u not in origem:
                urls.append(u)
                origem[u] = l.strip()
    urls = urls[:14]
    if not urls:
        raise RuntimeError("Nenhum vídeo encontrado nos links.")

    blocos, resumo_videos = [], []
    bloqueados: dict = {}          # site -> motivo (o Instagram pode pedir login e o YouTube continuar funcionando)
    assistidos = 0
    for i, u in enumerate(urls):
        site = _site(u)
        if site in bloqueados:     # esse site recusou: não insiste nele, mas segue com os outros
            continue
        _status(rid, "analisando", f"Assistindo vídeo {i + 1} de {len(urls)} · {_nome_perfil(origem[u])}",
                atual=i + 1, total=len(urls))
        meta = _yt(["-J", "--no-playlist", "--", u], timeout=60)
        info = json.loads(meta.stdout) if meta.returncode == 0 else {}
        arq = pasta / f"v{i}.mp4"
        if not arq.exists():
            r = _yt(["--no-playlist", "-f", "b[height<=480]/bv*[height<=480]+ba/b", "--merge-output-format", "mp4",
                     "--download-sections", f"*0-{MAX_MINUTOS * 60}", "-o", str(arq), "--", u], timeout=300)
            if r.returncode != 0 or not arq.exists():
                erro_txt = (r.stderr or b"").decode("utf-8", "replace").lower()
                if any(k in erro_txt for k in ("not a bot", "sign in", "login", "cookies", "rate-limit", "private")):
                    bloqueados[site] = "pede login"      # (tempo esgotado num vídeo não bloqueia o site inteiro)
                continue
        inf = midia.info(str(arq))
        tr = transcrever.transcrever(str(arq), cfg_rapido)
        palavras = len(tr["palavras"])
        fala_min = round(palavras / max(inf.duracao / 60, 0.1))
        inicio = " ".join(s["texto"] for s in tr["segmentos"] if s["ini"] < 15)
        cpm = _cortes_por_minuto(str(arq), inf.duracao)
        mosaico = _mosaico(str(arq), inf.duracao, pasta / f"v{i}_quadros.jpg")
        dados = {"titulo": info.get("title", ""), "duracao_total_s": info.get("duration") or round(inf.duracao),
                 "visualizacoes": info.get("view_count"), "formato": "vertical" if inf.vertical else "horizontal",
                 "cortes_por_minuto": cpm, "palavras_por_minuto": fala_min, "primeiros_15s": inicio,
                 "descricao": (info.get("description") or "")[:400]}
        resumo_videos.append(dados)
        assistidos += 1
        blocos.append({"type": "text", "text": f"VÍDEO {i + 1}: " + json.dumps(dados, ensure_ascii=False)})
        blocos.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                   "data": base64.standard_b64encode(mosaico.read_bytes()).decode()}})
    if not blocos:
        # sem download (perfil privado, Instagram pedindo login, YouTube pedindo verificação): análise leve só com
        # títulos e durações dos vídeos do canal — ainda dá um guia útil de ganchos, títulos e formato
        _status(rid, "analisando", "Não deu para baixar os vídeos; analisando títulos e durações…")
        for l in ref["links"]:
            for aba in ("", "/videos", "/shorts") if "youtube.com/@" in l and not l.rstrip("/").endswith(("/videos", "/shorts")) else ("",):
                url = l.split("?")[0].rstrip("/") + aba
                r = _yt(["--flat-playlist", "--playlist-end", "30", "--print", "%(title)s|%(duration)s|%(view_count)s", "--", url])
                for linha in (r.stdout or b"").decode("utf-8", "replace").splitlines():
                    partes = linha.rsplit("|", 2)
                    if len(partes) == 3 and partes[0].strip() and partes[0] != "NA":
                        dur = None if partes[1] in ("NA", "None", "") else float(partes[1])
                        resumo_videos.append({"titulo": partes[0].strip(), "duracao_total_s": dur,
                                              "visualizacoes": None if partes[2] in ("NA", "None", "") else int(float(partes[2])),
                                              "cortes_por_minuto": None, "palavras_por_minuto": None})
        vistos = set()
        resumo_videos = [v for v in resumo_videos if not (v["titulo"] in vistos or vistos.add(v["titulo"]))]
        if not resumo_videos:
            raise RuntimeError("Não consegui ler nada destes links daqui (perfil privado ou o site pediu login). "
                               "Tente com links de vídeos públicos do YouTube.")
        blocos.append({"type": "text", "text": "ANÁLISE LEVE (sem acesso aos vídeos, só títulos e durações):\n"
                       + json.dumps(resumo_videos[:60], ensure_ascii=False)})

    _status(rid, "escrevendo", "O Claude está escrevendo o guia de estilo…")
    blocos.append({"type": "text", "text": "Escreva o guia de estilo a partir desses vídeos."})
    from .selecionar import SemIA
    try:
        try:
            res = chamar_claude(cfg, analista(cfg, rid), blocos, SCHEMA_GUIA)
        except SemIA:
            raise
        except Exception as e:
            raise ErroClaude(f"O Claude não respondeu: {e}") from e
    except SemIA:   # modo sem IA: guia só com os números medidos
        cpm = [v["cortes_por_minuto"] for v in resumo_videos if v.get("cortes_por_minuto") is not None]
        ppm = [v["palavras_por_minuto"] for v in resumo_videos if v.get("palavras_por_minuto")]
        media_cpm = sum(cpm) / len(cpm) if cpm else 0
        media_ppm = sum(ppm) / len(ppm) if ppm else 0
        guia = (f"## Ritmo (medido)\n- Cerca de {media_cpm:.1f} cortes por minuto"
                f" (um corte a cada {60 / media_cpm:.0f} s).\n" if media_cpm else "## Ritmo (medido)\n")
        guia += f"- Fala a ~{media_ppm:.0f} palavras por minuto.\n" if media_ppm else ""
        durs = sorted(v["duracao_total_s"] for v in resumo_videos if v.get("duracao_total_s"))
        if durs:
            curtos = [d for d in durs if d <= 180]
            longos = [d for d in durs if d > 180]
            guia += "\n## Formato (medido)\n"
            if curtos:
                guia += f"- Vídeos curtos: duração típica {curtos[len(curtos) // 2]:.0f} s.\n"
            if longos:
                guia += f"- Vídeos longos: duração típica {longos[len(longos) // 2] / 60:.0f} min.\n"
        titulos = [v["titulo"] for v in sorted(resumo_videos, key=lambda v: -(v.get("visualizacoes") or 0))][:12]
        if titulos:
            guia += "\n## Títulos de exemplo (mais vistos primeiro)\n" + "".join(f"- {t}\n" for t in titulos)
        guia += ("\n(Guia feito no modo sem IA: só números e títulos. Com o Claude ligado, o guia fica completo.)")
        res = {"guia": guia, "resumo": f"{media_cpm:.1f} cortes/min, {media_ppm:.0f} palavras/min"}
    ref = json.loads((PASTA / rid / "ref.json").read_text(encoding="utf-8"))   # pega edições feitas durante a análise
    if ref.get("guia_editado") and ref.get("guia"):      # nunca perde o texto que a usuária escreveu
        ref["guia_anterior"] = {"texto": ref["guia"], "quando": time.time()}
    ref.update({"guia": res["guia"], "resumo": res["resumo"], "videos": resumo_videos, "analisado": time.time(),
                "analise_leve": assistidos == 0, "assistidos": assistidos, "tentados": len(urls), "guia_editado": False,
                "bloqueados": [{"site": k, "motivo": v} for k, v in bloqueados.items()]})
    salvar(ref)
    msg = (f"{assistidos} vídeo{'s' if assistidos != 1 else ''} assistido{'s' if assistidos != 1 else ''}"
           if assistidos else "Feito só com os títulos dos vídeos")
    _status(rid, "pronto", msg)


if __name__ == "__main__":
    if sys.argv[1] == "--fila":
        trabalhar_fila()
    else:                       # compatibilidade: analisa uma só
        rid = sys.argv[1]
        try:
            analisar(rid)
        except Exception as e:
            print(traceback.format_exc(), flush=True)
            _status(rid, "erro", "Erro na análise da referência", str(e))
            sys.exit(1)
        finally:
            shutil.rmtree(PASTA / rid / "videos", ignore_errors=True)
