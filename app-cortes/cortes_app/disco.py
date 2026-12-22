"""P11 (1.4.1): espaço no disco na tela Hoje.

- "Dá para mais ~N dias": média do que cada dia de gravação ocupou (lotes das últimas 3 semanas) contra o espaço livre
  do disco do app, guardando 20 GB de folga (o Windows e o render precisam de espaço livre).
- Sugestão de apagar as CÓPIAS dos lotes já postados (todos os vídeos prontos marcados como postados ou "não vou
  postar"): a pasta `entrada` do lote (cópias do cartão da GoPro e arquivos juntados) e as prévias. Os vídeos prontos
  e as pastas do PC escolhidas no Estúdio nunca são apagados. Só apaga com a confirmação da pessoa.
"""
import os
import shutil
import time
from pathlib import Path

from . import config

FOLGA_GB = 20.0
JANELA_DIAS = 21


def _tamanho(p: Path) -> int:
    total = 0
    if p.is_file():
        try:
            return p.stat().st_size
        except OSError:
            return 0
    for raiz, _, arqs in os.walk(p):
        for a in arqs:
            try:
                total += os.path.getsize(os.path.join(raiz, a))
            except OSError:
                pass
    return total


def _livre_gb() -> float | None:
    try:
        return shutil.disk_usage(str(config.BASE)).free / 1e9
    except OSError:
        return None


def media_por_dia_gb() -> tuple:
    """(GB por dia de gravação, n de dias medidos)."""
    from . import pipeline
    if not config.LOTES.exists():
        return None, 0
    limite = time.time() - JANELA_DIAS * 86400
    por_dia: dict = {}
    for p in config.LOTES.glob("*/lote.json"):
        dados = pipeline.ler(p.parent.name, "lote.json", {}) or {}
        criado = float(dados.get("criado") or 0)
        if criado < limite:
            continue
        dia = dados.get("data_gravacao") or time.strftime("%Y-%m-%d", time.localtime(criado))
        tam = _tamanho(p.parent)
        # originais escolhidos de uma pasta do PC também ocupam o disco (se estiverem no disco do app)
        for v in dados.get("videos") or []:
            c = Path(v.get("caminho") or "")
            if c.exists() and not str(c.resolve()).startswith(str(config.LOTES.resolve())):
                if os.path.splitdrive(str(c))[0].upper() == os.path.splitdrive(str(config.BASE))[0].upper():
                    tam += _tamanho(c)
        por_dia[dia] = por_dia.get(dia, 0) + tam
    if not por_dia:
        return None, 0
    return round(sum(por_dia.values()) / len(por_dia) / 1e9, 2), len(por_dia)


def _todos_postados(plano: dict, redes: list) -> bool:
    itens = [plano["edicao"]] if plano.get("modo") == "edicao" else plano.get("cortes", [])
    prontos = [c for c in itens if c.get("arquivo") and Path(c["arquivo"]).exists()]
    if not prontos:
        return False
    for c in prontos:
        if c.get("descartado"):
            continue
        em = c.get("postado_em") or {}
        if not (c.get("postado") or (redes and all(em.get(r) for r in redes))):
            return False
    return True


def copias_postados() -> list:
    """[{lote, nome, bytes, gb}] dos lotes já postados que ainda guardam cópias (entrada/prévias)."""
    from . import pipeline
    out = []
    if not config.LOTES.exists():
        return out
    cfg = config.carregar()
    for p in config.LOTES.glob("*/lote.json"):
        lote = p.parent.name
        try:
            if pipeline.status_real(lote).get("etapa") in pipeline.ETAPAS_ATIVAS:
                continue
            dados = pipeline.ler(lote, "lote.json", {}) or {}
            plano = pipeline.ler(lote, "plano.json") or {}
            redes = list(cfg.get("redes_edicao" if dados.get("modo") == "edicao" else "redes_cortes") or [])
            if not plano or not _todos_postados(plano, redes):
                continue
            tam = sum(_tamanho(p.parent / x) for x in ("entrada", "previas") if (p.parent / x).exists())
            if tam < 50 * 1024 * 1024:
                continue
            out.append({"lote": lote, "nome": dados.get("nome") or lote, "bytes": tam, "gb": round(tam / 1e9, 1),
                        "tem_cartao": (p.parent / "entrada" / "do_cartao").exists()})
        except Exception:  # noqa: BLE001
            continue
    return sorted(out, key=lambda x: -x["bytes"])


def resumo() -> dict:
    livre = _livre_gb()
    media, n = media_por_dia_gb()
    dias = None
    if livre is not None and media and media > 0.05:
        dias = max(0, int((livre - FOLGA_GB) / media))
    copias = copias_postados()
    return {"livre_gb": round(livre, 1) if livre is not None else None, "gb_por_dia": media, "dias_medidos": n,
            "dias_restantes": dias, "copias": copias,
            "copias_gb": round(sum(c["bytes"] for c in copias) / 1e9, 1)}


def apagar_copias(lotes: list) -> dict:
    """Apaga entrada/ e previas/ dos lotes pedidos (só se continuam todos postados). {bytes, lotes}."""
    from . import pipeline
    validos = {c["lote"]: c for c in copias_postados()}
    total, feitos = 0, []
    for lote in lotes or []:
        if lote not in validos:
            continue
        pasta = config.LOTES / lote
        for x in ("entrada", "previas"):
            alvo = pasta / x
            if alvo.exists():
                tam = _tamanho(alvo)
                shutil.rmtree(alvo, ignore_errors=True)
                total += tam - (_tamanho(alvo) if alvo.exists() else 0)
        try:
            dados = pipeline.ler(lote, "lote.json", {}) or {}
            dados["originais_apagados"] = pipeline.originais_sumiram(dados)    # só a prévia: dá para gerar de novo
            pipeline.gravar_lote(lote, dados)          # (já usa a trava do lote.json)
        except OSError:
            pass
        feitos.append(lote)
    return {"bytes": total, "gb": round(total / 1e9, 1), "lotes": feitos}
