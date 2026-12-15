"""H4: momentos marcados na hora da gravação.

1. Botão HiLight da GoPro: a HERO5/6 grava as marcas no átomo `moov/udta/HMMT` (contagem + milissegundos, uint32
   big-endian); a HERO7/8/9+ grava no `moov/udta/GPMF` (KLV do GPMF, chave `HLMT` com `MANL` em ms). Lemos os dois.
   A leitura anda pelos átomos com seek (nunca carrega o vídeo na memória), aceita tamanhos de 64 bits e para em
   qualquer coisa estranha (arquivo cortado, átomo com tamanho absurdo) sem derrubar o lote.
2. "Marca essa!" falado (transcrição): "marca essa", "marca esse", "marca isso", "marca aí", "marca aqui".

A seleção sem IA dá um bônus pequeno ao trecho com marca (`bonus`). Capítulos da GoPro (GH01…, GH02…) são juntados
num arquivo só: `mapear` soma a duração dos capítulos anteriores às marcas de cada capítulo.
"""
import re
import struct
from pathlib import Path

MAX_MARCAS = 200
BONUS_HILIGHT = 5.0
BONUS_FALADO = 4.0
BONUS_MAX = 7.0


# ---------------------------------------------------------------- MP4 (átomos)
def _atomos(f, ini: int, fim: int):
    """(tipo, inicio_dos_dados, fim) de cada átomo entre ini e fim."""
    pos = ini
    while pos + 8 <= fim:
        f.seek(pos)
        cab = f.read(8)
        if len(cab) < 8:
            return
        tam, tipo = struct.unpack(">I4s", cab)
        dados = pos + 8
        if tam == 1:
            ext = f.read(8)
            if len(ext) < 8:
                return
            tam = struct.unpack(">Q", ext)[0]
            dados = pos + 16
        elif tam == 0:
            tam = fim - pos
        if tam < (dados - pos) or pos + tam > fim:
            return                                   # tamanho inválido: para aqui (arquivo cortado/estragado)
        yield tipo.decode("latin-1"), dados, pos + tam
        pos += tam


def _achar(f, ini: int, fim: int, caminho: list):
    if not caminho:
        return ini, fim
    for tipo, a, b in _atomos(f, ini, fim):
        if tipo == caminho[0]:
            r = _achar(f, a, b, caminho[1:])
            if r:
                return r
    return None


def _hmmt(dados: bytes) -> list:
    if len(dados) < 4:
        return []
    n = struct.unpack(">I", dados[:4])[0]
    if n == 0 or n > MAX_MARCAS or len(dados) < 4 + 4 * n:
        return []
    return [x / 1000.0 for x in struct.unpack(f">{n}I", dados[4:4 + 4 * n])]


_TAM_TIPO = {"b": 1, "B": 1, "c": 1, "s": 2, "S": 2, "l": 4, "L": 4, "f": 4, "d": 8, "j": 8, "J": 8, "q": 4, "Q": 8,
             "U": 16, "F": 4, "G": 16}


def _klv(dados: bytes, prof: int = 0):
    """(chave, tipo, tam_amostra, repeticoes, payload) do GPMF."""
    pos = 0
    while pos + 8 <= len(dados) and prof < 8:
        chave = dados[pos:pos + 4]
        tipo = chr(dados[pos + 4]) if dados[pos + 4] else "\0"
        tam = dados[pos + 5]
        rep = struct.unpack(">H", dados[pos + 6:pos + 8])[0]
        n = tam * rep
        pad = (n + 3) & ~3
        carga = dados[pos + 8:pos + 8 + n]
        if len(carga) < n:
            return
        try:
            k = chave.decode("ascii")
        except UnicodeDecodeError:
            return
        yield k, tipo, tam, rep, carga
        pos += 8 + pad


def _gpmf(dados: bytes, prof: int = 0, dentro_hl: bool = False) -> list:
    out = []
    for k, tipo, tam, rep, carga in _klv(dados, prof):
        if tipo == "\0":                                    # aninhado
            out += _gpmf(carga, prof + 1, dentro_hl or k == "HLMT")
        elif k in ("MANL", "HLMT") or (dentro_hl and k == "MANL"):
            if tipo in ("L", "l") and tam == 4:
                out += [x / 1000.0 for x in struct.unpack(f">{rep}{'I' if tipo == 'L' else 'i'}", carga[:4 * rep])]
    return out


def hilights(caminho: str) -> list:
    """Marcas HiLight (s) do arquivo MP4 da GoPro, em ordem, sem repetir. [] se não houver ou não der para ler."""
    try:
        p = Path(caminho)
        tam = p.stat().st_size
        with open(p, "rb") as f:
            moov = _achar(f, 0, tam, ["moov"])
            if not moov:
                return []
            udta = _achar(f, moov[0], moov[1], ["udta"])
            if not udta:
                return []
            marcas = []
            for tipo, a, b in _atomos(f, udta[0], udta[1]):
                if b - a > 4_000_000:
                    continue
                if tipo == "HMMT":
                    f.seek(a)
                    marcas += _hmmt(f.read(b - a))
                elif tipo == "GPMF":
                    f.seek(a)
                    marcas += _gpmf(f.read(b - a))
    except (OSError, struct.error, ValueError, RecursionError):
        return []
    return sorted({round(m, 2) for m in marcas if 0 <= m < 24 * 3600})[:MAX_MARCAS]


def mapear(antes: list, depois: list, duracao=None) -> dict:
    """Marcas de cada arquivo FINAL (depois de juntar os capítulos da GoPro). `antes` = caminhos originais,
    `depois` = a lista devolvida por gopro.juntar_capitulos. `duracao(caminho)` = duração em s (padrão: ffprobe)."""
    from . import gopro
    if duracao is None:
        from . import midia
        duracao = lambda c: midia.info(c).duracao   # noqa: E731
    out: dict = {}
    grupos: dict = {}
    for c in antes:
        k = gopro._chave(Path(c).name)
        if k:
            grupos.setdefault(k[0], []).append((k[1], c))
        else:
            m = hilights(c) if Path(c).suffix.lower() == ".mp4" else []
            if m:
                out[c] = m
    for nome, caps in grupos.items():
        caps.sort()
        final = next((d for d in depois if Path(d).name == f"gopro_{nome}_completo.mp4"), None)
        if len(caps) == 1 or final is None:
            for _, c in caps:
                m = hilights(c)
                if m:
                    out[c] = m
            continue
        desloc, todas = 0.0, []
        for _, c in caps:
            todas += [desloc + t for t in hilights(c)]
            try:
                desloc += float(duracao(c) or 0)
            except Exception:  # noqa: BLE001
                break
        if todas:
            out[final] = [round(t, 2) for t in todas]
    return out


# ---------------------------------------------------------------- "marca essa" falado
_SEM = str.maketrans("áàâãéêíóôõúç", "aaaaeeiooouc")
_DEPOIS = {"essa", "esse", "isso", "ai", "aqui", "esta", "isto"}


def falados(palavras: list) -> list:
    """Tempos (s) em que a pessoa disse "marca essa/esse/isso/aí/aqui"."""
    out = []
    pal = [(float(w[0]), re.sub(r"[^a-z]", "", str(w[2]).lower().translate(_SEM))) for w in palavras or []
           if len(w) >= 3]
    for i in range(len(pal) - 1):
        if pal[i][1] in ("marca", "marque") and pal[i + 1][1] in _DEPOIS:
            if not out or pal[i][0] - out[-1] > 5:
                out.append(round(pal[i][0], 2))
    return out


def do_video(v: dict) -> dict:
    """{"hilight": [s], "falado": [s]} de um vídeo do lote (dict da análise)."""
    tr = v.get("transcricao") or {}
    return {"hilight": [float(x) for x in v.get("hilights") or []], "falado": falados(tr.get("palavras") or [])}


def bonus(v: dict, a: float, b: float) -> tuple:
    """(pontos, etiqueta|None) para o trecho [a, b] do vídeo v. A marca da GoPro costuma vir uns segundos DEPOIS
    do momento (a pessoa reage e aperta): vale de a-2 até b+8. A falada vale de a-5 até b+5."""
    m = v.get("_marcas")
    if m is None:
        m = v["_marcas"] = do_video(v)
    pts, rot = 0.0, None
    if any(a - 2 <= t <= b + 8 for t in m["hilight"]):
        pts += BONUS_HILIGHT
        rot = "Marcado na GoPro (HiLight)"
    if any(a - 5 <= t <= b + 5 for t in m["falado"]):
        pts += BONUS_FALADO
        rot = rot or "Marcado na fala (\"marca essa\")"
    return min(pts, BONUS_MAX), rot
