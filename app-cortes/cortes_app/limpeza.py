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
import os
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


def lotes_e_usos(cfg: dict) -> list:
    """A regra única de quem usa cada arquivo e até quando (a limpeza apaga por ela e a aba Biblioteca mostra por ela):
    [{id, pasta, dados, ativo, vence_em, origem, narracoes}]. vence_em (hora) só existe no lote pronto e parado: depois dela os originais podem
    sair; None = o lote ainda precisa deles. ilegivel: não deu para saber o que ele usa (quem apaga não apaga nada)."""
    dias = float(cfg.get("limpeza_dias", 3))
    out = []
    for lj in sorted(config.LOTES.glob("*/lote.json")) if config.LOTES.exists() else []:
        lote = lj.parent.name
        dados, escritos, ilegivel = pipeline.ler(lote, "lote.json"), [], False
        if not isinstance(dados, dict):          # preso ou estragado agora: vale o que der para achar escrito nele
            from . import acervo
            textos = acervo._textos_do_lote(lj.parent)
            dados, ilegivel = {}, textos is None
            escritos = [Path(x) for x in textos or () if os.path.isabs(x)]
        st = pipeline.status_real(lote)
        plano = pipeline.ler(lote, "plano.json", {}) or {}
        itens_plano = [plano.get("edicao") or {}] if plano.get("modo") == "edicao" else plano.get("cortes") or []
        ativo = st.get("etapa") in pipeline.ETAPAS_ATIVAS or any(c.get("previa_estado") == "gerando" for c in itens_plano if isinstance(c, dict))
        if not ativo:                     # 1.6.1: lote esperando a fila da noite ainda vai usar os originais
            try:
                from . import fila
                ativo = fila.item(lote) is not None
            except Exception:  # noqa: BLE001
                pass
        est = pipeline.ler(lote, "narracao.json", {}) or {}
        narr = [(dados.get("opcoes") or {}).get("narracao"), est.get("arquivo") if isinstance(est, dict) else None]
        out.append({"id": lote, "pasta": lj.parent, "dados": dados, "ativo": ativo,
                    "vence_em": float(st.get("atualizado", 0)) + dias * 86400 if st.get("etapa") == "pronto" and not ativo and dados else None, "ilegivel": ilegivel,
                    "origem": escritos + [Path(c) for c in dados.get("arquivos", [])] +
                    [Path(c) for cs in (dados.get("links_baixados") or {}).values() for c in cs] +
                    [Path(v["caminho"]) for v in dados.get("videos", []) if v.get("caminho")],
                    "narracoes": [Path(n) for n in narr if isinstance(n, str) and n]})
    return out


def _apagar_solto(p: Path, did: str | None, simular: bool) -> int:
    """Apaga um download só se ele não estiver guardado AGORA (a pessoa pode clicar em Guardar com a limpeza rodando)."""
    from . import acervo
    with acervo.TRAVA:
        try:
            if did and f"download:{did}" in acervo.guardados():
                return 0
        except (OSError, ValueError):
            return 0                      # lista ilegível agora: não apaga (a próxima rodada tenta de novo)
        return _apagar(p, simular)


def _id_do_download(p: Path) -> str | None:
    try:
        return p.resolve().relative_to((config.DADOS / "downloads").resolve()).parts[0]
    except (ValueError, IndexError, OSError):
        return None


def executar(simular: bool = False, cfg: dict | None = None, incluir_cartao: bool = False) -> dict:
    """Roda a limpeza (ou só calcula, com simular=True). Devolve {bytes, itens: [descrições]}."""
    cfg = cfg or config.carregar()
    if not cfg.get("limpeza_ativa", True) and not simular:
        return {"bytes": 0, "itens": []}
    dias = float(cfg.get("limpeza_dias", 3))
    limite = time.time() - dias * 86400
    total, itens = 0, []
    usados_ativos = set()          # arquivos de uploads/downloads ainda usados por lotes não vencidos

    # 1ª passada: o que ainda está em uso por lotes NÃO vencidos (nunca apagar o que um lote novo usa)
    infos, no_escuro = [], False
    for x in lotes_e_usos(cfg):
        if x["ilegivel"]:                  # não dá para saber o que este lote usa: nada de downloads, uploads e originais nesta rodada
            print(f"limpeza: não consegui ler o lote {x['id']}; downloads ficam para a próxima", flush=True)
            no_escuro = True
        vencido = x["vence_em"] is not None and x["vence_em"] < time.time()
        if not vencido:
            usados_ativos.update(str(p.resolve()) for p in x["origem"] + x["narracoes"] if p.exists())
        infos.append((x["id"], x["pasta"], x["dados"], x["ativo"], vencido, x["origem"]))

    # um download com algum arquivo em uso fica inteiro (o vídeo de um lote já gerado e a narração de outro, por exemplo)
    downloads_em_uso = {_id_do_download(Path(a)) for a in usados_ativos} - {None}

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
            if _dentro(p, config.DADOS / "uploads") or _dentro(p, config.DADOS / "downloads"):
                if not no_escuro and str(p.resolve()) not in usados_ativos and _id_do_download(p) not in downloads_em_uso:
                    liberado += _apagar_solto(p, _id_do_download(p), simular)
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
    if dl_dir.exists() and not no_escuro:
        for d in dl_dir.iterdir():
            if d.name == "Voz clonada":        # 1.7.9: falas geradas pela pessoa (voz_clone.pasta_saida): não são download, nunca somem sozinhas
                continue
            if d.is_dir() and d.stat().st_mtime < limite:
                arqs = [str(f.resolve()) for f in d.rglob("*") if f.is_file()]
                if not any(a in usados_ativos for a in arqs):
                    t = _apagar_solto(d, d.name, simular)
                    if t:
                        total += t
                        itens.append(f"Download antigo sem uso ({t / 1e9:.1f} GB)")
    # uploads velhos sem uso
    up_dir = config.DADOS / "uploads"
    if up_dir.exists() and not no_escuro:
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
