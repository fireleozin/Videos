"""Ensaio seco: roda o render inteiro e só não executa o FFmpeg de montagem. Guarda o que ele decidiu (grafo, .ass e
argumentos), em texto que não muda de um PC para outro.

Serve para provar que corte automático, Edição completa e versão curta saem IDÊNTICOS sem os campos do Destaq Cut: o
retrato (tests/dados/destaq/igualdade.json.gz) foi tirado do commit 82f0b42, antes de mexer no motor. Para tirar outro,
de propósito:  python3 tests/ensaio_seco.py <pasta app-cortes de referência> <saida.json.gz>
Com "narracao" no fim do comando, tira o retrato da narração (narracao.renderizar), que fica em igualdade_narracao.json.gz."""
import copy
import gzip
import importlib
import json
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

FALAS = [(0.5, "hoje"), (1.0, "eu"), (1.3, "ganhei"), (1.8, "trezentos"), (2.4, "reais"), (3.0, "caraca"), (3.8, "mano"),
         (4.4, "né"), (9.0, "rodei"), (9.5, "duzentos"), (10.0, "quilômetros"), (10.8, "no"), (11.0, "total"),
         (12.0, "é"), (12.4, "isso"), (13.0, "aí.")]
PALAVRAS = [[t, round(min(t + 0.45, FALAS[i + 1][0] if i + 1 < len(FALAS) else t + 0.45), 2), w, 0.9]
            for i, (t, w) in enumerate(FALAS)]
SEM_NUMERO = [[a, b, {"trezentos": "muito", "duzentos": "bastante"}.get(w, w), p] for a, b, w, p in PALAVRAS]


def clipe(destino: Path, em_pe: bool = False) -> Path:
    """20 s com fala de mentira (tom), 2 s de preto calado e 1 s de preto com fala."""
    if not destino.exists():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        f"testsrc2=s={'180x320' if em_pe else '320x180'}:r=30:d=20", "-f", "lavfi", "-i",
                        "aevalsrc='0.3*sin(2*PI*300*t)*(between(t,0.5,5)+between(t,9,13.5))+0.002*sin(2*PI*90*t)':s=48000:d=20",
                        "-vf", "drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill:enable='between(t,6,8)+between(t,12,13)'",
                        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(destino)], check=True)
    return destino


def _t(a, b, v="V1", **k):
    return {"video": v, "inicio": a, "fim": b, **k}


def planos() -> dict:
    ed = {"id": "E1", "titulos": ["a"], "titulo": "a", "titulo_gancho": "", "formato": "horizontal", "tirar_pausas": False,
          "legendas": True}
    ct = {"id": "C1", "titulo": "a", "titulo_gancho": "Ganhei quanto?", "formato": "vertical", "legendas": True}
    dois = [_t(0, 5.5, capitulo="Um"), _t(5.5, 14, capitulo="Dois"), _t(0, 9.8, "V2", capitulo="Três")]
    efeitos = [{"id": "a", "tipo": "zoom", "video": "V1", "inicio": 9.2, "fim": 10.2},
               {"id": "b", "tipo": "tremor", "video": "V1", "inicio": 11, "fim": 11.5},
               {"id": "c", "tipo": "congelar", "video": "V1", "inicio": 2, "fim": 3},
               {"id": "d", "tipo": "transicao", "video": "V1", "trecho": 1, "inicio": 9, "estilo": "flash"}]
    tempo = [{"id": "e", "tipo": "velocidade", "video": "V1", "inicio": 9, "fim": 11, "velocidade": 2},
             {"id": "f", "tipo": "replay", "video": "V1", "inicio": 11, "fim": 12.5}]
    return {
        "edicao": dict(ed, trechos=[_t(0, 20)]),
        "edicao_pausas": dict(ed, trechos=[_t(0, 20)], tirar_pausas=True),
        "edicao_capitulos": dict(ed, trechos=dois),
        "edicao_em_pe": dict(ed, trechos=[_t(0, 14, "V2")], formato="vertical"),
        "edicao_efeitos": dict(ed, trechos=[_t(0, 5), _t(9, 14)], edicoes=efeitos),
        "edicao_tempo": dict(ed, trechos=[_t(0, 5), _t(9, 14)], edicoes=tempo),
        "edicao_v2_ocultar": dict(ed, trechos=[_t(0, 14)], _plano_versao=2, ocultar=[
            {"video": "V1", "inicio": 2.9, "fim": 3.5, "motivo": "palavrao", "acao": "bipar"}], legenda_trocas=[
            {"video": "V1", "inicio": 9.0, "fim": 9.5, "texto": "andei"}]),
        "corte": dict(ct, trechos=[_t(0, 5), _t(9, 14)]),
        "corte_sem_pausas": dict(ct, trechos=[_t(0, 14)], tirar_pausas=False, modo="cinema"),
        "corte_em_pe_efeitos": dict(ct, trechos=[_t(0, 5, "V2"), _t(9, 14, "V2")],
                                    edicoes=[dict(e, video="V2") for e in efeitos[:3] + tempo]),
        "curta": dict(ct, trechos=[_t(9, 13.4)], _render_curto=True, titulo_gancho=""),
    }


def _limpar(txt: str, pastas) -> str:
    for p in sorted({str(x) for p in pastas for x in (p, Path(p).resolve())}, key=len, reverse=True):
        txt = txt.replace(p, "<P>")
    return re.sub(r"<P>[^\s'\",]*/", "<P>/", txt)


def ensaio(modulos, corte: dict, videos: dict, palavras: list, pasta: Path, cfg_extra: dict | None = None, previa=False) -> dict:
    """modulos = (config, midia, renderizar, editor_render) da versão do app a ensaiar."""
    config, midia, r, er = modulos
    corte, feito = copy.deepcopy(corte), {}
    trab = pasta / "trab"
    shutil.rmtree(trab, ignore_errors=True)
    original = {(r, "_executar"): r._executar, (r, "_ajustar_loudness"): r._ajustar_loudness, (midia, "rodar"): midia.rodar,
                (midia, "escolher_encoder"): midia.escolher_encoder, (midia, "deep_filter"): midia.deep_filter}
    primeiro = next(iter(videos.values()))

    def executar(args, cwd, enc, *a, **k):
        shutil.copyfile(primeiro, args[-1])
        feito.setdefault("args", []).append([str(x) for x in args[1:]])
        return {"encoder": enc}

    def rodar(args, *a, **k):
        if any("filtro_editor.txt" in str(x) for x in args):
            shutil.copyfile(primeiro, args[-1])
            feito.setdefault("args", []).append([str(x) for x in args[1:]])
            return None
        return original[(midia, "rodar")](args, *a, **k)
    r._executar, r._ajustar_loudness, midia.rodar = executar, lambda *a, **k: {}, rodar
    midia.escolher_encoder, midia.deep_filter = lambda *a, **k: "libx264", lambda *a, **k: None
    try:
        cfg = config.carregar()
        cfg.update({"canal": "x", "canal_atual": "x", "bipe_palavrao": True, "desfocar_placas": False}, **(cfg_extra or {}))
        trs = {v: {"palavras": palavras, "segmentos": []} for v in videos}
        feito["dur"] = r.renderizar_corte(corte, {v: str(p) for v, p in videos.items()}, trs, cfg, trab, pasta / "saida.mp4",
                                          previa=previa)
    finally:
        for (mod, nome), fn in original.items():
            setattr(mod, nome, fn)
    pastas = [pasta, config.BASE, config.DADOS, *(Path(p).parent for p in videos.values())]
    for nome in ("filtro.txt", "legendas.ass", "filtro_editor.txt"):
        if (trab / nome).exists():
            feito[nome] = _limpar((trab / nome).read_text(encoding="utf-8"), pastas)
    # a opção que lê o filtro de um arquivo muda com a versão do FFmpeg
    feito["args"] = [[_limpar(x, pastas) for x in a if x not in ("-/filter_complex", "-filter_complex_script")]
                     for a in feito.get("args", [])]
    feito["inicios"], feito["efeitos"] = corte.get("inicios_trechos"), json.loads(json.dumps(corte.get("efeitos_usados")))
    feito["_corte"] = corte
    return feito


def todos(modulos, pasta: Path) -> dict:
    videos = {"V1": clipe(pasta / "deitado.mp4"), "V2": clipe(pasta / "empe.mp4", em_pe=True)}
    out = {}
    for nome, corte in planos().items():
        usa = {t["video"] for t in corte["trechos"]}
        res = ensaio(modulos, corte, {v: videos[v] for v in sorted(usa)}, SEM_NUMERO, pasta, previa=nome == "edicao")
        res.pop("_corte")
        out[nome] = json.loads(json.dumps(res))
    return out


# ---------------------------------------------------------------- narração
def ditas(ini: float, texto: str, passo: float = 0.42) -> list:
    return [[round(ini + k * passo, 2), round(ini + k * passo + 0.36, 2), w, 0.9] for k, w in enumerate(texto.split())]


# dinheiro, hora, número por extenso, palavrões colados e pausas de mais de 3 s (a narração encurta para ~1 s).
# Fica de fora, de propósito, o número já em algarismo dito por mais de 0,6 s: a legenda dele mudou, e
# test_destaq_igualdade_narracao.py mostra o antes e o depois
NARRADAS = (ditas(0.8, "acordei às onze e meia e rodei duzentos quilômetros.")
            + ditas(10.0, "ganhei mil e oitenta reais em três corridas, caralho porra, cem por cento.")
            + ditas(19.5, "fui dormir às dez da noite com 50 reais"))
NA_CAMERA = {"V1": ditas(1.0, "caraca mano faturei trezentos e cinquenta reais hoje") + ditas(12.0, "são 86 km e vinte e dois, beleza"),
             "V2": ditas(3.0, "porra caralho já são onze e meia e fiz três corridas")}
PLACA = {"inicio": 2.0, "fim": 6.0, "x": 0.4, "y": 0.6, "w": 0.12, "h": 0.06, "nota": 0.9, "trilha": 1, "fonte": "ia"}


def planos_narracao() -> dict:
    """nome: (tipo do vídeo, campos do item, configuração, argumentos do render)"""
    troca = [{"video": "V1", "inicio": 1.0, "fim": 1.78, "texto": "caramba galera"}]
    curta = {"removidos": [{"ini": 6.0, "fim": 9.0}, {"ini": 14.0, "fim": 15.5, "devolvido": True}]}
    return {
        "narracao": ("montado", {"formato": "horizontal"}, {}, {}),
        "narracao_algarismo": ("montado", {"formato": "vertical"}, {"hora_algarismo": True}, {}),
        "narracao_fala_camera": ("hibrido", {"formato": "vertical", "legenda_trocas": troca}, {}, {}),
        "narracao_curta": ("hibrido", {"formato": "horizontal", "versao_curta": curta}, {"hora_algarismo": True}, {"curta": True}),
        "narracao_segura": ("bruto", {"formato": "vertical"}, {"render_seguro": True, "musica_edicao": True}, {}),
    }


def ensaio_narracao(tipo: str, item: dict, videos: dict, pasta: Path, cfg_extra: dict | None = None, narradas=None,
                    na_camera=None, **render) -> dict:
    """Do preparo do lote ao fim do narracao.renderizar, com a transcrição, as cenas, as placas, a música e as medições de
    mentira (iguais dos dois lados). Só a montagem do FFmpeg não roda: guarda os comandos, os grafos e as legendas."""
    config, midia, narracao, renderizar, cenas, placas, efeitos, ritmo, transcrever = (
        importlib.import_module(f"cortes_app.{m}") for m in
        ("config", "midia", "narracao", "renderizar", "cenas", "placas", "efeitos", "ritmo", "transcrever"))
    trab, feito = pasta / "trab", {"comandos": [], "bipes": []}
    voz = pasta / "narracao.wav"
    with wave.open(str(voz), "wb") as w:
        w.setparams((1, 2, 8000, 0, "NONE", ""))
        w.writeframes(bytes(2 * 8000 * 26))
    por_nome = {str(p): v for v, p in videos.items()}
    rodar_, bipes_ = midia.rodar, narracao.bipes_na_saida

    def rodar(args, *a, **k):
        if str(k.get("cwd") or "") != str(trab):
            return rodar_(args, *a, **k)
        (trab / args[-1]).write_bytes(b"x")
        feito["comandos"].append({"args": [str(x) for x in args[1:]], **{c: k.get(c) for c in ("timeout", "parado", "duracao")}})

    def bipes(*a):
        feito["bipes"] = bipes_(*a)
        return feito["bipes"]
    trocas = [
        (config, "LOTES", pasta / "lotes"), (midia, "rodar", rodar), (narracao, "bipes_na_saida", bipes),
        (midia, "escolher_encoder", lambda *a, **k: "h264_nvenc"),
        (transcrever, "em_cache", lambda cam, cfg: {"palavras": (na_camera or NA_CAMERA)[por_nome[str(cam)]], "segmentos": []}),
        (narracao, "narracao_em_cache", lambda *a: {"palavras": narradas or NARRADAS, "segmentos": [], "duracao": 26.0}),
        (narracao, "_rostos_em_cache", lambda cam: [(8.0, 1)]),
        (cenas, "amostras", lambda cam: {}), (cenas, "bons_intervalos", lambda am, a, b: [(a, 6.0), (8.0, b)]),
        (placas, "placas_do_trecho", lambda cam, *a, **k: [PLACA] if por_nome[str(cam)] == "V1" else []),
        (efeitos, "escolher_musica", lambda *a: str(voz)), (efeitos, "loudness", lambda *a: -20.0),
        (ritmo, "analisar", lambda *a: {"bpm": None, "batidas": []}),
        (renderizar, "_medir_loudness", lambda *a, **k: (-14.0, -1.5, None))]
    antes = [(m, n, getattr(m, n)) for m, n, _ in trocas]
    for m, n, v in trocas:
        setattr(m, n, v)
    try:
        cfg = dict(config.carregar(), canal="x", canal_atual="x", bipe_palavrao=True, desfocar_placas=True, **(cfg_extra or {}))
        lista = [{"id": v, "nome": v, "caminho": str(p), "duracao": 20.0} for v, p in videos.items()]
        dados = {"videos": lista, "opcoes": {"tipo_video": tipo, "narracao": str(voz)}}
        shutil.rmtree(pasta / "lotes" / "L1", ignore_errors=True)
        config.gravar_atomico(pasta / "lotes" / "L1" / "lote.json", json.dumps(dados))
        item = {"id": "E1", "titulo": "a", "legendas": True, "qualidade": "720p", "modo": "auto",
                "trechos": [_t(0, 20)], **copy.deepcopy(item)}
        item = narracao.preparar_edicao("L1", dados, lista, cfg, item)
        feito["dur"] = narracao.renderizar("L1", item, cfg, trab, pasta / "saida.mp4", **render)
        feito["estado"] = narracao.ler_estado("L1")
    finally:
        for m, n, v in antes:
            setattr(m, n, v)
    item["relatorio_render"].pop("etapas")            # o tempo que levou
    feito["item"] = item
    # a opção que lê o filtro de um arquivo muda com a versão do FFmpeg
    for c in feito["comandos"]:
        c["args"] = [x for x in c["args"] if x not in ("-/filter_complex", "-filter_complex_script")]
    for arq in sorted([*trab.glob("*.txt"), *trab.glob("*.ass")]):
        feito[arq.name] = arq.read_text(encoding="utf-8")
    if (trab / "musica_envelope.wav").exists():
        with wave.open(str(trab / "musica_envelope.wav")) as w:     # a curva a cada 0,25 s (o último bit muda com o PC)
            quadro, som = w.getnchannels() * w.getsampwidth(), w.readframes(w.getnframes())
            feito["musica_envelope"] = [round(int.from_bytes(som[i:i + 2], "little", signed=True) / 32768, 2)
                                        for i in range(0, len(som), quadro * (w.getframerate() // 4))]
            assert w.getsampwidth() == 2, "a curva da música mudou de formato"
    pastas = [pasta, config.BASE, *(Path(p).parent for p in videos.values())]

    def limpo(x):
        if isinstance(x, dict):
            return {k: limpo(v) for k, v in x.items()}
        return [limpo(v) for v in x] if isinstance(x, (list, tuple)) else _limpar(x, pastas) if isinstance(x, str) else x
    return json.loads(json.dumps(limpo(feito)))


def todos_narracao(pasta: Path) -> dict:
    videos = {"V1": clipe(pasta / "deitado.mp4"), "V2": clipe(pasta / "empe.mp4", em_pe=True)}
    return {nome: ensaio_narracao(tipo, item, videos, pasta, cfg, **render)
            for nome, (tipo, item, cfg, render) in planos_narracao().items()}


def sem_declaradas(x):
    """O ensaio de agora sem as mudanças combinadas depois do 82f0b42, para comparar com o retrato dele:
    - asetpts=N/SR/TB depois do loudnorm: o som dos últimos 3 s deixa de atrasar até 0,1 s (tests/salto_loudnorm.py);
    - 1.7.4: o vídeo entra na grade de quadros ([edg]) antes dos efeitos do editor, que piscavam um quadro preto;
    - 1.7.4: o borrão da placa vale até o último quadro (eof_action=repeat).
    Fora daqui, também combinado: o segundo palavrão colado no primeiro ganha bipe próprio, e a frase comprida da legenda 16:9 se
    divide no meio (test_destaq_motor_onda1.py)."""
    if isinstance(x, dict):
        return {k: sem_declaradas(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [sem_declaradas(v) for v in x]
    if not isinstance(x, str):
        return x
    x = re.sub(r"(loudnorm=I=[^,]*,aresample=48000),asetpts=N/SR/TB", r"\1", x)
    x = re.sub(r"(overlay=\d+:\d+):eof_action=repeat(:enable=)", r"\1:eof_action=pass\2", x)
    grade = re.search(r"(\[\w+\])fps=\d+\[edg\];\n?", x)
    return x.replace(grade.group(0), "", 1).replace("[edg]", grade.group(1)) if grade else x


def main():
    ref, saida = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
    sys.path = [str(ref)] + [p for p in sys.path if Path(p or ".").resolve() != Path(__file__).resolve().parents[1]]
    import tempfile
    from cortes_app import config
    assert Path(config.__file__).is_relative_to(ref), config.__file__
    pasta = Path(tempfile.mkdtemp())
    config.DADOS = pasta / "dados"
    config.CACHE, config.CONFIG_FILE = config.DADOS / "cache", config.DADOS / "config.json"
    config.CACHE.mkdir(parents=True)
    from cortes_app import editor_render, midia, renderizar
    dados = (todos_narracao(pasta) if sys.argv[3:] == ["narracao"] else
             todos((config, midia, renderizar, editor_render), pasta))
    saida.write_bytes(gzip.compress(json.dumps(dados, ensure_ascii=False, sort_keys=True).encode(), mtime=0))
    print(len(dados), "planos;", saida.stat().st_size, "bytes")
    shutil.rmtree(pasta, ignore_errors=True)


if __name__ == "__main__":
    main()
