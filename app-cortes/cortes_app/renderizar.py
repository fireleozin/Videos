"""Renderiza um vídeo final: vertical 1080x1920 (cortes) ou horizontal 1920x1080 (edição completa).

Faz em uma única exportação: enquadramento, corte de pausas, legendas, marca d'água e tela final.
"""
import re
import shutil
import unicodedata
from pathlib import Path

from . import config, legendas, midia, pausas, rostos, telafinal

FADE_EMENDA = 0.025
DUR_TELA_FINAL = 3.5
FADE_TELA_FINAL = 0.35
TAMANHOS = {"vertical": (1080, 1920), "horizontal": (1920, 1080)}


def slug(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")[:40] or "corte"


def _filtro_layout(i: int, modo: str, inf: midia.InfoVideo, ow: int, oh: int, cmd_a: str, cmd_b: str) -> str:
    """Transforma a entrada i em ow x oh (saída rotulada [lay{i}])."""
    if modo in ("vertical", "cinema"):
        # vídeo inteiro por cima de uma versão ampliada e desfocada dele mesmo
        return (f"split=2[bg{i}][fg{i}];"
                f"[bg{i}]scale={ow}:{oh}:force_original_aspect_ratio=increase,crop={ow}:{oh},"
                f"boxblur=24:2,eq=brightness=-0.06[bgb{i}];"
                f"[fg{i}]scale={ow}:{oh}:force_original_aspect_ratio=decrease[fgs{i}];"
                f"[bgb{i}][fgs{i}]overlay=(W-w)/2:(H-h)/2[lay{i}]")
    ih = inf.altura - inf.altura % 2
    if modo == "rosto":
        cw = min(inf.largura, int(ih * 9 / 16) // 2 * 2)
        return (f"sendcmd=f={cmd_a},crop@ca{i}=w={cw}:h={ih}:x={(inf.largura - cw) // 2}:y=0,"
                f"scale={ow}:{oh}[lay{i}]")
    # duplo: dois recortes empilhados (rosto da esquerda em cima)
    cw = min(inf.largura, int(ih * 9 / 8) // 2 * 2)
    return (f"split=2[da{i}][db{i}];"
            f"[da{i}]sendcmd=f={cmd_a},crop@ca{i}=w={cw}:h={ih}:x=0:y=0,scale={ow}:{oh // 2}[ta{i}];"
            f"[db{i}]sendcmd=f={cmd_b},crop@cb{i}=w={cw}:h={ih}:x={inf.largura - cw}:y=0,scale={ow}:{oh // 2}[tb{i}];"
            f"[ta{i}][tb{i}]vstack=inputs=2[lay{i}]")


def _comandos_enquadramento(pasta: Path, i: int, modo: str, inf, amostras, d) -> tuple:
    cmd_a, cmd_b = f"cmd_a{i}.txt", f"cmd_b{i}.txt"
    ih = inf.altura - inf.altura % 2
    if modo == "rosto":
        cw = min(inf.largura, int(ih * 9 / 16) // 2 * 2)
        (pasta / cmd_a).write_text(
            rostos.comandos_crop(amostras, rostos.trilha(amostras), f"crop@ca{i}", inf.largura, cw, d)
            or f"0.0 crop@ca{i} x {(inf.largura - cw) // 2};\n", encoding="utf-8")
    elif modo == "duplo":
        cw = min(inf.largura, int(ih * 9 / 8) // 2 * 2)
        for lado, nome, arq in (("esq", f"crop@ca{i}", cmd_a), ("dir", f"crop@cb{i}", cmd_b)):
            (pasta / arq).write_text(
                rostos.comandos_crop(amostras, rostos.trilha(amostras, lado), nome, inf.largura, cw, d)
                or f"0.0 {nome} x 0;\n", encoding="utf-8")
    return cmd_a, cmd_b


def renderizar_corte(corte: dict, videos: dict, transcricoes: dict, cfg: dict,
                     pasta_trabalho: Path, saida: Path, progresso=None, previa: bool = False) -> float:
    """corte: {titulo_gancho, trechos:[{video, inicio, fim}], modo, desfocar, tirar_pausas, formato}.
    videos: id -> caminho; transcricoes: id -> transcrição. Retorna a duração final (s).
    previa=True: versão rápida e pequena para a revisão (sem desfoque, tela final e crítico)."""
    pasta_trabalho.mkdir(parents=True, exist_ok=True)
    fontes_local = pasta_trabalho / "fontes"
    if not fontes_local.exists():
        shutil.copytree(config.FONTES, fontes_local)

    formato = corte.get("formato", "vertical")
    ow, oh = TAMANHOS[formato]
    trechos = corte["trechos"]
    infos = [midia.info(videos[t["video"]]) for t in trechos]
    fps_cfg = str(cfg.get("fps_saida", "auto"))
    fps = int(fps_cfg) if fps_cfg.isdigit() else (60 if infos[0].fps >= 50 else 30)
    tirar = corte.get("tirar_pausas", cfg.get("tirar_pausas", True))
    max_pausa = float(cfg.get("pausa_max_cortes" if formato == "vertical" else "pausa_max_edicao", 0.7))

    entradas, filtros, palavras, inicios = [], [], [], []
    offset, modos_usados, energias = 0.0, [], {}
    for i, (t, inf) in enumerate(zip(trechos, infos)):
        if progresso:
            progresso(0.05 + 0.4 * i / len(trechos), f"Analisando trecho {i + 1}/{len(trechos)}")
        vid = t["video"]
        src, a, b = videos[vid], float(t["inicio"]), float(t["fim"])
        orig_a, d = a, b - a
        palavras_vid = transcricoes[vid]["palavras"]

        # 1) enquadramento
        modo = corte.get("modo") or "auto"
        if formato == "horizontal" or inf.vertical:
            modo = "cinema" if formato == "horizontal" else "vertical"
        amostras = []
        if modo in ("auto", "rosto", "duplo"):
            amostras = rostos.amostrar(src, a, b, inf)
        if modo == "auto":
            modo = rostos.decidir_modo(inf, amostras)
        modos_usados.append(modo)

        # 2) pausas a remover (intervalos mantidos, no tempo do vídeo original)
        ints = [(a, b)]
        if tirar:
            if vid not in energias and inf.tem_audio:
                energias[vid] = pausas.energia(src)
            ints = pausas.intervalos(a, b, palavras_vid, energias.get(vid), max_pausa=max_pausa)
        d_final = sum(y - x for x, y in ints)

        # 3) desfoque de passageiros (gera uma cópia do trecho)
        if corte.get("desfocar") and not previa:
            tmp = pasta_trabalho / f"desfocado_{i}.mp4"
            rostos.desfocar_passageiros(src, a, b, inf, str(tmp), fps)
            src, a = str(tmp), 0.0

        cmd_a, cmd_b = _comandos_enquadramento(pasta_trabalho, i, modo, inf, amostras, d)
        entradas += ["-ss", f"{a:.3f}", "-t", f"{d:.3f}", "-i", src]
        corte_v = corte_a = ""
        if len(ints) > 1:
            expr = pausas.expr_select(ints, orig_a)
            corte_v = f",select='{expr}',setpts=N/FRAME_RATE/TB"
            corte_a = f",aselect='{expr}',asetpts=N/SR/TB"
        filtros.append(f"[{i}:v]fps={fps},setpts=PTS-STARTPTS,"
                       f"{_filtro_layout(i, modo, inf, ow, oh, cmd_a, cmd_b)}")
        filtros.append(f"[lay{i}]setsar=1,format=yuv420p{corte_v}[v{i}]")
        if inf.tem_audio:
            filtros.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS{corte_a},"
                           f"afade=t=in:st=0:d={FADE_EMENDA},"
                           f"afade=t=out:st={max(d_final - FADE_EMENDA, 0):.3f}:d={FADE_EMENDA}[a{i}]")
        else:
            filtros.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={d_final:.3f}[a{i}]")

        inicios.append(round(offset, 2))
        # 4) palavras da legenda no tempo do vídeo final
        for w in palavras_vid:
            if ints[0][0] - 0.05 <= w[0] < ints[-1][1]:
                ini = pausas.mapear(max(w[0], ints[0][0]), ints)
                if ini is None:
                    continue
                fim = pausas.mapear(min(w[1], ints[-1][1]) - 0.001, ints)
                fim = ini + 0.1 if fim is None or fim <= ini else fim
                palavras.append((offset + ini, offset + max(fim, ini + 0.1), w[2], i))
        offset += d_final

    total = offset
    n = len(trechos)
    filtros.append("".join(f"[v{i}][a{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[cv][ca]")

    legendas.gerar_ass(palavras, total, corte.get("titulo_gancho", ""), cfg.get("marca_dagua", ""),
                       modos_usados[0], cfg.get("cor_destaque", "#FFE14D"), cfg.get("censura", {}),
                       str(pasta_trabalho / "legendas.ass"), largura=ow, altura=oh,
                       mostrar_legendas=corte.get("legendas", True))
    filtros.append("[cv]ass=legendas.ass:fontsdir=fontes[vleg]")
    limpeza = "highpass=f=70,afftdn=nr=10:nf=-30," if cfg.get("limpar_audio", True) else ""
    filtros.append(f"[ca]{limpeza}loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[anorm]")

    final_total = total
    if cfg.get("usar_tela_final", True) and formato == "vertical" and not previa:
        tela = telafinal.caminho_tela_final(cfg)
        entradas += ["-loop", "1", "-t", f"{DUR_TELA_FINAL}", "-framerate", str(fps), "-i", str(tela)]
        filtros.append(f"[{n}:v]format=yuv420p,scale={int(ow * 1.1)}:{int(oh * 1.1)},"
                       f"zoompan=z='max(1.1-0.1*on/18,1)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:"
                       f"s={ow}x{oh}:fps={fps},setsar=1,settb=1/{fps}[tela]")
        filtros.append(f"[vleg]fps={fps},settb=1/{fps}[vbase]")
        filtros.append(f"[vbase][tela]xfade=transition=fade:duration={FADE_TELA_FINAL}:"
                       f"offset={max(total - FADE_TELA_FINAL, 0):.3f}[vout]")
        filtros.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={DUR_TELA_FINAL}[sil]")
        filtros.append(f"[anorm]afade=t=out:st={max(total - 0.6, 0):.3f}:d=0.6[afim]")
        filtros.append(f"[afim][sil]acrossfade=d={FADE_TELA_FINAL}[aout]")
        final_total = total + DUR_TELA_FINAL - FADE_TELA_FINAL
        vmap, amap = "[vout]", "[aout]"
    else:
        vmap, amap = "[vleg]", "[anorm]"

    if previa:   # reduz para 1/3 e exporta rápido
        filtros.append(f"{vmap}scale={ow // 3 // 2 * 2}:{oh // 3 // 2 * 2}[vprev]")
        vmap = "[vprev]"
    enc = "previa" if previa else midia.escolher_encoder(cfg.get("encoder", "auto"))
    (pasta_trabalho / "filtro.txt").write_text(";\n".join(filtros), encoding="utf-8")
    saida.parent.mkdir(parents=True, exist_ok=True)
    args = ([midia.FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + entradas +
            ["-filter_complex_script", "filtro.txt", "-map", vmap, "-map", amap]
            + (["-c:v", "libx264", "-preset", "ultrafast", "-crf", "30"] if previa else midia.args_encoder(enc)) +
            ["-pix_fmt", "yuv420p", "-r", str(fps), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
             "-movflags", "+faststart", str(saida.resolve())])
    if progresso:
        progresso(0.5, f"Exportando ({enc})")
    try:
        midia.rodar(args, cwd=str(pasta_trabalho))
    except RuntimeError:
        if enc in ("libx264", "previa"):
            raise
        i0, i1 = args.index("-c:v"), args.index("-pix_fmt")   # placa falhou: tenta no processador
        args[i0:i1] = midia.args_encoder("libx264")
        midia.rodar(args, cwd=str(pasta_trabalho))
    if progresso:
        progresso(1.0, "Pronto")
    corte["modos_usados"] = modos_usados
    corte["inicios_trechos"] = inicios
    return round(final_total, 1)
