"""Ensaio seco: roda o render inteiro e só não executa o FFmpeg de montagem. Guarda o que ele decidiu (grafo, .ass e
argumentos), em texto que não muda de um PC para outro.

Serve para provar que corte automático, Edição completa e versão curta saem IDÊNTICOS sem os campos do Destaq Cut: o
retrato (tests/dados/destaq/igualdade.json.gz) foi tirado do commit 82f0b42, antes de mexer no motor. Para tirar outro,
de propósito:  python3 tests/ensaio_seco.py <pasta app-cortes de referência> <saida.json.gz>"""
import copy
import gzip
import json
import re
import shutil
import subprocess
import sys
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
    dados = todos((config, midia, renderizar, editor_render), pasta)
    saida.write_bytes(gzip.compress(json.dumps(dados, ensure_ascii=False, sort_keys=True).encode(), mtime=0))
    print(len(dados), "planos;", saida.stat().st_size, "bytes")
    shutil.rmtree(pasta, ignore_errors=True)


if __name__ == "__main__":
    main()
