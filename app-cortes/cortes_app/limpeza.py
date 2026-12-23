"""Limpeza automática do disco (o 4K da GoPro enche o disco rápido).

O que é apagado (só arquivos que o próprio app criou):
- vídeos ORIGINAIS que o app baixou (links, Drive) ou juntou (capítulos da GoPro) de lotes prontos há mais de
  `limpeza_dias` dias — depois disso o lote não pode mais ser renderizado de novo;
- uploads (arquivos arrastados para o app) usados só por esses lotes;
- arquivos de trabalho que sobraram, prévias de lotes prontos, temporários e miniaturas antigas;
- downloads da aba "Baixar mídia" que não foram usados em nenhum lote, depois de `limpeza_dias` dias.
Nunca apaga: os vídeos prontos, as pastas do PC indicadas pela usuária, as transcrições e os modelos.
"""
import json
import shutil
import time
from pathlib import Path

from . import config, pipeline


def _tamanho(p: Path) -> int:
    if p.is_file():
        return p.stat().st_size
    total = 0
    for f in p.rglob("*"):
        try:
            if f.is_file():
                total += f.stat().st_size
        except OSError:
            pass
    return total


def _apagar(p: Path, simular: bool) -> int:
    """Apaga (ou só mede, se simular) e devolve os bytes que saíram. Arquivo aberto no Windows: pula sem erro (numa
    pasta, 1.7.4: só ele fica; antes, a limpeza parava nele, deixava o resto e contava zero)."""
    if not p.exists():
        return 0
    tam = _tamanho(p)
    if simular:
        return tam
    try:
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
            return tam - (_tamanho(p) if p.exists() else 0)
        else:
            p.unlink()
        return tam
    except OSError:
        return 0


def _dentro(p: Path, base: Path) -> bool:
    try:
        return base.resolve() in p.resolve().parents
    except OSError:
        return False


def executar(simular: bool = False, cfg: dict | None = None, incluir_cartao: bool = False) -> dict:
    """Roda a limpeza (ou só calcula, com simular=True). Devolve {bytes, itens: [descrições]}."""
    cfg = cfg or config.carregar()
    if not cfg.get("limpeza_ativa", True) and not simular:
        return {"bytes": 0, "itens": []}
    dias = float(cfg.get("limpeza_dias", 3))
    limite = time.time() - dias * 86400
    total, itens = 0, []
    from . import acervo
    try:
        guardados = acervo.guardados()
    except (OSError, ValueError):        # lista ilegível agora: não apaga nenhum download (a próxima rodada tenta de novo)
        guardados = None
    usados_ativos = set()          # arquivos de uploads/downloads ainda usados por lotes não vencidos

    lotes = sorted(config.LOTES.glob("*/lote.json")) if config.LOTES.exists() else []
    infos = []
    # 1ª passada: o que ainda está em uso por lotes NÃO vencidos (nunca apagar o que um lote novo usa)
    for lj in lotes:
        lote = lj.parent.name
        dados = pipeline.ler(lote, "lote.json", {}) or {}
        st = pipeline.status_real(lote)
        plano = pipeline.ler(lote, "plano.json", {}) or {}
        itens_plano = [plano["edicao"]] if plano.get("modo") == "edicao" else plano.get("cortes", [])
        gerando_previa = any(c.get("previa_estado") == "gerando" for c in itens_plano)
        ativo = st.get("etapa") in pipeline.ETAPAS_ATIVAS or gerando_previa
        if not ativo:                     # 1.6.1: lote esperando a fila da noite ainda vai usar os originais
            try:
                from . import fila
                ativo = fila.item(lote) is not None
            except Exception:  # noqa: BLE001
                pass
        pronto_ha = float(st.get("atualizado", 0)) if st.get("etapa") == "pronto" else None
        vencido = pronto_ha is not None and pronto_ha < limite and not ativo
        origem = [Path(c) for c in dados.get("arquivos", [])] + \
                 [Path(c) for cs in (dados.get("links_baixados") or {}).values() for c in cs] + \
                 [Path(v["caminho"]) for v in dados.get("videos", []) if v.get("caminho")]
        if not vencido:
            usados_ativos.update(str(p.resolve()) for p in origem if p.exists())
            narr = (dados.get("opcoes") or {}).get("narracao")       # 1.7.8: o MP3 baixado que este lote usa como narração
            est = pipeline.ler(lote, "narracao.json", {}) or {}
            for a_ in (narr, est.get("arquivo") if isinstance(est, dict) else None):
                if isinstance(a_, str) and a_ and Path(a_).exists():
                    usados_ativos.add(str(Path(a_).resolve()))
        infos.append((lote, lj.parent, dados, ativo, vencido, origem))

    # 2ª passada: apaga
    for lote, pasta, dados, ativo, vencido, origem in infos:
        if ativo:
            continue
        if (pasta / "trabalho").exists():       # trabalho que sobrou de algum processo que parou no meio
            total += _apagar(pasta / "trabalho", simular)
        if not vencido:
            continue
        liberado = 0
        entrada = pasta / "entrada"
        if entrada.exists():
            for item in entrada.iterdir():
                # cópias do cartão SD são a ÚNICA cópia do bruto (o cartão pode ter sido formatado): nunca apaga
                if (item.name == "do_cartao" and not incluir_cartao) or str(item.resolve()) in usados_ativos:
                    continue
                liberado += _apagar(item, simular)
        for p in origem:
            if guardados is None or any(_dentro(p, config.DADOS / "downloads" / g[9:]) for g in guardados):
                continue
            if _dentro(p, config.DADOS / "uploads") or _dentro(p, config.DADOS / "downloads"):
                if str(p.resolve()) not in usados_ativos:
                    liberado += _apagar(p, simular)
        originais = liberado                    # 1.7.4: só prévia apagada não é "originais apagados"
        liberado += _apagar(pasta / "previas", simular)
        if liberado:
            itens.append(f"{dados.get('nome') or lote}: {'originais e prévias' if originais else 'prévias'} "
                         f"({liberado / 1e9:.1f} GB)")
            total += liberado
            if originais and not simular:
                dados["originais_apagados"] = pipeline.originais_sumiram(dict(dados, originais_apagados=True))
                pipeline.gravar_lote(lote, dados)

    # downloads da aba "Baixar mídia" sem uso, velhos
    dl_dir = config.DADOS / "downloads"
    if dl_dir.exists() and guardados is not None:
        for d in dl_dir.iterdir():
            if f"download:{d.name}" in guardados:       # 1.8.0: "Guardar" na aba Biblioteca
                continue
            if d.name == "Voz clonada":        # 1.7.9: falas geradas pela pessoa (voz_clone.pasta_saida): não são download, nunca somem sozinhas
                continue
            if d.is_dir() and d.stat().st_mtime < limite:
                arqs = [str(f.resolve()) for f in d.rglob("*") if f.is_file()]
                if not any(a in usados_ativos for a in arqs):
                    t = _apagar(d, simular)
                    if t:
                        total += t
                        itens.append(f"Download antigo sem uso ({t / 1e9:.1f} GB)")
    # uploads velhos sem uso
    up_dir = config.DADOS / "uploads"
    if up_dir.exists():
        for f in up_dir.iterdir():
            if f.is_file() and f.stat().st_mtime < limite and str(f.resolve()) not in usados_ativos:
                total += _apagar(f, simular)
    # temporários e miniaturas
    for p in (config.DADOS / "tmp").glob("*") if (config.DADOS / "tmp").exists() else []:
        if p.stat().st_mtime < time.time() - 86400:
            total += _apagar(p, simular)
    mini = config.CACHE / "miniaturas"
    if mini.exists():
        for p in mini.glob("*.jpg"):
            if p.stat().st_mtime < time.time() - 30 * 86400:
                total += _apagar(p, simular)
    return {"bytes": total, "itens": itens}


if __name__ == "__main__":
    print(json.dumps(executar(simular=True), ensure_ascii=False, indent=2))
