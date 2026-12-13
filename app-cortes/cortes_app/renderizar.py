"""Renderiza um vídeo final: vertical 1080x1920 (cortes) ou horizontal 1920x1080 (edição completa).

Numa exportação só: enquadramento (segue o rosto), cortes secos nas pausas (cada pedaço com microfade de áudio,
sem estalo, e zoom alternado para não parecer um "pulo"), emojis de reação, selo do canal, legendas e tela final.
Edições longas (muitos trechos) são montadas em blocos para não estourar a linha de comando do Windows.
"""
import re
import shutil
import unicodedata
from pathlib import Path

from . import config, legendas, midia, pausas, privacidade, rostos, telafinal

FADE_PEDACO = 0.008       # microfade de áudio em cada emenda (evita o "clique")
DUR_TELA_FINAL = 2.0
FADE_TELA_FINAL = 0.25
ZOOM = 1.10               # zoom dos pedaços alternados nos cortes secos
TAMANHOS = {"vertical": (1080, 1920), "horizontal": (1920, 1080)}
TRECHOS_POR_BLOCO = 10
EMOJIS_MAX = 4
# decodificação pela placa de vídeo (4K da GoPro pesa no processador); "-hwaccel auto" cai para o processador
# sozinho se a placa não suportar. Removido na segunda tentativa se algo falhar.
HWACCEL = midia.HWACCEL


def slug(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")[:40] or "corte"


# ---------- enquadramento ----------
def _dims(modo: str, inf: midia.InfoVideo) -> tuple:
    """(largura, altura) do recorte em pixels da fonte."""
    ih = inf.altura - inf.altura % 2
    if modo == "rosto":   # recorte 9:16 um pouco menor que a altura total: dá espaço para posicionar os olhos
        hc = int(ih / 1.12) // 2 * 2
        return min(inf.largura, int(hc * 9 / 16) // 2 * 2), hc
    if modo == "duplo":   # cada metade é 9:8
        return min(inf.largura, int(ih * 9 / 8) // 2 * 2), ih
    return inf.largura - inf.largura % 2, ih


def _escala(dst_w: int, dst_h: int, src_w: int, src_h: int) -> str:
    """scale com lanczos e, se estiver ampliando bastante, uma nitidez leve."""
    f = f"scale={dst_w}:{dst_h}:flags=lanczos"
    if dst_w / max(src_w, 1) >= 1.3:
        f += ",unsharp=5:5:0.5"
    return f


def _fundo_desfocado(ow: int, oh: int) -> str:
    """Fundo ampliado e desfocado (feito em baixa resolução: bem mais rápido)."""
    return (f"scale={ow}:{oh}:force_original_aspect_ratio=increase,crop={ow}:{oh},"
            f"scale={max(ow // 4, 2) // 2 * 2}:{max(oh // 4, 2) // 2 * 2},gblur=sigma=10,"
            f"scale={ow}:{oh},eq=brightness=-0.15:saturation=1.3,vignette=PI/5")


def _filtro_layout(i, modo: str, inf: midia.InfoVideo, ow: int, oh: int, cmd_a: str, cmd_b: str,
                   y_a: int, y_b: int) -> str:
    """Filtros que transformam [s{i}] em ow x oh, saída [lay{i}]."""
    if modo == "cinema" and oh > ow and not inf.vertical:
        # horizontal num vídeo vertical: imagem 20% maior no centro, fundo desfocado
        fw = int(ow * 1.2) // 2 * 2
        fh = int(fw * inf.altura / inf.largura) // 2 * 2
        y = int(oh * 0.45 - fh / 2)
        return (f"[s{i}]split=2[bg{i}][fg{i}];[bg{i}]{_fundo_desfocado(ow, oh)}[bgb{i}];"
                f"[fg{i}]{_escala(fw, fh, inf.largura, inf.altura)},crop={ow}:{fh}[fgs{i}];"
                f"[bgb{i}][fgs{i}]overlay=0:{y}[lay{i}]")
    if modo in ("vertical", "cinema"):
        mesma_proporcao = abs(inf.largura / inf.altura - ow / oh) < 0.02
        if mesma_proporcao:
            return f"[s{i}]{_escala(ow, oh, inf.largura, inf.altura)}[lay{i}]"
        # vídeo inteiro por cima de uma versão ampliada e desfocada dele mesmo
        return (f"[s{i}]split=2[bg{i}][fg{i}];[bg{i}]{_fundo_desfocado(ow, oh)}[bgb{i}];"
                f"[fg{i}]scale={ow}:{oh}:force_original_aspect_ratio=decrease:flags=lanczos[fgs{i}];"
                f"[bgb{i}][fgs{i}]overlay=(W-w)/2:(H-h)/2[lay{i}]")
    cw, ch = _dims(modo, inf)
    if modo == "rosto":
        return (f"[s{i}]sendcmd=f={cmd_a},crop@ca{i}=w={cw}:h={ch}:x={(inf.largura - cw) // 2}:y={y_a},"
                f"{_escala(ow, oh, cw, ch)}[lay{i}]")
    # duplo: dois recortes empilhados (rosto da esquerda em cima) com uma linha divisória
    meia = oh // 2
    return (f"[s{i}]split=2[da{i}][db{i}];"
            f"[da{i}]sendcmd=f={cmd_a},crop@ca{i}=w={cw}:h={ch}:x=0:y={y_a},{_escala(ow, meia, cw, ch)}[ta{i}];"
            f"[db{i}]sendcmd=f={cmd_b},crop@cb{i}=w={cw}:h={ch}:x={inf.largura - cw}:y={y_b},"
            f"{_escala(ow, meia, cw, ch)}[tb{i}];"
            f"[ta{i}][tb{i}]vstack=inputs=2,drawbox=x=0:y={meia - 4}:w={ow}:h=8:color=black@0.9:t=fill[lay{i}]")


def _comandos_enquadramento(pasta: Path, i: int, modo: str, inf, amostras, d) -> tuple:
    """Grava os comandos de movimento do recorte; devolve (arq_a, arq_b, y_a, y_b)."""
    cmd_a, cmd_b = f"cmd_a{i}.txt", f"cmd_b{i}.txt"
    cw, ch = _dims(modo, inf)
    folga = inf.altura - inf.altura % 2 - ch

    def y_para(lado):
        cy = rostos.altura_olhos(amostras, lado)
        if cy is None or folga <= 0:
            return folga // 2 // 2 * 2
        return int(min(max(cy * inf.altura - 0.40 * ch, 0), folga)) // 2 * 2

    y_a = y_b = 0
    if modo == "rosto":
        y_a = y_para(None)
        (pasta / cmd_a).write_text(
            rostos.comandos_crop(amostras, rostos.trilha(amostras), f"crop@ca{i}", inf.largura, cw, d)
            or f"0.0 crop@ca{i} x {(inf.largura - cw) // 2};\n", encoding="utf-8")
    elif modo == "duplo":
        for lado, nome, arq in (("esq", f"crop@ca{i}", cmd_a), ("dir", f"crop@cb{i}", cmd_b)):
            (pasta / arq).write_text(
                rostos.comandos_crop(amostras, rostos.trilha(amostras, lado), nome, inf.largura, cw, d)
                or f"0.0 {nome} x 0;\n", encoding="utf-8")
    return cmd_a, cmd_b, y_a, y_b


# ---------- montagem dos trechos ----------
def _grafo(trechos: list, ow: int, oh: int, fps: int, zoom: bool, n_pedaco: int) -> tuple:
    """trechos: [{src, a, d, ints (relativos ao início), modo, inf, cmd_a, cmd_b, y_a, y_b}].
    Devolve (entradas, filtros, n_pedaco) e deixa o resultado em [cv][ca]."""
    entradas, filtros, rotulos = [], [], []
    for i, t in enumerate(trechos):
        inf = t["inf"]
        entradas += ["-ss", f"{t['a']:.3f}", "-t", f"{t['d']:.3f}"] + HWACCEL + ["-i", t["src"]]
        # pedaços: (ini, fim, plano_aberto, emenda_seca). plano_aberto = sem rosto na câmera (mostra tudo);
        # emenda_seca = começa depois de um corte de pausa (leva microfade e alterna o zoom)
        pedacos = t["pedacos"]
        abertos = [p for p in pedacos if p[2]]
        fechados = [p for p in pedacos if not p[2]]
        if abertos and fechados:
            filtros.append(f"[{i}:v]fps={fps},setpts=PTS-STARTPTS,split=2[s{i}][s{i}c]")
        else:
            filtros.append(f"[{i}:v]fps={fps},setpts=PTS-STARTPTS[s{i}]")
        rot_layout = {}
        if fechados or not abertos:
            filtros.append(_filtro_layout(i, t["modo"] if fechados else "cinema", inf, ow, oh,
                                          t["cmd_a"], t["cmd_b"], t["y_a"], t["y_b"]))
            rot_layout[False if fechados else True] = f"lay{i}"
        if abertos and fechados:
            filtros.append(_filtro_layout(f"{i}c", "cinema", inf, ow, oh, "", "", 0, 0))
            rot_layout[True] = f"lay{i}c"
        for aberto, rot in rot_layout.items():
            meus = [j for j, p in enumerate(pedacos) if p[2] == aberto]
            filtros.append(f"[{rot}]setsar=1,format=yuv420p" + (f",split={len(meus)}" if len(meus) > 1 else "")
                           + "".join(f"[lv{i}_{j}]" for j in meus))
        k = len(pedacos)
        if inf.tem_audio:
            filtros.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS"
                           + (f",asplit={k}" if k > 1 else "") + "".join(f"[la{i}_{j}]" for j in range(k)))
        for j, (x, y, aberto, seca) in enumerate(pedacos):
            dur = y - x
            if seca:
                n_pedaco += 1
            com_zoom = zoom and t["modo"] != "duplo" and not aberto and n_pedaco % 2 == 0
            z = (f",scale={int(ow * ZOOM) // 2 * 2}:{int(oh * ZOOM) // 2 * 2}:flags=bicubic,"
                 f"crop={ow}:{oh}:(iw-{ow})/2:(ih-{oh})*0.35") if com_zoom else ""
            filtros.append(f"[lv{i}_{j}]trim=start={x:.3f}:end={y:.3f},setpts=PTS-STARTPTS{z}[pv{i}_{j}]")
            if inf.tem_audio:
                fade_in = f",afade=t=in:st=0:d={FADE_PEDACO}" if seca else ""
                fim_seco = j + 1 >= k or pedacos[j + 1][3]
                fade_out = f",afade=t=out:st={max(dur - FADE_PEDACO, 0):.3f}:d={FADE_PEDACO}" if fim_seco else ""
                filtros.append(f"[la{i}_{j}]atrim=start={x:.3f}:end={y:.3f},asetpts=PTS-STARTPTS"
                               f"{fade_in}{fade_out}[pa{i}_{j}]")
            else:
                filtros.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={dur:.3f}[pa{i}_{j}]")
            rotulos.append(f"[pv{i}_{j}][pa{i}_{j}]")
    filtros.append("".join(rotulos) + f"concat=n={len(rotulos)}:v=1:a=1[cv][ca]")
    return entradas, filtros, n_pedaco


def _sem_hwaccel(args: list) -> list:
    out, i = [], 0
    while i < len(args):
        if args[i] == "-hwaccel":
            i += 2
            continue
        out.append(args[i])
        i += 1
    return out


def _pedacos(rel: list, amostras: list, tam_min: float = 0.06, dur_min: float = 1.5) -> list:
    """Divide os intervalos mantidos onde a câmera fica sem rosto por 1,5 s ou mais (Danilo mostrando o celular,
    o painel, a estrada): nesses pedaços o enquadramento abre e mostra a imagem toda em vez de recortar no vazio."""
    sem_rosto = []
    if amostras:
        ini = None
        for t, fs in amostras + [(amostras[-1][0] + 1, [(0.5, 0.5, 1.0)])]:
            tem = any(f[2] >= tam_min for f in fs)
            if not tem and ini is None:
                ini = t
            elif tem and ini is not None:
                if t - ini >= dur_min:
                    sem_rosto.append((ini, t))
                ini = None
    out = []
    for x, y in rel:
        cortes = sorted({x, y} | {c for a, b in sem_rosto for c in (a, b) if x < c < y})
        for k, (p0, p1) in enumerate(zip(cortes, cortes[1:])):
            if p1 - p0 < 0.05:
                continue
            meio = (p0 + p1) / 2
            aberto = any(a <= meio < b for a, b in sem_rosto)
            out.append((p0, p1, aberto, k == 0))
    return out or [(x, y, False, True) for x, y in rel]


def _executar(args: list, pasta: Path, enc: str) -> None:
    """Roda o ffmpeg; se falhar, tenta de novo tudo no processador (sem placa de vídeo)."""
    try:
        midia.rodar(args, cwd=str(pasta))
    except RuntimeError:
        args = _sem_hwaccel(args)
        if enc not in ("libx264", "previa", "intermediario"):
            i0, i1 = args.index("-c:v"), args.index("-pix_fmt")
            args[i0:i1] = midia.args_encoder("libx264")
        midia.rodar(args, cwd=str(pasta))


def _emojis_no_tempo(corte: dict, trechos_info: list, inicios: list) -> list:
    """Converte os emojis sugeridos (tempo do vídeo original) para o tempo do vídeo final."""
    out = []
    for e in (corte.get("emojis") or [])[:EMOJIS_MAX]:
        nome = str(e.get("emoji", "")).strip()
        if not (config.EMOJIS / f"{nome}.png").exists():
            continue
        for t, ini in zip(trechos_info, inicios):
            if t["video"] == e.get("video") and t["orig_a"] <= float(e.get("tempo", -1)) < t["orig_a"] + t["d"]:
                rel = pausas.mapear(float(e["tempo"]), [(x + t["orig_a"], y + t["orig_a"]) for x, y in t["ints"]])
                if rel is not None:
                    out.append((ini + rel, nome))
                break
    out.sort()
    filtrados = []
    for tm, nome in out:   # no máximo um a cada 3 s, e nunca nos primeiros 2 s (o gancho está na tela)
        if tm >= 2.0 and (not filtrados or tm - filtrados[-1][0] >= 3.0):
            filtrados.append((tm, nome))
    return filtrados


def _trocar_arquivo(novo: Path, destino: Path) -> Path:
    """Põe o arquivo novo no lugar do antigo. No Windows, se o antigo estiver aberto (tocando na interface),
    não dá para substituir: salva com outro nome (…_v2) em vez de falhar."""
    import time
    for _ in range(10):
        try:
            novo.replace(destino)
            return destino
        except PermissionError:
            time.sleep(0.2)
    for n in range(2, 50):
        alt = destino.with_name(f"{destino.stem}_v{n}{destino.suffix}")
        try:
            novo.replace(alt)
            return alt
        except PermissionError:
            continue
    raise RuntimeError(f"Não consegui salvar {destino.name}: feche o vídeo se estiver aberto e tente de novo.")


def renderizar_corte(corte: dict, videos: dict, transcricoes: dict, cfg: dict,
                     pasta_trabalho: Path, saida: Path, progresso=None, previa: bool = False) -> float:
    """corte: {titulo_gancho, trechos:[{video, inicio, fim}], modo, desfocar, tirar_pausas, formato, legendas, emojis}.
    videos: id -> caminho; transcricoes: id -> transcrição. Retorna a duração final (s).
    previa=True: versão rápida e pequena para a revisão (sem desfoque e sem tela final)."""
    def prog(p, msg):
        if progresso:
            try:
                progresso(p, msg)
            except Exception:
                pass

    trechos = [t for t in corte.get("trechos", []) if t.get("video") in videos and float(t["fim"]) > float(t["inicio"])]
    if not trechos:
        raise RuntimeError("Este corte não tem trechos válidos.")
    pasta_trabalho.mkdir(parents=True, exist_ok=True)
    fontes_local = pasta_trabalho / "fontes"
    if not fontes_local.exists():
        shutil.copytree(config.FONTES, fontes_local)

    ap = config.aparencia(cfg)
    formato = corte.get("formato", "vertical")
    W, H = TAMANHOS[formato]
    fator = 1 / 3 if previa else (2 / 3 if corte.get("qualidade") == "720p" else 1.0)
    ow, oh = int(W * fator) // 2 * 2, int(H * fator) // 2 * 2
    infos = {vid: midia.info(videos[vid]) for vid in {t["video"] for t in trechos}}
    fps_cfg = str(cfg.get("fps_saida", "auto"))
    fps = int(fps_cfg) if fps_cfg.isdigit() else (60 if infos[trechos[0]["video"]].fps >= 50 else 30)
    if previa:
        fps = min(fps, 30)
    tirar = corte.get("tirar_pausas", cfg.get("tirar_pausas", True))
    max_pausa = float(cfg.get("pausa_max_cortes" if formato == "vertical" else "pausa_max_edicao", 0.7))
    zoom = bool(ap["memes"].get("zoom", True)) and tirar

    info_trechos, palavras, inicios, modos_usados, energias = [], [], [], [], {}
    ocultar = cfg.get("ocultar_dados_pessoais", True)
    sensiveis = {vid: privacidade.trechos_sensiveis(transcricoes.get(vid, {}).get("palavras", [])) if ocultar else []
                 for vid in {t["video"] for t in trechos}}
    mudos = []   # trechos do vídeo final com dado pessoal na fala (ficam sem som)
    offset = 0.0
    for i, t in enumerate(trechos):
        prog(0.03 + 0.35 * i / len(trechos), f"Enquadrando a cena {i + 1} de {len(trechos)}")
        vid = t["video"]
        inf = infos[vid]
        src = videos[vid]
        a = max(0.0, float(t["inicio"]))
        b = min(float(t["fim"]), inf.duracao) if inf.duracao else float(t["fim"])
        d = b - a
        if d <= 0.05:
            continue
        palavras_vid = transcricoes.get(vid, {}).get("palavras", [])

        # 1) enquadramento
        modo = corte.get("modo") or "auto"
        if formato == "horizontal":
            modo = "cinema"
        elif inf.vertical:
            modo = "vertical"
        amostras = rostos.amostrar(src, a, b, inf) if modo in ("auto", "rosto", "duplo") else []
        if modo == "auto":
            modo = rostos.decidir_modo(inf, amostras)
        if modo in ("rosto", "duplo") and not amostras:
            modo = "cinema"
        modos_usados.append(modo)

        # 2) pausas a remover (intervalos mantidos, relativos ao início do trecho)
        ints = [(a, b)]
        if tirar:
            if vid not in energias and inf.tem_audio:
                energias[vid] = pausas.energia(src)
            ints = pausas.intervalos(a, b, palavras_vid, energias.get(vid), max_pausa=max_pausa,
                                     vad=pausas.fala_vad(src) if inf.tem_audio else None)
        rel = [(max(x - a, 0.0), min(y - a, d)) for x, y in ints]
        rel = [(x, y) for x, y in rel if y - x > 0.04] or [(0.0, d)]
        d_final = sum(y - x for x, y in rel)

        # 3) desfoque de passageiros (gera uma cópia do trecho)
        src_uso, a_uso, inf_uso = src, a, inf
        if corte.get("desfocar") and not previa:
            prog(0.03 + 0.35 * (i + 0.5) / len(trechos), f"Desfocando passageiros (cena {i + 1})")
            tmp = pasta_trabalho / f"desfocado_{i}.mkv"
            rostos.desfocar_passageiros(src, a, b, inf, str(tmp), fps)
            # a cópia desfocada pode ter outra resolução (4K vira 1080p): o enquadramento usa as medidas dela
            src_uso, a_uso, inf_uso = str(tmp), 0.0, midia.info(str(tmp))
            inf_uso.tem_audio = inf.tem_audio and inf_uso.tem_audio

        cmd_a, cmd_b, y_a, y_b = _comandos_enquadramento(pasta_trabalho, i, modo, inf_uso, amostras, d)
        pedacos = _pedacos(rel, amostras if modo in ("rosto", "duplo") else [])
        info_trechos.append({"src": src_uso, "a": a_uso, "d": d, "ints": rel, "pedacos": pedacos, "modo": modo,
                             "inf": inf_uso,
                             "cmd_a": cmd_a, "cmd_b": cmd_b, "y_a": y_a, "y_b": y_b,
                             "video": vid, "orig_a": a})
        inicios.append(round(offset, 2))

        # 4) palavras da legenda no tempo do vídeo final
        abs_ints = [(x + a, y + a) for x, y in rel]
        for w in palavras_vid:
            if abs_ints[0][0] - 0.05 <= w[0] < abs_ints[-1][1]:
                ini = pausas.mapear(max(w[0], abs_ints[0][0]), abs_ints)
                if ini is None:
                    continue
                fim = pausas.mapear(min(w[1], abs_ints[-1][1]) - 0.001, abs_ints)
                fim = ini + 0.1 if fim is None or fim <= ini else fim
                texto = "•••" if privacidade.dentro(w[0], sensiveis.get(vid, [])) else w[2]
                palavras.append((offset + ini, offset + max(fim, ini + 0.1), texto, i))
        for sa, sb, _ in sensiveis.get(vid, []):
            if sb > abs_ints[0][0] and sa < abs_ints[-1][1]:
                ma = pausas.mapear(max(sa, abs_ints[0][0]), abs_ints)
                mb = pausas.mapear(min(sb, abs_ints[-1][1]) - 0.001, abs_ints)
                if ma is not None and mb is not None and mb > ma:
                    mudos.append((offset + ma, offset + mb))
        offset += d_final

    if not info_trechos:
        raise RuntimeError("Este corte não tem trechos válidos.")
    total = offset

    # ---------- montagem (direto ou em blocos) ----------
    enc = "previa" if previa else midia.escolher_encoder(cfg.get("encoder", "auto"))
    if len(info_trechos) <= TRECHOS_POR_BLOCO:
        entradas, filtros, _ = _grafo(info_trechos, ow, oh, fps, zoom, 0)
    else:
        blocos, n_pedaco = [], 0
        grupos = [info_trechos[k:k + TRECHOS_POR_BLOCO] for k in range(0, len(info_trechos), TRECHOS_POR_BLOCO)]
        for bi, grupo in enumerate(grupos):
            prog(0.4 + 0.3 * bi / len(grupos), f"Juntando as cenas (parte {bi + 1} de {len(grupos)})")
            ent, filt, n_pedaco = _grafo(grupo, ow, oh, fps, zoom, n_pedaco)
            arq_filtro = f"filtro_bloco{bi}.txt"
            (pasta_trabalho / arq_filtro).write_text(";\n".join(filt), encoding="utf-8")
            destino = pasta_trabalho / f"bloco{bi}.mkv"
            _executar([midia.FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + ent
                      + midia.args_filtro_arquivo(arq_filtro) + ["-map", "[cv]", "-map", "[ca]",
                      "-c:v", "libx264", "-preset", "ultrafast" if previa else "veryfast", "-crf", "14",
                      "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", str(destino.resolve())], pasta_trabalho, "intermediario")
            blocos.append(destino)
        entradas = []
        for blk in blocos:
            entradas += ["-i", str(blk.resolve())]
        filtros = ["".join(f"[{k}:v][{k}:a]" for k in range(len(blocos))) + f"concat=n={len(blocos)}:v=1:a=1[cv][ca]"]
    n_ent = len(entradas) // 2 if len(info_trechos) > TRECHOS_POR_BLOCO else len(info_trechos)

    # ---------- sobreposições: emojis e selo do canal ----------
    atual = "[cv]"
    if ap["memes"].get("emojis") and not corte.get("sem_emojis"):
        for k, (tm, nome) in enumerate(_emojis_no_tempo(corte, info_trechos, inicios)):
            lado = int(260 * fator) // 2 * 2
            entradas += ["-loop", "1", "-t", "1.3", "-framerate", str(fps), "-i", str(config.EMOJIS / f"{nome}.png")]
            x, y = (int(ow * 0.70), int(oh * 0.36)) if oh > ow else (int(ow * 0.80), int(oh * 0.18))
            filtros.append(f"[{n_ent}:v]format=rgba,scale={lado}:{lado},rotate=0.12*sin(2*PI*t*1.5):c=none:ow=hypot(iw\\,ih):oh=ow,"
                           f"fade=t=in:st=0:d=0.12:alpha=1,fade=t=out:st=1.05:d=0.25:alpha=1,"
                           f"setpts=PTS-STARTPTS+{tm:.3f}/TB[emo{k}]")
            filtros.append(f"{atual}[emo{k}]overlay={x - lado // 2}:{y - lado // 2}:eof_action=pass[ve{k}]")
            atual = f"[ve{k}]"
            n_ent += 1
    ident = ap.get("identidade", {})
    mostrar_ident = bool(ident.get("mostrar")) and (ident.get("nome") or ident.get("arroba"))
    if mostrar_ident:
        png = telafinal.gerar_identidade(ap, pasta_trabalho / "identidade.png")
        if png:
            entradas += ["-loop", "1", "-framerate", str(fps), "-i", str(png)]
            esc = f",scale=iw*{fator:.4f}:-2" if previa else ""
            pos = (f"(W-w)/2:{int(oh * 0.765)}-h/2" if oh > ow else f"{int(40 * fator)}:{int(40 * fator)}")
            filtros.append(f"[{n_ent}:v]format=rgba{esc}[ident]")
            filtros.append(f"{atual}[ident]overlay={pos}:shortest=1[vid]")
            atual = "[vid]"
            n_ent += 1

    # ---------- legendas ----------
    usar_tela = cfg.get("usar_tela_final", True) and formato == "vertical" and not previa
    ap_leg = config.mesclar(ap, {"marca_dagua": {"mostrar": False}}) if mostrar_ident else ap
    legendas.gerar_ass(palavras, total, corte.get("titulo_gancho", ""), ap_leg, modos_usados[0] if modos_usados else "",
                       cfg.get("censura", {}), str(pasta_trabalho / "legendas.ass"), largura=W, altura=H,
                       mostrar_legendas=corte.get("legendas", True),
                       fim_legendas=total - 0.3 if usar_tela else total)
    filtros.append(f"{atual}ass=legendas.ass:fontsdir=fontes[vleg]")
    # com o DeepFilterNet instalado, a limpeza da voz é feita depois (bem melhor); senão, o filtro do FFmpeg
    usar_dfn = cfg.get("limpar_audio", True) and not previa and midia.deep_filter() is not None
    limpeza = ("highpass=f=70," if usar_dfn else "highpass=f=70,afftdn=nr=14:nf=-30,") \
        if cfg.get("limpar_audio", True) else ""
    silencio = ""
    if mudos:   # endereço/nome de passageiro dito pela voz do app: some do áudio
        silencio = "volume=0:enable='" + "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in mudos) + "',"
    filtros.append(f"[ca]{silencio}{limpeza}loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[anorm]")

    # ---------- tela final ----------
    final_total = total
    if usar_tela:
        tela, sobrepor = telafinal.caminho_tela_final(cfg)
        D, F, T = DUR_TELA_FINAL, FADE_TELA_FINAL, total
        filtros.append(f"[vleg]fps={fps},tpad=stop_mode=clone:stop_duration={D},settb=1/{fps},split[vx][vy]")
        if sobrepor:   # último quadro desfocado + elementos por cima
            filtros.append(f"[vy]trim=start={T:.3f},setpts=PTS-STARTPTS,scale={ow // 4}:{oh // 4},gblur=sigma=8,"
                           f"scale={ow}:{oh},eq=brightness=-0.25:saturation=1.1[vyb]")
            filtros.append(f"[vx][vyb]xfade=transition=fade:duration={F}:offset={T:.3f}[vbg]")
            entradas += ["-loop", "1", "-t", f"{D}", "-framerate", str(fps), "-i", str(tela)]
            filtros.append(f"[{n_ent}:v]format=rgba,fade=t=in:st=0:d=0.3:alpha=1,"
                           f"setpts=PTS-STARTPTS+{T:.3f}/TB[cartao]")
            filtros.append("[vbg][cartao]overlay=0:0:eof_action=pass[vout]")
        else:          # imagem própria da usuária, tela cheia
            filtros.append("[vy]nullsink")
            entradas += ["-loop", "1", "-t", f"{D}", "-framerate", str(fps), "-i", str(tela)]
            filtros.append(f"[{n_ent}:v]scale={ow}:{oh},setsar=1,format=yuv420p,fps={fps},settb=1/{fps}[cartao]")
            filtros.append(f"[vx][cartao]xfade=transition=fade:duration={F}:offset={T:.3f}[vout]")
        n_ent += 1
        # som ambiente bem baixo por baixo da tela final (silêncio total faz a pessoa passar o vídeo)
        filtros.append(f"[anorm]apad=whole_dur={T + D:.3f},afade=t=out:st={max(T - 0.1, 0):.3f}:d=0.5[afim]")
        filtros.append(f"anoisesrc=color=brown:amplitude=0.25:r=48000:d={T + D:.3f},lowpass=f=600,"
                       f"aformat=channel_layouts=stereo,volume=0:enable='lt(t,{T - 0.2:.3f})',"
                       f"afade=t=in:st={max(T - 0.2, 0):.3f}:d=0.4[ambiente]")
        filtros.append("[afim][ambiente]amix=inputs=2:normalize=0:duration=first[aout]")
        final_total = T + D
        vmap, amap = "[vout]", "[aout]"
    else:
        vmap, amap = "[vleg]", "[anorm]"

    (pasta_trabalho / "filtro.txt").write_text(";\n".join(filtros), encoding="utf-8")
    saida.parent.mkdir(parents=True, exist_ok=True)
    temp_saida = saida.with_name(saida.stem + ".parcial" + saida.suffix)
    args = ([midia.FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + entradas
            + midia.args_filtro_arquivo("filtro.txt") + ["-map", vmap, "-map", amap]
            + (["-c:v", "libx264", "-preset", "veryfast", "-crf", "30"] if previa else midia.args_encoder(enc))
            + ["-pix_fmt", "yuv420p", "-r", str(fps), "-c:a", "aac", "-b:a", "128k" if previa else "192k",
               "-ar", "48000", "-movflags", "+faststart", str(temp_saida.resolve())])
    prog(0.72, "Gerando a prévia" if previa else "Montando o vídeo final")
    _executar(args, pasta_trabalho, enc)
    if usar_dfn:
        prog(0.9, "Limpando o barulho do carro no áudio")
        limpo = temp_saida.with_name(temp_saida.stem + "_voz" + temp_saida.suffix)
        if midia.limpar_voz(str(temp_saida), str(limpo), str(pasta_trabalho),
                            manter_desde=total if usar_tela else None):
            temp_saida.unlink(missing_ok=True)
            limpo.replace(temp_saida)
    saida = _trocar_arquivo(temp_saida, saida)

    if formato == "horizontal" and not previa and corte.get("legendas", True):
        legendas.gerar_srt(palavras, cfg.get("censura", {}), str(saida.with_suffix(".srt")))
    prog(1.0, "Pronto")
    corte["arquivo_gerado"] = str(saida)
    corte["modos_usados"] = modos_usados
    corte["inicios_trechos"] = inicios
    return round(final_total, 1)
