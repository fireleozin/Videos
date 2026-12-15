"""G3: Meus cortes › "Exportar" os vídeos prontos escolhidos para uma pasta ou pen drive, com progresso.

Copia em blocos (o progresso anda por bytes, não por arquivo), nunca apaga nada da origem e nunca escreve por cima de
um arquivo diferente no destino (ganha " (2)" no nome). Junto de cada vídeo vai um .txt com a legenda do post
(opcional). Regra 0: com o app no D:, o destino no disco do sistema (C:) é recusado.
"""
import os
import re
import shutil
import threading
import time
import uuid
from pathlib import Path

from . import config

_trabalhos: dict = {}
_trava = threading.Lock()
BLOCO = 4 * 1024 * 1024


class ErroExportar(Exception):
    pass


def _disco_do_sistema() -> str:
    return (os.environ.get("SystemDrive") or "C:").upper()


def validar_destino(destino: str) -> Path:
    d = str(destino or "").strip().strip('"')
    if not d:
        raise ErroExportar("Escolha a pasta ou o pen drive de destino.")
    p = Path(d)
    if not p.is_absolute():
        raise ErroExportar("Use o caminho completo, começando pela letra do disco (ex.: E:\\Cortes).")
    if os.name == "nt":
        letra = os.path.splitdrive(str(p))[0].upper()
        app = os.path.splitdrive(str(config.BASE))[0].upper()
        if letra == _disco_do_sistema() and app != _disco_do_sistema():
            raise ErroExportar("O disco C: está quase cheio e o app não grava nada nele. Escolha o D: ou o pen drive.")
    try:
        if config.LOTES.resolve() in [p.resolve(), *p.resolve().parents]:
            raise ErroExportar("Escolha uma pasta fora da pasta do app (ela é a origem dos vídeos).")
    except OSError:
        pass
    if p.exists() and not p.is_dir():
        raise ErroExportar("O destino precisa ser uma pasta.")
    return p


_PROIBIDO = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def nome_arquivo(dia: str, horario: str, titulo: str, ext: str) -> str:
    base = " ".join(x for x in (dia, (horario or "").replace(":", "h"), "-", titulo) if x).strip(" -")
    base = _PROIBIDO.sub("", base)
    base = re.sub(r"\s+", " ", base).strip(" .")[:90] or "corte"
    return base + ext


def _livre(p: Path, nome: str, tamanho: int | None = None) -> Path:
    """Caminho livre no destino: o mesmo nome se não existe (ou se é o mesmo arquivo, já copiado), senão "(2)"."""
    alvo = p / nome
    n = 2
    while alvo.exists():
        if tamanho is not None and alvo.stat().st_size == tamanho:
            return alvo
        alvo = p / f"{Path(nome).stem} ({n}){Path(nome).suffix}"
        n += 1
    return alvo


def _itens_do_pedido(pedido: list) -> list:
    """[{lote, item}] -> [{origem, nome, legenda, tamanho, titulo}] só dos que existem e estão prontos."""
    from . import pipeline
    out = []
    for x in pedido or []:
        lote, item = str((x or {}).get("lote", "")), str((x or {}).get("item", (x or {}).get("item_id", "")))
        if not re.fullmatch(r"[\w\-]+", lote) or not re.fullmatch(r"[\w\-]+", item):
            continue
        dados = pipeline.ler(lote, "lote.json", {}) or {}
        plano = pipeline.ler(lote, "plano.json") or {}
        c = pipeline._item(plano, item) if plano else None
        if not c or not c.get("arquivo") or not Path(c["arquivo"]).exists():
            continue
        arq = Path(c["arquivo"])
        dia = c.get("postar_em") or dados.get("postar_em") or time.strftime(
            "%Y-%m-%d", time.localtime(dados.get("criado", 0)))
        titulo = c.get("titulo") or c.get("titulo_gancho") or item
        descricao = c.get("descricao_final", c.get("descricao", ""))
        hashtags = c.get("hashtags", "")
        out.append({"origem": arq, "nome": nome_arquivo(dia, c.get("horario", ""), titulo, arq.suffix.lower()),
                    "legenda": f"{titulo}\n\n{descricao}\n\n{hashtags}".strip(), "tamanho": arq.stat().st_size,
                    "titulo": titulo})
    return out


def iniciar(pedido: list, destino: str, com_legenda: bool = True) -> dict:
    dest = validar_destino(destino)
    itens = _itens_do_pedido(pedido)
    if not itens:
        raise ErroExportar("Nenhum dos vídeos escolhidos está pronto no PC.")
    total = sum(i["tamanho"] for i in itens)
    try:
        dest.mkdir(parents=True, exist_ok=True)
        livre = shutil.disk_usage(str(dest)).free
    except OSError as e:
        raise ErroExportar(f"Não consegui abrir o destino ({e.strerror or e}). O pen drive está conectado?")
    if livre < total + 20 * 1024 * 1024:
        raise ErroExportar(f"Falta espaço no destino: precisa de {total / 1e9:.2f} GB e tem {livre / 1e9:.2f} GB livres.")
    tid = uuid.uuid4().hex[:10]
    est = {"id": tid, "estado": "copiando", "destino": str(dest), "total": len(itens), "feitos": 0,
           "bytes_total": total, "bytes_feitos": 0, "progresso": 0.0, "atual": "", "erro": None,
           "pulados": 0, "inicio": time.time(), "fim": None, "cancelar": False}
    with _trava:
        _trabalhos[tid] = est
    threading.Thread(target=_copiar, args=(est, itens, dest, com_legenda), daemon=True).start()
    return publico(est)


def _copiar(est: dict, itens: list, dest: Path, com_legenda: bool) -> None:
    parcial = None
    try:
        for it in itens:
            if est["cancelar"]:
                est["estado"] = "cancelado"
                return
            est["atual"] = it["titulo"]
            alvo = _livre(dest, it["nome"], it["tamanho"])
            if alvo.exists() and alvo.stat().st_size == it["tamanho"]:
                est["pulados"] += 1                       # já copiado antes (mesmo nome e tamanho)
                est["bytes_feitos"] += it["tamanho"]
            else:
                # nome único por trabalho: duas exportações para a mesma pasta não gravam no mesmo .parcial
                parcial = alvo.with_name(f"{alvo.name}.{est['id']}.parcial")
                with open(it["origem"], "rb") as f, open(parcial, "wb") as g:
                    while True:
                        if est["cancelar"]:
                            break
                        b = f.read(BLOCO)
                        if not b:
                            break
                        g.write(b)
                        est["bytes_feitos"] += len(b)
                        est["progresso"] = round(est["bytes_feitos"] / max(est["bytes_total"], 1), 3)
                if est["cancelar"]:
                    parcial.unlink(missing_ok=True)
                    est["estado"] = "cancelado"
                    return
                os.replace(parcial, alvo)
                parcial = None
            if com_legenda:
                try:
                    alvo.with_suffix(".txt").write_text(it["legenda"] + "\n", encoding="utf-8-sig")
                except OSError:
                    pass
            est["feitos"] += 1
            est["progresso"] = round(est["bytes_feitos"] / max(est["bytes_total"], 1), 3)
        est["estado"] = "pronto"
        est["progresso"] = 1.0
    except OSError as e:
        est["estado"] = "erro"
        est["erro"] = (f"A cópia parou: {e.strerror or e}. Confira se o pen drive continua conectado e tem espaço."
                       if not isinstance(e, PermissionError) else
                       "O Windows não deixou gravar no destino (pasta protegida ou pen drive só de leitura).")
    finally:
        if parcial is not None:          # erro de disco/pen drive tirado no meio: não deixa o pedaço para trás
            try:
                parcial.unlink(missing_ok=True)
            except OSError:
                pass
        est["fim"] = time.time()
        est["atual"] = ""


def publico(est: dict) -> dict:
    out = {k: v for k, v in est.items() if k != "cancelar"}
    decorrido = time.time() - est["inicio"]
    p = est["bytes_feitos"] / max(est["bytes_total"], 1)
    out["eta_s"] = int(decorrido * (1 - p) / p) if est["estado"] == "copiando" and p > 0.03 else None
    return out


def estado(tid: str) -> dict | None:
    est = _trabalhos.get(tid)
    return publico(est) if est else None


def cancelar(tid: str) -> dict | None:
    est = _trabalhos.get(tid)
    if est and est["estado"] == "copiando":
        est["cancelar"] = True
    return publico(est) if est else None
