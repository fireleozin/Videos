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
def _yt(args: list, **kw):
    return subprocess.run([sys.executable, "-m", "yt_dlp"] + args, capture_output=True,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), **kw)


def _expandir(link: str) -> list:
    """Link de canal/perfil/playlist -> links dos primeiros vídeos; link de vídeo -> ele mesmo."""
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
    for i, u in enumerate(urls):
        _status(rid, "analisando", f"Analisando vídeo {i + 1}/{len(urls)}")
        meta = _yt(["-J", "--no-playlist", u])
        info = json.loads(meta.stdout) if meta.returncode == 0 else {}
        arq = pasta / f"v{i}.mp4"
        if not arq.exists():
            r = _yt(["--no-playlist", "-f", "b[height<=480]/bv*[height<=480]+ba/b", "--merge-output-format", "mp4",
                     "--download-sections", f"*0-{MAX_MINUTOS * 60}", "-o", str(arq), u])
            if r.returncode != 0 or not arq.exists():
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
        raise RuntimeError("Não consegui baixar nenhum vídeo da referência (link privado ou bloqueado?).")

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
        guia += ("\n(Guia feito no modo sem IA: só números. Com o Claude ligado, o guia fica completo.)")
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
