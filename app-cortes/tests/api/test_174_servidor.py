"""1.7.4, conserto dos críticos (parte do servidor e dos canais): telefone, capítulos, originais apagados, canal novo."""
import json
import time

import pytest

from cortes_app import (canais, config, disco, heuristica, limpeza, memes, musica_yt, pipeline, privacidade, selecionar,
                        telafinal)


# ---------------------------------------------------------------- F10: celular com o 9 separado, fixo e e-mail
def _achou(texto: str) -> list:
    return [t for _, _, t in privacidade.trechos_sensiveis([[k, k + 1, w] for k, w in enumerate(texto.split())])]


CELULARES = [
    "o telefone é 11 9 8765 4321", "me chama no 11 9 8765-4321", "9 8765 4321", "9 8765-4321 é o meu", "(11) 9 8765-4321",
    "+55 11 9 8765-4321", "11 9.8765-4321", "11.98765.4321", "faça seu pedido no 11 9 8765 4321",
    "98765-4321", "11 98765 4321"]                                  # os dois últimos já eram achados na 1.7.3
NAO_SAO_TELEFONE = [
    "saí às 9 e voltei às 18:30", "são 9 h 45", "9:30 da manhã",                                         # hora
    "paguei R$ 9 1500 2000", "ganhei 98.765 reais", "deu 9.876,54 reais", "de 3450-3500 reais",           # preço
    "dia 9 de dezembro de 2026", "9/12/2026 1500", "9 2024 2025", "temporada 2024-2025",                 # data
    "rodei 98.765 km", "rodei 9 1234 5678 km", "o carro tem 98765 km", "9 8765 4321 passos",             # distância
    "pedido 4587 1234", "pedido número 9 8765 4321", "o número do pedido é 9 8765 4321",                 # nº de pedido
    "protocolo: 9 8765-4321", "protocolo é o 9 8765-4321", "pedido 3456-7890", "nota 9 em 2024 e 2025", "de 2000-3000 pessoas", "segue o @meucanal"]


@pytest.mark.parametrize("texto", CELULARES)
def test_celular_com_o_9_separado_e_telefone(texto):
    assert _achou(texto) == ["telefone"] and privacidade.tem_contato(texto)


@pytest.mark.parametrize("texto", NAO_SAO_TELEFONE)
def test_hora_preco_data_km_e_pedido_nao_sao_telefone(texto):
    assert _achou(texto) == [] and not privacidade.tem_contato(texto)


@pytest.mark.parametrize("texto", ["liga no 3456-7890", "(11) 3456 7890", "o telefone é 3456 7890", "fulana@exemplo.com.br",
                                   "doces arroba gmail ponto com"])
def test_fixo_e_email_barram_o_titulo_sem_dar_bipe(texto):
    assert privacidade.tem_contato(texto) and _achou(texto) == []


@pytest.mark.parametrize("canal", ["motorista", "vlog"])
def test_celular_separado_ganha_bipe_em_todo_canal(canal):
    pal = [[k * 0.5, k * 0.5 + 0.4, w, 0.95] for k, w in enumerate("o telefone é 11 9 8765 4321 tá bom".split())]
    v = {"id": "V1", "transcricao": {"palavras": pal, "segmentos": []}}
    c = {"id": "C1", "trechos": [{"video": "V1", "inicio": 0.0, "fim": 6.0}]}
    heuristica._ocultar(c, {"V1": v}, {"canal": "c1", "canais": [{"id": "c1", "tipo": canal}]})
    bipes = [x for x in c["ocultar"] if x["acao"] == "bipar"]
    assert bipes and bipes[0]["inicio"] < 1.6 and bipes[-1]["fim"] > 3.3           # do DDD ao último número


# ---------------------------------------------------------------- F6: renomear e tirar capítulo com nome vindo da fala
FALAS = ["Hoje eu vou ensinar vocês a fazer pão caseiro. A massa precisa descansar.",
         "Agora a gente sova a massa com calma na bancada. Ela fica lisinha.",
         "Olha o tamanho que essa massa ficou depois de crescer!",
         "Ficou uma delícia, a casca quebra que é uma beleza."]


def _edicao_da_fala(app, canal: str, narrada: bool) -> str:
    """Lote de edição completa com quatro gravações e sem nomes no roteiro (narrada: um nome só para todas as cenas)."""
    lote, videos, trechos = "ed_fala", [], []
    (config.LOTES / lote).mkdir(parents=True, exist_ok=True)
    config.CACHE.mkdir(parents=True, exist_ok=True)
    for n, fala in enumerate(FALAS, 1):
        arq = config.LOTES / lote / f"v{n}.mp4"
        arq.write_bytes(b"x" * n)
        pal = fala.split()
        tr = {"duracao": 40.0, "segmentos": [{"ini": 0.0, "fim": 30.0, "texto": fala}],
              "palavras": [[i * 2.0, i * 2.0 + 1.5, w, 0.95] for i, w in enumerate(pal)]}
        (config.CACHE / f"chave{n}.json").write_text(json.dumps(tr, ensure_ascii=False), encoding="utf-8")
        videos.append({"id": f"V{n}", "nome": arq.name, "caminho": str(arq), "duracao": 40.0, "transcricao_chave": f"chave{n}"})
        trechos.append({"video": f"V{n}", "inicio": 0.0, "fim": 40.0, "capitulo": "Narração" if narrada else ""})
    pipeline.gravar(lote, "lote.json", {"id": lote, "nome": "Lote", "criado": 1.0e9, "modo": "edicao", "canal": canal,
                                        "formato": "horizontal", "opcoes": {"acesso_claude": "offline"}, "videos": videos})
    pipeline.gravar(lote, "plano.json", {"modo": "edicao", "edicao": {
        "id": "E1", "titulo": "T", "titulos": ["T"], "descricao": "Vlog", "trechos": trechos, "duracao": 160.0,
        "duracao_estimada": 160.0, "duracao_final": 160.0, "inicios_trechos": [0, 40, 80, 120], "descricao_final": "velha"}})
    pipeline.status(lote, "pronto", 1.0, "Pronto")
    return lote


@pytest.mark.parametrize("narrada", [False, True])
@pytest.mark.parametrize("canal", ["danilo", "receitas"])
def test_renomear_e_tirar_capitulo_que_veio_da_fala(cliente, app_isolado, canal, narrada):
    config.salvar(dict(config.carregar(), canal_padrao=canal,
                       canais=[{"id": canal, "nome": "Canal", "tipo": "motorista" if canal == "danilo" else "vlog"}]))
    url = f"/api/lotes/{_edicao_da_fala(app_isolado, canal, narrada)}/capitulos"
    lista = cliente.get(url).json()["lista"]
    assert len(lista) == 4 and not {"Começo", "Sem fala"} & {c["chave"] for c in lista}        # os nomes vêm da fala
    for c in lista:
        r = cliente.put(url, json={"renomear": {"chave": c["chave"], "titulo": f"Meu {c['t']:.0f}"}})
        assert r.status_code == 200, (c, r.text)
    assert [c["titulo"] for c in r.json()["lista"]] == ["Meu 0", "Meu 40", "Meu 80", "Meu 120"]
    d = cliente.put(url, json={"remover": lista[1]["chave"]}).json()
    assert [c["titulo"] for c in d["validos"]] == ["Meu 0", "Meu 80", "Meu 120"]
    assert "1:20 Meu 80" in pipeline.ler("ed_fala", "plano.json")["edicao"]["descricao_final"]
    assert cliente.put(url, json={"remover": "Não existe"}).status_code == 404


# ---------------------------------------------------------------- F7: "originais apagados" quem diz é o disco
def _lote_pronto(tmp_path, original_na_entrada: bool = False, **extra) -> tuple:
    """Lote pronto, postado e vencido, com o original na pasta da própria pessoa (ou na `entrada` do lote)."""
    lote = "lote_pronto"
    pasta = config.LOTES / lote
    for x in ("entrada", "previas", "prontos"):
        (pasta / x).mkdir(parents=True, exist_ok=True)
    video = (pasta / "entrada" if original_na_entrada else tmp_path) / "GH010581.MP4"
    video.write_bytes(b"x" * 9000)
    (pasta / "previas" / "C1.mp4").write_bytes(b"x" * 5000)
    pronto = pasta / "prontos" / "C1.mp4"
    pronto.write_bytes(b"x")
    pipeline.gravar(lote, "lote.json", {"id": lote, "nome": "Lote", "criado": 1.0e9, "modo": "cortes", "canal": "danilo",
                                        "arquivos": [str(video)], "opcoes": {"acesso_claude": "offline"},
                                        "videos": [{"id": "V1", "nome": video.name, "caminho": str(video), "duracao": 6.0}], **extra})
    pipeline.gravar(lote, "plano.json", {"modo": "cortes", "cortes": [
        {"id": "C1", "aprovado": True, "arquivo": str(pronto), "postado": True, "titulo_gancho": "Oi",
         "trechos": [{"video": "V1", "inicio": 0.0, "fim": 4.0}]}]})
    pipeline.gravar(lote, "status.json", {"etapa": "pronto", "progresso": 1, "atualizado": time.time() - 90 * 86400})
    return lote, video


def _apagados(cliente, lote) -> bool:
    return cliente.get(f"/api/lotes/{lote}").json()["originais_apagados"]


def test_lote_marcado_errado_pela_1_7_3_volta_a_deixar_refazer(cliente, app_isolado, tmp_path, monkeypatch):
    lote, video = _lote_pronto(tmp_path, originais_apagados=True)          # a 1.7.3 marcava ao apagar só a prévia
    assert _apagados(cliente, lote) is False
    monkeypatch.setattr(pipeline, "iniciar_em_segundo_plano", lambda *a: None)
    assert cliente.post(f"/api/lotes/{lote}/renderizar", json={}).status_code == 202
    pipeline.gravar(lote, "status.json", {"etapa": "pronto", "progresso": 1, "atualizado": time.time()})
    video.unlink()                                                         # sumiu de verdade: aí sim
    assert _apagados(cliente, lote) is True
    assert cliente.post(f"/api/lotes/{lote}/renderizar", json={}).status_code == 409


def test_lote_sem_videos_listados_segue_a_marca(cliente, app_isolado, tmp_path):
    lote, _ = _lote_pronto(tmp_path, originais_apagados=True)
    dados = pipeline.ler(lote, "lote.json")
    pipeline.gravar(lote, "lote.json", dict(dados, videos=[]))
    assert _apagados(cliente, lote) is True


@pytest.mark.parametrize("na_entrada", [False, True])
@pytest.mark.parametrize("jeito", ["copias", "limpeza"])
def test_apagar_so_a_previa_nao_marca_o_lote(cliente, app_isolado, tmp_path, monkeypatch, na_entrada, jeito):
    lote, video = _lote_pronto(tmp_path, original_na_entrada=na_entrada)
    if jeito == "copias":                                  # botão "Apagar as cópias" dos lotes já postados
        monkeypatch.setattr(disco, "copias_postados", lambda: [{"lote": lote}])
        assert disco.apagar_copias([lote])["lotes"] == [lote]
    else:
        assert limpeza.executar(cfg=dict(config.PADRAO, limpeza_dias=7))["bytes"] >= 5000
    assert not (config.LOTES / lote / "previas").exists()
    assert video.exists() is not na_entrada
    assert bool(pipeline.ler(lote, "lote.json").get("originais_apagados")) is na_entrada
    assert _apagados(cliente, lote) is na_entrada


def test_limpeza_pula_so_o_arquivo_preso(app_isolado, tmp_path, monkeypatch):
    """O mesmo de tests/windows (arquivo aberto de verdade), aqui com a recusa imitada: um arquivo preso não segura os
    outros da pasta, e a conta é só do que saiu."""
    import os
    lote, video = _lote_pronto(tmp_path, original_na_entrada=True)
    juntos = video.parent / "GoPro"
    juntos.mkdir()
    for nome, n in (("a.mp4", 700), ("b preso.mp4", 900), ("c.mp4", 50)):
        (juntos / nome).write_bytes(b"x" * n)
    apagar = os.unlink

    def recusa(p, *a, **k):
        if str(p).endswith("b preso.mp4"):
            raise PermissionError(13, "em uso", str(p))
        return apagar(p, *a, **k)
    monkeypatch.setattr(os, "unlink", recusa)
    r = limpeza.executar(cfg=dict(config.PADRAO, limpeza_dias=7))
    assert [x.name for x in juntos.iterdir()] == ["b preso.mp4"] and r["bytes"] == 9000 + 5000 + 750


# ---------------------------------------------------------------- I4: o nome digitado é o nome no vídeo e na marca d'água
@pytest.fixture
def novo(app_isolado, cliente):
    """Instalação nova: sem config.json."""
    config.CONFIG_FILE.unlink(missing_ok=True)
    return cliente


def _boas_vindas(cliente, nome="Receitas da Ana", **mais) -> dict:
    r = cliente.post("/api/boas-vindas", json={"nome_canal": nome, "seu_nome": "Ana Paula", **mais})
    assert r.status_code == 200, r.text
    return r.json()


def _tudo_que_a_tela_le(cliente) -> str:
    cids = [c["id"] for c in cliente.get("/api/canais").json()["canais"]]
    rotas = ["/api/config", "/api/canais", "/api/aparencia", "/api/boas-vindas", "/api/aparencia/estilos"]
    rotas += [f"/api/canais/{c}/detalhes" for c in cids] + [f"/api/aparencia?canal={c}" for c in cids]
    return " ".join(cliente.get(r).text for r in rotas).lower()


def test_nome_das_boas_vindas_vai_para_o_video_e_a_marca(novo):
    assert novo.get("/api/boas-vindas").json()["mostrar"] is True
    esperado = {"nome": "Receitas da Ana", "arroba": "", "marca_dagua": "Receitas da Ana", "tela_final": False}
    assert _boas_vindas(novo)["identidade"] == esperado
    c = novo.get("/api/canais").json()["canais"][0]
    assert c["identidade"] == esperado
    ap = novo.get("/api/aparencia").json()
    assert ap["marca_dagua"] == {"mostrar": False, "texto": "Receitas da Ana"}          # pronta, mas desligada
    assert ap["identidade"]["nome"] == "Receitas da Ana" and ap["identidade"]["mostrar"] is False


def test_provisorio_nunca_chega_na_tela(novo):
    assert "seu canal\"" not in _tudo_que_a_tela_le(novo) and "seucanal" not in _tudo_que_a_tela_le(novo)
    # a config que uma instalação nova da 1.7.3 gravou: os três provisórios no geral e o canal sem identidade própria
    config.salvar(dict(config.carregar(), nome_canal="SEU CANAL", arroba="@seucanal", marca_dagua="SEU CANAL"))
    assert "seu canal\"" not in _tudo_que_a_tela_le(novo) and "seucanal" not in _tudo_que_a_tela_le(novo)
    c = novo.post("/api/canais", json={"nome": "Conversa com a Bia"}).json()
    assert c["identidade"]["nome"] == c["identidade"]["marca_dagua"] == "Conversa com a Bia" and c["identidade"]["arroba"] == ""
    assert "seucanal" not in _tudo_que_a_tela_le(novo)


def test_nome_comprido_cabe_no_campo_sem_partir_palavra(novo):
    i = _boas_vindas(novo, nome="Receitas da Vovó Ana e da Tia Clotilde do Interior")["identidade"]
    assert i["nome"] == i["marca_dagua"] == "Receitas da Vovó Ana e da Tia Clotilde"


def test_canal_que_ja_existe_nao_muda(app_isolado, cliente):
    """O canal antigo com o provisório gravado: a tela mostra vazio, o que está guardado e o que o motor lê é o mesmo."""
    velha = {"nome": "SEU CANAL", "arroba": "@seucanal", "marca_dagua": "SEU CANAL", "tela_final": False}
    config.salvar(dict(config.carregar(), canal_padrao="danilo", canais=[
        {"id": "danilo", "nome": "Danilo", "tipo": "motorista", "identidade": dict(velha)}]))
    na_tela = {"nome": "", "arroba": "", "marca_dagua": "", "tela_final": False}
    assert cliente.get("/api/canais").json()["canais"][0]["identidade"] == na_tela
    assert cliente.get("/api/config").json()["canais"][0]["identidade"] == na_tela
    cliente.put("/api/canais/danilo", json={"nome": "Danilo", "lote": {"cortes": 5}})       # salvou sem trocar o nome
    cliente.put("/api/config", json=cliente.get("/api/config").json())                      # a página salva tudo de volta
    cfg = config.carregar()
    assert cfg["canais"][0]["identidade"] == velha and canais.aplicar(cfg, "danilo")["marca_dagua"] == "SEU CANAL"
    # quem já tinha LIGADO a marca d'água com o provisório continua vendo o aviso de trocar o texto
    ap = cliente.get("/api/aparencia?canal=danilo").json()
    assert ap["marca_dagua"]["texto"] == ""
    ap["marca_dagua"] = {"mostrar": True, "texto": "SEU CANAL"}
    cliente.put("/api/aparencia?canal=danilo", json=ap)
    assert cliente.get("/api/aparencia?canal=danilo").json()["marca_dagua"] == {"mostrar": True, "texto": "SEU CANAL"}


def test_marca_dagua_de_um_canal_nunca_sai_com_o_nome_de_outro(novo):
    """O canal novo segue o estilo geral (o do canal padrão), mas a marca d'água é a dele; trocar o padrão não mistura."""
    ana = _boas_vindas(novo)["id"]
    ap = novo.get("/api/aparencia").json()
    ap["marca_dagua"]["mostrar"] = True
    novo.put(f"/api/aparencia?canal={ana}", json=ap)
    bia = novo.post("/api/canais", json={"nome": "Conversa com a Bia"}).json()["id"]

    def marcas():
        return {c: novo.get(f"/api/aparencia?canal={c}").json()["marca_dagua"] for c in (ana, bia)}
    certo = {ana: {"mostrar": True, "texto": "Receitas da Ana"}, bia: {"mostrar": True, "texto": "Conversa com a Bia"}}
    assert marcas() == certo
    novo.put("/api/canais/padrao", json={"id": bia})
    assert marcas() == certo
    novo.put("/api/canais/padrao", json={"id": ana})
    assert marcas() == certo
    assert novo.delete(f"/api/canais/{ana}").status_code == 200
    assert novo.get(f"/api/aparencia?canal={bia}").json()["marca_dagua"]["texto"] == "Conversa com a Bia"


@pytest.mark.parametrize("nome", ["Receitas da Ana", "Ateliê da Bruna e das Meninas", "Um nome de canal comprido demais para",
                                  "SUPERCALIFRAGILISTICOEXPIALIDOSO"])
def test_nome_comprido_cabe_inteiro_no_circulo_da_tela_final(app_isolado, tmp_path, monkeypatch, nome):
    """O nome agora vem preenchido: com mais de 12 letras, saía cortado ("RECEITAS DA") e por cima da borda."""
    from PIL import Image, ImageDraw
    escrito, original = [], ImageDraw.ImageDraw.text

    def text(self, xy, texto, *a, **k):
        escrito.append((texto, self.textbbox(xy, texto, font=k.get("font"), anchor=k.get("anchor"))))
        return original(self, xy, texto, *a, **k)
    monkeypatch.setattr(ImageDraw.ImageDraw, "text", text)
    img = Image.open(telafinal.gerar_sobreposicao({"nome_canal": nome, "arroba": "", "canal": "x", "canais": [
        {"id": "x", "nome": "X", "tipo": "vlog"}]}, tmp_path / "a.png"))
    linhas = [(t, b) for t, b in escrito if b[3] < 800]
    assert img.size == (1080, 1920) and " ".join(t for t, _ in linhas) == nome.upper()
    for t, (x0, y0, x1, y1) in linhas:                      # cada canto da linha fica dentro do círculo (centro 540, 600; raio 190)
        assert max((x - 540) ** 2 + (y - 600) ** 2 for x in (x0, x1) for y in (y0, y1)) < 182 ** 2, (t, x0, y0, x1, y1)
    escrito.clear()                                         # no canal de motorista, a tela final segue a da 1.7.3
    telafinal.gerar_sobreposicao({"nome_canal": nome, "arroba": "", "canal": "x", "canais": [
        {"id": "x", "nome": "X", "tipo": "motorista"}]}, tmp_path / "b.png")
    assert escrito[0][0] == nome.upper()[:12]


def test_nome_vazio_nao_desenha_nada(app_isolado, tmp_path):
    """Tela final e marca d'água são opcionais: ligadas sem nome nem @, saem só com o resto (nunca "SEU CANAL")."""
    from PIL import Image, ImageChops
    vazio = {"nome_canal": "", "arroba": ""}
    a = Image.open(telafinal.gerar_sobreposicao(vazio, tmp_path / "a.png")).convert("RGBA")
    b = Image.open(telafinal.gerar_sobreposicao(dict(vazio, nome_canal="Ana", arroba="@ana"), tmp_path / "b.png")).convert("RGBA")
    assert ImageChops.difference(a, b).getbbox() is not None          # com nome, desenha
    assert a.crop((0, 1350, 1080, 1920)).getchannel("A").getbbox() is None                    # a linha do @ fica limpa
    assert telafinal.gerar_identidade({"identidade": {"nome": "", "arroba": ""}}, tmp_path / "c.png") is None
    cfg = config.carregar()
    cfg["canais"] = [{"id": "x", "nome": "X", "tipo": "vlog", "identidade": dict(canais.IDENTIDADE_PADRAO)}]
    cfg.update(canal_padrao="x", canal_atual="x", aparencia={"marca_dagua": {"mostrar": True, "texto": ""}})
    assert config.aparencia(cfg)["marca_dagua"]["texto"] == ""


# ---- renomear o canal: "Viagens da Lulia" corrigido para "Viagens da Júlia" continuava "Lulia" no vídeo
def _renomear(cliente, cid: str, nome: str) -> dict:
    r = cliente.put(f"/api/canais/{cid}", json={"nome": nome})
    assert r.status_code == 200, r.text
    return r.json()["identidade"]


def test_renomear_leva_o_nome_no_video_e_a_marca(novo):
    cid = novo.post("/api/canais", json={"nome": "Viagens da Lulia"}).json()["id"]
    guardada = config.DADOS / "tela_final_sobreposicao.png"
    guardada.write_bytes(b"velha")
    i = _renomear(novo, cid, "Viagens da Júlia")
    assert (i["nome"], i["marca_dagua"], i["arroba"]) == ("Viagens da Júlia", "Viagens da Júlia", "")
    assert not guardada.exists()                                             # a tela final é refeita com o nome novo
    assert canais.aplicar(config.carregar(), cid)["nome_canal"] == "Viagens da Júlia"
    ap = novo.get(f"/api/aparencia?canal={cid}").json()
    assert ap["identidade"]["nome"] == ap["marca_dagua"]["texto"] == "Viagens da Júlia"


def test_renomear_nao_mexe_no_texto_que_a_pessoa_escreveu(novo):
    cid = novo.post("/api/canais", json={"nome": "Viagens da Lulia"}).json()["id"]
    novo.put(f"/api/canais/{cid}", json={"identidade": {"nome": "Lulia pelo mundo", "arroba": "@lulia"}})
    assert _renomear(novo, cid, "Viagens da Júlia") == {
        "nome": "Lulia pelo mundo", "arroba": "@lulia", "marca_dagua": "Viagens da Júlia", "tela_final": False}
    # apagou os dois: o próximo nome preenche; e nome comprido entra sem palavra pela metade, na ida e na volta
    novo.put(f"/api/canais/{cid}", json={"identidade": {"nome": "", "marca_dagua": "Fora do mapa"}})
    comprido = "Viagens da Júlia e da Tia Clotilde pelo Interior"
    i = _renomear(novo, cid, comprido)
    assert i["nome"] == "Viagens da Júlia e da Tia Clotilde pelo" and i["marca_dagua"] == "Fora do mapa"
    assert _renomear(novo, cid, "Curto")["nome"] == "Curto"


@pytest.mark.parametrize("padrao", [True, False])
def test_renomear_troca_tambem_a_marca_do_estilo_salvo(novo, padrao):
    """Quem já salvou o Estilo dos vídeos tem o texto da marca guardado lá: era ele que ia para o vídeo."""
    ana = _boas_vindas(novo, nome="Receitas da Ama")["id"]
    bia = novo.post("/api/canais", json={"nome": "Conversa com a Bya"}).json()["id"]
    cid, outro, nome = (ana, bia, "Receitas da Ana") if padrao else (bia, ana, "Conversa com a Bia")
    for c in (ana, bia):
        ap = novo.get(f"/api/aparencia?canal={c}").json()
        novo.put(f"/api/aparencia?canal={c}", json=dict(ap, marca_dagua=dict(ap["marca_dagua"], mostrar=True)))
    antes = novo.get(f"/api/aparencia?canal={outro}").json()["marca_dagua"]
    _renomear(novo, cid, nome)
    assert novo.get(f"/api/aparencia?canal={cid}").json()["marca_dagua"] == {"mostrar": True, "texto": nome}
    assert novo.get(f"/api/aparencia?canal={outro}").json()["marca_dagua"] == antes          # o outro canal não muda


def test_canal_de_motorista_so_muda_se_alguem_renomear(app_isolado, cliente):
    """O canal antigo com "SEU CANAL" gravado: salvar as outras opções não toca em nada; só o nome novo entra."""
    velha = {"nome": "SEU CANAL", "arroba": "@seucanal", "marca_dagua": "SEU CANAL", "tela_final": False}
    config.salvar(dict(config.carregar(), canal_padrao="danilo", canais=[
        {"id": "danilo", "nome": "Danilo", "tipo": "motorista", "identidade": dict(velha)}]))
    for corpo in ({"lote": {"cortes": 4}}, {"nome": "Danilo"}, {"tipo": "motorista"}):
        cliente.put("/api/canais/danilo", json=corpo)
        assert config.carregar()["canais"][0]["identidade"] == velha, corpo
    _renomear(cliente, "danilo", "Danilo P.")
    assert config.carregar()["canais"][0]["identidade"] == dict(velha, nome="Danilo P.", marca_dagua="Danilo P.")


# ---- a tela final nas cores da marca, com qualquer nome dentro do círculo
@pytest.mark.parametrize("nome", ["Ana", "Duda", "Marla", "Danilo", "Marina", "Wagnerm", "Fernanda", "Francisco", "Maria Luz",
                                  "WMWMWMWMWM", "Papo da Bia", "Achadinhos M", "Viagens da Lú"])
def test_nome_curto_nao_passa_da_borda_do_circulo(app_isolado, tmp_path, monkeypatch, nome):
    from PIL import Image, ImageDraw
    escrito, original = [], ImageDraw.ImageDraw.text

    def text(self, xy, texto, *a, **k):
        escrito.append((texto, self.textbbox(xy, texto, font=k.get("font"), anchor=k.get("anchor"))))
        return original(self, xy, texto, *a, **k)
    monkeypatch.setattr(ImageDraw.ImageDraw, "text", text)
    cfg = {"nome_canal": nome, "arroba": "@x", "canal": "x", "canais": [{"id": "x", "nome": "X", "tipo": "vlog"}]}
    img = Image.open(telafinal.gerar_sobreposicao(cfg, tmp_path / "a.png")).convert("RGBA")
    linhas = [(t, b) for t, b in escrito if b[3] < 800]
    assert " ".join(t for t, _ in linhas) == nome.upper()
    for t, (x0, y0, x1, y1) in linhas:                      # o anel branco começa a 181 do centro
        assert max((x - 540) ** 2 + (y - 600) ** 2 for x in (x0, x1) for y in (y0, y1)) < 176 ** 2, (t, x0, y0, x1, y1)
    assert img.getpixel((540, 440))[:3] == telafinal.GRAFITE and img.getpixel((280, 1060))[:3] == telafinal.CORAL
    # nada de roxo nem de rosa: em toda cor forte, o vermelho manda e o azul é o mais fraco (coral)
    fortes = {c[:3] for _, c in img.getcolors(1 << 24) if c[3] == 255 and max(c[:3]) - min(c[:3]) > 25}
    assert fortes and all(r >= g >= b for r, g, b in fortes)


def test_tela_final_do_canal_de_motorista_e_a_de_antes(app_isolado, tmp_path):
    from PIL import Image
    for nome in ("Marina", "Receitas da Ana"):
        cfg = {"nome_canal": nome, "arroba": "@x", "canal": "x", "canais": [{"id": "x", "nome": "X", "tipo": "motorista"}]}
        img = Image.open(telafinal.gerar_sobreposicao(cfg, tmp_path / "a.png")).convert("RGBA")
        assert img.getpixel((540, 440)) == (25, 10, 50, 255) and img.getpixel((280, 1060)) == (255, 60, 120, 255)


# ---------------------------------------------------------------- I5: nomes liberados
def test_nome_recusado_diz_o_que_pode(novo):
    cid = _boas_vindas(novo)["id"]
    for nome in ("Dona Marlene 2", "Bia!", "@bia", ""):
        r = novo.post(f"/api/canais/{cid}/nomes_liberados", json={"nome": nome})
        assert r.status_code == 400 and r.json()["detail"] == "Use só letras, sem número nem símbolo. Ex.: Marlene"


def test_canal_novo_herda_os_nomes_liberados(novo):
    ana = _boas_vindas(novo)["id"]
    bia = novo.post("/api/canais", json={"nome": "Conversa com a Bia"}).json()["id"]
    assert novo.get(f"/api/canais/{bia}/nomes_liberados").json()["nomes"] == ["Ana Paula", "Ana"]
    # é uma cópia: mexer num canal não mexe no outro
    assert novo.post(f"/api/canais/{bia}/nomes_liberados", json={"nome": "Bia"}).json()["nomes"][-1] == "Bia"
    assert novo.get(f"/api/canais/{ana}/nomes_liberados").json()["nomes"] == ["Ana Paula", "Ana"]

    pal = [[k * 0.5, k * 0.5 + 0.4, w, 0.95] for k, w in enumerate("oi eu sou a Ana e hoje a Bia e a Fernanda chegaram".split())]
    v = {"id": "V1", "transcricao": {"palavras": pal, "segmentos": []}}
    c = {"id": "C1", "trechos": [{"video": "V1", "inicio": 0.0, "fim": 7.0}]}
    heuristica._ocultar(c, {"V1": v}, pipeline.cfg_do_lote({"canal": bia}))
    assert [x["texto"] for x in c["ocultar"] if x["acao"] == "bipar"] == ["Fernanda"]


# ---------------------------------------------------------------- o que o Claude lê no pedido, e o aviso do fim da análise
@pytest.mark.parametrize("tipo,titulo", [("vlog", "PEDIDO DE QUEM CUIDA DO CANAL"), ("motorista", "PEDIDO DA DONA DO CANAL")])
def test_pedido_do_lote_no_prompt(app_isolado, monkeypatch, tipo, titulo):
    config.salvar(dict(config.carregar(), canal_padrao="c1", canais=[{"id": "c1", "nome": "C", "tipo": tipo}]))
    cfg = pipeline.cfg_do_lote({"canal": "c1", "opcoes": {"pedido": "só a história do bolo"}})
    assert cfg["pedido"] == "só a história do bolo" and json.dumps(cfg["pedido"]) == json.dumps("só a história do bolo")
    lidos = []

    def falso(cfg, sistema, *a, **k):
        lidos.append(sistema)
        return {"cortes": [{"titulo_gancho": "X", "trechos": [{"video": "V1", "inicio": 0, "fim": 2}]}], "avaliacoes": []}
    monkeypatch.setattr(selecionar, "chamar_claude", falso)
    monkeypatch.setattr(selecionar, "_transcricoes", lambda *a: "V1 ...")
    videos = [{"id": "V1", "duracao": 60, "transcricao": {"segmentos": [], "palavras": []}}]
    cortes = [dict(c, id="C1", descricao="") for c in selecionar.escolher(videos, cfg, "regras")]
    selecionar.criticar(cortes, videos, cfg, "regras")
    assert len(lidos) == 2 and all(f"=== {titulo} PARA ESTE LOTE" in t and "história do bolo" in t for t in lidos)
    assert not any("PEDIDO D" in t.replace(titulo, "") for t in lidos)


def test_mensagens_sem_genero(app_isolado, monkeypatch):
    """Nada de "logada": quem usa pode ser qualquer pessoa."""
    textos = [json.dumps(musica_yt.FONTES_LIVRES, ensure_ascii=False)]
    for navegador in (None, "edge"):
        config.salvar(dict(config.carregar(), cookies_navegador=navegador or ""))
        monkeypatch.setattr(memes, "_rodar_yt", lambda *a, **k: (1, "ERROR: Sign in to confirm you're not a bot"))
        monkeypatch.setattr(musica_yt, "_yt", lambda *a, **k: (1, "ERROR: Sign in to confirm you're not a bot"))
        monkeypatch.setattr(pipeline, "_rodar_ytdlp", lambda *a, **k: (1, ["ERROR: Sign in to confirm you're not a bot"]))
        for chamada in (lambda: memes.baixar_trecho("https://exemplo.com/x", 1, 3, "som", config.DADOS),
                        lambda: musica_yt.buscar("uma música"), lambda: musica_yt.previa("abcdefghijk"),
                        lambda: pipeline._baixar_ytdlp("https://exemplo.com/x", config.DADOS, "1080p")):
            with pytest.raises(Exception) as e:
                chamada()
            textos.append(str(e.value))
        fid = musica_yt.baixar("abcdefghijk")                    # este baixa em segundo plano: o erro fica na faixa
        fim = time.time() + 30
        while not musica_yt._ler_indice()[fid]["erro"] and time.time() < fim:
            time.sleep(0.05)
        textos.append(musica_yt._ler_indice()[fid]["erro"])
    assert len(textos) == 11 and all("conta" in t for t in textos)
    assert not [t for t in textos if "logad" in t.lower()]


# ---------------------------------------------------------------- F10: contato nunca vira título, descrição nem capítulo
@pytest.mark.parametrize("dado", ["11 9 8765 4321", "3456-7890", "fulana@exemplo.com.br", "doces arroba gmail ponto com"])
def test_contato_dito_na_fala_nunca_e_escrito(app_isolado, monkeypatch, dado):
    """Nos canais que não são de motorista (o do Danilo continua com os títulos da 1.7.3)."""
    import copy

    from cortes_app import capitulos, pausas
    canal = "receitas"
    config.salvar(dict(config.carregar(), canal_padrao=canal, canais=[{"id": canal, "nome": "Canal", "tipo": "vlog"}]))
    monkeypatch.setattr(pausas, "energia", lambda *a, **k: None)
    monkeypatch.setattr(pausas, "fala_vad", lambda *a, **k: [])
    monkeypatch.setattr(pipeline, "_previa_e_marcar", lambda *a, **k: None)
    falas = [f"Gente, o telefone é {dado}, me chama agora, eu não acredito!", "Foi a cena mais engraçada da minha vida, juro!",
             "Eu nunca vou esquecer desse dia, que vergonha!", "Hoje eu vou mostrar a reforma da minha casa inteira.",
             "Gastei 2000 reais em tudo e valeu a pena.", "Caraca, olha como ficou linda essa cozinha!"]
    videos = []
    for n in range(1, 5):
        t, pal, seg = 0.5, [], []
        for fala in falas:
            ini = t
            for w in fala.split():
                pal.append([round(t, 2), round(t + 0.3, 2), w, 0.95])
                t += 0.36
            seg.append({"ini": ini, "fim": round(t, 2), "texto": fala})
            t += 0.5
        videos.append({"id": f"V{n}", "nome": f"v{n}.mp4", "caminho": f"/nao/existe/v{n}.mp4", "duracao": t + 1, "vertical": False,
                       "gravado_em": f"2026-12-10T1{n}:00:00", "transcricao": {"palavras": pal, "segmentos": seg, "duracao": t + 1},
                       "reacoes": [], "rostos": [], "transcricao_chave": None, "hilights": []})
    escrito = []
    for modo in ("cortes", "edicao"):
        def preparar(lote, dados, cfg):
            dados["videos"] = [{k: v[k] for k in ("id", "nome", "caminho", "duracao", "vertical")} for v in videos]
            pipeline.gravar_lote(lote, dados)
            return copy.deepcopy(videos)
        monkeypatch.setattr(pipeline, "_preparar_videos", preparar)
        (config.LOTES / modo).mkdir(parents=True, exist_ok=True)
        pipeline.gravar(modo, "lote.json", {"id": modo, "nome": "L", "criado": 1.0e9, "modo": modo, "canal": canal, "arquivos": [],
                                            "formato": "vertical", "links": [], "opcoes": {"acesso_claude": "offline"}})
        pipeline.analisar(modo)
        plano = pipeline.ler(modo, "plano.json")
        for c in [plano["edicao"]] if modo == "edicao" else plano["cortes"] + plano["sugestoes"]:
            escrito += [c.get("titulo_gancho"), c.get("descricao"), *(c.get("titulos") or []), *(c.get("ganchos_alternativos") or [])]
            if modo == "edicao":
                sem_nome = {**c, "trechos": [{k: x for k, x in t.items() if k != "capitulo"} for t in c["trechos"]]}
                cfg = pipeline.cfg_do_lote(pipeline.ler(modo, "lote.json"))
                trs = {v["id"]: v["transcricao"] for v in videos}
                escrito += [x["titulo"] for i in (c, sem_nome) for x in capitulos.montar(i, trs, cfg)["lista"]]
    escrito = [t for t in escrito if t]
    assert len(escrito) > 8 and not [t for t in escrito if heuristica.norm(dado).split()[0] in heuristica.norm(t).split()
                                     or privacidade.tem_contato(t)], escrito
