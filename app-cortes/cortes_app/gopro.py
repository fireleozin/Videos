"""Junta os arquivos que a GoPro divide automaticamente (capítulos) em um vídeo só."""
import re
from collections import defaultdict
from pathlib import Path

from . import midia

# HERO5+: GH010123.MP4 (H.264) / GX010123.MP4 (H.265): 2 dígitos = capítulo, 4 dígitos = número do vídeo.
# Modelos antigos: GOPR0123.MP4 (1º capítulo), GP010123.MP4, GP020123.MP4...
_NOVO = re.compile(r"^(G[HX])(\d{2})(\d{4})\.mp4$", re.I)
_ANTIGO = re.compile(r"^(GOPR|GP)(\d{2})?(\d{4})\.mp4$", re.I)


def _chave(nome: str):
    m = _NOVO.match(nome)
    if m:
        return f"{m.group(1).upper()}{m.group(3)}", int(m.group(2))
    m = _ANTIGO.match(nome)
    if m:
        cap = 0 if m.group(1).upper() == "GOPR" else int(m.group(2) or 0)
        return f"GOPR{m.group(3)}", cap
    return None


def juntar_capitulos(caminhos: list, destino: Path, log=print) -> list:
    """Retorna a lista com os capítulos de cada gravação substituídos por um arquivo único.

    A ordem de entrada é mantida (é a ordem escolhida no Estúdio): cada gravação juntada entra na posição
    do seu primeiro capítulo (o de menor número); os outros capítulos dela saem da lista."""
    grupos = defaultdict(list)
    for pos, c in enumerate(caminhos):
        k = _chave(Path(c).name)
        if k:
            grupos[k[0]].append((k[1], pos, c))
    # posição na lista -> o que entra ali (None = capítulo que já entrou junto com a gravação)
    no_lugar = {pos: c for pos, c in enumerate(caminhos)}
    for nome, caps in grupos.items():
        caps.sort()
        if len(caps) == 1:
            continue
        for _, pos, _c in caps[1:]:
            no_lugar[pos] = None
        saida = destino / f"gopro_{nome}_completo.mp4"
        if not saida.exists():
            lista = destino / f"gopro_{nome}_lista.txt"
            esc = lambda c: Path(c).resolve().as_posix().replace("'", "'\\''")   # noqa: E731
            lista.write_text("".join(f"file '{esc(c)}'\n" for _, _, c in caps), encoding="utf-8")
            # só vídeo e áudio (a GoPro grava também trilhas de telemetria que atrapalham a junção)
            parcial = saida.with_name(saida.stem + ".parcial.mp4")   # só vira o nome final se terminar inteiro
            midia.rodar([midia.FFMPEG, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lista),
                         "-map", "0:v:0", "-map", "0:a:0?", "-c", "copy", "-movflags", "+faststart", str(parcial)])
            parcial.replace(saida)
            log(f"GoPro {nome}: {len(caps)} partes juntadas em {saida.name}")
        no_lugar[caps[0][1]] = str(saida)
    return [c for _, c in sorted(no_lugar.items()) if c is not None]
