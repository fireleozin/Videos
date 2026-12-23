"""1.7.2 — "ouro" do canal que já existia antes do app ficar neutro.

`capturar(cfg_arquivo, regras)` grava a config (como estava no PC antes da atualização), o regras.md antigo e devolve
as saídas das funções puras que decidem o plano, as legendas, o selo e as opções do canal (prompts do Claude, plano
sem IA, hashtags, hotwords, estilo, identidade, regras do lote...). O arquivo `ouro_canal_v171.json` foi gerado com o
código da 1.7.1 (antes de qualquer mudança): o teste roda o mesmo `capturar` com o código novo (que migra a config) e
exige saídas IGUAIS. Nada de mídia real nem de dados pessoais: nomes e textos fictícios.

Gerar de novo (só se a 1.7.1 mudar, nunca para "consertar" o teste):  python tests/unit/ouro_canal.py
"""
import copy
import json
import shutil
import sys
from pathlib import Path

ARQ_OURO = Path(__file__).resolve().parent / "dados" / "ouro_canal_v171.json"
REGRAS_FICTICIAS = "# Regras do canal (teste)\n\n- Canal fictício de teste: priorize histórias com começo, meio e fim.\n"

# config de um PC antigo, só com o que a 1.0 gravava (o resto vinha do código)
CFG_MINIMA = {"nome_canal": "SEU CANAL", "arroba": "@seucanal", "marca_dagua": "SEU CANAL",
              "hashtags": "#motoristadeaplicativo #uber #99pop #humor #fyp",
              "canais": [{"id": "danilo", "nome": "Danilo (motorista de app)"}], "canal_padrao": "danilo",
              "jeito_de_falar": {"danilo": "mesmo = memo"}}
# config bem antiga: nem a lista de canais estava gravada; placas ligadas no geral
CFG_SEM_CANAIS = {"nome_canal": "Canal Teste", "arroba": "@canalteste", "desfocar_placas": True,
                  "cortes_por_lote": 6, "cortes_longos": 3}


def cfg_completa():
    """Config de um PC na 1.7.1 que já salvou tudo (o config.json leva o PADRAO inteiro), com um 2º canal."""
    from cortes_app import config
    cfg = copy.deepcopy(config.PADRAO)          # (só roda com o código da 1.7.1; o teste usa a cópia do JSON)
    cfg.update({
        "nome_canal": "Fulano Teste", "arroba": "@fulanoteste", "marca_dagua": "FULANO", "usar_tela_final": True,
        "horarios": ["10:00", "13:00", "19:00"], "cortes_por_lote": 5, "cortes_longos": 2,
        "hashtags": "#teste #canalteste",
        "canais": [{"id": "danilo", "nome": "Danilo (motorista de app)",
                    "meta": {"ligado": True, "valor_total": 30000, "acumulado": 8400, "dia_n": 12},
                    "nomes_liberados": ["Beltrano"]},
                   {"id": "cortes_x", "nome": "Cortes X", "bipe_palavrao": True}],
        "temas": {"danilo": "motorista", "cortes_x": "auto"},
        "hotwords": {"danilo": "Comfort, Black, X", "cortes_x": "Ciclano"},
        "aparencia": {"legenda": {"estilo": "", "cor_destaque": "#00FF00"}, "titulo": {"estilo": ""},
                      "identidade": {"mostrar": True}, "marca_dagua": {"mostrar": True, "texto": "FULANO"}},
    })
    return cfg


def _videos():
    frases = ["hoje eu fechei o dia com trezentos reais.", "mano a corrida tocou e veio um passageiro muito louco.",
              "ele entrou no carro falando do ex.", "e eu não acreditei no que aconteceu depois!",
              "a gente riu demais kkkk.", "rodei cento e quarenta quilômetros e fiz doze corridas.",
              "gastei oitenta reais de gasolina hoje.", "foi um dia muito bom mesmo.",
              "aí ela pediu pra parar no meio da rua.", "caraca mano que história é essa?",
              "eu falei calma que já já a gente chega.", "no fim ela deixou cinco estrelas e uma gorjeta."]
    pal, t = [], 0.0
    segs = []
    for i in range(10):
        for f in frases[i % 3:] + frases[:i % 3]:
            ini = t
            for w in f.split():
                pal.append([round(t, 2), round(t + 0.35, 2), w, 0.95])
                t += 0.42
            segs.append({"ini": round(ini, 2), "fim": round(t - 0.07, 2), "texto": f})
            t += 0.9
        t += 3.0
    tr = {"palavras": pal, "segmentos": segs, "duracao": round(t + 1, 2)}
    return [{"id": "V1", "nome": "GH010001.MP4", "caminho": "V1.mp4", "duracao": tr["duracao"], "vertical": False,
             "transcricao": tr, "reacoes": [], "rostos": []}]


def capturar(cfg_arquivo: dict, regras: str = REGRAS_FICTICIAS) -> dict:
    from cortes_app import (canal_opcoes, config, efeitos, heuristica, pipeline, renderizar, selecionar,
                            transcrever)
    config.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(config.DADOS / "canais", ignore_errors=True)
    config.CONFIG_FILE.write_text(json.dumps(cfg_arquivo, ensure_ascii=False), encoding="utf-8")
    config.REGRAS.write_text(regras, encoding="utf-8")
    cfg_disco = config.carregar()
    out = {}
    canais = [c["id"] for c in cfg_disco.get("canais") or []]
    prompts = {}

    def falso(cfg, sistema, pedido, schema, max_tokens=16000):
        if "ATENÇÃO: a resposta anterior" not in pedido:      # 1.8.1: a 2ª tentativa repete o mesmo prompt
            prompts.setdefault("ultimo", []).append(sistema)
        return {"cortes": [], "avaliacoes": [], "cenas": [], "titulos": [], "descricao": "",
                "momento_thumbnail": {"inicio": 0, "fim": 1}}
    original = selecionar.chamar_claude
    selecionar.chamar_claude = falso
    try:
        for cid in canais + [None]:          # None = lote antigo, sem o campo "canal"
            dados = {"canal": cid, "opcoes": {}} if cid else {"opcoes": {}}
            cfg = pipeline.cfg_do_lote(dados)
            chave = cid or "(lote sem canal)"
            r = {}
            r["opcoes"] = canal_opcoes.todas(cfg, cfg["canal"])
            r["cfg_lote"] = {k: cfg.get(k) for k in (
                "canal", "canal_atual", "cortes_por_lote", "cortes_longos", "cortes_reserva", "duracao_longa_min",
                "horarios", "censura", "nome_canal", "arroba", "marca_dagua", "usar_tela_final", "bipe_palavrao",
                "desfocar_placas", "hora_algarismo", "giria_transcricao", "atraso_narracao_s")}
            r["hashtags"] = [heuristica.hashtags_do_canal(dict(cfg, _texto_lote=t)) if t is not None
                             else heuristica.hashtags_do_canal(cfg) for t in (None, "fui de uber hoje", "nada aqui")]
            r["tema"] = heuristica.tema_do_lote(_videos(), cfg)
            ap = config.aparencia(cfg)
            r["aparencia"] = {"legenda_estilo": ap["legenda"]["estilo"], "gancho_estilo": ap["titulo"]["estilo"],
                              "identidade": ap["identidade"], "marca_dagua": ap["marca_dagua"],
                              "cor_destaque": ap["legenda"]["cor_destaque"]}
            r["selo"] = config.selo_serie(cfg, cfg["canal_atual"])
            r["texto_serie"] = renderizar.texto_serie(cfg, cfg["canal_atual"], "2026-12-13")
            r["regras"] = pipeline._regras(dados)
            r["hotwords"] = transcrever.hotwords(cfg)
            r["prompt_giria"] = transcrever.prompt_giria(cfg)
            prompts.clear()
            vids = _videos()
            for chamada in (lambda: selecionar.escolher(copy.deepcopy(vids), dict(cfg), "REGRAS"),
                            lambda: selecionar.escolher_edicao(copy.deepcopy(vids), dict(cfg), "REGRAS"),
                            lambda: selecionar.criticar([{"id": "C1", "titulo_gancho": "", "descricao": "",
                                                          "trechos": []}], copy.deepcopy(vids), dict(cfg), "REGRAS")):
                try:
                    chamada()
                except Exception:  # noqa: BLE001  (a resposta falsa é vazia; só o prompt importa)
                    pass
            r["prompts"] = list(prompts.get("ultimo", []))
            pal = vids[0]["transcricao"]["palavras"]
            r["rotulos_dinheiro"] = [efeitos.rotulo_dinheiro(pal, w[0]) for w in pal[::7]][:20]
            r["numeros"] = efeitos.achar_numeros(pal)
            try:
                plano = heuristica.escolher(copy.deepcopy(vids), dict(cfg))
                r["plano_sem_ia"] = [{k: c.get(k) for k in ("trechos", "titulo_gancho", "descricao", "hashtags",
                                                            "longo", "horario")} for c in plano]
            except Exception as e:  # noqa: BLE001
                r["plano_sem_ia"] = f"erro: {type(e).__name__}"
            out[chave] = r
    finally:
        selecionar.chamar_claude = original
    return json.loads(json.dumps(out, ensure_ascii=False, default=str))


if __name__ == "__main__":       # gera o arquivo de ouro (rodar com o código da 1.7.1)
    import os
    import tempfile
    app = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(app))
    tmp = Path(tempfile.mkdtemp(prefix="ouro_", dir=os.environ.get("OURO_TMP") or None))
    from cortes_app import config
    config.DADOS = tmp / "dados"
    config.LOTES = config.DADOS / "lotes"
    config.CACHE = config.DADOS / "cache"
    config.MODELOS = config.DADOS / "modelos"
    config.MARCA = config.DADOS / "marca"
    config.CONFIG_FILE = config.DADOS / "config.json"
    config.REGRAS = tmp / "regras.md"
    res = {"minima": capturar(CFG_MINIMA), "sem_canais": capturar(CFG_SEM_CANAIS), "completa": capturar(cfg_completa())}
    res["_cfg_completa"] = cfg_completa()
    ARQ_OURO.parent.mkdir(parents=True, exist_ok=True)
    ARQ_OURO.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)
    print("ok", ARQ_OURO, ARQ_OURO.stat().st_size)
