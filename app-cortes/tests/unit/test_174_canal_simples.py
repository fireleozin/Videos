"""1.7.4 (decisão da dona, 21/12): sem escolha de "tipo de canal" na tela. Canal novo começa neutro (vlog por dentro) e
o que os tipos ligavam vira interruptor normal por canal (Privacidade, Lote e regras, Estúdio). O canal do Danilo
continua EXATAMENTE igual (tipo interno "motorista"; o ouro está em test_172_canais_neutros.py).

Também (críticos da 1.7.3): rosto com borrão próprio mais suave, faixa da máscara com a altura já crescida, _varrer
não descarta lados pendentes numa leitura vazia, cache de placas antigo apagado com segurança e selo longo que encolhe
no motor como na prévia."""
import os
import re
import time
from pathlib import Path

import numpy as np
import pytest

from cortes_app import canais, config

WEB = Path(__file__).resolve().parents[2] / "web" / "src"


@pytest.fixture
def limpo(app_isolado):
    import shutil
    shutil.rmtree(config.DADOS / "canais", ignore_errors=True)
    config.CONFIG_FILE.unlink(missing_ok=True)
    yield app_isolado


# ---------------------------------------------------------------- canal novo: neutro, sem tipo na tela
def test_canal_novo_sem_tipo_nasce_neutro(limpo, cliente):
    r = cliente.post("/api/canais", json={"nome": "Viagens"})          # a tela da 1.7.4 não manda `tipo`
    assert r.status_code == 200, r.text
    c = r.json()
    assert c["tipo"] == canais.TIPO_PADRAO == "vlog"
    assert c["recursos"]["motorista"] is False and c["lote"]["longos"] == 0 and c["lote"]["mais_sugestoes"] is False
    op = cliente.get(f"/api/canais/{c['id']}/opcoes").json()
    assert op["opcoes"]["desfocar_placas"] is False and op["opcoes"]["bipe_palavrao"] is False


def test_o_que_o_tipo_ligava_continua_como_interruptor_em_qualquer_canal(limpo, cliente):
    cid = cliente.post("/api/canais", json={"nome": "Viagens"}).json()["id"]
    # placa borrada e bipe: Privacidade do canal (desligados no canal novo, ligáveis)
    r = cliente.put(f"/api/canais/{cid}/opcoes", json={"desfocar_placas": True, "bipe_palavrao": True,
                                                       "ocultar_nomes": False})
    assert r.status_code == 200, r.text
    assert r.json()["opcoes"]["desfocar_placas"] is True and r.json()["opcoes"]["bipe_palavrao"] is True
    # "Mais sugestões por lote": Lote e regras de qualquer canal
    j = cliente.put(f"/api/canais/{cid}", json={"lote": {"mais_sugestoes": True, "longos": 2}}).json()
    assert j["lote"]["mais_sugestoes"] is True and j["lote"]["longos"] == 2
    # nada disso transforma o canal em "motorista" (layout, pop-ups de corrida e pico no clima continuam fora)
    assert j["tipo"] == "vlog" and j["recursos"]["motorista"] is False


def test_boas_vindas_sem_tipo(limpo, cliente):
    r = cliente.post("/api/boas-vindas", json={"nome_canal": "Canal da Ana", "seu_nome": "Ana"})
    assert r.status_code == 200, r.text
    c = canais.canal(config.carregar(), "meu_canal")
    assert c["nome"] == "Canal da Ana" and c["tipo"] == "vlog" and "Ana" in c["nomes_liberados"]


def test_api_ainda_aceita_tipo_de_telas_antigas_e_editar_sem_tipo_nao_muda(limpo, cliente):
    cid = cliente.post("/api/canais", json={"nome": "Corridas", "tipo": "motorista"}).json()["id"]
    assert canais.tipo(config.carregar(), cid) == "motorista"
    # a tela da 1.7.4 edita nome/identidade sem mandar o tipo: o tipo interno não muda
    j = cliente.put(f"/api/canais/{cid}", json={"identidade": {"nome": "Corridas", "arroba": "@x"}}).json()
    assert j["tipo"] == "motorista" and j["recursos"]["motorista"] is True
    assert cliente.post("/api/canais", json={"nome": "X", "tipo": "nada"}).status_code == 400


def test_canal_que_virou_podcast_na_172_continua_funcionando(limpo, cliente):
    cid = cliente.post("/api/canais", json={"nome": "Papo", "tipo": "podcast"}).json()["id"]
    cfg = config.carregar()
    assert canais.tipo(cfg, cid) == "podcast"                  # nada migra de volta
    ui = canais.para_ui(cfg, cid)
    assert ui["lote"]["cortes"] == 8 and ui["recursos"]["duas_pessoas"] is True
    j = cliente.put(f"/api/canais/{cid}", json={"nome": "Papo 2"}).json()
    assert j["tipo"] == "podcast" and j["nome"] == "Papo 2"


def test_pacote_continua_levando_o_tipo(limpo, cliente):
    cid = cliente.post("/api/canais", json={"nome": "Corridas", "tipo": "motorista"}).json()["id"]
    from cortes_app import pacote_canal
    import inspect
    assert "tipo" in inspect.getsource(pacote_canal)
    assert canais.para_ui(config.carregar(), cid)["tipo"] == "motorista"


# ---------------------------------------------------------------- a tela não escolhe mais o tipo
def _ler(rel: str) -> str:
    return (WEB / rel).read_text(encoding="utf-8")


def test_interface_sem_escolha_de_tipo():
    for rel in ("components/BoasVindas.tsx", "components/CanaisCanal.tsx", "pages/Configuracoes.tsx"):
        s = _ler(rel)
        assert "EscolhaTipo" not in s and "TIPOS_CANAL" not in s and "MUDA_COM_TIPO" not in s, rel
        assert "Tipo do canal" not in s and "Que tipo de vídeo" not in s, rel
    assert "Tipo e nome no vídeo" not in _ler("pages/Configuracoes.tsx")
    cli = _ler("api/client.ts")
    assert re.search(r"criarCanal: \(nome: string, padrao = false\)", cli)
    nov = _ler("components/ModalNovidades.tsx")
    bloco = nov[nov.index("export const NOVIDADES"):nov.index("// 1.7.1")]
    assert "'1.7.4'" in nov and "tipo" not in bloco.split("// 1.7.3")[0].replace("tipo:", "")
    assert "Confira o tipo dos outros canais" not in nov and "Podcast/entrevista" not in nov


def test_privacidade_mostra_placa_para_qualquer_canal():
    s = _ler("components/PrivacidadeCanal.tsx")
    assert "(motorista || op.desfocar_placas) && <Interruptor" not in s
    assert "<Interruptor ligado={op.desfocar_placas}" in s


def test_modelos_do_desafio_neutros_e_meta_em_reais_so_no_motorista():
    s = _ler("lib/desafio.ts")
    corpo = s[s.index("export function modelosDo"):]
    corpo = corpo[:corpo.index("\n}\n")]
    assert "if (tipo === 'motorista') return [MOD.dinheiro" in corpo
    assert "return [MOD.dias, MOD.episodio, META_LIVRE, TEXTO_FIXO]" in corpo
    assert "podcast" not in corpo and "vlog" not in corpo


# ---------------------------------------------------------------- rosto com redução própria
def test_rosto_tem_reducao_mais_suave_que_placa():
    from cortes_app import editor_render as er
    assert er._fator_reducao(400, forte=True) == pytest.approx(400 / er.REDUZ_ALVO_PX)
    assert er._fator_reducao(400, forte=False) == pytest.approx(400 / er.REDUZ_ALVO_ROSTO_PX)
    assert 10 <= er.REDUZ_ALVO_ROSTO_PX <= 12
    assert er._fator_reducao(60, forte=False) == er.REDUZ_MIN        # rosto pequeno: igual a antes (12x)
    assert er._so_rosto({"rosto": True}, 100, 120) and not er._so_rosto({"rosto": True, "placa": True}, 100, 120)
    assert not er._so_rosto({"rosto": True}, 200, 100)               # caixa larga (duas pessoas, para-brisa): o forte
    assert not er._so_rosto({}, 100, 120)                                       # sem marca (tela do app, outro): o forte


def test_desfoque_a_mao_so_vira_rosto_com_motivo_rosto():
    from cortes_app import editor_render as er
    c = {"desfoques": [{"id": "a", "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.3, "motivo": "rosto"},
                       {"id": "b", "x": 0.5, "y": 0.1, "w": 0.2, "h": 0.3, "motivo": "tela_app"},
                       {"id": "c", "x": 0.5, "y": 0.5, "w": 0.2, "h": 0.3}]}
    areas = er.areas_borrar(c, {}, "V1", "x.mp4", None, 0.0, 10.0)
    assert [a.get("rosto", False) for a in areas] == [True, False, False]


def test_rosto_junto_com_placa_fica_com_o_borrao_forte():
    from cortes_app import editor_render as er
    p = {"x": 0.1, "y": 0.1, "w": 0.1, "h": 0.1, "t0": 0.0, "t1": 1.0, "rosto": True}
    er._uniao(p, {"x": 0.15, "y": 0.15, "w": 0.1, "h": 0.1, "t0": 0.0, "t1": 1.0, "placa": True})
    assert p["placa"] is True and p["rosto"] is False
    q = {"x": 0.1, "y": 0.1, "w": 0.1, "h": 0.1, "t0": 0.0, "t1": 1.0, "rosto": True}
    er._uniao(q, {"x": 0.15, "y": 0.15, "w": 0.1, "h": 0.1, "t0": 0.0, "t1": 1.0, "rosto": True})
    assert q["rosto"] is True


def test_cadeia_de_rosto_grande_reduz_menos(monkeypatch):
    from types import SimpleNamespace
    from cortes_app import editor_render as er
    inf = SimpleNamespace(largura=1920, altura=1080)
    area = {"x": 0.3, "y": 0.2, "w": 0.25, "h": 0.5, "t0": None, "t1": None}
    forte = er._cadeia_borrar([dict(area)], inf, "bz0")
    suave = er._cadeia_borrar([dict(area, rosto=True)], inf, "bz0")

    def reduz(f):
        return tuple(int(v) for v in re.search(r"scale=(\d+):(\d+):flags=area", f).groups())
    assert reduz(suave)[1] > reduz(forte)[1]


def test_mascara_escolhe_a_faixa_com_a_altura_ja_crescida(tmp_path, monkeypatch):
    """Antes a faixa usava a altura de antes de _crescer_caixa: o fator ficava ~25% menor que o da fila."""
    from types import SimpleNamespace
    from cortes_app import editor_render as er
    vistos = []
    real = er._fator_reducao
    monkeypatch.setattr(er, "_fator_reducao", lambda h, forte=True: vistos.append(h) or real(h, forte))
    monkeypatch.setattr(er, "_gravar_mascara", lambda caixas, W, H, fps, r, pasta: (f"{r}.mkv", (0, 0, 64, 64)))
    inf = SimpleNamespace(largura=1920, altura=1080)
    area = {"x": 0.3, "y": 0.3, "w": 0.2, "h": 0.2, "t0": 0.0, "t1": 1.0, "placa": True}
    er._borrar_mascara([area], inf, "bz0", str(tmp_path), 30.0)
    h0 = int(0.2 * 1080) // 2 * 2
    assert vistos and vistos[0] == er._crescer_caixa(0, 300, 384, h0, 1920, 1080)[3] > h0


# ---------------------------------------------------------------- _varrer: leitura vazia não para os pendentes
def test_varrer_continua_os_pendentes_quando_uma_leitura_volta_vazia(monkeypatch):
    from types import SimpleNamespace
    from cortes_app import placas
    pytest.importorskip("cv2")
    rng = np.random.default_rng(3)
    img = (rng.random((540, 960)) * 255).astype(np.uint8)
    inf = SimpleNamespace(fps=30.0, largura=1920, altura=1080)

    def quadros(caminho, inf_, x0, x1, fps):
        if x0 < 5.0:               # a janela da 1ª placa não abre (trecho ilegível do arquivo)
            return []
        n = max(int((x1 - x0) * fps), 1)
        return [(round(x0 + k / fps, 3), img) for k in range(n)]
    monkeypatch.setattr(placas, "_cinza_quadros", quadros)
    d = {"x": 0.4, "y": 0.4, "w": 0.1, "h": 0.05}
    a = placas._Lado(dict(d, t=2.0), 4.0, 0.9)
    b = placas._Lado(dict(d, t=40.0), 60.0, 0.9)
    placas._varrer("x.mp4", inf, [a, b], para_tras=False)
    assert a.out == [] and b.out, "a placa da janela seguinte ficou sem seguimento"


# ---------------------------------------------------------------- cache de placas antigo
def test_cache_de_placas_antigo_apagado_com_seguranca(app_isolado):
    from cortes_app import placas
    pasta = config.CACHE / "placas"
    pasta.mkdir(parents=True, exist_ok=True)
    h = "0123456789abcdef0123"
    atual = pasta / f"{h}.v{placas.VERSAO_CACHE}.json"
    outra = pasta / f"{h}.v8.json"
    sem_v_novo = pasta / f"{'a' * 20}.json"
    sem_v_velho = pasta / f"{'b' * 20}.json"
    sem_v_recente = pasta / f"{'d' * 20}.json"
    estranho = pasta / "minhas_notas.json"
    pasta_dentro = pasta / f"{'c' * 20}.json"
    for p in (atual, outra, sem_v_novo, sem_v_velho, sem_v_recente, estranho):
        p.write_text("[]", encoding="utf-8")
    pasta_dentro.mkdir()
    # sem versão no nome: 30 dias sem uso (no Windows a data do último acesso costuma ficar parada)
    velho, recente = time.time() - 31 * 86400, time.time() - 29 * 86400
    os.utime(sem_v_velho, (velho, velho))
    os.utime(sem_v_recente, (recente, recente))
    n = placas.limpar_caches_antigos()
    assert n == 2
    assert atual.exists() and sem_v_novo.exists() and estranho.exists() and pasta_dentro.is_dir()
    assert sem_v_recente.exists()
    assert not outra.exists() and not sem_v_velho.exists()
    assert placas.limpar_caches_antigos() == 0


def test_cache_de_versao_anterior_nao_vale_e_a_placa_e_procurada_de_novo(app_isolado, monkeypatch, tmp_path):
    """A busca mudou (placa grande): o resultado guardado pela 1.7.3 deixaria a placa nítida."""
    import hashlib
    import json
    from cortes_app import placas
    v = tmp_path / "v.mp4"
    v.write_bytes(b"x" * 10)
    monkeypatch.setattr(placas, "detector_em_uso", lambda: "cv")
    st = os.stat(v)
    chave = hashlib.sha1(f"{v}|{st.st_size}|{int(st.st_mtime)}|{0.0:.2f}|{3.0:.2f}|"
                         f"{placas.PASSO_CV}|cv|()|v9".encode()).hexdigest()[:20]
    pasta = config.CACHE / "placas"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / f"{chave}.json").write_text(json.dumps([{"x": 0.1}]), encoding="utf-8")
    procuras = []
    monkeypatch.setattr(placas, "_placas_sem_cache", lambda *a, **k: (procuras.append(1) or [{"x": 0.2}], False))
    for _ in range(2):                                   # a 2ª vez já sai do cache novo
        assert placas.placas_do_trecho(str(v), 0.0, 3.0) == [{"x": 0.2}]
    assert len(procuras) == 1 and len(list(pasta.glob(f"*.v{placas.VERSAO_CACHE}.json"))) == 1


# ---------------------------------------------------------------- selo longo encolhe no motor
def test_selo_longo_encolhe_para_caber_na_largura():
    from cortes_app import legendas as L
    longo = "WWW MMM WWW MMM WWW MMM WWW MMM WWW MMM"      # 39 letras largas
    W = 1080
    ev = L._selos([], longo, 0.0, W, 1920, 30.0, [], [])
    assert ev
    fs = int(re.search(r"\\fs(\d+)", ev[1]).group(1))
    f = L._fonte_pil(fs, "Inter-Bold.otf")
    assert L.SELO_X + L._largura(f, L.texto_tela(longo)) + 1.2 * fs <= W - L.SELO_X + 1
    assert fs < L.SELO_TAM
    curto = L._selos([], "EP 5", 0.0, W, 1920, 30.0, [], [])
    assert f"\\fs{L.SELO_TAM}" in curto[1]                   # selo curto: igual a antes
