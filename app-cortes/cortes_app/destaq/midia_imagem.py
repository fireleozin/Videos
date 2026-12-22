"""A imagem dos itens "midia" do projeto (meme, emoji, efeito pronto, animação, foto da pessoa), por baixo da legenda.

Quem sabe do acervo é o destaq/midia_item.py (arquivo, lugar na tela e momento); aqui é só o desenho no FFmpeg. O som dos
mesmos itens entra por midia_item.por_som. Item que não dá para usar sai com aviso; o vídeo sai do mesmo jeito.
"""
from __future__ import annotations

from pathlib import Path

ENTRADA_S, SAIDA_S = 0.12, 0.15
BORDA = 6 / 1080                      # da largura do lado menor
MAX_IMAGENS = 80                      # cada uma é uma entrada do FFmpeg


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


def aplicar(corte: dict, atual: str, entradas: list, filtros: list, n_ent: int, ow: int, oh: int, fps: int, total: float,
            pasta: Path, info_trechos: list, caixas, rostos, avisos: list, projeto=None) -> tuple:
    """(rótulo novo, n_ent, o que entrou). caixas(t0, t1) = [(x0, x1, y0, y1)] em px do que o .ass desenha ali;
    rostos(t0, t1) = [(cx, cy, meia_altura)] de 0 a 1."""
    itens = [e for e in corte.get("edicoes") or [] if isinstance(e, dict) and e.get("tipo") == "midia"
             and e.get("ligado") is not False and e.get("midia") != "som"]
    if not itens:
        return atual, n_ent, []
    from .. import config, editor_render, memes
    from . import midia_item
    info_trechos, feitos, postos = midia_item._com_pedaco(info_trechos, corte), [], []
    fora, corte["_midia_arquivos"] = corte.get("_midia_fora") or [], []      # refeito sem a imagem que o FFmpeg recusou
    if len(itens) > MAX_IMAGENS:
        avisos.append(f"{len(itens) - MAX_IMAGENS} imagens ficaram de fora: o limite é {MAX_IMAGENS} por vídeo.")
    for k, e in enumerate(itens[:MAX_IMAGENS]):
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
            if midia_item.tela_cheia(e):
                atual, n_ent = editor_render._pronto_imagem(atual, f"mi{k}", t0, t1, info, entradas, filtros, n_ent, ow, oh, fps)
                feitos.append(ficha)
                continue
            s = memes.sondar(Path(info["caminho"])) if not (e.get("w") and e.get("h")) else {}
            medido = dict(e, w=e.get("w") or s.get("largura") or s.get("w"), h=e.get("h") or s.get("altura") or s.get("h"))
            ocupado = list(caixas(t0, t1)) + [c for a, b, c in postos if a < t1 and t0 < b]
            pos = midia_item.lugar(medido, ow, oh, rostos(t0, t1), ocupado)
            lw = _par(float(pos["larg_pct"]) / 100 * ow)
            cx, cy = float(pos["x_pct"]) / 100 * ow, float(pos["y_pct"]) / 100 * oh
            prop = midia_item._proporcao(medido)
            postos.append((t0, t1, (cx - lw / 2, cx + lw / 2, cy - lw / prop / 2, cy + lw / prop / 2)))
            com_borda = info["modo"] != "alfa" and e.get("borda") is not False
            borda = max(_par(BORDA * min(ow, oh)), 2) if com_borda else 0
            comeco = max(midia_item._num(e.get("comeco")), 0.0) if info["tipo"] == "video" else 0.0
            animado = Path(info["caminho"]).parent == config.EMOJIS_ANIMADOS
            if info["tipo"] == "imagem" and not animado:
                entradas += ["-loop", "1", "-framerate", str(fps), "-t", f"{d:.3f}", "-i", info["caminho"]]
            else:
                entradas += (["-ss", f"{comeco:.3f}"] if comeco else ["-stream_loop", "-1"]) + ["-t", f"{d:.3f}", "-i",
                                                                                                info["caminho"]]
            moldura = f",pad=iw+{2 * borda}:ih+{2 * borda}:{borda}:{borda}:color=white" if borda else ""
            entra, sai = min(ENTRADA_S, d / 3), min(SAIDA_S, d / 3)
            filtros.append(f"[{n_ent}:v]fps={fps},scale={max(lw - 2 * borda, 2)}:-2:flags=lanczos,setsar=1{moldura},format=rgba,"
                           f"fade=t=in:st=0:d={entra:.3f}:alpha=1,fade=t=out:st={max(d - sai, 0):.3f}:d={sai:.3f}:alpha=1,"
                           f"setpts=PTS-STARTPTS+{t0:.4f}/TB[mi{k}]")
            filtros.append(f"{atual}[mi{k}]overlay={cx:.0f}-w/2:{cy:.0f}-h/2:eof_action=pass[mo{k}]")
            atual, n_ent = f"[mo{k}]", n_ent + 1
            feitos.append(dict(ficha, **pos))
        except Exception as ex:  # noqa: BLE001  (uma imagem com problema não derruba o vídeo)
            avisos.append(f"“{nome}” ficou de fora ({str(ex)[-120:]}).")
    return atual, n_ent, feitos
