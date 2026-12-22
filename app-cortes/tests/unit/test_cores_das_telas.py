"""Guarda das cores das telas: o app tem 4 cores e 2 fundos (escuro e claro), e uma tela nova quase sempre é feita olhando
só para o escuro. Este teste lê os arquivos da tela (não abre navegador, leva menos de 1 s) e reprova:

1. cor fixa num componente (letra branca, #hex, preto translúcido...) fora de uma lista curta com o motivo escrito;
2. par de cores ilegível em qualquer uma das 8 combinações, cor roxa, cor criada só num dos fundos;
3. nome de cor ou de fundo que não bate entre a página, a tela e o motor.

Reprovou uma tela sua? A mensagem diz a linha e o que usar. O guia está no topo de web/src/index.css. O contraste medido
nas telas abertas, com tudo junto, é o web/medidor/medir.mjs."""
import colorsys
import re
from collections import Counter

import pytest

from cortes_app import config, pagina_tela

WEB = config.BASE / "web"
SRC = WEB / "src"
CSS = (SRC / "index.css").read_text(encoding="utf-8")
CORES, FUNDOS = ("faixa", "painel", "grafite", "brasa"), ("escuro", "claro")

# ================================================================ 1. cor fixa nos componentes
# Desenho inteiro: não muda com o fundo, porque imita o vídeo pronto (ou é a marca).
DESENHO = {
    "components/PreviaCelular.tsx": "o celular da prévia: por dentro é o vídeo, igual nos dois fundos",
    "components/LegendaPrevia.tsx": "a legenda simulada, com as cores que vão no vídeo",
    "components/ArteAnimacao.tsx": "as animações que entram no vídeo",
    "components/LogoDestaq.tsx": "a marca",
}
# Cor fixa conferida, uma a uma: arquivo -> (o que pode aparecer, por quê). Repetiu, conta de novo.
CONFERIDO = {
    "components/DesafioCanal.tsx": ("border-white/10 #46525e #2b333c #1b2026 #FFE14D #111", "desenho do selo como sai no vídeo"),
    "components/LogoCanal.tsx": ("#2a2d36 #1d2027", "quadriculado atrás de figura sem fundo"),
    "components/ExtrasCorte.tsx": ("#2a2d36 #1d2027", "quadriculado atrás de figura sem fundo"),
    "pages/EfeitosProntos.tsx": ("#2a2d36 #1d2027", "quadriculado atrás de figura sem fundo"),
    "components/EnviarCelular.tsx": ("bg-white bg-white text-black text-black", "código QR: preto no branco, senão o celular não lê"),
    "components/Diagnostico.tsx": ("bg-black/30 outline-primario", "atrás da foto anexada e foco do X em cima dela"),
    "pages/Aparencia.tsx": ("#F5C518 #E5243B #FFE14D #7C5CFF #111111 #FFFFFF #00B37E #FF7A00 #1E88E5 #27314f #0b0c12 #0b0c12"
                            " text-white #000 bg-primario", "cores que a pessoa escolhe para o vídeo e amostras dele"),
    "pages/MeusCortes.tsx": ("border-white/90 bg-black/40 border-primario", "caixinha de marcar em cima da miniatura"),
    "pages/lote/editor/DesfoqueCorte.tsx": ("border-primario border-white/80 rgba(2 border-white bg-primario border-primario",
                                            "caixas desenhadas em cima do quadro do vídeo"),
    "pages/lote/editor/LegendaCorte.tsx": ("text-white #000 rgba(0", "prévia da frase com a cor que vai no vídeo"),
    "pages/lote/editor/VistasGoPro.tsx": ("border-primario", "recorte em cima do quadro do vídeo"),
    "components/ui.tsx": ("text-primario", "o visto dentro da bolinha escura da chave ligada"),
    "../tailwind.config.js": ("#ffffff26 #ffffff33", "brilho de 1 px no alto do botão cheio"),
    # chegam com as outras funções da mesma leva (lidas no código delas: tudo desenhado em cima do quadro do vídeo)
    "components/BarraDoVideo.tsx": ("rgb(0 rgb(2", "a barra de progresso como sai no vídeo"),
    "components/CamadaPrevia.tsx": ("text-white rgb(0", "o crédito da fonte como sai no vídeo"),
    "lib/barra.ts": ("#FFE14D #F5C518", "cores da barra que vão no vídeo"),
    "components/GaleriaLegendas.tsx": ("#3c4d57 bg-black/55 text-white", "amostra da legenda em cima de uma cena"),
    "components/pedaco/Tocador.tsx": ("text-white/70 text-white/70", "aviso em cima do quadro preto do vídeo"),
    "components/capa/PalcoCapa.tsx": ("outline-white outline-white/85 outline-white", "contorno do texto em cima da capa"),
    "components/capa/PerfilCapa.tsx": ("text-white", "as visualizações em cima da foto, como no celular"),
    "components/capa/EditorCapa.tsx": ("#111 #fff", "letra preta ou branca em cima da cor que a pessoa escolheu"),
    "components/JuntarCortes.tsx": ("text-white", "botão de assistir em cima da miniatura"),
    "components/AssAoVivo.tsx": ("#FFFFFF rgba(0 rgba(0", "a legenda como sai no vídeo"),
}

_UTIL = r"(?:bg|text|border(?:-[trblxyse])?|ring|ring-offset|fill|stroke|from|via|to|shadow|outline|divide|decoration|accent|caret|placeholder)"
_ALFA = r"(?:/(?:\d+|\[[\d.]+\]))?"
_FIM = r"(?![\w/.-])"
_PALETA = "slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose"
_VIDEO = "em cima de vídeo ou miniatura: bg-video-fundo/75 com text-video-texto; no resto: text-texto, bg-painel2, border-linha2..."
REGRAS = [
    ("branco ou preto fixo", re.compile(rf"(?<![\w-]){_UTIL}-(?:white|black){_ALFA}{_FIM}"), _VIDEO),
    ("cor escrita em #hex", re.compile(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})(?![0-9a-zA-Z-])"),
     "uma cor do guia (text-atencao, bg-painel2...) ou, em SVG e style, cor('nome')"),
    ("cor escrita em números", re.compile(r"\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch)\(\s*[\d.]"), "cor('nome', opacidade) de lib/tema.ts"),
    ("cor da paleta do Tailwind", re.compile(rf"(?<![\w-]){_UTIL}-(?:{_PALETA})-\d{{2,3}}{_ALFA}{_FIM}"), "sucesso, atencao, erro, info ou uma cor do guia"),
    ("nome de cor", re.compile(rf"""\b(?:fill|stroke|color|background|\w+Color)\s*[=:]\s*\{{?\s*['"](?:white|black|{_PALETA}|grey|brown|gold)\b"""), _VIDEO),
    ("fundo do navegador preso", re.compile(r"\[color-scheme:"), "nada: o index.css já troca o calendário e as barras com o fundo"),
    ("cor do botão usada como letra", re.compile(rf"(?<![\w-])(?:text|fill|stroke|placeholder|decoration)-primario{_ALFA}{_FIM}"),
     "text-primario-claro (no fundo claro o amarelo some como letra)"),
    ("cor do botão usada como borda", re.compile(rf"(?<![\w-])(?:border(?:-[trblxyse])?|ring|outline|divide)-primario{_ALFA}{_FIM}"),
     "border-primario-borda"),
    ("cor do botão sem contorno", re.compile(rf"(?<![\w-])bg-primario{_ALFA}{_FIM}"),
     "junto com shadow-fio (barra, bolinha) ou shadow-botao (botão); item marcado é bg-primario-fundo"),
]


def _forca(classe: str) -> float:
    m = re.search(r"/(?:(\d+)|\[([\d.]+)\])$", classe)
    return 100 if not m else float(m[1]) if m[1] else float(m[2]) * 100


def _resolvido(linha: str, cor: str) -> bool:
    """O que se basta sozinho, sem precisar da lista: letra ou fio branco na própria chapa escura, marca branca com contorno
    preto (aparece em cima de qualquer foto), preto atrás do vídeo, véu em cima da miniatura e botão cheio com contorno."""
    fixas = REGRAS[0][1].findall(linha)

    def tem(comeco, minimo):
        return any(c.startswith(comeco) and _forca(c) >= minimo for c in fixas)

    chapa_escura = tem("bg-black", 55) or tem("from-black", 70) or bool(re.search(r"bg-video-fundo/(?:5[5-9]|[6-9]\d)", linha))
    contorno_preto = tem("border-black", 50) or "_rgba(0,0,0" in linha
    if cor.startswith("text-white"):
        return chapa_escura and _forca(cor) >= 75
    if re.match(r"border-white|ring-white", cor):
        return chapa_escura or (contorno_preto and _forca(cor) >= 75)
    if cor.startswith("border-black"):
        return tem("bg-white", 85)
    if cor.startswith("text-black"):
        return tem("bg-white", 85)
    if cor.startswith("bg-white"):
        return _forca(cor) >= 85 and (tem("text-black", 90) or contorno_preto)
    if cor.startswith("bg-black"):
        return (_forca(cor) == 100 or "absolute inset-0" in linha
                or (_forca(cor) >= 55 and (tem("text-white", 75) or "text-video-" in linha)))
    if re.match(r"(?:from|via|to)-black", cor):
        return True
    if cor.startswith("bg-primario"):       # tinta fraca (até 25%) não precisa: some, mas não apaga nada
        return _forca(cor) <= 25 or bool(re.search(r"shadow-(?:botao|fio|puxador)|border-primario-(?:contorno|borda)|text-primario-texto|\bcor ?=", linha))
    return False


def _sem_comentario(texto: str) -> str:
    """Tira os comentários sem mudar o número das linhas."""
    texto = re.sub(r"/\*.*?\*/", lambda m: "\n" * m[0].count("\n"), texto, flags=re.S)
    return re.sub(r"(?m)(^|[\s;,{(])//.*$", r"\1", texto)


def achar(texto: str):
    """[(linha, regra, cor, dica)] de cada cor fixa que não se resolve na própria linha."""
    achadas = []
    for n, linha in enumerate(_sem_comentario(texto).splitlines(), 1):
        if "<svg xmlns=" in linha:          # figura inteira de exemplo (modo de exemplo), não é tela
            continue
        for regra, padrao, dica in REGRAS:
            achadas += [(n, regra, m[0], dica) for m in padrao.finditer(linha) if not _resolvido(linha, m[0])]
    return achadas


def _arquivos():
    for p in sorted([*SRC.rglob("*.ts"), *SRC.rglob("*.tsx"), WEB / "tailwind.config.js"]):
        nome = p.relative_to(SRC).as_posix() if SRC in p.parents else "../" + p.name
        if nome not in DESENHO and "mock" not in nome.lower() and not nome.endswith(".d.ts"):
            yield nome, p


def test_nenhuma_cor_fixa_nova():
    erros = []
    for nome, p in _arquivos():
        sobra = Counter(CONFERIDO.get(nome, ("", ""))[0].split())
        for n, regra, cor, dica in achar(p.read_text(encoding="utf-8")):
            if sobra[cor] > 0:
                sobra[cor] -= 1
            else:
                erros.append(f"web/src/{nome}:{n}  {cor}  ({regra}). Use {dica}")
    assert not erros, ("cor fixa some num dos fundos (claro ou escuro). Troque pela cor do guia no topo de web/src/index.css; "
                       "se for desenho do próprio vídeo, some à lista CONFERIDO deste teste com o motivo:\n" + "\n".join(erros))


@pytest.mark.parametrize("linha, pega", [
    ('<p className="text-white">oi</p>', "text-white"),
    ('<p className="border border-white/10 bg-painel">', "border-white/10"),
    ('<div className="fixed inset-0 z-50 bg-black/60">', "bg-black/60"),                    # véu de janela: bg-veu
    ('<b className="bg-black/40 text-white">', "text-white"),                                # chapa fraca: some na foto clara
    ('<i className="rounded-md border border-black/20 bg-white" />', "bg-white"),              # contorno fraco: some no claro
    ('<i className="shadow-[0_0_0_1px_#ffffff22]">', "#ffffff22"),
    ('<i className="bg-[linear-gradient(175deg,#465566_0%,#171C22_100%)]">', "#465566"),
    ("const c = 'rgba(255, 199, 44, .4)'", "rgba(2"),
    ("<path fill=\"#fff\" />", "#fff"),
    ("<path fill={'white'} />", "fill={'white"),
    ('<i className="text-purple-400">', "text-purple-400"),
    ('<i className="hover:bg-zinc-800/50">', "bg-zinc-800/50"),
    ('<input className="campo [color-scheme:dark]" />', "[color-scheme:"),
    ('<b className="text-primario">', "text-primario"),
    ('<b className="focus:border-primario">', "border-primario"),
    ('<i className="h-1 bg-primario" />', "bg-primario"),
    ('<i className="h-1 bg-primario/60" />', "bg-primario/60"),
])
def test_o_guarda_pega(linha, pega):
    assert pega in [c for _, _, c, _ in achar(linha)]


@pytest.mark.parametrize("linha", [
    '<p className="text-texto bg-painel2 border-linha2">',
    '<b className="absolute bottom-1 rounded bg-black/75 px-1 text-white">0:41</b>',
    '<b className="bg-video-fundo/75 text-video-ok">Postado</b>',
    '<button className="absolute rounded-lg border border-white/25 bg-black/75 text-white">Capa</button>',
    '<i className="absolute w-[5px] rounded-full border border-black/70 bg-white" />',
    '<i className="absolute border border-dashed border-white/80 shadow-[0_0_0_1px_rgba(0,0,0,.45)]" />',
    '<video className="h-full w-full bg-black" />',
    '<span className="absolute inset-0 bg-black/0 group-hover:bg-black/30" />',
    '<div className="bg-gradient-to-t from-black/80 to-transparent text-white">',
    '<b className="bg-primario text-primario-texto shadow-botao">',
    '<i className="h-full bg-primario shadow-fio" />',
    '<li className="border-primario-borda bg-primario-fundo text-primario-claro">',
    '<span className="bg-primario/15 text-primario-claro">padrão</span>',
    "  // era text-white e #fff até a 1.7.4",
    "  /* text-white */",
    "<a href=\"https://exemplo.com/#abc-secao\">",
    '<Link to="/configuracoes?aba=sistema#app">',
])
def test_o_guarda_nao_implica_com(linha):
    assert not achar(linha)


def test_folha_de_estilo_sem_cor_fixa_depois_dos_temas():
    resto = re.sub(r"\.hachura \{.*?\}", "", _sem_comentario(CSS)[_sem_comentario(CSS).index("@layer base"):], flags=re.S)
    achadas = [m[0] for _, padrao, _ in REGRAS[:5] for m in padrao.finditer(resto)]
    assert not achadas, f"use rgb(var(--nome)) no index.css: {achadas}"      # .hachura é desenhada em cima da prévia


# ================================================================ 2. as 8 combinações
def _blocos():
    texto = _sem_comentario(CSS)
    texto = texto[texto.index(":root"):texto.index("@layer base")]
    for seletores, corpo in re.findall(r"([^{};]+)\{([^{}]*)\}", texto):
        yield [s.strip() for s in seletores.split(",")], dict(
            (k, v.strip()) for k, v in re.findall(r"--([\w-]+):\s*([^;]+);", corpo))


def _peso(seletor: str, cor: str, fundo: str):
    """Quantos atributos casam (a especificidade), ou None se o bloco não vale nesta combinação."""
    pedidos = re.findall(r'\[data-(tema|fundo)="(\w+)"\]', seletor)
    if any(v != {"tema": cor, "fundo": fundo}[k] for k, v in pedidos):
        return None
    return len(pedidos) or (1 if seletor == ":root" else None)


def tokens(cor: str, fundo: str) -> dict:
    """As variáveis valendo no <html data-tema data-fundo>, na ordem do navegador (especificidade, depois posição)."""
    validos = []
    for n, (seletores, valores) in enumerate(_blocos()):
        pesos = [p for p in (_peso(s, cor, fundo) for s in seletores) if p is not None]
        if pesos:
            validos.append((max(pesos), n, valores))
    v = {}
    for _, _, valores in sorted(validos, key=lambda x: x[:2]):
        v.update(valores)

    def resolver(x, volta=0):
        m = re.fullmatch(r"var\(--([\w-]+)\)", x)
        return resolver(v[m[1]], volta + 1) if m and volta < 9 else x
    saida = {}
    for k, x in v.items():
        x = resolver(x)
        rgb = re.fullmatch(r"(\d+) (\d+) (\d+)", x)
        saida[k] = tuple(map(int, rgb.groups())) if rgb else x
    return saida


def contraste(a, b) -> float:
    def luz(c):
        r = [x / 255 / 12.92 if x / 255 <= .04045 else ((x / 255 + .055) / 1.055) ** 2.4 for x in c]
        return .2126 * r[0] + .7152 * r[1] + .0722 * r[2]
    x, y = sorted((luz(a), luz(b)), reverse=True)
    return (x + .05) / (y + .05)


def sobre(frente, alfa, atras):
    return tuple(f * alfa + a * (1 - alfa) for f, a in zip(frente, atras))


COMBINACOES = [(c, f) for f in FUNDOS for c in CORES]
AVISOS = ("sucesso", "atencao", "erro", "info")
BRANCO, PRETO = (255, 255, 255), (0, 0, 0)


def _pares(v, fundo):
    """(o que, em cima de quê, contraste, mínimo): letra 4,5; ícone, borda de campo e marca da linha do tempo 3."""
    letras = ("texto", "texto2", "texto3", "primario-claro")
    escolhido = {b: sobre(v["primario-fundo"], float(v["primario-fundo-a"]), v[b]) for b in ("painel", "painel2", "fundo")}
    for b in ("fundo", "painel", "painel2", "campo", "escolhido"):
        for t in (*letras, *AVISOS):
            yield t, b, contraste(v[t], v[b]), 4.5
    for t in letras:
        yield t, "painel3", contraste(v[t], v["painel3"]), 4.5
        for b, c in escolhido.items():
            yield t, f"item marcado no {b}", contraste(v[t], c), 4.5
    for b in ("painel", "painel2"):
        yield "primario-claro", f"selo (bg-primario/15) no {b}", contraste(v["primario-claro"], sobre(v["primario"], .15, v[b])), 4.5
    for t in AVISOS:
        for b in ("painel", "painel2", "fundo"):
            for alfa in (.07, .10, .15):
                chapa = sobre(v[f"{t}-tinta"], alfa, v[b])
                # no escuro, o vermelho em cima da tinta mais forte dele fica em 4,2 a 4,4 desde sempre: o escuro não muda nesta função
                yield t, f"tinta de {t} a {alfa:.0%} no {b}", contraste(v[t], chapa), 4.1 if fundo == "escuro" else 4.5
                yield "texto", f"tinta de {t} a {alfa:.0%} no {b}", contraste(v["texto"], chapa), 4.5
        yield t, "painel3 (ícone)", contraste(v[t], v["painel3"]), 3
        for b in ("painel", "painel3", "fundo"):
            yield f"{t}-tinta", f"{b} (bolinha, barra)", contraste(v[f"{t}-tinta"], v[b]), 3
    for b in ("primario", "primario-hover", "primario-pressionado"):
        yield "primario-texto", b, contraste(v["primario-texto"], v[b]), 4.5
        if b != "primario-pressionado":     # a segunda linha do botão grande do Hoje (80%), parado e com o mouse em cima
            yield "primario-texto a 80%", b, contraste(sobre(v["primario-texto"], .8, v[b]), v[b]), 4.5
    for b in ("fundo", "painel", "painel2"):
        yield "contorno", b, contraste(v["contorno"], v[b]), 3
        yield "primario-borda", b, contraste(v["primario-borda"], v[b]), 3
        yield "foco", b, contraste(v["foco"], v[b]), 3
        for n in ("youtube", "tiktok", "instagram", "twitch", "kick", "drive", "outro"):
            yield f"rede-{n}", b, contraste(v[f"rede-{n}"], v[b]), 3
        if fundo == "claro":        # no escuro são discretas de propósito
            yield "contorno-fino", b, contraste(v["contorno-fino"], v[b]), 3
    for b in ("fundo", "painel", "painel2", "painel3"):
        yield "primario-contorno", b, contraste(v["primario-contorno"], v[b]), 3
    for b, c in (("painel", v["painel"]), ("painel com tinta de info", sobre(v["info-tinta"], .05, v["painel"]))):
        yield "ícone apagado", b, contraste(sobre(v["texto3"], float(v["apagado-icone-a"]), c), c), 3
    # editor e linha do tempo
    for forca in ("tl-apagado-a", "tl-par-a"):          # o horário que não está escolhido e o trecho par são mais fracos
        yield "tl-corte-texto", f"tl-corte com {forca}", contraste(v["tl-corte-texto"], sobre(v["tl-corte"], float(v[forca]), v["tl-fundo"])), 4.5
    yield "tl-corte-texto", "tl-corte", contraste(v["tl-corte-texto"], v["tl-corte"]), 4.5
    for n in range(1, 7):
        yield "capitulo-texto", f"capitulo-{n}", contraste(v["capitulo-texto"], v[f"capitulo-{n}"]), 4.5
        yield f"capitulo-{n}", "tl-fundo", contraste(v[f"capitulo-{n}"], v["tl-fundo"]), 3
    for n in ("velocidade", "replay", "congelar", "zoom", "tremor", "pronto"):
        yield "ef-texto", f"ef-{n}", contraste(v["ef-texto"], v[f"ef-{n}"]), 4.5
        yield f"ef-{n}", "tl-fundo", contraste(v[f"ef-{n}"], v["tl-fundo"]), 3
    for n in ("marca", "hilight", "novo", "musica", "popup", "meme", "selo", "emoji", "bipe", "risada", "fala-escolhido"):
        yield f"tl-{n}", "tl-fundo", contraste(v[f"tl-{n}"], v["tl-fundo"]), 3
    # em cima da miniatura: a chapa a 75% tem de segurar a letra até na foto toda branca
    for n in ("texto", "ok", "atencao", "erro"):
        yield f"video-{n}", "chapa em foto branca", contraste(v[f"video-{n}"], sobre(v["video-fundo"], .75, BRANCO)), 4.5
        yield f"video-{n}", "chapa em foto preta", contraste(v[f"video-{n}"], sobre(v["video-fundo"], .75, PRETO)), 4.5
    yield "video-destaque", "chapa em foto branca (ícone)", contraste(v["video-destaque"], sobre(v["video-fundo"], .75, BRANCO)), 3


@pytest.mark.parametrize("cor, fundo", COMBINACOES)
def test_pares_legiveis(cor, fundo):
    ruins = [f"{a} em {b}: {c:.2f} (mínimo {m})" for a, b, c, m in _pares(tokens(cor, fundo), fundo) if c < m]
    assert not ruins, f"{cor} no fundo {fundo}, em web/src/index.css:\n" + "\n".join(ruins)


@pytest.mark.parametrize("cor, fundo", COMBINACOES)
def test_nada_roxo(cor, fundo):
    roxas = []
    for nome, c in tokens(cor, fundo).items():
        if not isinstance(c, tuple) or nome == "rede-twitch":       # o roxo do Twitch é a marca deles
            continue
        matiz, luz, forca = colorsys.rgb_to_hls(*(x / 255 for x in c))
        if 246 <= matiz * 360 <= 313 and forca > .12 and .12 < luz < .95:
            roxas.append(f"{nome} {c}")
    assert not roxas, f"{cor} no fundo {fundo}: {roxas}"


@pytest.mark.parametrize("fundo", FUNDOS)
def test_vizinhos_da_linha_do_tempo_nao_se_confundem(fundo):
    """Capítulos seguidos têm de parecer cores diferentes (diferença de luz ou de matiz)."""
    for cor in CORES:
        v = tokens(cor, fundo)
        for n in range(1, 7):
            a, b = v[f"capitulo-{n}"], v[f"capitulo-{n % 6 + 1}"]
            assert sum(abs(x - y) for x, y in zip(a, b)) > 90, f"{cor}/{fundo}: capítulos {n} e {n % 6 + 1} quase iguais"


# Iguais nos dois fundos de propósito: o que fica em cima do vídeo, a marca e a cor do botão.
IGUAIS = {"marca", "selecao", "primario", "primario-texto", "primario-tecla", "primario-chapa", "ef-texto",
          "video-fundo", "video-texto", "video-ok", "video-atencao", "video-erro", "video-destaque"}


def test_toda_cor_existe_nos_dois_fundos():
    escuro, claro = set(), set()
    por_cor = {c: set() for c in CORES}
    for seletores, valores in _blocos():
        juntos = " ".join(seletores)
        if 'data-fundo="claro"' in juntos:
            claro |= set(valores)
        elif 'data-fundo="escuro"' in juntos:
            escuro |= set(valores)
        else:
            for c in CORES:
                if f'data-tema="{c}"' in juntos:
                    por_cor[c] |= set(valores)
    assert len({frozenset(s) for s in por_cor.values()}) == 1, "as 4 cores têm de definir os mesmos nomes no escuro"
    escuro |= por_cor["faixa"]
    assert not (escuro - claro - IGUAIS), f"faltou o par no claro (ou ponha em IGUAIS, se é igual de propósito): {escuro - claro - IGUAIS}"
    assert not (claro - escuro), f"criada só no claro: {claro - escuro}"


def test_toda_cor_usada_existe():
    v = tokens("brasa", "escuro")
    usadas = Counter()
    for nome, p in _arquivos():
        texto = _sem_comentario(p.read_text(encoding="utf-8"))
        for n in [*re.findall(r"var\(--([a-z][\w-]*)", texto), *re.findall(r"\bcor\('([\w-]+)'", texto)]:
            usadas[(n, nome)] += 1
    # nome terminado em "-" é montado na hora: var(--capitulo-${n})
    faltam = sorted((n, a) for n, a in usadas if n not in v and not (n.endswith("-") and any(k.startswith(n) for k in v)))
    assert not faltam, f"cor que não existe no index.css: {faltam}"


# ================================================================ 3. página, tela e motor falam os mesmos nomes
def _pagina():
    return (WEB / "index.html").read_text(encoding="utf-8")


def test_nomes_iguais_na_pagina_na_tela_e_no_motor():
    html, tema = _pagina(), (SRC / "lib" / "tema.ts").read_text(encoding="utf-8")
    na_pagina = [set(x.split("|")) for x in re.findall(r"/\^\(([\w|]+)\)\$/\.test", html)]
    assert na_pagina == [set(CORES), {"escuro", "claro", "windows"}]
    assert set(pagina_tela.TEMAS) == set(CORES) and set(pagina_tela.ESQUEMA) == {"escuro", "claro", "windows"}
    assert set(re.findall(r"id: '(\w+)'", tema)) == set(CORES)
    assert set(re.search(r"type Fundo = (.+)", tema)[1].replace("'", "").replace(" ", "").split("|")) == set(pagina_tela.ESQUEMA)
    for constante, chave in (("TEMA_PADRAO", "tema_interface"), ("FUNDO_PADRAO", "fundo_interface")):
        padrao = re.search(rf"{constante}: \w+ = '(\w+)'", tema)[1]
        assert padrao == config.PADRAO[chave] and f"= '{padrao}'" in html, chave
    assert config.PADRAO["fundo_interface"] == "escuro", "ninguém é surpreendido: o claro só entra se a pessoa escolher"


def test_cor_entra_antes_do_primeiro_desenho():
    """O <script> da cor vem antes de qualquer folha de estilo e do código da tela: senão a janela pisca ao abrir."""
    paginas = [_pagina()]
    pronta = WEB / "dist" / "index.html"
    if pronta.is_file() and "fundoEscolhido" in pronta.read_text(encoding="utf-8"):     # o pacote pode ser de antes desta função
        paginas.append(pronta.read_text(encoding="utf-8"))
    for html in paginas:
        script = html.index("fundoEscolhido")
        assert "src=" not in html[html.rindex("<script", 0, script):script], "tem de ser script escrito na página, sem baixar nada"
        for depois in ('rel="stylesheet"', 'type="module"', "<body"):
            assert depois not in html or html.index(depois) > script, depois
        # filmado: com um "dark" fixo na página, o fundo claro abria preto por 0,2 s (é este <meta> que pinta enquanto o CSS não chega)
        assert not re.search(r'<meta\s[^>]*name="color-scheme"', html), "quem escreve o color-scheme é o motor ou o script, nunca a página"


def test_janela_nao_forca_o_escuro_do_navegador():
    """--force-dark-mode escureceria a barra do X, mas a página passaria a ler sempre "escuro": "Igual ao Windows" morreria."""
    for arq in ("janela.py", "bandeja.py", "servidor.py"):
        p = config.BASE / "cortes_app" / arq
        if p.exists():
            assert "force-dark-mode" not in p.read_text(encoding="utf-8"), arq
    assert "force-dark-mode" not in (config.BASE / "iniciar.bat").read_text(encoding="utf-8", errors="replace")


def test_escolher_a_cor_nao_perde_mudanca_de_outra_aba():
    """O caminho até Cores do app passa por outra aba: Canal e Lote continuam vivas (escondidas) com o que foi digitado."""
    pagina = (SRC / "pages" / "Configuracoes.tsx").read_text(encoding="utf-8")
    for aba in ("canal", "lote"):
        assert f"vistas.current.has('{aba}') && (" in pagina and f"hidden={{aba !== '{aba}'}}" in pagina, aba


def test_nomes_das_cores_servem_para_qualquer_criador():
    tema = _sem_comentario((SRC / "lib" / "tema.ts").read_text(encoding="utf-8"))
    escolha = _sem_comentario((SRC / "components" / "CoresDoApp.tsx").read_text(encoding="utf-8"))
    textos = " ".join(re.findall(r"(?:nome|texto|titulo): '([^']+)'", tema + escolha)).lower()
    assert "brasa" in textos and "mel" in textos
    for palavra in ("carro", "asfalto", "faixa", "estrada", "motorista", "painel", "noturno", "corrida"):
        assert palavra not in textos, palavra
