"""Etapas de um lote, executadas em segundo plano.

  python -m cortes_app.pipeline analisar <lote>    baixa, transcreve, escolhe (Claude) e critica as sugestões
  python -m cortes_app.pipeline renderizar <lote>  renderiza o que foi aprovado, critica o resultado e gera a agenda

Modos de lote: "cortes" (vários vídeos curtos verticais) e "edicao" (um vídeo longo editado).
"""
import csv
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

from . import config, gopro, midia, pausas, referencias, selecionar, transcrever

EXT_VIDEO = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi", ".3gp"}


# ---------- estado do lote ----------
def pasta(lote: str) -> Path:
    return config.LOTES / lote


def ler(lote: str, nome: str, padrao=None):
    p = pasta(lote) / nome
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return padrao
    return padrao


def gravar(lote: str, nome: str, dados) -> None:
    p = pasta(lote) / nome
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, p)


def status(lote: str, etapa: str, progresso: float, mensagem: str, erro: str = "") -> None:
    gravar(lote, "status.json", {"etapa": etapa, "progresso": round(progresso, 3), "mensagem": mensagem,
                                 "erro": erro, "atualizado": time.time(), "pid": os.getpid()})


def log(lote: str, msg: str) -> None:
    with open(pasta(lote) / "log.txt", "a", encoding="utf-8") as f:
        f.write(f"[{datetime.now():%H:%M:%S}] {msg}\n")


def criar_lote(links: list, arquivos: list, nome: str = "", modo: str = "cortes",
               formato: str = "horizontal", refs: list | None = None) -> str:
    """arquivos: caminhos no PC (usados no lugar, sem copiar). Uploads devem ser gravados em entrada/ depois."""
    config.garantir_pastas()
    lote = datetime.now().strftime("%Y-%m-%d_%H%M%S") + (f"_{nome}" if nome else "")
    (pasta(lote) / "entrada").mkdir(parents=True, exist_ok=True)
    usados = []
    for a in arquivos:
        p = Path(a)
        if p.is_dir():
            usados += sorted(str(x) for x in p.rglob("*") if x.suffix.lower() in EXT_VIDEO)
        elif p.exists():
            usados.append(str(p))
    gravar(lote, "lote.json", {"id": lote, "criado": time.time(), "modo": modo, "formato": formato,
                               "referencias": refs or [], "links": [l for l in links if l.strip()],
                               "arquivos": usados, "videos": []})
    status(lote, "na_fila", 0, "Aguardando início")
    return lote


def iniciar_em_segundo_plano(etapa: str, lote: str) -> None:
    """Dispara a etapa num processo separado (continua mesmo se fechar o navegador)."""
    flags = (subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "CREATE_NO_WINDOW", 0)) if os.name == "nt" else 0
    saida = open(pasta(lote) / "log.txt", "a", encoding="utf-8")
    subprocess.Popen([sys.executable, "-m", "cortes_app.pipeline", etapa, lote], cwd=str(config.BASE),
                     stdout=saida, stderr=subprocess.STDOUT, creationflags=flags)


# ---------- download ----------
def _baixar(link: str, destino: Path, lote: str) -> list:
    link = link.strip()
    antes = set(destino.rglob("*"))
    if "drive.google.com" in link or "docs.google.com" in link:
        import gdown
        if "/folders/" in link:
            gdown.download_folder(link, output=str(destino), quiet=True, remaining_ok=True)
        else:
            gdown.download(link, output=str(destino) + os.sep, quiet=True, fuzzy=True)
    else:
        args = [sys.executable, "-m", "yt_dlp", "--no-playlist", "--restrict-filenames",
                "-f", "bv*[height<=2160]+ba/b", "--merge-output-format", "mp4",
                "-o", str(destino / "%(title).70s_%(id)s.%(ext)s"), link]
        r = subprocess.run(args, capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode != 0:
            raise RuntimeError(f"Não consegui baixar {link}:\n{r.stderr.decode('utf-8', 'replace')[-1500:]}")
    novos = [p for p in set(destino.rglob("*")) - antes if p.suffix.lower() in EXT_VIDEO]
    log(lote, f"Baixado de {link}: {[p.name for p in novos]}")
    return sorted(str(p) for p in novos)


def _preparar_videos(lote: str, dados: dict, cfg: dict) -> list:
    entrada = pasta(lote) / "entrada"
    caminhos = list(dados.get("arquivos", []))
    for i, link in enumerate(dados.get("links", [])):
        status(lote, "baixando", 0.02 + 0.06 * i / max(len(dados["links"]), 1), f"Baixando {link[:60]}")
        caminhos += _baixar(link, entrada, lote)
    caminhos = [c for c in dict.fromkeys(caminhos) if Path(c).suffix.lower() in EXT_VIDEO]
    if not caminhos:
        raise RuntimeError("Nenhum vídeo encontrado nos links/arquivos do lote.")
    status(lote, "baixando", 0.08, "Organizando arquivos (GoPro)…")
    caminhos = gopro.juntar_capitulos(caminhos, entrada, log=lambda m: log(lote, m))

    videos = []
    for i, c in enumerate(caminhos):
        inf = midia.info(c)
        base, fatia = 0.1 + 0.55 * i / len(caminhos), 0.55 / len(caminhos)
        status(lote, "transcrevendo", base, f"Transcrevendo {Path(c).name} ({i + 1}/{len(caminhos)})")
        tr = transcrever.transcrever(
            c, cfg, progresso=lambda p, b=base, f=fatia, n=Path(c).name:
            status(lote, "transcrevendo", b + f * p, f"Transcrevendo {n} ({int(p * 100)}%)"))
        reac = pausas.reacoes(tr["palavras"], pausas.energia(c)) if inf.tem_audio else []
        videos.append({"id": f"V{i + 1}", "nome": Path(c).name, "caminho": c, "duracao": inf.duracao,
                       "vertical": inf.vertical, "transcricao": tr, "reacoes": reac})
    dados["videos"] = [{k: v[k] for k in ("id", "nome", "caminho", "duracao", "vertical")} for v in videos]
    gravar(lote, "lote.json", dados)
    return videos


def _regras(dados: dict) -> str:
    base = config.REGRAS.read_text(encoding="utf-8") if config.REGRAS.exists() else ""
    return base + referencias.guias_ativos(dados.get("referencias") or None)


# ---------- etapa 1: analisar ----------
def analisar(lote: str) -> None:
    cfg = config.carregar()
    dados = ler(lote, "lote.json")
    videos = _preparar_videos(lote, dados, cfg)
    regras = _regras(dados)
    if dados.get("modo") == "edicao":
        _analisar_edicao(lote, dados, videos, cfg, regras)
    else:
        _analisar_cortes(lote, videos, cfg, regras)


def _analisar_cortes(lote: str, videos: list, cfg: dict, regras: str) -> None:
    status(lote, "escolhendo", 0.7, "O Claude está escolhendo os melhores momentos…")
    cortes = selecionar.ajustar_cortes(selecionar.escolher(videos, cfg, regras), videos)
    for n, c in enumerate(cortes, 1):
        c.update({"id": f"C{n}", "modo": "auto", "desfocar": bool(cfg.get("desfocar_padrao")),
                  "tirar_pausas": bool(cfg.get("tirar_pausas", True)), "formato": "vertical", "aprovado": True})

    if cfg.get("critico_editorial", True) and cortes:
        status(lote, "criticando", 0.8, "O crítico está revisando as sugestões…")
        try:
            criticas = selecionar.criticar(cortes, videos, cfg, regras)
            for c in cortes:
                a = criticas.get(c["id"])
                if not a:
                    continue
                c["critica"] = {"veredito": a["veredito"], "nota": a["nota"], "problemas": a["problemas"]}
                if a["veredito"] == "ajustar" and a["trechos_corrigidos"]:
                    novos = selecionar.ajustar_as_palavras(a["trechos_corrigidos"], videos)
                    if novos:
                        c["trechos_originais"], c["trechos"] = c["trechos"], novos
                        c["duracao"] = round(sum(t["fim"] - t["inicio"] for t in novos), 1)
                elif a["veredito"] == "rejeitar":
                    c["aprovado"] = False
        except Exception as e:
            log(lote, f"Crítico editorial falhou (seguindo sem ele): {e}")

    cortes = selecionar.agendar(cortes, cfg)
    gravar(lote, "plano.json", {"modo": "cortes", "cortes": cortes})
    for n, c in enumerate(cortes):
        status(lote, "previas", 0.88 + 0.12 * n / max(len(cortes), 1), f"Gerando prévia {n + 1}/{len(cortes)}")
        previa_real(lote, c, cfg)
    status(lote, "revisao", 1.0, f"{len(cortes)} cortes sugeridos. Revise e aprove.")


def previa_real(lote: str, item: dict, cfg: dict | None = None, limite: float | None = None) -> Path | None:
    """Prévia no formato final (enquadramento, gancho e legenda), pequena e rápida."""
    from . import renderizar as rend
    cfg = cfg or config.carregar()
    dados = ler(lote, "lote.json")
    videos = {v["id"]: v["caminho"] for v in dados["videos"]}
    trs = {vid: transcrever.transcrever(videos[vid], cfg) for vid in {t["video"] for t in item["trechos"]}}
    alvo = dict(item)
    if limite:   # vídeo longo: só o começo
        acc, cortados = 0.0, []
        for t in item["trechos"]:
            if acc >= limite:
                break
            cortados.append(dict(t, fim=min(t["fim"], t["inicio"] + limite - acc)))
            acc += cortados[-1]["fim"] - t["inicio"]
        alvo["trechos"] = cortados
    saida = pasta(lote) / "previas" / f"{item['id']}.mp4"
    try:
        rend.renderizar_corte(alvo, videos, trs, cfg, pasta(lote) / "trabalho" / f"previa_{item['id']}", saida,
                              previa=True)
        return saida
    except Exception as e:   # prévia é só conveniência; tenta a versão simples
        log(lote, f"Prévia real {item['id']} falhou ({e}); usando prévia simples")
        try:
            gerar_previa(alvo["trechos"], videos, saida)
            return saida
        except Exception as e2:
            log(lote, f"Prévia simples {item['id']} falhou: {e2}")
            return None


def _analisar_edicao(lote: str, dados: dict, videos: list, cfg: dict, regras: str) -> None:
    status(lote, "escolhendo", 0.7, "O Claude está montando o roteiro de edição…")
    ed = selecionar.escolher_edicao(videos, cfg, regras)
    cenas = []
    for c in ed["cenas"]:
        aj = selecionar.ajustar_as_palavras([c], videos)
        cenas += [dict(t, capitulo=c.get("capitulo", "")) for t in aj]
    plano = {"modo": "edicao", "edicao": {
        "id": "E1", "titulos": ed["titulos"], "titulo": (ed["titulos"] or ["Vídeo"])[0],
        "descricao": ed["descricao"], "momento_thumbnail": ed.get("momento_thumbnail"),
        "trechos": cenas, "formato": dados.get("formato", "horizontal"), "modo": "auto",
        "legendas": bool(cfg.get("legendas_edicao", True)), "tirar_pausas": bool(cfg.get("tirar_pausas", True)),
        "desfocar": bool(cfg.get("desfocar_padrao")), "titulo_gancho": "", "aprovado": True,
        "duracao": round(sum(t["fim"] - t["inicio"] for t in cenas), 1)}}
    gravar(lote, "plano.json", plano)
    status(lote, "previas", 0.95, "Gerando prévia do começo do vídeo…")
    previa_real(lote, plano["edicao"], cfg, limite=60)
    status(lote, "revisao", 1.0, f"Roteiro com {len(cenas)} cenas "
                                 f"(~{plano['edicao']['duracao'] / 60:.1f} min antes de tirar as pausas). Revise e aprove.")


def gerar_previa(trechos: list, videos: dict, saida: Path, limite: float = 120) -> None:
    """Prévia leve (480 px, sem efeitos) só para a revisão."""
    saida.parent.mkdir(parents=True, exist_ok=True)
    entradas, filtros, acc = [], [], 0.0
    for t in trechos:
        if acc >= limite:
            break
        i = len(entradas) // 6
        d = min(t["fim"] - t["inicio"], limite - acc)
        acc += d
        entradas += ["-ss", f"{t['inicio']:.2f}", "-t", f"{d:.2f}", "-i", videos[t["video"]]]
        filtros.append(f"[{i}:v]fps=24,scale=480:480:force_original_aspect_ratio=decrease,"
                       f"pad=480:480:(ow-iw)/2:(oh-ih)/2,setsar=1,setpts=PTS-STARTPTS[v{i}];"
                       f"[{i}:a]aresample=44100,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS[a{i}]")
    n = len(entradas) // 6
    filtros.append("".join(f"[v{i}][a{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[v][a]")
    midia.rodar([midia.FFMPEG, "-v", "error", "-y"] + entradas +
                ["-filter_complex", ";".join(filtros), "-map", "[v]", "-map", "[a]",
                 "-c:v", "libx264", "-preset", "ultrafast", "-crf", "30", "-c:a", "aac", "-b:a", "96k",
                 "-movflags", "+faststart", str(saida)])


# ---------- etapa 2: renderizar ----------
def _tempo(s: float) -> str:
    s = int(s)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def renderizar(lote: str) -> None:
    from . import critico
    from . import renderizar as rend
    cfg = config.carregar()
    dados = ler(lote, "lote.json")
    plano = ler(lote, "plano.json")
    videos = {v["id"]: v["caminho"] for v in dados["videos"]}
    trs = {v["id"]: transcrever.transcrever(v["caminho"], cfg) for v in dados["videos"]}
    prontos = pasta(lote) / "prontos"
    prontos.mkdir(exist_ok=True)
    edicao = plano.get("modo") == "edicao"
    itens = [plano["edicao"]] if edicao else [c for c in plano["cortes"] if c.get("aprovado")]
    agenda = []
    for i, c in enumerate(itens):
        nome = (rend.slug(c.get("titulo", "video")) if edicao else
                f"{(c.get('horario') or '').replace(':', 'h')}_{rend.slug(c['titulo_gancho'])}".strip("_"))
        saida = prontos / f"{nome}.mp4"

        def prog(p, msg, i=i):
            status(lote, "renderizando", (i + p * 0.9) / len(itens), f"{'Vídeo' if edicao else 'Corte'} "
                                                                     f"{i + 1}/{len(itens)}: {msg}")
        dur = rend.renderizar_corte(c, videos, trs, cfg, pasta(lote) / "trabalho" / c["id"], saida, prog)
        c["arquivo"], c["duracao_final"] = str(saida), dur

        status(lote, "renderizando", (i + 0.95) / len(itens), f"Crítico avaliando {saida.name}…")
        c["qualidade"] = critico.avaliar(str(saida), cfg, dur)

        descricao = c["descricao"]
        if edicao:   # capítulos para a descrição do YouTube
            caps, ult = [], None
            for t, ini in zip(c["trechos"], c.get("inicios_trechos", [])):
                if t.get("capitulo") and t["capitulo"] != ult:
                    caps.append(f"{_tempo(ini)} {t['capitulo']}")
                    ult = t["capitulo"]
            if len(caps) >= 3:   # o YouTube só mostra capítulos com 3+ itens, começando em 0:00
                caps[0] = "0:00 " + caps[0].split(" ", 1)[1]
                descricao += "\n\n" + "\n".join(caps)
            _thumbnail(c, videos, prontos / f"{nome}_miniatura.jpg")
        agenda.append({"horario": c.get("horario", ""), "arquivo": saida.name, "duracao_s": dur,
                       "titulo": c.get("titulo", c.get("titulo_gancho", "")), "descricao": descricao,
                       "hashtags": cfg.get("hashtags", ""),
                       "legenda_completa": f"{descricao}\n\n{cfg.get('hashtags', '')}".strip()})
        gravar(lote, "plano.json", plano)

    with open(prontos / "agenda.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(agenda[0].keys()) if agenda else ["horario"], delimiter=";")
        w.writeheader()
        w.writerows(agenda)
    (prontos / "agenda.json").write_text(json.dumps(agenda, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.rmtree(pasta(lote) / "trabalho", ignore_errors=True)
    status(lote, "pronto", 1.0, f"{len(agenda)} vídeo(s) pronto(s) em {prontos}")


def _thumbnail(c: dict, videos: dict, saida: Path) -> None:
    m = c.get("momento_thumbnail") or {}
    if m.get("video") in videos:
        t = (float(m["inicio"]) + float(m["fim"])) / 2
        try:
            midia.rodar([midia.FFMPEG, "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", videos[m["video"]],
                         "-frames:v", "1", "-q:v", "2", str(saida)])
        except RuntimeError:
            pass


def main():
    etapa, lote = sys.argv[1], sys.argv[2]
    try:
        log(lote, f"Iniciando etapa {etapa}")
        (analisar if etapa == "analisar" else renderizar)(lote)
        log(lote, f"Etapa {etapa} concluída")
    except Exception as e:
        log(lote, traceback.format_exc())
        status(lote, "erro", 0, f"Erro na etapa {etapa}", str(e))
        sys.exit(1)


if __name__ == "__main__":
    main()
