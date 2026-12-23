"""1.7.4, conserto dos críticos (parte das telas). Sem navegador: a tela é montada no Node (esbuild e React que já vêm com o
web/) e comparada com o motor em Python, e o modo de exemplo (?mock=1) é comparado com o servidor de verdade.

Sem Node ou sem `npm ci` em web/, essas provas são puladas; as que leem o código da tela rodam sempre."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from cortes_app import canais, config, editor_render, pipeline, previsao

RAIZ = Path(__file__).resolve().parents[2] / "web"
WEB = RAIZ / "src"
sem_node = pytest.mark.skipif(not shutil.which("node") or not (RAIZ / "node_modules" / "esbuild").is_dir(),
                              reason="precisa do Node e do npm ci em web/")


def _fonte(nome: str) -> str:
    return (WEB / nome).read_text(encoding="utf-8")


def _no_node(tmp_path, entrada: str, busca: str = "?mock=1"):
    """Junta `entrada` (TypeScript que usa os arquivos de web/src) num arquivo só, roda no Node e devolve o JSON do fim."""
    (tmp_path / "junta.mjs").write_text(f"""
import {{ createRequire }} from 'node:module'
const {{ build }} = createRequire({json.dumps(str(RAIZ / 'package.json'))})('esbuild')
await build({{ stdin: {{ contents: {json.dumps(entrada)}, loader: 'tsx', resolveDir: {json.dumps(str(WEB))} }}, bundle: true, jsx: 'automatic',
  platform: 'node', format: 'cjs', outfile: {json.dumps(str(tmp_path / 'tela.cjs'))}, logLevel: 'error',
  define: {{ 'import.meta.env.VITE_MOCK': '"1"', 'import.meta.env.DEV': 'false', 'process.env.NODE_ENV': '"production"' }},
  loader: {{ '.svg': 'dataurl', '.png': 'dataurl', '.css': 'empty', '.woff2': 'empty' }} }})
""", encoding="utf-8")
    (tmp_path / "roda.cjs").write_text(f"""
globalThis.window = {{ location: {{ search: {json.dumps(busca)}, pathname: '/', hash: '' }}, addEventListener() {{}}, matchMedia: () => ({{ matches: false }}),
  dispatchEvent() {{}}, innerWidth: 1366, innerHeight: 768 }}
globalThis.document = {{ body: {{}}, addEventListener() {{}}, documentElement: {{ dataset: {{}}, classList: {{ add() {{}}, remove() {{}} }}, style: {{}} }} }}
const g = {{}}
globalThis.sessionStorage = {{ getItem: (k) => g[k] ?? null, setItem: (k, v) => {{ g[k] = v }}, removeItem: (k) => {{ delete g[k] }} }}
globalThis.localStorage = globalThis.sessionStorage
require('./tela.cjs')
""", encoding="utf-8")
    for passo in ("junta.mjs", "roda.cjs"):
        r = subprocess.run(["node", passo], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", timeout=120)
        assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout.splitlines()[-1])


# ---------------------------------------------------------------- I1: a revisão diz o que o motor vai fazer NESTE lote
COMBINA = [(canal, lote, corte) for canal in (True, False) for lote in (None, True, False) for corte in (None, True, False)]


def _motor_borra(canal: bool, lote, corte) -> bool:
    config.salvar(dict(config.carregar(), canal_padrao="c1",
                       canais=[{"id": "c1", "nome": "Canal", "tipo": "vlog", "desfocar_placas": canal}]))
    opcoes = {} if lote is None else {"desfocar_placas": lote}
    cfg = pipeline.cfg_do_lote({"id": "l", "canal": "c1", "opcoes": opcoes})
    return editor_render.placas_ligadas({} if corte is None else {"placas_auto": corte}, cfg)


def test_a_previsao_de_tempo_conta_as_placas_como_o_motor(app_isolado):
    """Canal com placas ligadas e lote desligado: a previsão ainda contava o tempo de procurar as placas."""
    for canal, lote, _ in COMBINA:
        borra = _motor_borra(canal, lote, None)
        assert previsao.placas_ligadas({"id": "l", "canal": "c1", "opcoes": {} if lote is None else {"desfocar_placas": lote}}) is borra


@sem_node
def test_a_tela_e_o_motor_concordam_sobre_as_placas(app_isolado, tmp_path):
    casos = [{"canal": c, "lote": {} if lt is None else {"desfocar_placas": lt}, "corte": {} if k is None else {"placas_auto": k}}
             for c, lt, k in COMBINA]
    r = _no_node(tmp_path, f"""
import {{ padraoPlacas, placasDoCorte, resumoPlacas, textoPlacas }} from './lib/placas'
import {{ DesfoqueCorte }} from './pages/lote/editor/DesfoqueCorte'
import {{ renderToStaticMarkup }} from 'react-dom/server'
const corte = {{ id: 'C1', trechos: [{{ video: 'V1', inicio: 0, fim: 30 }}] }}
const videos = [{{ id: 'V1', nome: 'a.mp4', duracao: 60, vertical: false, url: '' }}]
const casos = {json.dumps(casos)}
console.log(JSON.stringify(casos.map(({{ canal, lote, corte: c }}) => {{
  const p = padraoPlacas(lote, canal)
  const html = renderToStaticMarkup(<DesfoqueCorte c={{{{ ...corte, ...c }} as never}} loteId="l" videos={{videos as never}} tempo={{0}} ir={{() => {{}}}} mudar={{() => {{}}}} placasLote={{p}} />)
  return {{ vale: placasDoCorte(c, p), texto: textoPlacas(c, p), selo: resumoPlacas(c, p),
    chave: /role="switch" aria-checked="(\\w+)"/.exec(html)?.[1], editor: html.includes(textoPlacas(c, p)), aviso: html.includes('Nunca é perfeito'), dica: html.includes('passou sem borrão') }}
}})))""")
    for (canal, lote, corte), t in zip(COMBINA, r):
        borra = _motor_borra(canal, lote, corte)
        caso = f"canal={canal} lote={lote} corte={corte}: {t}"
        assert t["vale"] is borra and t["chave"] == str(borra).lower() and t["editor"], caso
        assert t["texto"].startswith("Ligado" if borra else "Desligado"), caso
        # desligado, a tela só diz que a placa sai legível (o "nunca é perfeito" é de quem está com a chave ligada)
        assert t["aviso"] is t["dica"] is borra and t["texto"].endswith(": as placas saem legíveis.") is not borra, caso
        # quem decidiu: o corte, o lote (só quando é diferente do canal) ou o canal
        padrao = canal if lote is None else lote
        onde = "neste corte" if corte not in (None, padrao) else "neste lote" if padrao != canal else "neste canal"
        assert onde in t["texto"], caso
        # o selo do cartão só aparece quando o corte sai diferente do lote, ou o lote do canal
        diferente = borra != padrao or padrao != canal or corte is True
        assert t["selo"] == ("" if not diferente else "placas desfocadas" if borra else "placas sem desfoque"), caso


@sem_node
def test_sem_a_opcao_do_canal_a_tela_nao_inventa(tmp_path):
    r = _no_node(tmp_path, """
import { padraoPlacas, resumoPlacas, textoPlacas } from './lib/placas'
console.log(JSON.stringify([textoPlacas({}, padraoPlacas({}, undefined)), textoPlacas({}, padraoPlacas({ desfocar_placas: true }, undefined)),
  textoPlacas({}, padraoPlacas({ desfocar_placas: 'sim' }, false)), resumoPlacas({}, padraoPlacas({ desfocar_placas: true }, undefined))]))""")
    assert r[3] == ""                       # enquanto a opção do canal não chega, nenhum selo pisca no cartão
    assert r[0].startswith("Vale a opção deste canal") and "neste lote" in r[1] and r[2] == "Desligado neste canal: as placas saem legíveis."


def test_a_revisao_passa_a_escolha_do_lote_para_o_cartao_e_o_editor():
    rev, cartao = _fonte("pages/lote/RevisaoCortes.tsx"), _fonte("pages/lote/CartaoCorte.tsx")
    assert "padraoPlacas(lote.opcoes, placasCanal)" in rev and "placas={placas}" in rev and "placasCanal={" not in rev
    assert cartao.count("placas={placas}") == 2 and "placasDoCorte(c, placas)" in cartao and "resumoEditor(c, placas)" in cartao
    assert "comPlacas ? 'placas' : resumoPlacas(c, placas)" in cartao                  # "Mais ajustes" diz quando o lote desligou
    assert "placasLote={placas}" in _fonte("pages/lote/editor/EditorCorte.tsx")


# ---------------------------------------------------------------- I2 e I3: o que a tela promete sobre as placas
def test_canal_que_nao_e_de_motorista_le_que_a_placa_pode_escapar():
    placas = _fonte("lib/placas.ts")
    assert "Placa pequena, de longe ou de lado pode escapar: assista antes de postar." in placas
    assert re.search(r"motorista \? 'Desde o primeiro quadro[^']*'\s*: `\$\{PLACAS_PODE_ESCAPAR\}", _fonte("components/PrivacidadeCanal.tsx"))
    assert "!recursos.motorista ? PLACAS_PODE_ESCAPAR" in _fonte("pages/Estudio.tsx")


def test_edicao_completa_nao_manda_para_um_editor_que_nao_existe():
    assert "não dá para desfocar à mão, e a prévia mostra só o 1º minuto" in _fonte("lib/placas.ts")
    est, rev = _fonte("pages/Estudio.tsx"), _fonte("pages/lote/RevisaoEdicao.tsx")
    assert re.search(r"modo === 'edicao' \? LONGO_SEM_DESFOQUE_A_MAO\s*: <>[^\n]*Editar › Desfoque", est)
    assert "modo === 'edicao' ? '' : ' Confira na prévia.'" in est
    assert "placasDoCorte(e, padraoPlacas(lote.opcoes, placasCanal))" in rev and "'desfocadas' : 'não desfocadas'" in rev
    assert "{LONGO_SEM_DESFOQUE_A_MAO}" in rev
    # placas desligadas: diz o que fazer, e só nesse caso
    assert "Para mudar, faça o lote de novo no Estúdio." in _fonte("lib/placas.ts") and re.search(r"\{placas === false && <p[^>]*>\{LONGO_LIGAR_PLACAS\}", rev)


# ---------------------------------------------------------------- I4 e I5: o modo de exemplo faz o mesmo que o servidor
@sem_node
@pytest.mark.parametrize("seu", ["Ana", "Ana Paula", ""])
def test_modo_de_exemplo_igual_ao_servidor_no_canal_novo(cliente, app_isolado, tmp_path, seu):
    config.CONFIG_FILE.unlink(missing_ok=True)                 # instalação nova: só o "Meu canal" de fábrica
    longo = "Receitas da vó Ana para o dia a dia de quem tem pressa"
    passos = [("POST", "/api/boas-vindas", {"nome_canal": "Receitas da Ana", "seu_nome": seu}), ("GET", "/api/canais", None),
              ("GET", "/api/canais/meu_canal/nomes_liberados", None),
              ("POST", "/api/canais/meu_canal/nomes_liberados", {"nome": "dona  Cida"}),
              ("POST", "/api/canais/meu_canal/nomes_liberados", {"nome": "Dona cida"}),
              ("POST", "/api/canais/meu_canal/nomes_liberados", {"nome": "Rua 7"}),
              ("POST", "/api/canais", {"nome": "Conversa com a Bia"}), ("GET", "/api/canais/conversa_com_a_bia/nomes_liberados", None),
              ("POST", "/api/canais", {"nome": longo}), ("GET", "/api/aparencia?canal=meu_canal", None)]
    r = _no_node(tmp_path, f"""
import {{ responderMock }} from './api/mock'
;(async () => {{
  const sai = []
  for (const [m, u, c] of {json.dumps(passos, ensure_ascii=False)}) sai.push(await responderMock(m, u, c ?? undefined).then((v) => v, (e) => ({{ erro: e.status }})))
  console.log(JSON.stringify(sai)); process.exit(0)
}})()""", "?mock=1&cenario=novo-cliente&boasvindas=0")

    def resumo(passo, v):
        if "erro" in v:
            return v
        if passo[1].endswith("nomes_liberados"):
            return v
        if passo[1].startswith("/api/aparencia"):
            return {"nome": v["identidade"]["nome"], "arroba": v["identidade"]["arroba"], "marca": v["marca_dagua"]["texto"]}
        if passo[1] == "/api/canais" and passo[0] == "GET":
            return [[c["id"], c["nome"], c["identidade"]] for c in v["canais"]]
        return None if passo[1] == "/api/boas-vindas" else [v["id"], v["nome"], v["identidade"]]
    for passo, exemplo in zip(passos, r):
        s = cliente.request(passo[0], passo[1], json=passo[2]) if passo[2] else cliente.get(passo[1])
        servidor = s.json() if s.status_code < 400 else {"erro": s.status_code}
        assert resumo(passo, exemplo) == resumo(passo, servidor), passo
    canal = r[1]["canais"][0]["identidade"]
    assert canal["nome"] == "Receitas da Ana" and canal["arroba"] == "" and "SEU CANAL" not in json.dumps(r, ensure_ascii=False)
    assert ("Ana" in r[7]["nomes"]) is bool(seu) and "dona Cida" in r[7]["nomes"]          # o 2º canal herda


@sem_node
def test_renomear_o_canal_leva_o_nome_no_video_e_a_marca(cliente, app_isolado, tmp_path):
    """Só muda o que era igual ao nome antigo ou estava vazio; o que a pessoa escreveu fica. Nome comprido: a mesma versão
    curta (40 letras). No modo de exemplo e no servidor."""
    config.CONFIG_FILE.unlink(missing_ok=True)
    longo = "Receitas da vó Ana para o dia a dia de quem tem pressa"
    passos = [("POST", "/api/canais", {"nome": "Viagens da Lulia"}), ("PUT", "/api/canais/viagens_da_lulia", {"nome": "Viagens da Júlia"}),
              ("PUT", "/api/canais/viagens_da_lulia", {"identidade": {"marca_dagua": "@julia"}}), ("PUT", "/api/canais/viagens_da_lulia", {"nome": longo}),
              ("PUT", "/api/canais/viagens_da_lulia", {"nome": "Júlia"}), ("PUT", "/api/canais/meu_canal", {"nome": "Receitas"})]
    r = _no_node(tmp_path, f"""
import {{ responderMock }} from './api/mock'
;(async () => {{
  const sai = []
  for (const [m, u, c] of {json.dumps(passos, ensure_ascii=False)}) sai.push(await responderMock(m, u, c ?? undefined))
  console.log(JSON.stringify(sai)); process.exit(0)
}})()""", "?mock=1&cenario=novo-cliente&boasvindas=0")
    certo = [("Viagens da Lulia", "Viagens da Lulia"), ("Viagens da Júlia", "Viagens da Júlia"), ("Viagens da Júlia", "@julia"),
             ("Receitas da vó Ana para o dia a dia de", "@julia"), ("Júlia", "@julia"), ("Receitas", "Receitas")]
    assert [(c["identidade"]["nome"], c["identidade"]["marca_dagua"]) for c in r] == certo
    if not hasattr(canais, "renomear"):
        pytest.skip("o servidor desta árvore ainda não renomeia junto (canais.renomear)")
    servidor = [cliente.request(m, u, json=c).json() for m, u, c in passos]
    assert [(c["identidade"]["nome"], c["identidade"]["marca_dagua"]) for c in servidor] == certo


def test_da_para_escrever_um_nome_que_nunca_leva_bipe():
    f = _fonte("components/NomesLiberados.tsx")
    assert "api.liberarNome(canal, nome)" in f and ">Adicionar nome<" in f


@sem_node
def test_nome_recusado_na_tela_e_o_que_o_servidor_recusa(tmp_path):
    from fastapi import HTTPException

    from cortes_app import servidor
    nomes = ["Marlene", "Dona Marlene 2", "Ana.", "D'Ávila", "Ana-Lú", "Zé", "9 dedos", "@bia", "Seu Zé 😀", "- Ana"]
    r = _no_node(tmp_path, f"""
import {{ NOME_INVALIDO, nomeValido }} from './components/NomesLiberados'
console.log(JSON.stringify([NOME_INVALIDO, {json.dumps(nomes, ensure_ascii=False)}.map(nomeValido)]))""")

    def aceita(n):
        try:
            return bool(servidor._nome_ok(n))
        except HTTPException:
            return False
    assert r[0] == "Use só letras, sem número nem símbolo. Ex.: Marlene" and r[1] == [aceita(n) for n in nomes]


@sem_node
def test_passo_do_nome_termina_sem_arroba_e_sem_foto(tmp_path):
    """O passo 1 só pedia o nome para terminar; o que falta vira uma linha curta, opcional."""
    r = _no_node(tmp_path, """
import { ChecklistPrimeirosPassos } from './components/ChecklistPrimeirosPassos'
import { MemoryRouter } from 'react-router-dom'
import { renderToStaticMarkup } from 'react-dom/server'
const lote = { id: 'lote', titulo: 'Fazer um lote', feito: false, acao: 'Novo lote', para: '/estudio' }
const nome = (feito, opcional) => ({ id: 'nome', titulo: 'Conferir o nome', dica: 'Só o nome é preciso.', feito, opcional, acao: 'Conferir', para: '/configuracoes' })
console.log(JSON.stringify([[false, 'o @ e a foto do canal'], [true, 'o @ e a foto do canal'], [true, '']].map(([f, o]) =>
  renderToStaticMarkup(<MemoryRouter><ChecklistPrimeirosPassos passos={[nome(f, o), lote]} /></MemoryRouter>).replace(/<[^>]+>/g, ' ').replace(/\\s+/g, ' '))))""")
    assert "Só o nome é preciso." in r[0] and "(opcional)" not in r[0]
    assert "Feito: conferir o nome" in r[1] and "Falta o @ e a foto do canal (opcional). Completar" in r[1]
    assert "Feito: conferir o nome" in r[2] and "Falta" not in r[2]
    assert "feito: !semNome(identPadrao?.nome ?? config.nome_canal)," in _fonte("pages/Hoje.tsx")


def test_com_o_nome_escrito_o_estilo_so_cobra_o_arroba():
    f = _fonte("pages/Aparencia.tsx")
    assert "nomeCanal ? 'Falta o @ do canal' : 'O nome do canal ainda é o provisório'" in f


def test_salvar_o_canal_nao_traz_o_valor_velho_de_volta():
    """Depois de salvar, o campo voltava ao valor antigo ("SEU CANAL"), a página dizia "não salvo" e salvar de novo desfazia
    a resposta: o canal devolvido pelo servidor entra na lista antes de o campo ser refeito."""
    f = _fonte("components/CanaisCanal.tsx")
    assert f.count("canalSalvo(canais, await api.editarCanal(canal, {") == 2          # nome no vídeo e regras do lote
    assert "canais.setDados((d) => d && {" in f and "(x.id === novo.id ? novo : x)" in f


# ---------------------------------------------------------------- I6 e I9: um canal só na página de Configurações
def test_jeito_de_falar_usa_o_canal_da_pagina():
    f = _fonte("pages/Configuracoes.tsx")
    corpo = re.search(r"function JeitoDeFalar\(.*?\n}\n", f, re.S).group(0)
    assert "useState" not in corpo and "valor[canal]" in corpo and "[canal]: e.target.value" in corpo
    uso = re.search(r"<JeitoDeFalar [^/]*?/>.*?/>", f, re.S).group(0)
    assert "canal={canalConteudo}" in uso and "<SeletorCanal valor={canalConteudo} mudar={trocarCanal}" in uso


def test_aviso_de_canal_criado_segue_a_lista():
    f = _fonte("pages/Configuracoes.tsx")
    assert "const criado = canaisLista.dados?.canais.find((x) => x.id === criadoId) ?? null" in f


# ---------------------------------------------------------------- I8, I10, I11, I12 e o "5 cortes" fixo
@sem_node
def test_pergunta_do_resultado_sem_o_faturamento_fora_do_canal_de_motorista(tmp_path):
    r = _no_node(tmp_path, """
import { AjustesExtras, SeloPergunta } from './pages/lote/Revisao141'
import { renderToStaticMarkup } from 'react-dom/server'
const c = { id: 'C1', pergunta_resultado: true } as never
console.log(JSON.stringify([true, false].map((m) => renderToStaticMarkup(<><AjustesExtras c={c} mudar={() => {}} motorista={m} /><SeloPergunta c={c} motorista={m} /></>))))""")
    assert "Chuta aí quanto eu fiz?" in r[0] and "chuta quanto eu fiz" in r[0]          # o canal do Danilo, como na 1.7.3
    assert "quanto eu fiz" not in r[1] and "Quanto você acha que custou?" in r[1] and "mostra a resposta" in r[1]
    f = _fonte("pages/lote/CartaoCorte.tsx")
    assert "<AjustesExtras c={c} mudar={mudar} motorista={motorista} />" in f and "<SeloPergunta c={c} motorista={motorista} />" in f


def test_clique_fora_e_esc_nao_fecham_as_boas_vindas():
    ui = re.search(r"export function Modal\(.*?\n}\n", _fonte("components/ui.tsx"), re.S).group(0)
    assert "onMouseDown={soNoBotao ? undefined : fechar}" in ui and "e.key === 'Escape' && !soNoBotao && fechar()" in ui
    assert re.search(r"<Modal aberto=\{aberto\} fechar=\{pular\} soNoBotao ", _fonte("components/BoasVindas.tsx"))


def test_publicar_sem_nenhum_video_pronto_mostra_por_onde_comecar():
    f = _fonte("pages/Publicar.tsx")
    vazio = re.search(r"\{dados && !dados\.length && \((.*?)\n      \)\}", f, re.S).group(1)
    assert "Os vídeos que você gerar aparecem aqui para postar." in vazio and "nav('/estudio')" in vazio and "Novo lote" in vazio
    assert "{dados && !!dados.length && !atual && (" in f


def test_meus_cortes_sem_nenhum_lote_tem_o_botao_novo_lote():
    f = _fonte("pages/MeusCortes.tsx")
    vazio = re.search(r"function SemVideos\(\) \{(.*?)\n\}\n", f, re.S).group(1)
    assert re.search(r"lotes\?\.length === 0 \? <Botao variante=\"primario\" icone=\{Plus\} onClick=\{\(\) => nav\('/estudio'\)\}>Novo lote<", vazio)
    assert "Ver lotes esperando revisão" in vazio and "<SemVideos />" in f


def test_novidades_da_174_dizem_o_que_vale_no_canal_do_danilo():
    f = _fonte("components/ModalNovidades.tsx")
    cartoes = [c.split("\n  // ")[0] for c in re.split(r"(?=\{ versao: '\d)", f) if c.startswith("{ versao: '1.7.4'")]
    assert len(cartoes) == 5 and "nada muda" not in "".join(cartoes).lower()
    vale = [c for c in cartoes if "textoDanilo: 'Vale também no canal do Danilo.'" in c]
    assert [re.search(r"titulo: '([^']+)'", c).group(1) for c in vale] == ["Placa bem perto da câmera", "Borrão do rosto mais suave", "Telefone dito aos poucos"]
    v = json.loads((RAIZ.parent / "versao.json").read_text(encoding="utf-8"))
    assert "Danilo" not in " ".join(v["novidades"]) and "Destaq" in v["novidades"][0] and len(v["novidades"]) <= 5


def test_um_minuto_so_quando_o_canal_pede_corte_longo():
    assert "exigidos <= 0 ? '' : n === 1 ?" in _fonte("pages/lote/RevisaoCortes.tsx")


def test_passos_da_biblioteca_do_youtube_iguais_no_exemplo_e_no_servidor():
    from cortes_app import musica_yt
    yt = next(f for f in musica_yt.FONTES_LIVRES if "audiolibrary" in f["url"])
    assert repr(yt["passos"][0]) in _fonte("api/musicaMock.ts")


def test_sem_sobra_de_texto_de_um_dono_so():
    """"como sempre" e "ele falou" não dizem nada a quem acabou de instalar; "a série" virou "o desafio"; e o número de
    cortes do lote é de cada canal."""
    ruim = re.compile(r"\b(?:como|de) sempre\b|\bquando ele repete\b|\bo que ele falou\b|\b(?:a|da) série\b|\bos 5 cortes\b", re.I)
    achados = []
    for arq in sorted(WEB.rglob("*.ts*")):
        nome = arq.relative_to(WEB).as_posix()
        if "mock" in nome.lower() or nome == "components/ModalNovidades.tsx":           # exemplo e histórico das versões
            continue
        for n, linha in enumerate(arq.read_text(encoding="utf-8").splitlines(), 1):
            texto = re.sub(r"\{?/\*.*?(\*/\}?|$)|(?<!:)//.*|^\s*\*.*", "", linha)
            if ruim.search(texto):
                achados.append(f"{nome}:{n}: {linha.strip()[:160]}")
    assert not achados, "\n".join(achados)


def test_revisao_comeca_pelos_cortes_e_menu_curto():
    """O primeiro corte aparece ao abrir: o que vale para o lote inteiro fica em "Opções do lote", fechado; as telas pouco usadas, em "Extras"."""
    f = _fonte("pages/lote/RevisaoCortes.tsx")
    assert "const [opcoesAbertas, setOpcoesAbertas] = useState(false)" in f
    bloco = re.search(r'<section id="opcoes-lote".*?</section>', f, re.S).group(0)
    assert "hidden={!opcoesAbertas}" in bloco and "!opcoesAbertas && musicaSumiu" in f and "if (musicaSumiu) problemas.push" in f
    assert all(x in bloco for x in ("<PedidoDoLote", "<MusicaDoLote", "<BuscaFala", "Selo do desafio neste lote", "Meus trechos", "Vistas da GoPro"))
    assert f.index("<PedidoDoLote") > f.index("aviso_pedido && (") or "!opcoesAbertas && plano.aviso_pedido" in f
    menu = _fonte("components/Layout.tsx")
    assert all(f"para: '/{x}'" in menu for x in ("memes", "musica", "efeitos", "voz", "referencias")) and "EXTRAS.some((x) => pathname.startsWith(x.para))" in menu


def test_ajuda_ao_lado_do_sino_e_tela_de_atualizacao():
    menu = _fonte("components/Layout.tsx")
    assert re.search(r"<ChipAtualizacao />\s*<AjudaTopo />\s*<BotaoClaroEscuro />\s*<ErrosGuardados />\s*<Notificacoes />", menu) and "<TelaAtualizando />" in menu
    assert "mostrarAtualizando({ versao, atual })" in _fonte("components/Atualizacao.tsx")
    tela = _fonte("components/TelaAtualizando.tsx")
    assert "fetch('/api/saude'" in tela and "'estudio-de-cortes'" in tela and "window.location.reload()" in tela and "Não clique no atalho" in tela


def test_mudanca_sem_salvar_e_contada_antes_de_atualizar():
    """O app se recarrega sozinho no fim da atualização: cada tela com texto por salvar tem de entrar na conta do aviso."""
    for tela in ("pages/Configuracoes.tsx", "pages/Referencias.tsx", "pages/Publicar.tsx", "pages/lote/editor/LegendaCorte.tsx"):
        assert "useContaMudanca(!!mudou)" in _fonte(tela), tela
    assert "saidaLivre()" in _fonte("pages/lote/usePlano.ts") and "temMudancaSemSalvar()" in _fonte("components/Atualizacao.tsx")
