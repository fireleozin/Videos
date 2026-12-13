"""Referências de estilo: canais/vídeos modelo que o Claude estuda para orientar cortes e edição.

  python -m cortes_app.referencias <id>   analisa uma referência em segundo plano
"""
import base64
import json
import os
import re
import subprocess
import sys
import time
import traceback
from pathlib import Path

from . import config, midia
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
estilo no canal do Danilo (motorista de aplicativo que grava vlogs no carro). Seções (markdown, curto e concreto):
## Gancho (como os vídeos começam nos primeiros segundos)
## Ritmo e cortes (duração média de plano, pausas, uso de zoom/jump cut)
## Duração e estrutura (como a história é contada, onde fica o clímax, como termina)
## Texto na tela e legendas (estilo, posição, cores, emojis), pelo que dá para ver nos quadros
## Enquadramento (rosto, tela dividida, câmera, B-roll)
## Títulos e descrições (padrões)
## O que copiar no canal do Danilo (5 a 8 regras objetivas que o editor deve seguir)
Baseie-se só no que os dados mostram; quando algo não der para saber, diga. "resumo": 1 frase."""


def _status(rid: str, etapa: str, msg: str, erro: str = ""):
    config.gravar_atomico(PASTA / rid / "status.json", json.dumps(
        {"etapa": etapa, "mensagem": msg, "erro": erro, "atualizado": time.time()}, ensure_ascii=False))


def listar() -> list:
    if not PASTA.exists():
        return []
    out = []
    for p in sorted(PASTA.iterdir()):
        f = p / "ref.json"
        if f.exists():
            r = json.loads(f.read_text(encoding="utf-8"))
            st = p / "status.json"
            r["status"] = json.loads(st.read_text(encoding="utf-8")) if st.exists() else {}
            out.append(r)
    return out


def salvar(ref: dict) -> None:
    (PASTA / ref["id"]).mkdir(parents=True, exist_ok=True)
    dados = {k: v for k, v in ref.items() if k != "status"}
    config.gravar_atomico(PASTA / ref["id"] / "ref.json", json.dumps(dados, ensure_ascii=False, indent=2))


def criar(nome: str, links: list, canal: str = "danilo", tema: str = "") -> str:
    base = re.sub(r"[^a-z0-9]+", "_", nome.lower()).strip("_")[:30] or f"ref{int(time.time())}"
    rid, n = base, 2
    while (PASTA / rid).exists():
        rid, n = f"{base}_{n}", n + 1
    salvar({"id": rid, "nome": nome, "links": links, "ativa": True, "guia": "", "resumo": "", "canal": canal,
            "tema": tema, "videos": [], "criado": time.time()})
    _status(rid, "na_fila", "Aguardando análise")
    return rid


def iniciar_em_segundo_plano(rid: str) -> None:
    flags = (subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "CREATE_NO_WINDOW", 0)) if os.name == "nt" else 0
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    with open(PASTA / rid / "log.txt", "a", encoding="utf-8") as log:
        subprocess.Popen([sys.executable, "-m", "cortes_app.referencias", rid], cwd=str(config.BASE),
                         stdout=log, stderr=subprocess.STDOUT, creationflags=flags, env=env)


def semear() -> int:
    """Copia as referências que vêm com o app (referencias_iniciais/) para dados/, sem sobrescrever as existentes."""
    origem = config.BASE / "referencias_iniciais"
    n = 0
    for arq in sorted(origem.glob("*.json")) if origem.exists() else []:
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
        _status(ref["id"], "pronto", "Guia inicial (análise leve). Use 'Analisar de novo' para completar no PC.")
        n += 1
    return n


def guias_ativos(ids: list | None = None, canal: str | None = None) -> str:
    """Texto dos guias para incluir nas regras do Claude — SÓ referências do mesmo canal do lote."""
    canal = canal or "danilo"
    refs = [r for r in listar() if r.get("guia") and r.get("canal", "danilo") == canal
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
        from .pipeline import env_navegador
        return subprocess.run([sys.executable, "-m", "yt_dlp"] + extra + list(args), capture_output=True,
                              timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                              env=env_navegador() if cfg.get("cookies_navegador") else None, **kw)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 1, b"", b"tempo esgotado")


def _mais_vistos_youtube(link: str) -> list:
    """Canal do YouTube: os vídeos MAIS VISTOS entre os ~60 mais recentes (3 longos + 3 Shorts), que são os que
    mostram o que funciona no canal, em vez dos 5 últimos."""
    base = re.sub(r"/(videos|shorts|streams|featured)/?$", "", link.rstrip("/"))
    escolhidos = []
    for aba, n in (("videos", 3), ("shorts", 3)):
        r = _yt(["--flat-playlist", "--playlist-end", "60", "--print", "%(view_count)s|%(url)s", f"{base}/{aba}"],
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
    if re.search(r"youtube\.com/(@|c/|channel/|user/)", link) and "/watch" not in link:
        try:
            urls = _mais_vistos_youtube(link)
            if urls:
                return urls
        except Exception:
            pass
    r = _yt(["--flat-playlist", "--playlist-end", str(MAX_VIDEOS_CANAL), "-J", link])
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
                 "-vf", f"fps=8/{janela:.2f},scale=240:-2,tile=4x2", "-frames:v", "1", "-q:v", "4", str(saida)])
    return saida


def analisar(rid: str) -> None:
    from . import transcrever
    ref = json.loads((PASTA / rid / "ref.json").read_text(encoding="utf-8"))
    pasta = PASTA / rid / "videos"
    pasta.mkdir(parents=True, exist_ok=True)
    cfg = config.carregar()
    cfg_rapido = dict(cfg, whisper_modelo="small")

    _status(rid, "buscando", "Buscando os vídeos da referência…")
    urls = []
    for l in ref["links"]:
        urls += _expandir(l.strip())
    urls = list(dict.fromkeys(urls))[: MAX_VIDEOS_CANAL * 2]
    if not urls:
        raise RuntimeError("Nenhum vídeo encontrado nos links.")

    blocos, resumo_videos = [], []
    bloqueado = False
    for i, u in enumerate(urls):
        if bloqueado:      # o site recusou downloads: não adianta insistir nos outros vídeos
            break
        _status(rid, "analisando", f"Analisando vídeo {i + 1}/{len(urls)}")
        meta = _yt(["-J", "--no-playlist", u], timeout=60)
        info = json.loads(meta.stdout) if meta.returncode == 0 else {}
        arq = pasta / f"v{i}.mp4"
        if not arq.exists():
            r = _yt(["--no-playlist", "-f", "b[height<=480]/bv*[height<=480]+ba/b", "--merge-output-format", "mp4",
                     "--download-sections", f"*0-{MAX_MINUTOS * 60}", "-o", str(arq), u], timeout=300)
            if r.returncode != 0 or not arq.exists():
                erro_txt = (r.stderr or b"").decode("utf-8", "replace").lower()
                if any(k in erro_txt for k in ("not a bot", "sign in", "login", "cookies", "tempo esgotado")):
                    bloqueado = True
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
                r = _yt(["--flat-playlist", "--playlist-end", "30", "--print", "%(title)s|%(duration)s|%(view_count)s", url])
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
        ref["analise_leve"] = True

    _status(rid, "escrevendo", "O Claude está escrevendo o guia de estilo…")
    blocos.append({"type": "text", "text": "Escreva o guia de estilo a partir desses vídeos."})
    from .selecionar import SemIA
    try:
        res = chamar_claude(cfg, ANALISTA, blocos, SCHEMA_GUIA)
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
    ref.update({"guia": res["guia"], "resumo": res["resumo"], "videos": resumo_videos, "analisado": time.time()})
    salvar(ref)
    _status(rid, "pronto", f"Guia pronto ({len(resumo_videos)} vídeos analisados)")


if __name__ == "__main__":
    rid = sys.argv[1]
    try:
        analisar(rid)
    except Exception as e:
        print(traceback.format_exc(), flush=True)
        _status(rid, "erro", "Erro na análise da referência", str(e))
        sys.exit(1)
