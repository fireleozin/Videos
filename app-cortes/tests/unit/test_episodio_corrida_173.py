"""1.7.3 (crítico, F4): dois lotes do mesmo canal gerados ao mesmo tempo (ou com o cfg lido antes do outro congelar)
pegavam o MESMO número de episódio. O número agora é reservado dentro da trava da config (pipeline._congelar_episodio).
"""
import threading, time
from cortes_app import config, desafio, pipeline

def _config_com(des):
    cfg = config.carregar()
    cfg["canais"] = [{"id": "danilo", "nome": "Canal Teste", "tipo": "podcast"}]
    cfg["canal_padrao"] = "danilo"
    desafio.gravar(cfg["canais"][0], des)
    config.salvar(cfg)

def _lote(nome):
    pipeline.gravar(nome, "lote.json", {"id": nome, "nome": "t", "criado": time.time(), "modo": "cortes",
                                        "canal": "danilo", "dia": "2026-12-13", "videos": []})
    return nome

def test_dois_lotes_ao_mesmo_tempo(app_isolado):
    _config_com({"ligado": True, "tipo": "episodio", "texto": "EP {n}", "n": 5})
    lotes = [_lote(f"l{k}") for k in range(4)]
    # como pipeline.renderizar: cfg lido no começo do render, depois serie_do_lote
    cfgs = {l: pipeline.cfg_do_lote(pipeline.ler(l, "lote.json")) for l in lotes}
    res = {}
    bar = threading.Barrier(len(lotes))
    def r(l):
        bar.wait()
        res[l] = pipeline.serie_do_lote(l, congelar=True, cfg=cfgs[l])
    ts = [threading.Thread(target=r, args=(l,)) for l in lotes]
    [t.start() for t in ts]; [t.join() for t in ts]
    print(res, desafio.do_canal(config.carregar(), "danilo")["n"])
    assert len(set(res.values())) == len(lotes), res
    assert sorted(res.values()) == [f"EP {n}" for n in range(5, 5 + len(lotes))], res
    assert desafio.do_canal(config.carregar(), "danilo")["n"] == 5 + len(lotes)

def test_sequencial_com_cfg_lido_antes(app_isolado):
    """fila: o cfg do lote B é lido antes do lote A terminar de congelar (render de B começou junto)."""
    _config_com({"ligado": True, "tipo": "episodio", "texto": "EP {n}", "n": 5})
    a, b = _lote("a"), _lote("b")
    ca = pipeline.cfg_do_lote(pipeline.ler(a, "lote.json")); cb = pipeline.cfg_do_lote(pipeline.ler(b, "lote.json"))
    ra = pipeline.serie_do_lote(a, congelar=True, cfg=ca); rb = pipeline.serie_do_lote(b, congelar=True, cfg=cb)
    assert (ra, rb) == ("EP 5", "EP 6")
    # gerar de novo não gasta outro número (o selo do lote fica congelado)
    assert pipeline.serie_do_lote(a, congelar=True, cfg=ca) == "EP 5"
    assert desafio.do_canal(config.carregar(), "danilo")["n"] == 7
