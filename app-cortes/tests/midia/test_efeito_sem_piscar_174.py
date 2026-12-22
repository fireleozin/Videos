"""1.7.4 (crítico visual, bloqueia): efeito do editor não pode piscar um quadro PRETO quando começa.

O `tpad` que atrasa o pedaço do efeito (ver editor_render._ramo) conta em quadros inteiros; o vídeo que sai do `concat`
(cenas emendadas, ou os blocos .mkv da edição longa) tem tempos quebrados, fora da grade de quadros. Sem pôr o vídeo na
grade antes dos efeitos, o último quadro preto do tpad ainda valia quando o efeito ligava. Em 60 fps piscavam 5 de 7.
"""
import subprocess

import numpy as np
import pytest

from conftest import FFMPEG
from cortes_app import editor_render, midia

L, A = 192, 108
# (tipo, início, duração): os tempos quebrados do vídeo de verdade ("4,31 s"), nunca em cima de um quadro
EFEITOS = (("zoom", 1.31, 0.8), ("tremor", 2.73, 0.6), ("congelar", 4.01, 1.0), ("zoom", 5.51, 0.8),
           ("zoom", 6.84, 0.8), ("tremor", 8.26, 0.6), ("zoom", 9.59, 0.8), ("congelar", 10.97, 0.7))
CENAS = (1.733, 2.417, 1.289, 2.951, 1.127, 2.683)      # s: nenhuma cabe num número inteiro de quadros


def _fontes(pasta, fps):
    """Uma fonte com som (o concat usa a duração do som, que não fecha em quadros)."""
    arq = pasta / f"fonte{fps}.mp4"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s={L}x{A}:r={fps}:d=4", "-f", "lavfi",
                    "-i", "sine=f=220:r=48000:d=4", "-vf", "eq=brightness=0.15", "-c:v", "libx264", "-preset", "ultrafast",
                    "-crf", "12", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(arq)], check=True, timeout=120)
    return arq


def _cenas(arq, fps):
    """O começo do grafo do render: cada cena na grade dela e tudo no concat -> [cv]."""
    ent, fil = [], []
    for k, d in enumerate(CENAS):
        ent += ["-ss", "0.217", "-t", f"{d:.3f}", "-i", str(arq)]
        fil += [f"[{k}:v]fps={fps},setpts=PTS-STARTPTS,setsar=1,format=yuv420p[v{k}]",
                f"[{k}:a]aresample=48000,asetpts=PTS-STARTPTS[a{k}]"]
    fil.append("".join(f"[v{k}][a{k}]" for k in range(len(CENAS))) + f"concat=n={len(CENAS)}:v=1:a=1[cv][ca]")
    return ent, fil


def _blocos(arq, fps, pasta):
    """Edição longa: as cenas viram dois blocos .mkv (tempos em milésimos) e o grafo final emenda os blocos."""
    destinos = []
    for b, cenas in enumerate((CENAS[:3], CENAS[3:])):
        ent, rot, fil = [], [], []
        for k, d in enumerate(cenas):
            ent += ["-ss", "0.217", "-t", f"{d:.3f}", "-i", str(arq)]
            fil += [f"[{k}:v]fps={fps},setpts=PTS-STARTPTS,setsar=1,format=yuv420p[v{k}]", f"[{k}:a]anull[a{k}]"]
            rot.append(f"[v{k}][a{k}]")
        fil.append("".join(rot) + f"concat=n={len(cenas)}:v=1:a=1[cv][ca]")
        destinos.append(pasta / f"bloco{fps}_{b}.mkv")
        subprocess.run([FFMPEG, "-v", "error", "-y", *ent, "-filter_complex", ";".join(fil), "-map", "[cv]", "-map", "[ca]",
                        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "14", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le",
                        str(destinos[-1])], check=True, timeout=180)
    return ([x for d in destinos for x in ("-i", str(d))], ["[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1[cv][ca]"])


@pytest.mark.parametrize("fps", [30, 60])
@pytest.mark.parametrize("montagem", ["cenas", "blocos"])
def test_nenhum_quadro_preto_no_comeco_do_efeito(tmp_path, monkeypatch, fps, montagem):
    arq = _fontes(tmp_path, fps)
    ent, fil = _cenas(arq, fps) if montagem == "cenas" else _blocos(arq, fps, tmp_path)
    total = sum(CENAS)
    trechos = [{"video": "V1", "offset": 0.0, "d": total, "orig_a": 0.0, "ints": [(0.0, total)], "oi": 0}]
    eds = [{"id": f"e{k}", "tipo": tp, "video": "V1", "inicio": t0, "fim": round(t0 + d, 3), "intensidade": "media"}
           for k, (tp, t0, d) in enumerate(EFEITOS)]
    # efeito pronto de tela cheia (mistura "screen", o outro lugar com tpad): uma imagem preta não muda o vídeo
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"color=black:s={L}x{A}", "-frames:v", "1",
                    str(tmp_path / "luz.png")], check=True, timeout=60)
    monkeypatch.setattr(editor_render, "_info_pronto", lambda *a, **k: {"tipo": "imagem", "modo": "screen",
                                                                        "caminho": str(tmp_path / "luz.png")})
    eds.append({"id": "p", "tipo": "pronto", "video": "V1", "inicio": 3.37, "fim": 3.93, "efeito": "luz"})
    corte = {"edicoes": eds}
    fim, _ = editor_render.filtros_antes_legenda(corte, trechos, "[cv]", ent, fil, ent.count("-i"), L, A, fps, total,
                                                 tmp_path)
    assert len(corte["_edicoes_aplicadas"]) == len(EFEITOS) + 1
    (tmp_path / "g.txt").write_text(";\n".join(fil + [f"{fim}format=gray[v]"]), encoding="utf-8")
    r = subprocess.run([FFMPEG, "-v", "error", *ent, *midia.args_filtro_arquivo("g.txt"), "-map", "[v]", "-r", str(fps),
                        "-f", "rawvideo", "-", "-map", "[ca]", "-f", "null", "-"], cwd=str(tmp_path), capture_output=True,
                       timeout=300)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-800:]
    media = np.frombuffer(r.stdout, np.uint8).reshape(-1, A, L).astype(np.float32).mean(axis=(1, 2))
    assert abs(len(media) - total * fps) <= 3                    # a duração não muda
    pretos = [(k, round(k / fps, 3)) for k in range(len(media)) if media[k] < 0.35 * np.median(media)]
    assert not pretos, f"quadros pretos em {pretos}"
