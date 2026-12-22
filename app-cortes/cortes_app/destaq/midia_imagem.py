"""A imagem dos itens "midia" do projeto (meme, emoji, efeito pronto, animação, foto da pessoa), por baixo da legenda.

Quem sabe do acervo é o destaq/midia_item.py (arquivo, lugar na tela e momento); aqui é só o desenho no FFmpeg. O som dos
mesmos itens entra por midia_item.por_som. Item que não dá para usar sai com aviso; o vídeo sai do mesmo jeito.

O que a pessoa trouxe (origem "arquivo") tem a mesma proteção da filmagem: a placa é procurada e borrada numa cópia, e o vídeo
entra sem som, porque ninguém ouviu a fala dele (palavrão, telefone, endereço). "som_protegido": true = o núcleo já ouviu e o arquivo é a cópia com bipe; a placa é procurada
sempre.
"""
from __future__ import annotations

import os
from pathlib import Path

ENTRADA_S, SAIDA_S = 0.12, 0.15
BORDA = 6 / 1080                      # da largura do lado menor
MAX_IMAGENS = 80                      # cada uma é uma entrada do FFmpeg
FOTO_GRANDE = 2_000_000               # px: acima disso a foto entra reduzida (12 MP custa uns 48 MB cada, lida sem parar)
FOTO_CLIPE_S = 3.0                    # a foto vira um vídeo curto para passar pelo mesmo detector de placa
_FOTOS: dict = {}                     # placas já procuradas em cada foto (a prévia pede a mesma várias vezes)


def _par(v: float) -> int:
    return max(int(v) // 2 * 2, 2)


def _momento(e: dict, info_trechos: list, total: float, fps: int):
    from . import midia_item
    if e.get("inteiro"):
        jan = (0.0, total)
    elif e.get("linha") is not None:                                     # presa ao montado, não a uma cena
        t = midia_item._num(e["linha"])
        jan = (t, min(t + max(midia_item._num(e.get("dur"), 2.0), 0.1), total)) if 0 <= t < total else None
    else:
        ini = midia_item._num(e.get("inicio"))
        jan = midia_item.janela_item(dict(e, inicio=ini, fim=max(midia_item._num(e.get("fim"), ini + 2.0), ini + 0.1)),
                                     info_trechos, total)
    if not jan:
        return None
    t0, t1 = round(jan[0] * fps) / fps, round(jan[1] * fps) / fps
    return (t0, t1) if t1 - t0 >= 2 / fps - 1e-6 else None


# ------------------------------------------------------------------ proteção do que a pessoa trouxe
def _da_pessoa(e: dict) -> bool:
    return e.get("origem") == "arquivo"


def _ouvida(f) -> bool:
    """A fala está inteira? Lista de palavras, ou a ficha dela com o estado "ok" ou "sem_fala"."""
    return isinstance(f, list) or isinstance(f, dict) and isinstance(f.get("palavras"), list) and f.get("estado") in (None, "ok", "sem_fala")


def som_protegido(corte: dict, cfg: dict, avisos: list, falas: dict | None = None) -> dict:
    """O corte sem o som do que a pessoa trouxe ou gravou e ninguém ouviu (vídeo, áudio, narração): a imagem continua, e a pessoa
    é avisada. falas = as do projeto, com a da narração pelo id do item: narração ouvida pelo núcleo já vem na cópia com bipe."""
    from . import acervo, midia_item
    calados = []                          # o som que a pessoa pôs, por id do objeto
    for e in midia_item._com_som(corte):
        narra = e.get("papel") == "narracao"
        if not (narra or _da_pessoa(e)) or e.get("som_protegido") is True or narra and _ouvida((falas or {}).get(str(e.get("id")))):
            continue
        cam = acervo.caminho(str(e.get("origem") or ""), str(e.get("ref") or ""), cfg.get("_projeto"))
        if cam is not None and midia_item._tem_audio(cam):
            avisos.append(f"“{str(e.get('nome') or '').strip() or 'Um item'}” entrou sem som: o app ainda não ouviu a "
                          "fala dele e poderia deixar passar um palavrão ou um dado pessoal.")
        calados.append(id(e))
    return dict(corte, edicoes=[e for e in corte["edicoes"] if id(e) not in calados]) if calados else corte


def _rodar(args: list, **k) -> None:
    """FFmpeg da tarefa em curso ("Ver este momento": obedece ao cancelar, com menos núcleos e prioridade baixa) ou o do app."""
    from .. import midia, rostos
    dona = getattr(rostos._LOCAL, "tarefa", None)
    (dona.rodar if dona else midia.rodar)(args, **k)


def _placas_em(caminho, corte: dict, cfg: dict | None, de: float, ate: float) -> list:
    """Áreas de placa de [de, ate] (tempos a partir de `de`), pela mesma procura da filmagem."""
    from .. import rostos
    from . import base
    dona = getattr(rostos._LOCAL, "tarefa", None)
    achadas = base.achar_placas(caminho, "M", de, ate, dict(cfg or {}, desfocar_placas=True), dona.parou if dona else None)
    areas = base.areas_gravadas({"base": {"M": {"placas": base.juntar_placas([achadas])}}}, "M", caminho, de, ate)
    if areas is None:
        raise RuntimeError("não deu para procurar placa nele")
    return areas


def _video_sem_placa(caminho: str, corte: dict, cfg, de: float, ate: float, destino: Path, larg: int = 1920) -> bool:
    """Cópia de [de, ate] com as placas borradas. False = não há placa ali (serve o original)."""
    from .. import editor_render, midia
    from . import base
    areas = _placas_em(caminho, corte, cfg, de, ate)
    if not areas:
        return False
    trab = destino.with_suffix(".trab")
    trab.mkdir(parents=True, exist_ok=True)
    inf = base._info(caminho)
    muitas = len(areas) > editor_render.MAX_AREAS_TRECHO
    # quadros em intervalo fixo desde o zero, como na filmagem: sem isso o borrão se perdia no último quadro, no arquivo cuja
    # imagem começa depois e no de celular com quadros variáveis. A área que vai até o fim passa dele
    fps = min(round(inf.fps) or 30, 60)
    areas = [dict(a, t1=a["t1"] + 1.0) if a.get("t1") is not None and a["t1"] >= ate - de - 0.2 else a for a in areas]
    borrar = editor_render.filtro_borrar({"borrar": areas, "inf": inf, "pasta_borrar": str(trab) if muitas else None,
                                          "fps_saida": fps}, "0")
    (trab / "filtro.txt").write_text(f"[0:v]{midia.filtro_sdr(inf)}fps={fps}:start_time=0,setpts=PTS-STARTPTS{borrar},"
                                     f"scale='min({larg},iw)':-2,format=yuv420p[v]", encoding="utf-8")
    _rodar([midia.FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{de:.3f}", "-t", f"{ate - de:.3f}", "-i",
            str(Path(caminho).resolve()), *midia.args_filtro_arquivo("filtro.txt"), "-map", "[v]", "-an", "-c:v", "libx264",
            "-preset", "veryfast", "-crf", "17", *midia.TAGS_BT709, str(destino.resolve())],
           parado=180.0, timeout=600.0 + 60.0 * (ate - de), duracao=ate - de, cwd=str(trab))
    return True


def _abrir_foto(caminho):
    """A foto em pé como o celular mostra (a virada fica anotada no arquivo)."""
    from PIL import Image, ImageOps
    with Image.open(caminho) as im:
        return ImageOps.exif_transpose(im).convert("RGBA")


def _tamanho_foto(caminho) -> tuple:
    from PIL import Image
    with Image.open(caminho) as im:
        w, h = im.size
        return (h, w) if im.getexif().get(0x0112) in (5, 6, 7, 8) else (w, h)


def _placas_da_foto(im, caminho: str, corte: dict, cfg, pasta: Path, nome: str) -> list:
    from .. import midia
    st = os.stat(caminho)
    chave = (caminho, st.st_size, st.st_mtime_ns)
    if chave not in _FOTOS:
        fundo = im.copy()
        fundo.thumbnail((1920, 1920))
        fundo = fundo.convert("RGB").crop((0, 0, _par(fundo.width), _par(fundo.height)))
        png, clipe = pasta / f"{nome}_procura.png", pasta / f"{nome}_procura.mp4"
        fundo.save(png)
        _rodar([midia.FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-framerate", "10", "-t",
                f"{FOTO_CLIPE_S}", "-i", str(png), "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p",
                str(clipe)], timeout=120.0)
        _FOTOS[chave] = [(a["x"], a["y"], a["w"], a["h"]) for a in _placas_em(str(clipe), corte, cfg, 0.0, FOTO_CLIPE_S)]
        png.unlink(missing_ok=True)
        clipe.unlink(missing_ok=True)
    return _FOTOS[chave]


def _foto_pronta(caminho: str, corte: dict, cfg, larg: int, procurar: bool, pasta: Path, nome: str) -> str:
    """O caminho da foto que vai para o FFmpeg: a própria, ou uma cópia reduzida e com as placas borradas."""
    from PIL import Image
    w, h = _tamanho_foto(caminho)
    if not procurar and w * h <= FOTO_GRANDE:
        return caminho
    im = _abrir_foto(caminho)
    areas = _placas_da_foto(im, caminho, corte, cfg, pasta, nome) if procurar else []
    if not areas and w * h <= FOTO_GRANDE:
        return caminho
    for x, y, lw, lh in areas:
        cx = (max(int(x * w), 0), max(int(y * h), 0), min(int((x + lw) * w) + 1, w), min(int((y + lh) * h) + 1, h))
        if cx[2] <= cx[0] or cx[3] <= cx[1]:
            continue
        parte = im.crop(cx)
        tinta = parte.convert("RGB").resize((4, 2), Image.BOX).resize(parte.size, Image.BICUBIC)
        tinta.putalpha(parte.getchannel("A"))
        im.paste(tinta, cx)
    if w > larg:
        im = im.resize((larg, max(round(h * larg / w), 1)), Image.LANCZOS)
    destino = pasta / f"{nome}.png"
    im.save(destino, compress_level=1)
    return str(destino)


# ------------------------------------------------------------------ desenho
def aplicar(corte: dict, atual: str, entradas: list, filtros: list, n_ent: int, ow: int, oh: int, fps: int, total: float,
            pasta: Path, info_trechos: list, caixas, rostos, avisos: list, projeto=None,
            recorte: tuple | None = None, cfg: dict | None = None) -> tuple:
    """(rótulo novo, n_ent, o que entrou). caixas(t0, t1) = [(x0, x1, y0, y1)] em px do que o .ass desenha ali;
    rostos(t0, t1) = [(cx, cy, meia_altura)] de 0 a 1. recorte = (ini, fim) do montado: só essa parte do vídeo está sendo
    montada, começando no zero ("Ver este momento"); o lugar de cada item é o mesmo do vídeo inteiro.
    cfg: a do canal (sem ela, procura placa: na dúvida, protege)."""
    itens = [e for e in corte.get("edicoes") or [] if isinstance(e, dict) and e.get("tipo") == "midia"
             and e.get("ligado") is not False and e.get("midia") != "som"]
    if not itens:
        return atual, n_ent, []
    from .. import config, editor_render, memes, midia
    from . import base, midia_item
    placas = base._borra_placas(corte, cfg)
    pasta = Path(pasta).resolve()
    info_trechos, feitos, postos = midia_item._com_pedaco(info_trechos, corte), [], []
    fora, corte["_midia_arquivos"] = corte.get("_midia_fora") or [], []      # refeito sem a imagem que o FFmpeg recusou
    if len(itens) > MAX_IMAGENS:
        avisos.append(f"{len(itens) - MAX_IMAGENS} imagens ficaram de fora: o limite é {MAX_IMAGENS} por vídeo.")
    d0, d1 = recorte or (0.0, total)
    desenhar = precisa = None
    if recorte:
        jans = [_momento(e, info_trechos, total, fps) for e in itens[:MAX_IMAGENS]]
        desenhar = {k for k, j in enumerate(jans) if j and j[0] < d1 and j[1] > d0}
        precisa = set(desenhar)                      # quem foi posto antes e divide a tela decide o lugar de quem vem depois
        for k in range(len(jans) - 1, -1, -1):
            if jans[k] and any(n > k and jans[n][0] < jans[k][1] and jans[k][0] < jans[n][1] for n in precisa):
                precisa.add(k)
    for k, e in enumerate(itens[:MAX_IMAGENS]):
        if recorte and k not in precisa:
            continue
        nome = str(e.get("nome") or "").strip() or "Um item"
        try:
            jan = _momento(e, info_trechos, total, fps)
            if not jan:
                avisos.append(f"“{nome}” ficou de fora: o momento dele foi cortado do vídeo.")
                continue
            t0, t1 = jan
            d = t1 - t0
            info = midia_item.info_midia(e, pasta, ow, oh, d, fps, avisos, projeto)
            if not info or info["tipo"] == "som" or info["caminho"] in fora:
                continue
            corte["_midia_arquivos"].append(info["caminho"])
            ficha = {"id": str(e.get("id") or f"m{k + 1}"), "tipo": "midia", "t": round(t0, 2), "dur": round(d, 2)}
            emendado = t0 < d0
            pulo = max(d0 - t0, 0.0)                 # o item começou antes do pedaço que está sendo montado
            if midia_item.tela_cheia(e):
                if recorte and k not in desenhar:
                    continue
                atual, n_ent = editor_render._pronto_imagem(atual, f"mi{k}", max(t0 - d0, 0.0), t1 - d0, info, entradas, filtros,
                                                            n_ent, ow, oh, fps, na_grade=True)
                if pulo and info["tipo"] != "imagem":
                    entradas[-2:-2] = ["-ss", f"{pulo:.3f}"]
                feitos.append(ficha)
                continue
            s = memes.sondar(Path(info["caminho"])) if not (e.get("w") and e.get("h")) else {}
            medido = dict(e, w=e.get("w") or s.get("largura") or s.get("w"), h=e.get("h") or s.get("altura") or s.get("h"))
            foto = info["tipo"] == "imagem" and Path(info["caminho"]).parent != config.EMOJIS_ANIMADOS
            if foto and e.get("origem") == "arquivo":
                medido["w"], medido["h"] = _tamanho_foto(info["caminho"])
            ocupado = list(caixas(t0, t1)) + [c for a, b, c in postos if a < t1 and t0 < b]
            pos = midia_item.lugar(medido, ow, oh, rostos(t0, t1), ocupado)
            lw = _par(float(pos["larg_pct"]) / 100 * ow)
            cx, cy = float(pos["x_pct"]) / 100 * ow, float(pos["y_pct"]) / 100 * oh
            prop = midia_item._proporcao(medido)
            postos.append((t0, t1, (cx - lw / 2, cx + lw / 2, cy - lw / prop / 2, cy + lw / prop / 2)))
            if recorte and k not in desenhar:
                continue
            t0, d = max(t0 - d0, 0.0), d - pulo
            com_borda = info["modo"] != "alfa" and e.get("borda") is not False
            borda = max(_par(BORDA * min(ow, oh)), 2) if com_borda else 0
            comeco = max(midia_item._num(e.get("comeco")), 0.0) if info["tipo"] == "video" else 0.0
            repete = not comeco
            if foto:
                info["caminho"] = _foto_pronta(info["caminho"], corte, cfg, lw, placas and _da_pessoa(e), pasta, f"foto_{k}")
            elif placas and _da_pessoa(e):
                dur = float(base._info(info["caminho"]).duracao)
                de, ate = comeco, min(comeco + pulo + d, dur)
                if recorte and comeco + pulo < dur:                      # na prévia de um momento, só o que aparece nele
                    fim = comeco + pulo + min(d, d1 - d0 - t0)
                    de, ate = (comeco + pulo, fim) if fim <= dur else (de, ate)
                copia = pasta / f"protegido_{k}.mp4"
                if ate > de and _video_sem_placa(info["caminho"], corte, cfg, de, ate, copia, 960 if recorte else 1920):
                    info["caminho"], s = str(copia), {"duracao": ate - de}
                    pulo, comeco = (0.0 if de > comeco else pulo), 0.0
            # gravação de celular em HDR: a mesma cor com ou sem a cópia protegida (que já sai convertida)
            sdr = midia.filtro_sdr(base._info(info["caminho"])) if _da_pessoa(e) and info["tipo"] == "video" else ""
            if info["caminho"] in fora:
                continue
            corte["_midia_arquivos"].append(info["caminho"])
            if foto:
                entradas += ["-threads", "1", "-loop", "1", "-framerate", str(fps), "-t", f"{d:.3f}", "-i", info["caminho"]]
            else:
                if pulo and repete:
                    pulo %= max(midia_item._num((s or memes.sondar(Path(info["caminho"]))).get("duracao")), 0.1)
                comeco += pulo
                entradas += (["-ss", f"{comeco:.3f}"] if comeco else []) + (["-stream_loop", "-1"] if repete else [])
                entradas += ["-t", f"{d:.3f}", "-i", info["caminho"]]
            moldura = f",pad=iw+{2 * borda}:ih+{2 * borda}:{borda}:{borda}:color=white" if borda else ""
            entra, sai = min(ENTRADA_S, d / 3), min(SAIDA_S, d / 3)
            filtros.append(f"[{n_ent}:v]{sdr}fps={fps},scale={max(lw - 2 * borda, 2)}:-2:flags=lanczos,setsar=1{moldura},format=rgba,"
                           + ("" if emendado else f"fade=t=in:st=0:d={entra:.3f}:alpha=1,") + f"fade=t=out:st={max(d - sai, 0):.3f}:d={sai:.3f}:alpha=1,"
                           f"settb=1/{fps},setpts=N+{round(t0 * fps)}[mi{k}]")
            filtros.append(f"{atual}[mi{k}]overlay={cx:.0f}-w/2:{cy:.0f}-h/2:eof_action=pass[mo{k}]")
            atual, n_ent = f"[mo{k}]", n_ent + 1
            feitos.append(dict(ficha, **pos))
        except Exception as ex:  # noqa: BLE001  (uma imagem com problema não derruba o vídeo)
            avisos.append(f"“{nome}” ficou de fora ({str(ex)[-120:]}).")
    return atual, n_ent, feitos
