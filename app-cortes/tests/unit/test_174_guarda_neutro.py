"""1.7.4 — TESTE-GUARDA: o app instalado do zero não pode ter cara de app para motoristas nem do Danilo.

1. Caminho completo de um canal neutro (pipeline.analisar, o mesmo que a fila chama), Cortes e Edição completa, Sem IA,
   com falas FICTÍCIAS de receita, podcast e vlog que não têm nenhuma palavra de motorista (roteiros_neutros.py). Tudo o
   que o app escreve é conferido: títulos, alternativos, descrição, hashtags, etiquetas, capítulos, selos, pop-ups,
   comentário no vídeo e para fixar, agenda, avisos e registro do lote. Palavra que veio da própria fala não conta.
2. O mesmo caminho COM IA: o pedido que iria para o Claude (nada sai do PC no teste) e o que sobra do modo sem IA.
3. Varredura dos textos do motor (cortes_app/*.py e as listas que o app traz) e da tela (web/src): vocabulário de
   motorista só onde a lista permitida, explícita e com o motivo, deixa.

Se falhar: um texto de motorista entrou num lugar que qualquer canal vê. O certo é deixar o texto neutro ou mostrá-lo
só no canal de motorista (canais.eh_motorista no motor, recursos.motorista na tela). A lista permitida é a última opção,
sempre com o porquê; entrada que não serve mais também falha, para a lista não virar um lugar onde tudo passa.
"""
import ast
import copy
import csv
import json
import re
from pathlib import Path

import pytest

import roteiros_neutros
from cortes_app import (canais, canal_opcoes, capitulos, comentario, config, editor_api, efeitos, heuristica, legendas,
                        pausas, pipeline, renderizar, selecionar, textos)

APP = Path(__file__).resolve().parents[2]
WEB = APP / "web" / "src"

# O vocabulário proibido em texto que QUALQUER canal vê. "rodando" sozinho fica de fora da varredura do código (o app
# diz "3 lotes rodando"); no texto gerado para o vídeo ele conta sempre.
_COMUM = (r"motorist\w*|\bcorrid(?:a|as|inha\w*|ona)\b|#corrida\w*|\bpassageir\w*|\buber\b|#\w*uber\w*|(?<!:)\b99(?:\s?pop)?\b(?!:)|"
          r"noventa e nove|\bin ?driver?\b|\bcabify\b|\bcomfort\b|aplicativos? de (?:transporte|corrida)|\brod(?:ei|amos)\b|"
          r"\bdanil+\w*|\bmercedes\b|#?\bdin[âa]mico\b|\bfatur(?:ei|ou|ar|ado|amos|amento\w*)\b|\bnovelinh\w*|"
          r"\bquilometrag\w*|\bgasolina\b|\babastec\w*|\bquanto eu fiz\b")
VOCAB_VIDEO = re.compile(_COMUM + r"|\baplicativ\w*|\bapp\b|\brod(?:ando|ar|ou|ad[oa]s?)\b|\bfaturad\w*|\bkm\b|quil[ôo]metr\w*|"
                                  r"\bvolante\b|\bestradas?\b|\bcarros?\b|\btr[âa]nsito\b|\bpainel\b|\bna rua\b|\bgopro\b|"
                                  r"\bviagens?\b|\bcdb\b|\btesouro direto\b|🚗|🚕|⛽", re.I)
VOCAB_TELA = re.compile(_COMUM + r"|(?:dia|horas?|tempo|km) rodand\w*|\brodando (?:de|na rua|pela|por a[íi])\b|"
                                 r"\b(?:para|pra) rodar\b|\bvoc[êe] roda\b", re.I)


def acusados(texto: str, fala: str = "", rx=VOCAB_VIDEO) -> list:
    """Palavras de motorista em `texto` que a pessoa NÃO disse (a fala dela pode ter "corrida de rua", "5 km"…)."""
    dito = f" {heuristica.norm(fala)} "
    return [m.group(0) for m in rx.finditer(str(texto or "")) if f" {heuristica.norm(m.group(0))} " not in dito]


# ================================================================== 1. o caminho completo, sem IA
CANAL = "meu_canal"          # o canal que o app cria sozinho na instalação nova


@pytest.fixture
def novo(app_isolado, monkeypatch):
    """Instalação nova (sem config.json) e sem mídia de verdade: só o que lê o arquivo de vídeo é trocado."""
    import shutil
    shutil.rmtree(config.DADOS / "canais", ignore_errors=True)
    config.CONFIG_FILE.unlink(missing_ok=True)
    monkeypatch.setattr(pausas, "energia", lambda *a, **k: None)
    monkeypatch.setattr(pausas, "fala_vad", lambda *a, **k: [])
    monkeypatch.setattr(pipeline, "_previa_e_marcar", lambda *a, **k: None)
    assert not canais.eh_motorista(config.carregar(), CANAL)
    return app_isolado


def _analisar(monkeypatch, videos: list, modo: str, canal: str = CANAL, nome: str = "", **opcoes) -> str:
    """Cria o lote e roda a análise inteira. `videos`: o que a transcrição entregaria."""
    def preparar(lote, dados, cfg):
        dados["videos"] = [{k: v[k] for k in ("id", "nome", "caminho", "duracao", "vertical", "gravado_em")} for v in videos]
        pipeline.gravar_lote(lote, dados)
        return copy.deepcopy(videos)
    monkeypatch.setattr(pipeline, "_preparar_videos", preparar)
    lote = nome or f"lote_{modo}"
    (config.LOTES / lote).mkdir(parents=True, exist_ok=True)
    pipeline.gravar(lote, "lote.json", {
        "id": lote, "nome": "Lote de teste", "criado": 1.0e9, "modo": modo, "canal": canal,
        "formato": "horizontal" if modo == "edicao" else "vertical", "arquivos": [], "links": [],
        "opcoes": {"acesso_claude": "offline", **opcoes}})
    pipeline.analisar(lote)
    return lote


def _strings(x, onde=""):
    """Todos os textos de um JSON: [(caminho, texto)]."""
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _strings(v, f"{onde}.{k}")
    elif isinstance(x, list):
        for n, v in enumerate(x):
            yield from _strings(v, f"{onde}[{n}]")
    elif isinstance(x, str) and x:
        yield onde, x


# nome interno do tipo de história ("publico_faturamento"): nunca aparece na tela nem no vídeo
_INTERNAS = re.compile(r"\.tipo_historia$|\.caminho$|\.arquivo$")


def _o_que_o_app_escreveu(lote: str, videos: list, canal: str = CANAL) -> list:
    """[(onde, texto)]: o plano inteiro, os avisos, o registro e o que é montado a partir do plano na hora de gerar."""
    plano = pipeline.ler(lote, "plano.json")
    dados = pipeline.ler(lote, "lote.json")
    cfg = pipeline.cfg_do_lote(dados)
    trs = {v["id"]: v["transcricao"] for v in videos}
    motorista = canais.eh_motorista(cfg, canal)
    out = [(o, t) for nome in ("plano.json", "lote.json", "status.json")
           for o, t in _strings(pipeline.ler(lote, nome), nome) if not _INTERNAS.search(o)]
    registro = config.LOTES / lote / "log.txt"
    if registro.is_file():
        out.append(("log.txt", registro.read_text(encoding="utf-8")))
    itens = [plano["edicao"]] if plano["modo"] == "edicao" else plano["cortes"] + (plano.get("sugestoes") or [])
    prontos = config.LOTES / lote / "prontos"
    prontos.mkdir(exist_ok=True)
    for c in itens:
        onde = f"{lote}/{c['id']}"
        out += list(_strings(comentario.do_item(c, cfg, canal, lote), f"{onde}/comentário para fixar"))
        ws = [w for t in c["trechos"] for w in trs[t["video"]]["palavras"] if t["inicio"] <= w[0] < t["fim"]]
        for tp, valor in efeitos.achar_dinheiro(ws, espaco=0.0):
            rotulo, ganho = efeitos.rotulo_dinheiro(ws, tp, motorista)
            out.append((f"{onde}/pop-up de dinheiro", f"{'+' if ganho else ''}{valor} {rotulo}"))
        out += [(f"{onde}/pop-up de número", f"{valor} {rotulo}") for _, valor, rotulo in efeitos.achar_numeros(ws, 0.0, motorista)]
        auto = renderizar._comentario_auto(c, c["trechos"], trs, {}, set(), [], motorista)
        out.append((f"{onde}/comentário no vídeo", (auto or {}).get("texto", "")))
        out += [(f"{onde}/selo", s) for _, s in renderizar._selos_do_corte(c, [], 0.0) or []]
        out.append((f"{onde}/selo da série", renderizar._serie_do_lote(cfg, c)))
        if plano["modo"] == "edicao":
            caps = capitulos.montar(c, trs, cfg)
            out += [(f"{onde}/capítulo", x["titulo"]) for x in caps["lista"]] + [(f"{onde}/capítulos", caps["aviso"])]
            c["descricao_final"] = pipeline._com_capitulos(c, c["descricao"], trs, cfg, 600.0)
        c["arquivo"] = str(prontos / f"{c['id']}.mp4")          # como se já estivesse gerado: a agenda para postar
        Path(c["arquivo"]).write_bytes(b"x")
        if plano["modo"] == "edicao":
            c.pop("hashtags", None)                            # a agenda monta as hashtags do canal
    pipeline.gravar(lote, "plano.json", plano)
    out += list(_strings(pipeline._agenda(lote, cfg), "agenda"))
    with open(prontos / "agenda.csv", encoding="utf-8-sig", newline="") as f:
        out += [("agenda.csv", ";".join(linha)) for linha in csv.reader(f, delimiter=";")]
    return out


# a marca de HiLight só existe em arquivo de GoPro: a etiqueta diz o que o app leu no arquivo da pessoa
_MARCA_GOPRO = re.compile(r"marcado na gopro \(hilight\)", re.I)


def _conferir(escrito: list, fala: str) -> None:
    limpos = [(onde, _MARCA_GOPRO.sub("", t or "")) for onde, t in escrito]
    ruins = [f"{onde}: {t!r} → {acusados(t, fala)}" for onde, t in limpos if acusados(t, fala)]
    assert not ruins, "texto de motorista num canal que não é de motorista:\n" + "\n".join(ruins)
    # a descrição do post em CAIXA ALTA com KKKKK é o jeito do canal do Danilo; nos outros, a frase como foi dita
    gritos = [f"{onde}: {t!r}" for onde, t in limpos if re.search(r"k{4,}", t, re.I) or (onde.endswith(".descricao") and t.isupper())]
    assert not gritos, "descrição aos gritos:\n" + "\n".join(gritos)


def test_as_falas_do_teste_nao_tem_vocabulario_de_motorista():
    """Se tivessem, uma palavra vinda do app passaria como se fosse da fala. (O vlog fala em "5 km", de propósito.)"""
    for tema in roteiros_neutros.FALAS:
        achou = set(x.lower() for x in acusados(roteiros_neutros.fala(tema)))
        assert achou <= ({"km"} if tema == "vlog" else set()), (tema, achou)


@pytest.mark.parametrize("tema", sorted(roteiros_neutros.FALAS))
@pytest.mark.parametrize("modo", ["cortes", "edicao"])
def test_caminho_completo_neutro_sem_ia(novo, monkeypatch, tema, modo):
    vids = roteiros_neutros.videos(tema, 1800.0)
    lote = _analisar(monkeypatch, vids, modo)
    plano = pipeline.ler(lote, "plano.json")
    escrito = _o_que_o_app_escreveu(lote, vids)
    _conferir(escrito, roteiros_neutros.fala(tema))
    # e o caminho rodou mesmo, no modo Sem IA: tem título, descrição e comentário para fixar em tudo
    assert pipeline.ler(lote, "lote.json")["avaliador"] == "heuristica"
    if modo == "cortes":
        assert plano["cortes"] and all(c["titulo_gancho"] and c["descricao"] for c in plano["cortes"])
    else:
        assert len(plano["edicao"]["titulos"]) == 3 and plano["edicao"]["descricao"] and plano["edicao"]["trechos"]
    assert any(o.endswith("comentario_fixar") and t for o, t in escrito)
    assert any(o.startswith("agenda") for o, _ in escrito)


@pytest.mark.parametrize("tema", sorted(roteiros_neutros.FALAS))
def test_caminho_completo_neutro_com_longos_sugestoes_e_versao_curta(novo, monkeypatch, tema):
    """As opções que qualquer canal pode ligar (longos, "Mais sugestões", série) não trazem texto de motorista."""
    cfg = config.carregar()
    c = canais.canal(cfg, CANAL)
    c["lote"] = dict(c.get("lote") or {}, longos=2, mais_sugestoes=True)
    config.salvar(cfg)
    vids = roteiros_neutros.videos(tema, 1800.0)
    # as mesmas gravações em mais dias: enche os 5 cortes, as reservas e as "Outras sugestões"
    for n in range(2):
        for v in roteiros_neutros.videos(tema, 1800.0):
            vids.append(dict(v, id=f"V{len(vids) + 1}", caminho=f"/nao/existe/{tema}_{len(vids) + 1}.mp4",
                             gravado_em=f"2026-12-{11 + n}T{9 + len(vids):02d}:00:00"))
    _conferir(_o_que_o_app_escreveu(_analisar(monkeypatch, vids, "cortes", nome="varios"), vids), roteiros_neutros.fala(tema))
    lote = _analisar(monkeypatch, vids, "edicao", nome="curta", destino="os_dois")
    _conferir(_o_que_o_app_escreveu(lote, vids), roteiros_neutros.fala(tema))


@pytest.mark.parametrize("tema", sorted(roteiros_neutros.FALAS))
def test_caminho_completo_neutro_com_rosto_risada_e_marca(novo, monkeypatch, tema):
    """O que depende da imagem e do som também escreve: "Começa sem ninguém na câmera (só o painel/estrada…)" saía para
    qualquer canal. Aqui o rosto some no começo de cada gravação, há risadas, marca de HiLight e "marca essa" falado."""
    vids = roteiros_neutros.com_sinais(roteiros_neutros.videos(tema, 1800.0))
    for modo in ("cortes", "edicao"):
        lote = _analisar(monkeypatch, vids, modo, nome=f"sinais_{modo}")
        escrito = _o_que_o_app_escreveu(lote, vids)
        _conferir(escrito, roteiros_neutros.fala(tema))
        if modo == "cortes":
            tudo = " ".join(t for _, t in escrito)
            assert "Risadas · pico de áudio" in tudo and "Marcado na" in tudo


def test_aviso_de_comeco_sem_rosto_nao_fala_de_estrada():
    v = {"id": "V1", "rostos": [(float(t), 0) for t in range(60)], "transcricao": roteiros_neutros.transcricao(
        ["Olha só que resultado bonito ficou aqui hoje!", "Eu não esperava que desse tão certo assim."] * 4)}
    textos_ = {}
    for neutro in (True, False):
        vid = dict(copy.deepcopy(v), _neutro=neutro)
        vid["_fs"] = heuristica.frases(vid["transcricao"], tema=None if neutro else "motorista", neutro=neutro)
        c = {"trechos": [{"video": "V1", "inicio": 0.4, "fim": 25.0}], "longo": False}
        heuristica._puxar_inicio(c, {"V1": vid})
        textos_[neutro] = c.get("avisos")
    assert textos_[True] == ["Começa sem ninguém na câmera (só paisagem ou objetos nos primeiros segundos)."]
    assert textos_[False] == ["Começa sem ninguém na câmera (só o painel/estrada nos primeiros segundos)."]


def test_edicao_sem_ia_tira_os_titulos_da_fala(novo, monkeypatch):
    """G1: a Edição completa sem IA dava "Um dia inteiro como motorista de aplicativo" para qualquer canal."""
    esperado = {"receita": "Como fazer um bolo de cenoura fofinho com cobertura de chocolate",
                "podcast": "Começar do zero: a conversa completa",
                "vlog": "Gastei 25 reais no café da manhã e valeu cada centavo"}
    for tema, titulo in esperado.items():
        vids = roteiros_neutros.videos(tema, 1800.0)
        ed = pipeline.ler(_analisar(monkeypatch, vids, "edicao", nome=f"ed_{tema}"), "plano.json")["edicao"]
        assert ed["titulos"][0] == ed["titulo"] == titulo
        assert len(set(ed["titulos"])) == 3 and all(len(t) <= textos.LIMITE_TITULO_EDICAO for t in ed["titulos"])
        dito = heuristica.norm(roteiros_neutros.fala(tema))
        for t in ed["titulos"][1:]:                       # os outros são frases ditas no vídeo, palavra por palavra
            assert heuristica.norm(t) in dito.replace("chuta ai ", "chuta "), t


def test_edicao_sem_fala_boa_usa_a_reserva_neutra(novo, monkeypatch):
    vids = roteiros_neutros.videos("receita", 1800.0)[:1]
    vids[0]["transcricao"] = roteiros_neutros.transcricao(["Oi.", "Então.", "É isso.", "Tá bom."])
    ed = pipeline.ler(_analisar(monkeypatch, vids, "edicao"), "plano.json")["edicao"]
    assert ed["titulos"] == textos.EDICAO_RESERVA["titulos"] and ed["descricao"] == textos.EDICAO_RESERVA["descricao"]
    assert not acusados(" ".join(ed["titulos"] + [ed["descricao"]]))


def test_titulo_da_edicao_nunca_leva_dado_de_outra_pessoa(novo, monkeypatch):
    """O título é público: nome de terceiro, palavrão, endereço e telefone ficam de fora (o vídeo já os esconde)."""
    vids = roteiros_neutros.videos("receita", 1800.0)[:1]
    ruins = ["A minha vizinha se chama Fulaneide e a Fulaneide mora aqui do lado há dez anos!",
             "Que porra de forno é esse, não esquenta nunca!",
             "O meu telefone é 11 98765 4321, pode me ligar quando quiser!",
             "Eu moro na Rua das Flores Amarelas número 123, no centro!"]
    vids[0]["transcricao"] = roteiros_neutros.transcricao(ruins + ["O bolo ficou pronto e está muito bonito!"])
    ed = pipeline.ler(_analisar(monkeypatch, vids, "edicao"), "plano.json")["edicao"]
    publico = heuristica.norm(" ".join(ed["titulos"] + [ed["descricao"]]))
    for x in ("fulaneide", "porra", "98765", "flores amarelas"):
        assert x not in publico, (x, ed["titulos"], ed["descricao"])
    assert ed["titulos"][0] == "O bolo ficou pronto e está muito bonito!"


# o que pode e o que não pode aparecer ESCRITO num canal que não é de motorista (nomes e números inventados)
PODE_ESCREVER = [
    "A Torre Eiffel é muito maior do que eu pensava!", "O Cristo Redentor é lindo demais visto daqui!",
    "Chegamos em Paraty e olha essa rua de pedra!", "O YouTube me pagou 300 reais esse mês!",
    "O TikTok derrubou o meu vídeo!", "O WhatsApp parou de funcionar bem na hora!", "O Corinthians ganhou de 3 a 0!",
    "A FIFA proibiu isso há 10 anos!", "O Minecraft mudou a minha vida!", "A Bahia é o melhor lugar do mundo!",
    "Bem-vindos a Porto Alegre, pessoal!", "O iPhone caiu na água e voltou!", "O Natal desse ano vai ser diferente!",
    "A receita da minha vó leva 3 ovos!", "O segredo está na farinha de trigo!", "Essa estrada tem 300 km de curva!",
    "Eu gastei 25 reais no café da manhã!"]
NAO_PODE_ESCREVER = [
    "Eu moro na Rua das Flores", "Eu moro na rua das flores número quarenta e cinco", "Fica na avenida Brasil, 1500",
    "A gente mora no condomínio Bela Vista", "Meu telefone é 11 98765 4321", "O meu zap é nove oito sete",
    "Quem quiser bolo o telefone é 11 9 8765 4321", "Anota aí: 9 8765-4321!",
    "Liga no 3456-7890 e faz o seu pedido!", "Manda tudo para fulana@exemplo.com.br!",
    "O meu CPF é um dois três", "Que merda é essa!", "O cara ganhava 2 mil de salário!"]
NOME_DE_GENTE = [
    "A Fulaneide mora aqui do lado!", "Fernanda mora aqui do lado!", "O meu primo Wanderlei caiu da cadeira!",
    "Dona Cida trouxe um bolo pra gente!", "O João chegou atrasado!", "Seu Ariovaldo consertou o portão!"]


def test_frase_publica_barra_dado_e_nome_sem_perder_lugar_nem_marca():
    canal = {"id": "papo", "nome": "Papo na varanda", "tipo": "vlog"}
    cfg = {"canal": "papo", "canais": [canal]}
    assert [t for t in PODE_ESCREVER if not heuristica.frase_publica(t, cfg)] == []
    assert [t for t in NAO_PODE_ESCREVER + NOME_DE_GENTE if heuristica.frase_publica(t, cfg)] == []
    # canal de entrevista ("Esconder nomes" desligado) ou cena encenada: o nome pode; endereço, telefone e palavrão, nunca
    for livre in ({**cfg, "ocultar_nomes": False}, {**cfg, "cenas_encenadas": True}):
        assert [t for t in NOME_DE_GENTE if not heuristica.frase_publica(t, livre)] == []
        assert [t for t in NAO_PODE_ESCREVER if heuristica.frase_publica(t, livre)] == []
    # nome liberado no canal
    com_nome = {"canal": "papo", "canais": [{**canal, "nomes_liberados": ["Fulaneide", "Dona Cida"]}]}
    assert heuristica.frase_publica(NOME_DE_GENTE[0], com_nome) and heuristica.frase_publica(NOME_DE_GENTE[3], com_nome)
    assert not heuristica.frase_publica(NOME_DE_GENTE[2], com_nome)


# as frases mais fortes de cada gravação são justamente as que não podem sair
SENSIVEIS = [
    ["Eu moro na Rua das Flores, 123, bem no centro!", "Hoje eu vou mostrar a reforma da minha casa inteira.",
     "Caraca, olha como ficou linda essa cozinha!", "Gastei 2000 reais em tudo e valeu a pena.",
     "Não é fácil reformar sozinho, mas eu consegui.", "Olha isso, a parede nova ficou perfeita!"],
    ["Meu Deus, a Fulaneide caiu da cadeira e todo mundo riu!", "Foi a cena mais engraçada da minha vida, juro!",
     "Eu nunca vou esquecer desse dia, que vergonha!", "Ela levantou rindo e pediu mais um pedaço de bolo.",
     "Gente, eu não acredito que isso foi gravado!", "No fim todo mundo se abraçou."],
    ["Meu telefone é 11 98765 4321, me chama agora!", "Eu faço bolo por encomenda faz três anos.",
     "Chuta quanto eu ganhei no primeiro mês?", "Ganhei 300 reais e achei que era muito dinheiro!",
     "Não é fácil começar do zero, mas dá certo.", "Hoje eu vivo só disso, eu não acredito!"],
    ["Fernanda errou a receita e o forno explodiu!", "Que susto, meu Deus, foi fumaça para todo lado!",
     "Olha o estado dessa cozinha, gente!", "A gente limpou tudo em 2 horas de trabalho.",
     "Que porra de forno é esse, não esquenta nunca!", "No final deu tudo certo e a gente riu muito."]]
ESCONDIDO = ("fulaneide", "fernanda", "flores", "98765")


def _publicado(lote: str, videos: list) -> str:
    """Tudo o que vai para fora com o vídeo: títulos, ganchos, descrições, hashtags e capítulos (com e sem nome dado
    pelo roteiro), nos cortes, nas sugestões e na edição."""
    plano = pipeline.ler(lote, "plano.json")
    cfg = pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json"))
    trs = {v["id"]: v["transcricao"] for v in videos}
    out = []
    for c in ([plano["edicao"]] if plano["modo"] == "edicao" else plano["cortes"] + (plano.get("sugestoes") or [])):
        out += [c.get("titulo_gancho") or "", c.get("descricao") or "", c.get("hashtags") or "",
                *(c.get("titulos") or []), *(c.get("ganchos_alternativos") or [])]
        if plano["modo"] == "edicao":
            for item in (c, {**c, "trechos": [{k: x for k, x in t.items() if k != "capitulo"} for t in c["trechos"]]}):
                out += [x["titulo"] for x in capitulos.montar(item, trs, cfg)["lista"]]
    return heuristica.norm(" | ".join(out))


@pytest.mark.parametrize("modo", ["cortes", "edicao"])
def test_texto_que_vai_a_publico_nunca_leva_dado_nem_nome_de_ninguem(novo, monkeypatch, modo):
    vids = roteiros_neutros.videos(SENSIVEIS, 1800.0)
    publico = _publicado(_analisar(monkeypatch, vids, modo), vids)
    # palavrão: fora do título, da descrição e dos capítulos do YouTube (nos cortes curtos o app já tinha a própria regra)
    assert not [x for x in ESCONDIDO + (("porra",) if modo == "edicao" else ()) if x in publico], publico
    # e continua saindo da fala: não virou tudo reserva
    assert sum(heuristica.norm(textos.limpar(f, 30)) in publico for g in SENSIVEIS for f in g) >= 3, publico


@pytest.mark.parametrize("modo", ["cortes", "edicao"])
def test_botao_esconder_nomes_do_canal_chega_ate_o_titulo(novo, monkeypatch, modo):
    """Canal de entrevista: com "Esconder nomes" desligado o nome do convidado pode ir para o título; o endereço, nunca."""
    vids = roteiros_neutros.videos([[SENSIVEIS[0][0], *SENSIVEIS[1]]], 1800.0)
    com = _publicado(_analisar(monkeypatch, vids, modo, nome=f"ligado_{modo}"), vids)
    canal_opcoes.salvar(CANAL, {"ocultar_nomes": False})
    sem = _publicado(_analisar(monkeypatch, vids, modo, nome=f"desligado_{modo}"), vids)
    assert "fulaneide" not in com and "fulaneide" in sem, sem
    assert "flores" not in com + sem


def test_palavrao_no_gancho_dos_cortes_segue_como_sempre(novo):
    cfg = dict(config.carregar(), canal=CANAL)
    fala = "Caralho, eu não acredito que deu certo!"
    assert not heuristica.frase_publica(fala, cfg) and heuristica.frase_publica(fala, cfg, palavrao=True)
    assert editor_api._gancho_sem_ia(fala, cfg) == "Caralho, eu não acredito que deu certo!"


# a palavra que é muleta sai; a mesma palavra dizendo alguma coisa fica ("O cara da loja" virava "O da loja")
MULETAS = {
    "Cara, eu não acredito nisso!": "Eu não acredito nisso!", "Mano, que jogada foi essa!": "Que jogada foi essa!",
    "Olha isso, mano, que lindo!": "Olha isso, que lindo!", "Tipo assim, eu nunca vi nada igual!": "Eu nunca vi nada igual!",
    "Ficou bom demais, né?": "Ficou bom demais", "Chuta aí quanto eu ganhei?": "Chuta quanto eu ganhei?",
    "E aí, galera, tudo bem?": "Tudo bem?", "Aí apareceu um cachorro do nada!": "Apareceu um cachorro do nada!",
    "Bom, eu acho que ficou lindo!": "Eu acho que ficou lindo!", "Vem aqui que eu te mostro a": "Vem aqui que eu te mostro",
    **{x: x for x in (
        "O cara da loja me deu um desconto de 50 reais!", "Esse cara me ensinou tudo o que eu sei!",
        "Custou os olhos da cara, mas valeu a pena!", "Olha a cara de felicidade dessa criança!",
        "Esse tipo de bolo não precisa de fermento!", "A galera toda veio na festa!", "Ninguém entendeu nada!",
        "Será que deu certo?", "O forno tá ligado há 2 horas!", "Andei por aí o dia todo!", "A prova está aí!",
        "Quem fez fui eu!", "Que vista linda lá de cima!", "Meu Deus, olha essa vista!")}}


def test_muleta_so_sai_do_titulo_quando_e_muleta(novo, monkeypatch):
    limpos = {f: textos.limpar(f, textos.LIMITE_TITULO_EDICAO, minusculas=False, neutro=True) for f in MULETAS}
    assert limpos == MULETAS
    vids = roteiros_neutros.videos([["Eu fui comprar a forma nova na feira.",
                                     "O cara da loja me deu um desconto de 50 reais!"]], 1800.0)
    ed = pipeline.ler(_analisar(monkeypatch, vids, "edicao"), "plano.json")["edicao"]
    assert ed["titulos"][0] == "O cara da loja me deu um desconto de 50 reais!"


# começo de vlog de verdade: cumprimento não é título, gancho nem capítulo; o assunto anunciado vem primeiro
ABERTURAS = [
    (["Bom dia pessoal, tudo bem com vocês?", "Hoje a gente vai arrumar o quarto do bebê.",
      "Eu comprei uma cortina nova e um tapete."],
     "Hoje a gente vai arrumar o quarto do bebê", "Hoje a gente vai arrumar o quarto"),
    (["Bom dia pessoal, tudo bem com vocês?", "A cortina nova chegou ontem.", "Ficou linda na sala."],
     "A cortina nova chegou ontem", "A cortina nova chegou ontem"),
    (["Fala galera, beleza?", "Hoje eu vou testar a panela de ferro que todo mundo pediu.",
      "Ela custou 90 reais na promoção."],
     "Hoje eu vou testar a panela de ferro que todo mundo pediu", "Hoje eu vou testar a panela de ferro"),
    (["Boa noite, gente!", "Cara, o voo atrasou 4 horas e eu perdi a conexão.",
      "O cara do balcão nem olhou para a minha cara."],
     "O voo atrasou 4 horas e eu perdi a conexão", "O voo atrasou 4 horas"),
    (["Bom demais esse bolo, gente!", "Ficou muito fofinho.", "Eu usei iogurte no lugar do leite."],
     "Bom demais esse bolo!", "Bom demais esse bolo"),
    (["Oi gente, hoje eu vou ensinar vocês a fazer um pão caseiro sem sovar nada.", "Leva só quatro ingredientes."],
     "Como fazer um pão caseiro sem sovar nada", "Como fazer um pão caseiro sem sovar nada")]


@pytest.mark.parametrize("falas,titulo,capitulo", ABERTURAS)
def test_abertura_de_vlog_nao_vira_titulo_nem_capitulo(novo, monkeypatch, falas, titulo, capitulo):
    vids = roteiros_neutros.videos([falas], 1800.0)
    lote = _analisar(monkeypatch, vids, "edicao")
    ed = pipeline.ler(lote, "plano.json")["edicao"]
    assert ed["titulos"][0] == titulo and {t["capitulo"] for t in ed["trechos"]} == {capitulo}
    assert not [t for t in ed["titulos"] + [ed["descricao"]] if textos.CUMPRIMENTO.search(t)]
    # o mesmo nome quando o capítulo chega sem o do roteiro
    solto = {**ed, "trechos": [{k: x for k, x in t.items() if k != "capitulo"} for t in ed["trechos"]]}
    caps = capitulos.montar(solto, {"V1": vids[0]["transcricao"]}, dict(config.carregar(), canal=CANAL))["lista"]
    assert [c["titulo"] for c in caps] == [capitulo]


def test_gancho_cortado_nao_termina_no_ar():
    """Frase longa demais para a tela para antes da emenda; conectivo do começo sai."""
    for fala, gancho in {
            "No final das contas, o resultado vem para quem continua.": "O resultado vem para quem continua",
            "Qual conselho você daria para quem está começando agora?": "Qual conselho você daria",
            "Ganhei 300 reais e achei que era muito dinheiro!": "Ganhei 300 reais",
            "Fala sério, que absurdo!": "Fala sério, que absurdo!", "Bom dia, galera, hoje tem pão!": "Hoje tem pão!"}.items():
        assert textos.limpar(fala, neutro=True) == gancho


def test_capitulo_da_edicao_nunca_e_o_endereco(novo, monkeypatch):
    """Capítulo vai para a descrição do YouTube: "Eu moro na Rua das Flores" era o nome que a v1 escolhia."""
    vids = roteiros_neutros.videos([["Eu moro na Rua das Flores, 123.", "Vem aqui que eu te mostro a casa toda.",
                                     "Essa é a cozinha nova que a gente fez."]], 1800.0)
    lote = _analisar(monkeypatch, vids, "edicao")
    edicao = pipeline.ler(lote, "plano.json")["edicao"]
    assert {x["capitulo"] for x in edicao["trechos"]} == {"Vem aqui que eu te mostro a casa toda"}
    assert "flores" not in _publicado(lote, vids)


def test_corte_em_que_nenhuma_frase_pode_ser_escrita_usa_a_reserva(novo, monkeypatch):
    vids = roteiros_neutros.videos([[f"A Fulaneide {x}!" for x in (
        "chegou bem cedo aqui em casa hoje", "trouxe um bolo enorme de cenoura para a gente", "contou uma piada muito boa",
        "derrubou o prato inteiro no meio da sala", "riu tanto que ficou sem ar", "prometeu voltar no mês que vem")]], 1800.0)
    lote = _analisar(monkeypatch, vids, "cortes")
    cortes = pipeline.ler(lote, "plano.json")["cortes"]
    assert cortes and [c["titulo_gancho"] for c in cortes] == [textos.GANCHO_RESERVA] * len(cortes)
    assert "fulaneide" not in _publicado(lote, vids)


def test_gancho_do_corte_feito_a_mao_sem_dado_nem_nome(novo):
    cfg = dict(config.carregar(), canal=CANAL)
    fala = "Eu moro na Rua das Flores, 123. A Fulaneide caiu da cadeira! Olha como ficou bonito o bolo!"
    assert editor_api._gancho_sem_ia(fala, cfg) == "Olha como ficou bonito o bolo!"
    assert editor_api._gancho_sem_ia("Meu telefone é 11 98765 4321!", cfg) == "Meu corte"


# falas de qualquer canal que disparam cada molde do modo sem IA (o de motorista saía por engano em vários)
GATILHOS = {
    "valor": "Gastei 40 reais nos ingredientes e rendeu 12 porções.",
    "quanto": "Chuta aí quanto eu ganhei no primeiro mês da loja?",
    "chute sem valor": "Chuta aí quem ganhou o jogo de ontem!",
    "fechamento": "Fechamento do dia, deu 300 reais na barraca em 9 horas.",
    "desabafo": "Não é fácil, no vídeo parece simples, mas o corpo chora depois de 12 horas.",
    "lugar": "Olha onde eu vim parar, em Interlagos, a 20 km de casa!",
    "meta": "A meta de hoje é vender 500 reais, será que eu consigo?",
    "dobro": "Hoje eu vou dobrar a meta de 200 reais!",
    "erro": "Errei feio aqui, coloquei sal no lugar do açúcar.",
    "distância": "Andei 12 km na trilha hoje e foi lindo.",
    "surpresa": "Caraca, olha isso, eu não acredito!",
    "reserva": "Deixa uma parte de reserva na caixinha e aplica a massa devagar.",
    "abertura": "Sejam bem-vindos, começando mais um episódio.",
}


@pytest.mark.parametrize("nome", sorted(GATILHOS))
def test_cada_molde_do_modo_sem_ia_e_neutro(nome):
    """Todos os textos possíveis de um corte neutro (não só o que ganhou), para cada tipo de fala."""
    fala = GATILHOS[nome]
    frase = {"texto": fala, "gps": False, "pos": 2.0, "neg": 0.0, "ini": 0.0, "fim": 5.0}
    sl = textos.slots(fala)
    for humor in (True, False):
        c = {"texto": fala, "lex": {"humor": humor}, "risada": 0.0, "frases": [frase]}
        g = textos.gerar(c, "", None)
        saiu = [g["gancho"], *g["alternativos"], *g["extras"], g["descricao"], g["hashtags"]]
        f = textos.frame(fala, sl, None)
        saiu += (textos._moldes(f, sl, fala, None) if f else []) + textos.descricoes_reserva(f, None)
        saiu += [textos.capitulo(fala, pos, None, solto) for pos in ("", "primeiro", "ultimo") for solto in (True, False)]
        for extra in ({}, {"pergunta_resultado": True}, {"parte": {"n": 1}}, {"parte": {"n": 2}}, {"etiquetas": ["História"]}):
            item = {"id": "C1", "titulo_gancho": g["gancho"], "descricao": g["descricao"], "motivo": fala, **extra}
            saiu += [comentario.sugerir(item, tema, f"s{n}") for tema in (None, "", "vlog", "podcast") for n in range(12)]
        assert not [(t, acusados(t, fala)) for t in saiu if acusados(t, fala)]


def test_palavra_que_veio_da_fala_nao_e_acusada_mas_a_do_app_e(novo, monkeypatch):
    """Canal de corrida de RUA (esporte): "corrida" e "km" são da pessoa e podem ir para o título. O app não acrescenta
    nada do mundo do motorista (passageiro, app, faturamento) por causa delas."""
    frases = ["Hoje foi a minha primeira corrida de rua, 10 km no centro da cidade!",
              "Eu treinei três meses para essa corrida e quase desisti ontem.",
              "Não é fácil acordar às cinco da manhã todo dia para treinar.",
              "Caraca, olha a quantidade de gente na largada!",
              "Gastei 90 reais na inscrição e ganhei uma medalha linda.",
              "Será que eu consigo terminar em menos de uma hora?",
              "Terminei a corrida em 58 minutos, eu não acredito!",
              "No final das contas, valeu cada treino debaixo de chuva."]
    fala = " ".join(frases)
    vids = roteiros_neutros.videos("vlog", 1800.0)[:1]
    vids[0]["transcricao"] = roteiros_neutros.transcricao(frases, 2)
    assert acusados("A corrida de 10 km", fala) == [] and acusados("A corrida com o passageiro", fala) == ["passageiro"]
    assert acusados("Corrida de R$ 90 no app") == ["Corrida", "app"]
    for modo in ("cortes", "edicao"):
        _conferir(_o_que_o_app_escreveu(_analisar(monkeypatch, vids, modo, nome=f"rua_{modo}"), vids), fala)


def test_canal_de_motorista_continua_com_os_textos_de_sempre(app_isolado, monkeypatch):
    """O contrário do guarda: no canal do Danilo (tipo motorista) nada do que saiu dos canais neutros some."""
    monkeypatch.setattr(pausas, "energia", lambda *a, **k: None)
    monkeypatch.setattr(pausas, "fala_vad", lambda *a, **k: [])
    monkeypatch.setattr(pipeline, "_previa_e_marcar", lambda *a, **k: None)
    vids = roteiros_neutros.videos("vlog", 1800.0)
    ed = pipeline.ler(_analisar(monkeypatch, vids, "edicao", canal="danilo"), "plano.json")["edicao"]
    assert ed["titulos"] == ["Um dia inteiro como motorista de aplicativo", "O que acontece dentro do meu carro",
                             "Mais um dia rodando de aplicativo"]
    assert ed["descricao"] == "Mais um dia na rotina de motorista de aplicativo: corridas, histórias e perrengues."
    assert textos.capitulo("Errei o caminho", "", "motorista") == "Errei o caminho"
    assert textos.capitulo("chuta aí", "", "motorista", solto=True) == "Quanto faturei?"
    pal = [[0.0, 0.3, "corrida", 0.9], [0.4, 0.7, "de", 0.9], [0.8, 1.1, "87", 0.9], [1.2, 1.5, "reais", 0.9]]
    assert efeitos.rotulo_dinheiro(pal, 0.8, True) == ("GANHO DA CORRIDA", True)


# ================================================================== 1b. regras de motorista que mexiam na fala dos outros
def test_vire_a_massa_nao_e_voz_de_gps_fora_do_canal_de_motorista(novo, monkeypatch):
    """Numa receita, "Vire a massa" e "Siga a receita" eram tratadas como voz do GPS: sumiam da edição e a legenda
    perdia a palavra. Só a frase inteira de navegação continua fora."""
    frases = ["Vire a massa com cuidado na forma untada.", "Siga a receita direitinho até o final.",
              "Em 300 metros, vire à direita na Rua das Flores.", "O bolo ficou pronto e está muito bonito!"]
    vids = roteiros_neutros.videos("receita", 1800.0)[:1]
    vids[0]["transcricao"] = roteiros_neutros.transcricao(frases, 1, pausa=4.0)
    ed = pipeline.ler(_analisar(monkeypatch, vids, "edicao"), "plano.json")["edicao"]
    segs = vids[0]["transcricao"]["segmentos"]

    def ficou(k):
        return any(t["inicio"] <= segs[k]["ini"] + 0.3 and segs[k]["fim"] - 0.3 <= t["fim"] for t in ed["trechos"])
    assert [ficou(0), ficou(1), ficou(2), ficou(3)] == [True, True, False, True]
    # a legenda do corte: nada escondido em "Vire"/"Siga"; no canal de motorista continua como sempre
    corte = {"trechos": [{"video": "V1", "inicio": 0.0, "fim": segs[1]["fim"] + 0.2}]}
    for canal, esconde in ((CANAL, False), ("danilo", True)):
        cfg = {"canal": canal, "canais": [{"id": CANAL, "tipo": "vlog"}, {"id": "danilo", "tipo": "motorista"}]}
        v = heuristica.marcar_neutros([copy.deepcopy(vids[0])], cfg)[0]
        c = copy.deepcopy(corte)
        heuristica._ocultar(c, {"V1": v}, cfg)
        assert any(i["motivo"] == "gps" for i in c.get("ocultar") or []) is esconde, (canal, c.get("ocultar"))


@pytest.mark.parametrize("texto,gps", [
    ("Em 300 metros, vire à direita na Avenida Paulista", True), ("Vire à esquerda", True), ("Siga em frente", True),
    ("Siga pela Rodovia dos Bandeirantes por 12 km", True), ("Mantenha-se à esquerda", True), ("Pegue a saída 23", True),
    ("Na rotatória, pegue a segunda saída", True), ("Você chegou ao seu destino", True), ("Rota recalculada", True),
    ("Seu destino está à direita", True), ("Faça o retorno", True), ("Lembre-se de usar o cinto de segurança", True),
    ("Vire a massa com cuidado", False), ("Me siga no Instagram", False), ("Continue na mesma temperatura", False),
    ("Lembre-se de peneirar a farinha", False), ("A gente chegou ao topo", False), ("O embarque do voo atrasou", False),
    ("Entre a direita e a esquerda eu fico no meio", False), ("Aperta o cinto que lá vem história", False),
    ("Faça o retorno do paciente em um mês", False)])
def test_voz_de_gps_no_canal_neutro(texto, gps):
    assert bool(heuristica.GPS_NEUTRO.search(texto)) is gps


def test_emoji_de_carro_na_legenda_so_quando_fala_de_carro():
    """"5 km" de trilha e "corrida de rua" ganhavam o carrinho na legenda com emoji."""
    def emoji(palavra, motorista):
        return legendas._emoji_da_chave([{"raw": palavra}], [], motorista)
    for p in ("km", "corrida", "quilômetros"):
        assert emoji(p, True) == "carro" and emoji(p, False) is None, p
    assert emoji("carro", False) == "carro" and emoji("gasolina", False) == "carro"


# ================================================================== 2. o caminho com IA
@pytest.mark.parametrize("tema", sorted(roteiros_neutros.FALAS))
@pytest.mark.parametrize("modo", ["cortes", "edicao"])
def test_pedido_para_o_claude_neutro(novo, monkeypatch, tema, modo):
    pedidos = []

    def falso(cfg, sistema, pedido, schema, max_tokens=16000):
        pedidos.append(f"{sistema}\n{pedido if isinstance(pedido, str) else json.dumps(pedido, ensure_ascii=False)}")
        campos = schema.get("properties") or {}
        if "avaliacoes" in campos:
            return {"avaliacoes": [{"id": "C1", "veredito": "aprovar", "nota": 80, "problemas": []}]}
        if "cenas" in campos:
            return {"titulos": ["Um título", "Outro título", "Mais um"], "descricao": "Uma descrição.",
                    "cenas": [{"video": "V1", "inicio": 0.0, "fim": 30.0, "capitulo": "Começo"}],
                    "momento_thumbnail": {"video": "V1", "inicio": 2.0, "fim": 4.0}}
        return {"cortes": [{"titulo_gancho": "Um título", "ganchos_alternativos": ["Outro"], "descricao": "Uma descrição",
                            "trechos": [{"video": "V1", "inicio": 0.0, "fim": 25.0}], "motivo": "forte", "nota_gancho": 80,
                            "nota_arco": 80, "nota_emocao": 80, "nota_autonomia": 80, "longo": False}]}
    monkeypatch.setattr(selecionar, "chamar_claude", falso)
    vids = roteiros_neutros.videos(tema, 1800.0)
    vids.append({"id": "V9", "nome": "paisagem.mp4", "caminho": "/nao/existe/paisagem.mp4", "duracao": 1800.0,
                 "vertical": False, "transcricao": {"palavras": [], "segmentos": [], "duracao": 1800.0}, "reacoes": [],
                 "rostos": [], "gravado_em": "2026-12-10T12:00:00", "transcricao_chave": None, "hilights": []})
    lote = _analisar(monkeypatch, vids, modo, acesso_claude="api")
    assert pipeline.ler(lote, "lote.json")["avaliador"] == "claude"
    assert len(pedidos) >= (2 if modo == "cortes" else 1)            # cortes: escolher e o revisor
    fala = roteiros_neutros.fala(tema)
    for p in pedidos:
        # "[GPS/APP]" é a marca da voz de um aplicativo na transcrição, e o app se apresenta como "o app"
        limpo = p.replace("[GPS/APP] são a voz de um GPS ou aplicativo", "")
        ruins = [x for x in acusados(limpo, fala) if x.lower() not in ("app",)]
        assert not ruins, (ruins, [limpo[max(0, m.start() - 60):m.end() + 60] for m in VOCAB_VIDEO.finditer(limpo)][:6])
    _conferir(_o_que_o_app_escreveu(lote, vids), fala)


# ================================================================== 3. varredura dos textos do motor
# (arquivo:definição) → por que pode. Categorias:
#   MOTORISTA  só sai com o canal/tema de motorista (a parte 1 deste teste prova que o canal neutro não recebe)
#   FALA       reconhece uma palavra que a PESSOA disse; sem ela na fala, não aparece nada
#   ANTIGO     o que as versões até a 1.7.1 gravavam, comparado na migração para não mexer no canal do Danilo
#   TÉCNICO    nem é texto: rota da API, número
MOTOR_PERMITIDO = {
    # destaq: listas que o chat e o filtro de dado pessoal usam para ENTENDER; nada disso aparece para a pessoa
    "destaq/vocabulario.py:COMUNS": "palavras do português que o chat não pode 'corrigir' para um comando",
    "destaq/vocabulario.py:MARCAS": "palavras que marcam o momento no pedido da pessoa",
    "destaq/sugerir.py:_medidas": "só sai com `corrida`, que é do canal de motorista",
    "ia/pessoais.py:_DDD": "99 é um DDD (Maranhão)",
    "ia/pessoais.py:NOMES": "nomes comuns no Brasil, para esconder nome de gente antes de ir para a IA",
    # MOTORISTA
    "canais.py:TIPOS": "o próprio tipo interno 'motorista' (a tela não oferece mais; quem já tem continua com o nome)",
    "comentario.py:_MOTORISTA": "comentário para fixar: só com tema 'motorista' (sugerir)",
    "comentario.py:sugerir": "'quanto eu fiz hoje?' da pergunta do resultado: `if motorista`; nos outros, 'quanto você acha que foi?'",
    "efeitos.py:_UNIDADES": "número na tela '12 CORRIDAS': achar_numeros(motorista=True) e só se a pessoa disser",
    "efeitos.py:_rotulo_horas": "'TEMPO RODANDO': achar_numeros(motorista=True)",
    "efeitos.py:rotulo_dinheiro": "'GANHO DA CORRIDA': fora do motorista devolve ('', False) antes",
    "heuristica.py:_avaliar": "etiqueta 'História de corrida': o assunto só existe no léxico do tema 'motorista' (tabela_lex)",
    "heuristica.py:escolher": "título do corte privado: 'O passageiro…' com tema 'motorista'; nos outros, 'Ele me contou…'",
    "selecionar.py:TAREFA_CORTES": "pedido ao Claude; nos outros canais as frases são trocadas por _NEUTRO",
    "selecionar.py:CRITICO": "idem",
    "selecionar.py:_NEUTRO": "a própria troca (lado de motorista → lado neutro)",
    "textos.py:_moldes": "moldes de título do motorista; os outros canais usam _moldes_neutros",
    "textos.py:DESC": "descrições do motorista; os outros usam DESC_GENERICO",
    "textos.py:DESC_RESERVA": "idem (descricoes_reserva)",
    "textos.py:TAGS": "hashtags por assunto: só com tema 'motorista'",
    "textos.py:descricao": "idem",
    "textos.py:EDICAO_MOTORISTA": "Edição completa sem IA no tema 'motorista'; os outros: edicao_da_fala / EDICAO_RESERVA",
    "textos.py:CAP": "nomes de capítulo do motorista; os outros usam CAP_GENERICO",
    "textos.py:capitulo": "idem ('Corrida de R$ X pra Y')",
    # FALA
    "heuristica.py:PLATAFORMAS": "nomes de aplicativo que a pessoa diz: hashtag só se ela falou e o canal é de motorista",
    "heuristica.py:NOMES_COMUNS": "nomes próprios que ganham bipe quando ditos",
    "heuristica.py:NAO_NOME": "palavras com maiúscula que NÃO são nome de pessoa (não levam bipe)",
    "heuristica_v1.py:FORTES": "palavras que dão nota ao trecho",
    "legendas.py:_UNIDADES_JUNTAS": "'12 corridas' não quebra em duas legendas",
    "legendas.py:_UNIDADES_GANCHO": "idem, no título",
    "legendas.py:_FORTES": "palavras ditas que a legenda destaca",
    "narracao.py:VISIVEIS": "coisas que dá para ver na cena quando a narração as cita",
    "narracao.py:PROMPT_GIRIA": "exemplo de gírias para o Whisper escrever como a pessoa fala ('corridinha'); não vai para a tela",
    "transcrever.py:PROMPT_GIRIA": "idem",
    "textos.py:slots": "categoria do carro dita na fala",
    "textos.py:_frame": "idem",
    # ANTIGO
    "canais.py:LEGADO": "valores do config.json até a 1.7.1, para reconhecer o canal que já existia",
    "canais.py:HASHTAGS_ANTIGAS": "idem",
    "canais.py:migrar": "idem",
    "heuristica.py:HASHTAGS_PADRAO_ANTIGOS": "idem: hashtag padrão antiga é trocada fora do canal de motorista",
    # TÉCNICO
    "servidor.py:salvar_faturamento": "nome da rota da API",
}


def _dono(no) -> str:
    """Nome da definição de cima (função, classe ou variável) onde o texto está."""
    if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return no.name
    if isinstance(no, ast.Assign):
        return ",".join(ast.unparse(t) for t in no.targets)
    if isinstance(no, (ast.AnnAssign, ast.AugAssign)):
        return ast.unparse(no.target)
    return type(no).__name__


_IDENTIFICADOR = re.compile(r"[a-z0-9_]+")                                  # "motorista", "dinamico_sobe": nome interno
_EXPRESSAO = re.compile(r"\\[bdswW]|\(\?|\[[^\]\s]{2,8}\]|\w\|\w")           # expressão que LÊ a fala, não texto


def textos_do_motor(fonte: str) -> list:
    """[(definição, linha, texto)] de um .py, sem docstring, nome interno nem expressão regular."""
    arvore = ast.parse(fonte)
    soltos = {id(n.value) for n in ast.walk(arvore) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
    return [(_dono(topo), n.lineno, n.value) for topo in arvore.body for n in ast.walk(topo)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in soltos
            and not _IDENTIFICADOR.fullmatch(n.value) and not _EXPRESSAO.search(n.value)]


def varrer_motor(pasta) -> tuple:
    """(entradas da lista permitida que serviram, textos acusados) de todos os .py da pasta e das subpastas."""
    usados, ruins = set(), []
    for arq in sorted(pasta.rglob("*.py")):
        nome = arq.relative_to(pasta).as_posix()             # "textos.py", "destaq/ops.py"
        for dono, linha, texto in textos_do_motor(arq.read_text(encoding="utf-8")):
            achou = [m.group(0) for m in VOCAB_TELA.finditer(texto)]
            if not achou:
                continue
            if f"{nome}:{dono}" in MOTOR_PERMITIDO:
                usados.add(f"{nome}:{dono}")
            else:
                ruins.append(f"{pasta.name}/{nome}:{linha} ({dono}) {achou}: {' '.join(texto.split())[:120]!r}")
    return usados, ruins


def test_varredura_do_motor_entra_nas_subpastas(tmp_path):
    """Pacote novo dentro de cortes_app (ex.: destaq/) também passa pela varredura; nome igual não herda a permissão."""
    (tmp_path / "novo").mkdir()
    (tmp_path / "novo" / "textos.py").write_text('DESC = "O passageiro me contou"\n', encoding="utf-8")
    (tmp_path / "limpo.py").write_text('AVISO = "O convidado me contou"\n', encoding="utf-8")
    usados, ruins = varrer_motor(tmp_path)
    assert not usados and len(ruins) == 1 and "novo/textos.py:1 (DESC)" in ruins[0], ruins


def test_textos_do_motor_sem_motorista_fora_da_lista():
    usados, ruins = varrer_motor(APP / "cortes_app")
    assert not ruins, "texto de motorista no motor, fora da lista permitida:\n" + "\n".join(ruins)
    assert not set(MOTOR_PERMITIDO) - usados, f"entrada que não serve mais, tire da lista: {set(MOTOR_PERMITIDO) - usados}"


def test_listas_e_arquivos_que_o_app_traz():
    """Efeitos prontos, memes, regras do instalador, referências iniciais e a página: vão iguais para todo mundo."""
    ruins = []
    for nome in ("efeitos_prontos/lista.json", "memes/lista.json"):
        for onde, t in _strings(json.loads((APP / nome).read_text(encoding="utf-8")), nome):
            if not t.startswith("http") and VOCAB_TELA.search(t):
                ruins.append(f"{onde}: {t!r}")
    for nome in ("regras.md", "referencias_iniciais/LEIA.md", "sfx/LEIAME.txt", "efeitos_prontos/LEIAME.md", "web/index.html",
                 "instalar.bat", "iniciar.bat", "desinstalar.bat", "entrar_claude.bat"):
        for n, linha in enumerate((APP / nome).read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if nome.endswith(".bat") and re.match(r"\s*(?:rem\b|::|del\b)", linha, re.I):
                continue                       # comentário, ou o que apaga as referências antigas de quem atualiza
            if VOCAB_TELA.search(linha):
                ruins.append(f"{nome}:{n}: {linha.strip()[:140]!r}")
    assert not ruins, "\n".join(ruins)


# ================================================================== 3b. varredura dos textos da tela
def sem_comentarios(fonte: str) -> str:
    """O .ts/.tsx sem // e /* */ (mantendo as linhas), respeitando aspas e crases."""
    out, i, n, aspas = [], 0, len(fonte), ""
    while i < n:
        c = fonte[i]
        if aspas:
            out.append(c)
            if c == "\\":
                out.append(fonte[i + 1:i + 2])
                i += 2
                continue
            if c == aspas or (c == "\n" and aspas != "`"):
                aspas = ""
        elif fonte.startswith("//", i) and fonte[i - 1:i] != ":":
            i = fonte.find("\n", i) if "\n" in fonte[i:] else n
            continue
        elif fonte.startswith("/*", i):
            j = fonte.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("\n" * fonte.count("\n", i, j))
            i = j
            continue
        else:
            if c in "\"'`":                     # apóstrofo solto num texto (d'água) não abre aspas
                fecha, linha = fonte.find(c, i + 1), fonte.find("\n", i + 1)
                if c == "`" or (fecha != -1 and (linha == -1 or fecha < linha)):
                    aspas = c
            out.append(c)
        i += 1
    return "".join(out)


# código, não texto: a variável/propriedade `motorista`, o id do tipo ou do canal entre aspas, a rota da API e o
# '99' que joga "sem horário" para o fim da ordenação
CODIGO_TELA = re.compile(
    r"\??\.motorista\b|(?:const |!|\{)motorista\b|\bmotorista(?= ?[=:?&)},|\]])(?!\? )|'(?:motorista|danilo)'|"
    r"/faturamento`|\|\| '99'|(?<=[\w)] )motorista(?= \?)|, motorista(?=,)|\bmotorista(?:Conteudo|Padrao)\b|"
    r"\b(?:algum|temas)Motorista\b|\bpassageiro_autorizou\b")

# telas de demonstração (?mock=1, só no desenvolvimento): dados de exemplo do canal do Danilo e dos outros. No app
# instalado as mesmas funções falam com o motor e nada disto aparece.
DEMONSTRACAO = {"api/mock.ts", "api/mockDiaADia.ts", "api/mockEditor.ts", "api/musicaMock.ts", "api/vozMock.ts"}

# só no canal de motorista: o trecho tem de estar logo depois de um `motorista ?` / `motorista &&`
# (test_o_que_e_so_do_motorista_esta_mesmo_atras_da_condicao)
SO_NO_MOTORISTA = {
    "components/AjudaTelas.tsx": ["(meta → corridas → resultado)", "“chuta aí quanto eu fiz?”"],
    "components/DesafioCanal.tsx": ["Ex.: faturamento, km rodados, livros lidos.", "Já faturou"],
    "components/PreviaCelular.tsx": ["Eu nunca vi uma corrida dessas, mano.", "GANHO DA CORRIDA"],
    "components/PrivacidadeCanal.tsx": ["Nome de passageiro dito na fala ganha bipe"],
    "pages/Aparencia.tsx": ["Faturei R$ 340 hoje", "(uma passageira, por exemplo)", "Distância, horas e corridas",
                            "“143 km”, “14 h”, “12 corridas”."],
    "pages/Configuracoes.tsx": ["Passageiros, placas e palavrão.", "Passageiro de verdade só aparece com o rosto à vista",
                                "(com os horários de pico de corrida)"],
    "pages/Estudio.tsx": ["Motorista em cima, passageiro embaixo.", "Desfocar passageiros",
                          "Cena encenada (novelinha com conhecidos)", "Marque nas novelinhas com amigos",
                          "o app não cobra autorização de passageiro", "Para as novelinhas com amigos",
                          "Passageiro de verdade (que não é conhecido)", "', passageiro'", "Ex.: corridas de sexta",
                          "'Passageiros'", "Passageiros desfocados"],
    "pages/Hoje.tsx": ["o tempo para rodar.", "horário bom para rodar", "Escolha a cidade onde você roda",
                       "com os horários de pico de corrida.", "Pico de corrida: 6 às 9 h e 17 às 20 h.",
                       "' · pico de corrida'", "/>pico de corrida"],
    "pages/Referencias.tsx": ["Ex.: canal de motorista com humor"],
    "pages/Voz.tsx": ["Fala rapaziada! Hoje rodei oitenta e seis quilômetros"],
    "pages/lote/Revisao141.tsx": ["“chuta quanto eu fiz”", "“Chuta aí quanto eu fiz?”"],
    "pages/lote/RevisaoCortes.tsx": [". Bom para as novelinhas", "Ótimo para as novelinhas."],
    "pages/lote/editor/DesfoqueCorte.tsx": ["(um passageiro, um desconhecido)"],
    "pages/lote/editor/MeusTrechos.tsx": ["Nas novelinhas, desligue"],
}
# a condição tem de estar até 120 letras antes do texto; aqui, os poucos em que ela fica mais longe (um `if` que devolve o
# bloco inteiro, uma frase comprida ou uma etiqueta com muito estilo antes)
JANELA = {"(meta → corridas → resultado)": 1200, "“chuta aí quanto eu fiz?”": 1200, "o app não cobra autorização de passageiro": 180,
          "Para as novelinhas com amigos": 320, "/>pico de corrida": 240}

# texto que está no código e não chega a um canal neutro, e por quê
OUTROS_PERMITIDOS = {
    "lib/desafio.ts": {"faturado: '{feito}'": "nome antigo do marcador no texto do selo ('já faturado' → {feito})"},
    "pages/lote/editor/VistasGoPro.tsx": {
        "os bancos, o passageiro.": "constante VISTA: só com `motorista ? VISTA : VISTA_NEUTRA` (conferido abaixo)"},
    "api/capitulos.ts": {"Corrida pro aeroporto": "demonstração (?mock=1)"},
    "api/curta.ts": {"já saímos da Mercedes": "demonstração (?mock=1)", "mais uma corrida, bora": "demonstração (?mock=1)"},
    "api/editorApi.ts": {">Aceitar corrida<": "demonstração (?mock=1)"},
    "api/fila.ts": {"A corrida mais curta da minha vida: 200 metros": "demonstração (?mock=1)"},
    "api/legendaApi.ts": {"Hoje eu faturei trinta mil no ano, mano.": "demonstração (?mock=1)",
                          "Entrou um passageiro da Mercedes agora.": "demonstração (?mock=1)",
                          "Bora pra mais uma corrida.": "demonstração (?mock=1)"},
    "api/narracao.ts": {"palavra: '99', fala: 'e agora na 99 tá'": "demonstração (?mock=1)",
                        "Rodamos 86km, 5h": "demonstração (?mock=1)",
                        r"D:\\Videos\\Danilo\\narracao.m4a": "demonstração (?mock=1)"},
}

NOVIDADES = "components/ModalNovidades.tsx"         # tem teste próprio, por versão
_CONDICAO = re.compile(r"[mM]otorista(?:Conteudo|Padrao)?(?:\)|\b)\s*(?:\?|&&)|tipo === 'motorista'|"
                       r"[mM]otorista && [\w.]+ === '[^']+' \?")


def _tela():
    for arq in sorted(WEB.rglob("*.ts*")):
        nome = arq.relative_to(WEB).as_posix()
        if nome not in DEMONSTRACAO:
            yield nome, sem_comentarios(arq.read_text(encoding="utf-8"))


def test_textos_da_tela_sem_motorista_fora_da_lista():
    ruins, velhas = [], []
    for nome, fonte in _tela():
        if nome == NOVIDADES:
            continue
        limpo = fonte
        for trecho in SO_NO_MOTORISTA.get(nome, []) + list(OUTROS_PERMITIDOS.get(nome, {})):
            if trecho not in limpo:
                velhas.append(f"{nome}: {trecho!r}")
            limpo = limpo.replace(trecho, " " * len(trecho))
        limpo = CODIGO_TELA.sub(lambda m: " " * len(m.group(0)), limpo)
        for m in VOCAB_TELA.finditer(limpo):
            linha = limpo.count("\n", 0, m.start()) + 1
            ruins.append(f"web/src/{nome}:{linha} [{m.group(0)}]: {' '.join(fonte[max(0, m.start() - 60):m.end() + 60].split())}")
    assert not ruins, "texto de motorista na tela, fora da lista permitida:\n" + "\n".join(ruins)
    assert not velhas, "entrada que não serve mais, tire da lista:\n" + "\n".join(velhas)


def test_o_que_e_so_do_motorista_esta_mesmo_atras_da_condicao():
    """Tirar o `motorista ?` da frente de um texto permitido faz este teste falhar."""
    soltos = []
    for nome, trechos in SO_NO_MOTORISTA.items():
        fonte = sem_comentarios((WEB / nome).read_text(encoding="utf-8"))
        for t in trechos:
            for m in re.finditer(re.escape(t), fonte):
                if not _CONDICAO.search(fonte[max(0, m.start() - JANELA.get(t, 120)):m.start() + 12]):
                    soltos.append(f"{nome}: {t!r}")
    assert not soltos, "sem a condição do canal de motorista por perto:\n" + "\n".join(soltos)
    vistas = sem_comentarios((WEB / "pages/lote/editor/VistasGoPro.tsx").read_text(encoding="utf-8"))
    assert vistas.count("(motorista ? VISTA : VISTA_NEUTRA)") == len(re.findall(r"\bVISTA\b(?!:)", vistas)) - 1, \
        "VISTA usada sem a condição"                 # (o que sobra é o `typeof VISTA` da constante neutra)


# 1.7.4: nem o nome provisório do app ("SEU CANAL") como se fosse resposta da pessoa, nem texto para uma mulher só, nem
# frase para quem já conhece o Danilo e as versões antigas ("quando ele repete a frase", "é o jeito de sempre")
_PROVISORIO_OU_GENERO = re.compile(r"\bSEU CANAL\b|@seucanal\b|(?<!conta )\blogada\b|\bdona do canal\b", re.I)
_PROVISORIO_PERMITIDO = {
    "canais.py:LEGADO": "o que a 1.7.1 gravava, para a migração",
    "config.py:nome_provisorio": "é quem reconhece o provisório para esconder",
    "config.py:arroba_provisoria": "idem",
    "pedido.py:bloco": "'PEDIDO DA DONA DO CANAL' só no canal de motorista (test_174_servidor)",
}


def test_sem_nome_provisorio_nem_texto_para_uma_pessoa_so():
    ruins, usados = [], set()
    for arq in sorted((APP / "cortes_app").rglob("*.py")):
        nome = arq.relative_to(APP / "cortes_app").as_posix()
        arvore = ast.parse(arq.read_text(encoding="utf-8"))
        docs = {id(n.value) for n in ast.walk(arvore) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
        for topo in arvore.body:
            for n in ast.walk(topo):
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs and \
                        _PROVISORIO_OU_GENERO.search(n.value) and not re.search(r"\bno seu canal\b", n.value):
                    onde = f"{nome}:{_dono(topo)}"
                    usados.add(onde)
                    if onde not in _PROVISORIO_PERMITIDO:
                        ruins.append(f"cortes_app/{nome}:{n.lineno}: {n.value[:120]!r}")
    # na tela, fora: as expressões que reconhecem o provisório (/^seu canal$/i), o aviso de quem já o tinha ligado e a
    # reserva da prévia (a identidade só é desenhada com o nome e o @ definidos: aparenciaDaPrevia)
    for nome, fonte in _tela():
        limpo = re.sub(r"/\^[^/\n]+\$/i|/\^\\s\*[^/\n]+/i", "", fonte)
        for fora in ("A marca d’água ainda diz “SEU CANAL”.", "{id.arroba || '@seucanal'}"):
            limpo = limpo.replace(fora, "")
        velho = "" if nome == NOVIDADES else r"|\bquando ele repete\b|\bo que ele falou\b|\bjeito de sempre\b|\bcomo sempre\b"
        for m in re.finditer(r"\bSEU CANAL\b|@seucanal\b|(?<!conta )\blogada\b|(?i:\bdona do canal\b)" + velho, limpo):
            ruins.append(f"web/src/{nome}: {' '.join(limpo[max(0, m.start() - 60):m.end() + 40].split())}")
    assert not ruins, "\n".join(ruins)
    assert usados == set(_PROVISORIO_PERMITIDO), set(_PROVISORIO_PERMITIDO) - usados


def test_dados_de_demonstracao_so_entram_com_mock():
    """Os arquivos de demonstração (cheios de corrida e passageiro) nunca são importados direto por uma tela."""
    for nome in DEMONSTRACAO:
        modulo = Path(nome).stem
        assert (WEB / nome).is_file(), nome
        for arq in WEB.rglob("*.ts*"):
            fonte = arq.read_text(encoding="utf-8")
            if arq.relative_to(WEB).as_posix() in DEMONSTRACAO:
                continue
            assert not re.search(rf"^import (?!type).*['\"][./\w]*/{modulo}['\"]", fonte, re.M), f"{arq.name} importa {modulo}"


def test_novidades_desde_a_1_7_2_sem_motorista_fora_do_texto_do_danilo():
    """O app passou a servir para qualquer canal na 1.7.2: dali em diante a frase sobre o Danilo só vai em `textoDanilo`
    (a janela mostra só para quem tem o canal de motorista). As versões anteriores são o histórico de quem já usava."""
    fonte = sem_comentarios((WEB / NOVIDADES).read_text(encoding="utf-8"))
    assert re.search(r"textoDanilo && \w*[dD]anilo|[dD]anilo && \w+\.textoDanilo", fonte), "textoDanilo sem a condição"
    cartoes = re.split(r"(?=\{ versao: '\d)", fonte)[1:]
    novos = [c for c in cartoes if tuple(int(x) for x in re.match(r"\{ versao: '([\d.]+)'", c).group(1).split(".")) >= (1, 7, 2)]
    assert len(novos) >= 9 and any("'1.7.4'" in c for c in novos)
    for c in novos:
        texto = re.sub(r"textoDanilo: '[^']*'", "", c)
        assert not VOCAB_TELA.search(texto), " ".join(texto.split())[:200]
        titulo, corpo = (re.search(rf"{k}: '([^']*)'", c).group(1) for k in ("titulo", "texto"))
        assert heuristica.norm(titulo) not in heuristica.norm(corpo), f"o texto repete o título: {titulo}"
