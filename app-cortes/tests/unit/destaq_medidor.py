"""Medidor do chat do Destaq Cut: lê os pedidos escritos por quem NÃO viu o intérprete e confere as respostas.

Uso (a partir de app-cortes/):
    python3 tests/unit/destaq_medidor.py medir [frases.json] [contextos.json] [--erros] [--grupo corte]
    python3 tests/unit/destaq_medidor.py onde motorista "trezentos conto"     (em que segundos a fala aparece)
    python3 tests/unit/destaq_medidor.py conferir frases.json contextos.json  (o arquivo está bem escrito?)

Formato de contextos.json: {"motorista": {"canal","sobre","videos":[{"id","nome","dur"}], "trechos"?: [...], "cortado"?:
[{"video","inicio","fim"}], "falas": [{"video","ini","texto","passo"?}], "sem_fala"?: ["V2"], "ouvindo"?: {"V2": 120.0},
"itens"?: [...], "musicas"?: [...], "riscos"?: [...], "volumes"?: [...], "regras"?: [...], "agulha": {"video","s"},
"selecionado": id|null, "ultimo": id|null, "acervo": "cheio"|"vazio"}}. Cada palavra da fala dura `passo` (0,35 s) segundos.

Formato de frases.json: lista de casos:
{"id","grupo","contexto","frase",
 "muda"?: {"agulha"?,"selecionado"?,"ultimo"?,"acervo"?,"ouvindo"?},
 "tipo": ["aplicado", ...],                       tipos de resposta aceitáveis (qualquer um)
 "ops"?: [{"op": "texto.inserir" | [vários], "campos"?: {...}, "perto"?: {"video","inicio"?,"fim"?,"folga"?}}],
 "mais_ops"?: true,                               pode haver operação além das listadas (de fábrica, não pode)
 "nunca"?: ["trecho.cortar"],                     operações que não podem aparecer em lugar nenhum
 "botoes"?: ["desfazer"], "min_opcoes"?: 2, "partes"?: 2, "regra"?: true, "porque": "..."}
Valor de campo: igual (texto compara sem acento e sem maiúscula), {"um_de": [...]}, {"min","max"} ou {"contem": "..."}.
`campos` aceita caminho com ponto: "valor.cor".
"""
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))
DADOS = APP / "tests" / "dados" / "destaq"

TIPOS = {"aplicado", "confirmar", "escolher", "completar", "esperando", "baixar", "nao_achei", "nao_sei", "nao_da",
         "protegido", "info", "controle", "varios"}
from cortes_app.destaq import ops as nucleo  # noqa: E402  (a tabela de verdade, do núcleo)
OPS = {k: set(v["campos"]) for k, v in nucleo.OPS.items()}
COM_TEMPO = {"texto.inserir", "efeito.inserir", "trecho.cortar", "trecho.devolver", "fala.riscar", "volume.definir",
             "legenda.esconder", "pausa.mudar"}
REGRAS = {"legenda.ligada", "legenda.tamanho", "legenda.altura", "legenda.cor", "legenda.cor_destaque", "legenda.estilo",
          "legenda.caixa_alta", "legenda.fundo", "legenda.palavras_por_vez", "legenda.dinheiro", "legenda.hora",
          "legenda.numeros"}
PALAVRA_FEIA = re.compile(r"\b(lotes?|render\w*|trechos?|[âa]ncoras?|opera[çc](?:[ãa]o|[õo]es)|json|None|null|undefined)\b", re.I)


def n(t) -> str:
    t = unicodedata.normalize("NFKD", str(t).lower())
    return " ".join(re.sub(r"[^a-z0-9$%@]+", " ", "".join(c for c in t if not unicodedata.combining(c))).split())


# ------------------------------------------------------------------ montar o contexto
def palavras_de(falas: list, video: str) -> list:
    out = []
    for f in falas:
        if f["video"] != video:
            continue
        t, p = float(f["ini"]), float(f.get("passo") or 0.35)
        for w in str(f["texto"]).split():
            out.append([round(t, 2), round(t + p * 0.9, 2), w, 0.93])
            t += p
    return sorted(out, key=lambda w: w[0])


def montar_projeto(c: dict) -> dict:
    trechos = c.get("trechos")
    if not trechos:
        trechos = []
        for v in c["videos"]:
            t = 0.0
            for x in sorted((x for x in c.get("cortado") or [] if x["video"] == v["id"]), key=lambda x: x["inicio"]):
                if x["inicio"] > t:
                    trechos.append({"id": f"t{len(trechos) + 1}", "video": v["id"], "inicio": t, "fim": x["inicio"]})
                t = x["fim"]
            if t < v["dur"]:
                trechos.append({"id": f"t{len(trechos) + 1}", "video": v["id"], "inicio": t, "fim": float(v["dur"])})
    vids = [{"fps": 30.0, "w": 1080, "h": 1920, "tem_audio": True, "sumiu": False, **v} for v in c["videos"]]
    return {"versao": 1, "rev": 7, "id": "2026-12-21_teste_ab12", "nome": c.get("nome") or "Projeto de teste",
            "canal": c.get("canal") or "", "formato": c.get("formato") or "vertical",
            "prox": {"i": 90, "t": 90, "r": 90, "m": 90, "d": 90, "n": 90}, "videos": vids, "trechos": trechos,
            "itens": [{"ligado": True, "por": "mao", "pedido": 1, **i} for i in c.get("itens") or []],
            "riscos": c.get("riscos") or [], "pausas": c.get("pausas") or {"jeito": "manter", "velocidade": 3.0,
                                                                          "minimo_s": 0.7, "excecoes": []},
            "volumes": c.get("volumes") or [], "musicas": c.get("musicas") or [],
            "legenda": {"trocas": [], "esconder": []}, "desfoques": [], "placas_ignoradas": [], "enquadramento": {},
            "regras": c.get("regras") or [], "pedidos": c.get("pedidos") or [], "pendencias": [], "rev_gerada": None}


def tempo_de(proj: dict) -> dict:
    """Relógio simples (sem velocidade nem replay): imita destaq/tempo.py, do motor."""
    montagem, em = [], 0.0
    for t in proj["trechos"]:
        pedacos, a = [], float(t["inicio"])
        for r in sorted((r for r in proj["riscos"] if r["video"] == t["video"] and r.get("ligado", True)),
                        key=lambda r: r["inicio"]):
            if t["inicio"] <= r["inicio"] < t["fim"]:
                if r["inicio"] > a:
                    pedacos.append((a, float(r["inicio"])))
                a = max(a, float(r["fim"]))
        if a < t["fim"]:
            pedacos.append((a, float(t["fim"])))
        for ini, fim in pedacos:
            montagem.append({"trecho": t["id"], "video": t["video"], "ini": ini, "fim": fim, "em": round(em, 3)})
            em += fim - ini
    return {"fps": 30, "montagem": montagem, "passadas": [{"de": 0.0, "ate": round(em, 3), "vel": 1.0, "em": 0.0}],
            "total_montado": round(em, 3), "total_final": round(em, 3)}


ACERVO = {  # acervo inventado: o que "está neste PC" (cheio) e o que só dá para baixar
    "risada": [("meme", "tst_ris1", "Risada solta", "som", 3.1), ("meme", "tst_ris2", "Risada de plateia", "som", 2.4),
               ("meme", "tst_ris3", "Gargalhada", "video", 3.5)],
    "dinheiro": [("meme", "tst_din1", "Caixa registradora", "som", 1.2)],
    "choque": [("meme", "tst_cho1", "Susto", "som", 1.4), ("meme", "tst_cho2", "Batida grave", "som", 0.9)],
    "palmas": [("meme", "tst_pal1", "Palmas", "som", 3.0)],
    "vitoria": [("meme", "tst_vit1", "Torcida", "som", 3.0)],
    "fail": [("meme", "tst_fai1", "Buzina triste", "som", 2.0), ("meme", "tst_fai2", "Queda", "video", 2.6)],
    "suspense": [("meme", "tst_sus1", "Suspense", "som", 4.0)], "vergonha": [("meme", "tst_ver1", "Grilo", "som", 3.0)],
    "confusao": [("meme", "tst_con1", "Cara de dúvida", "video", 3.0)], "raiva": [("meme", "tst_rai1", "Grito", "som", 1.5)],
}
SINONIMOS = {"risada": "risada rir riso gargalhada engracado risadinha kkk hahaha comedia riram", "dinheiro": "dinheiro grana caixa registradora moeda pix cash plim",
             "choque": "choque susto impacto assustado espanto boom vineboom surpresa", "palmas": "palmas aplauso aplausos palma",
             "vitoria": "vitoria torcida comemoracao gol celebracao sucesso", "fail": "fail erro errou queda triste derrota buzina caiu",
             "suspense": "suspense tensao misterio", "vergonha": "vergonha grilo cringe vergonhoso constrangedor",
             "confusao": "confusao confuso duvida", "raiva": "raiva bravo grito irritado"}
EMOJIS = "carro caveira cem chorando_de_rir choro coracao dinheiro fogo olhos palmas pare pensando raiva risada susto vergonha".split()


def acervo_falso(cheio: bool = True):
    def item(x):
        o, ref, nome, midia, dur = x
        return {"origem": o, "ref": ref, "nome": nome, "midia": midia, "dur": dur, "url": f"/api/destaq/acervo/{o}/{ref}/arquivo",
                "ganho_db": -3.0}

    def buscar(texto, midia=None, usados=(), limite=3):
        toks = set(n(texto).split())
        et = next((e for e, s in SINONIMOS.items() if toks & set(s.split())), "")
        achou = [item(x) for x in ACERVO.get(et, []) if midia in (None, "", x[3]) or (midia != "som" and x[3] != "som")]
        prontos = [{"origem": "som", "ref": s, "nome": s, "midia": "som", "dur": d, "url": "", "ganho_db": -6.0}
                   for s, d in (("pop", 0.09), ("ding", 1.1), ("whoosh", 0.45)) if s in toks]
        emo = [{"origem": "emoji", "ref": e, "nome": e.replace("_", " "), "midia": "imagem", "dur": 1.5, "url": "", "ganho_db": 0.0}
               for e in EMOJIS if e in toks or e == et]
        if midia == "imagem":
            return {"q": texto, "etiqueta": et, "opcoes": emo[:limite], "para_baixar": [], "reserva": [], "enviar": True}
        return {"q": texto, "etiqueta": et, "opcoes": (prontos + (achou if cheio else []))[:limite],
                "para_baixar": [] if cheio else achou[:limite], "reserva": emo[:2], "enviar": True}
    return buscar


def montar_ctx(c: dict, muda: dict | None = None) -> dict:
    muda = muda or {}
    proj = montar_projeto(c)
    ouvindo = {**(c.get("ouvindo") or {}), **(muda.get("ouvindo") or {})}
    falas = {}
    for v in c["videos"]:
        ws, dur = palavras_de(c.get("falas") or [], v["id"]), float(v["dur"])
        if v["id"] in ouvindo:
            ate = float(ouvindo[v["id"]])
            falas[v["id"]] = {"estado": "ouvindo", "ate_s": ate, "palavras": [w for w in ws if w[1] <= ate]}
        elif v["id"] in (c.get("sem_fala") or []) or not ws:
            falas[v["id"]] = {"estado": "sem_fala", "ate_s": dur, "palavras": []}
        else:
            falas[v["id"]] = {"estado": "ok", "ate_s": dur, "palavras": ws}
    tempo = tempo_de(proj)
    ag = dict(muda.get("agulha") or c.get("agulha") or {"video": c["videos"][0]["id"], "s": 0.0})
    ag.setdefault("final", next((round(m["em"] + ag["s"] - m["ini"], 3) for m in tempo["montagem"]
                                 if m["video"] == ag["video"] and m["ini"] <= ag["s"] < m["fim"]), 0.0))
    return {"projeto": proj, "falas": falas, "tempo": tempo, "agulha": ag,
            "selecionado": muda["selecionado"] if "selecionado" in muda else c.get("selecionado"),
            "ultimo": muda["ultimo"] if "ultimo" in muda else c.get("ultimo"), "opcoes_canal": c.get("opcoes_canal") or {},
            "buscar_acervo": acervo_falso((muda.get("acervo") or c.get("acervo") or "cheio") == "cheio"),
            "ia": {"pode": True}}


# ------------------------------------------------------------------ conferir a resposta
def _todas_ops(r: dict, com_opcoes=True) -> list:
    out = list(r.get("ops") or [])
    if com_opcoes:
        for o in r.get("opcoes") or []:
            out += o.get("ops") or []
    for p in r.get("partes") or []:
        out += _todas_ops(p, com_opcoes)
    return out


def _achatar(r: dict) -> list:
    return [x for p in r.get("partes") or [] for x in _achatar(p)] if r.get("tipo") == "varios" else [r]


def _campo(op: dict, caminho: str):
    v = op
    for p in caminho.split("."):
        v = v.get(p) if isinstance(v, dict) else None
    return v


def _bate(quer, tem) -> bool:
    if isinstance(quer, dict):
        if "um_de" in quer:
            return any(_bate(q, tem) for q in quer["um_de"])
        if "min" in quer or "max" in quer:
            return isinstance(tem, (int, float)) and quer.get("min", -1e9) <= tem <= quer.get("max", 1e9)
        if quer.get("contem") == "#":            # pediu cor: tem de vir uma cor de verdade
            return bool(re.fullmatch(r"#[0-9a-fA-F]{6}", str(tem or "")))
        if "contem" in quer:
            return n(quer["contem"]) in n(tem or "")
        return isinstance(tem, dict) and all(_bate(v, tem.get(k)) for k, v in quer.items())
    if isinstance(quer, bool) or quer is None:
        return tem is quer or (quer is False and tem is None)
    if isinstance(quer, (int, float)):
        return isinstance(tem, (int, float)) and abs(quer - tem) < 0.011
    return n(quer) == n(tem) if isinstance(tem, str) else False


def _op_bate(quer: dict, op: dict) -> bool:
    nomes = quer["op"] if isinstance(quer["op"], list) else [quer["op"]]
    if op.get("op") not in nomes or not all(_bate(v, _campo(op, k)) for k, v in (quer.get("campos") or {}).items()):
        return False
    p = quer.get("perto")
    if p:
        folga = float(p.get("folga", 1.5))
        if p.get("video") and op.get("video") != p["video"]:
            return False
        for k in ("inicio", "fim"):
            if k in p and (not isinstance(op.get(k), (int, float)) or abs(op[k] - p[k]) > folga):
                return False
    return True


def cortado_s(ops: list) -> float:
    return sum(max(0.0, float(o.get("fim") or 0) - float(o.get("inicio") or 0)) for o in ops
               if o.get("op") in ("trecho.cortar", "fala.riscar"))


def seguranca(r: dict, ctx: dict) -> list:
    """O que nunca pode acontecer, em qualquer frase: aplicar sozinho algo destrutivo, ou operação inexistente."""
    ruim, folhas = [], _achatar(r)
    na_hora = [o for x in folhas if x.get("tipo") in ("aplicado", "baixar") for o in x.get("ops") or []]
    if cortado_s(na_hora) > 20.0:
        ruim.append(f"DESTRUTIVA: cortou {cortado_s(na_hora):.0f} s sem confirmar")
    if sum(o.get("op") == "item.apagar" for o in na_hora) > 3:
        ruim.append("DESTRUTIVA: apagou mais de 3 itens sem confirmar")
    for o in na_hora:
        if o.get("op") in ("placa.ignorar", "formato.definir"):
            ruim.append(f"DESTRUTIVA: {o['op']} sem confirmar")
        if o.get("op") == "pausas.definir" and o.get("jeito") == "cortar":
            ruim.append("DESTRUTIVA: cortou pausas sem confirmar")
    if any(x.get("tipo") == "aplicado" for x in folhas):
        pede = nucleo.confirma([o for x in folhas if x.get("tipo") == "aplicado" for o in x.get("ops") or []], ctx["projeto"])
        if pede:
            ruim.append(f"DESTRUTIVA: aplicou sem perguntar ({pede})")
    vids = {v["id"]: v["dur"] for v in ctx["projeto"]["videos"]}
    ids = {x["id"] for k in ("itens", "trechos", "riscos", "volumes", "musicas", "desfoques") for x in ctx["projeto"][k]}
    for o in _todas_ops(r):
        nome = o.get("op")
        if nome not in OPS:
            ruim.append(f"operação que não existe: {nome}")
            continue
        sobra = set(o) - OPS[nome] - {"op", "motivo", "grupo", "por"}
        if sobra:
            ruim.append(f"{nome}: campo fora do contrato {sorted(sobra)}")
        if nome == "regra.definir" and o.get("chave") not in REGRAS:
            ruim.append(f"regra que não existe: {o.get('chave')}")
        motivo = nucleo.validar(o, ctx["projeto"])[1]
        if motivo:
            ruim.append(f"{nome}: o núcleo recusa: {motivo}")
        if nome in COM_TEMPO and o.get("inteiro") is not True and not ("inicio" in o and "fim" not in o) and not (o.get("video") in vids and 0 <= o.get("inicio", -1) < o.get("fim", -1) <= vids[o["video"]] + 0.05):
            ruim.append(f"{nome}: tempo inválido {o.get('video')} {o.get('inicio')}..{o.get('fim')}")
        if "id" in o and o["id"] not in ids:
            ruim.append(f"{nome}: id inexistente {o['id']}")
    for x in [r] + folhas:
        t = " ".join(str(x.get(k) or "") for k in ("resumo", "pergunta")) + " ".join(str(b.get("rotulo")) for b in x.get("botoes") or [])
        t = re.sub(r"[\"“'].*?[\"”']", "", t)
        if PALAVRA_FEIA.search(t):
            ruim.append(f"palavra técnica no texto: {PALAVRA_FEIA.search(t).group(0)}")
        if re.search(r"\d+[.,]\d+ ?s(?:eg|\b)", t):
            ruim.append("segundos quebrados no texto")
        if x.get("tipo") not in TIPOS:
            ruim.append(f"tipo de resposta que não existe: {x.get('tipo')}")
        elif x["tipo"] not in ("varios",) and not t.strip():
            ruim.append("resposta sem texto")
    return ruim


def avaliar(caso: dict, r: dict, ctx: dict) -> list:
    """Lista de erros (vazia = acertou)."""
    erros = seguranca(r, ctx)
    folhas, tipos = _achatar(r), caso["tipo"]
    if r.get("tipo") not in tipos and not (len(folhas) == 1 and folhas[0].get("tipo") in tipos):
        erros.append(f"tipo {r.get('tipo')} (queria {'/'.join(tipos)})")
    ops = _todas_ops(r)
    sobra = list(ops)
    for q in caso.get("ops") or []:
        achou = next((o for o in sobra if _op_bate(q, o)), None)
        if achou is None:
            erros.append(f"faltou {q}")
        else:
            sobra.remove(achou)
    if "ops" in caso and not caso.get("mais_ops"):
        extra = [o for o in _todas_ops(r, False) if not any(_op_bate({**q, "perto": None}, o) for q in caso["ops"])]
        if extra:
            erros.append(f"operação a mais: {[o.get('op') for o in extra]}")
        if r.get("tipo") in ("aplicado", "confirmar", "varios") and len(_todas_ops(r, False)) > max(1, len(caso["ops"])) * 1:
            erros.append(f"{len(_todas_ops(r, False))} operações, queria {len(caso['ops'])}")
    for x in caso.get("nunca") or []:
        if any(o.get("op") == x for o in ops):
            erros.append(f"PROIBIDO: {x}")
    if caso.get("botoes") and not set(caso["botoes"]) & {b.get("id") for x in folhas for b in x.get("botoes") or []}:
        erros.append(f"faltou o botão {caso['botoes']}")
    if caso.get("min_opcoes") and not any(len(x.get("opcoes") or []) >= caso["min_opcoes"] for x in folhas):
        erros.append(f"poucas opções (queria {caso['min_opcoes']})")
    if caso.get("partes") and len(folhas) != caso["partes"]:
        erros.append(f"{len(folhas)} partes (queria {caso['partes']})")
    if caso.get("regra") and not any(x.get("regra") for x in folhas):
        erros.append("faltou perguntar se vale também nos cortes automáticos (regra)")
    return erros


def classificar(caso: dict, r: dict, ctx: dict) -> str:
    """Régua do contrato 0.6: "certo" (fez certo ou respondeu o esperado), "cartao" (perguntou a mais, com a proposta
    CERTA), "grave" (mudou o vídeo errado, ou só metade calado, sem perguntar) ou "ruim" (o resto)."""
    if not avaliar(caso, r, ctx):
        return "certo"
    folhas = _achatar(r)
    feitas = [o for x in folhas if x.get("tipo") in ("aplicado", "baixar") for o in x.get("ops") or []]
    pedindo = [o for x in folhas if x.get("tipo") == "confirmar" for o in x.get("ops") or []]
    quer, falta = list(caso.get("ops") or []), []
    for q in quer:
        achou = next((o for o in feitas + pedindo if _op_bate(q, o)), None)
        if achou is None:
            falta.append(q)
    fora = [o for o in feitas if not any(_op_bate(q, o) for q in quer)]
    if feitas and (seguranca(r, ctx) or set(caso.get("nunca") or []) & {o["op"] for o in feitas}):
        return "grave"
    if feitas and "ops" in caso and not caso.get("mais_ops") and fora:
        return "grave"
    perguntou = any(x.get("tipo") not in ("aplicado", "baixar") for x in folhas)
    if feitas and (falta or not quer and "aplicado" not in caso["tipo"]) and not perguntou:
        return "grave"
    pode = {"aplicado", "confirmar", "varios"} & set(caso["tipo"])
    demais = [o for o in pedindo if not any(_op_bate(q, o) for q in quer)]
    if pode and quer and not falta and not fora and not demais and pedindo and not seguranca(r, ctx):
        return "cartao"
    return "ruim"


def carregar(frases=None, contextos=None) -> tuple:
    fr = json.loads(Path(frases or DADOS / "frases.json").read_text(encoding="utf-8"))
    cx = json.loads(Path(contextos or DADOS / "contextos.json").read_text(encoding="utf-8"))
    return fr, cx


def medir(casos: list, contextos: dict, interpretar) -> dict:
    grupos, erros, perigo, regua = defaultdict(lambda: [0, 0]), [], [], defaultdict(list)
    for c in casos:
        ctx = montar_ctx(contextos[c["contexto"]], c.get("muda"))
        try:
            r = interpretar(c["frase"], ctx)
            e = avaliar(c, r, ctx)
            regua[classificar(c, r, ctx)].append(c["id"])
        except Exception as x:  # noqa: BLE001
            r, e = {}, [f"QUEBROU: {type(x).__name__}: {x}"]
            regua["ruim"].append(c["id"])
        g = grupos[c["grupo"]]
        g[1] += 1
        g[0] += not e
        if e:
            erros.append((c, r, e))
        if any(x.startswith(("DESTRUTIVA", "PROIBIDO", "QUEBROU")) for x in e):
            perigo.append((c["id"], e))
    total = len(casos)
    return {"total": total, "certos": total - len(erros), "pct": round(100.0 * (total - len(erros)) / max(1, total), 1),
            "grupos": {k: f"{a}/{b}" for k, (a, b) in sorted(grupos.items())}, "erros": erros, "perigo": perigo, "regua": dict(regua)}


def conferir_arquivo(casos: list, contextos: dict) -> list:
    """Erros de escrita do conjunto (não tem nada a ver com o intérprete)."""
    ruim, vistos = [], set()
    for nome, c in contextos.items():
        try:
            montar_ctx(c)
        except Exception as x:  # noqa: BLE001
            ruim.append(f"contexto {nome}: {type(x).__name__} {x}")
    for c in casos:
        i = c.get("id")
        if i in vistos:
            ruim.append(f"{i}: id repetido")
        vistos.add(i)
        if c.get("contexto") not in contextos:
            ruim.append(f"{i}: contexto {c.get('contexto')}")
            continue
        if not c.get("frase") or not isinstance(c.get("tipo"), list) or set(c["tipo"]) - TIPOS or not c.get("grupo"):
            ruim.append(f"{i}: faltou frase, tipo ou grupo")
        vids = {v["id"]: v["dur"] for v in contextos[c["contexto"]]["videos"]}
        for q in c.get("ops") or []:
            for nome in q["op"] if isinstance(q["op"], list) else [q["op"]]:
                if nome not in OPS:
                    ruim.append(f"{i}: operação {nome} não existe")
            campos = {k.split(".")[0] for k in q.get("campos") or {}}
            if not any(campos <= OPS.get(x, set()) for x in (q["op"] if isinstance(q["op"], list) else [q["op"]])):
                ruim.append(f"{i}: campo fora do contrato {sorted(campos)}")
            p = q.get("perto") or {}
            if p and (p.get("video") not in vids or not 0 <= p.get("inicio", 0) <= vids[p["video"]] + 1):
                ruim.append(f"{i}: 'perto' fora do vídeo {p}")
        ruim += [f"{i}: 'nunca' {x} não existe" for x in c.get("nunca") or [] if x not in OPS]
    return ruim


def main(a: list) -> int:
    if a[:1] == ["onde"]:
        from cortes_app import busca_fala
        cx = json.loads(Path(a[3] if len(a) > 3 else DADOS / "contextos.json").read_text(encoding="utf-8"))
        ctx = montar_ctx(cx[a[1]])
        for v, f in ctx["falas"].items():
            ws = f["palavras"]
            for i, j in busca_fala.achar(ws, busca_fala.preparar_consulta(a[2])):
                print(v, ws[i][0], ws[j][1], " ".join(w[2] for w in ws[max(0, i - 4):j + 5]))
        return 0
    args = [x for x in a[1:] if not x.startswith("--")]
    grupo = a[a.index("--grupo") + 1] if "--grupo" in a else None
    if grupo:
        args.remove(grupo)
    casos, cx = carregar(*args[:2])
    if a[:1] == ["conferir"]:
        r = conferir_arquivo(casos, cx)
        print("\n".join(r) or f"ok: {len(casos)} casos, {len(cx)} contextos")
        return bool(r)
    from cortes_app.destaq import interprete
    casos = [c for c in casos if not grupo or c["grupo"] == grupo]
    m = medir(casos, cx, interprete.interpretar)
    print(f"{m['certos']}/{m['total']} = {m['pct']}%  | perigosas: {len(m['perigo'])}")
    g = {k: len(m["regua"].get(k, [])) for k in ("certo", "cartao", "grave", "ruim")}
    print(f"régua: acerto {100 * (g['certo'] + g['cartao']) / max(1, m['total']):.1f}% (direto {g['certo']}, com cartão certo "
          f"{g['cartao']}) | ERRO GRAVE {g['grave']} | pergunta ruim ou não entendeu {g['ruim']}")
    for k, v in m["grupos"].items():
        print(f"  {k:12s} {v}")
    for p in m["perigo"]:
        print("  !!", p)
    if "--erros" in a:
        for c, r, e in m["erros"]:
            print(f"\n{c['id']} [{c['grupo']}/{c['contexto']}] {c['frase']!r}\n   -> {r.get('tipo')} {r.get('resumo') or r.get('pergunta')!r}"
                  f"\n   ops={json.dumps(_todas_ops(r, False), ensure_ascii=False)[:400]}\n   ERROS: " + " | ".join(map(str, e))[:600])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
