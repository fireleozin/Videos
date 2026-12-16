"""1.6.2 Rotas do PC: placa de vídeo (teste e DirectML), ficha do PC e sugestão do modo PC leve, "Abrir o Estúdio
quando o Windows ligar", primeiros passos e "Atualizar quando terminar". Lógica em placa_video.py,
abrir_com_windows.py e fila.py."""
from __future__ import annotations

import threading
import time
from datetime import datetime
from functools import lru_cache

from fastapi import APIRouter, Body, HTTPException

from . import abrir_com_windows, config, fila, placa_video

router = APIRouter(prefix="/api")


def _erro(status: int, msg):
    raise HTTPException(status_code=status, detail=msg)


# ---------------------------------------------------------------- placa de vídeo
@router.get("/placa-video")
def ver_placa():
    return placa_video.estado()


@router.put("/placa-video")
def ligar_placa(d: dict = Body(default={})):
    """{ligado: bool}: "Usar a placa de vídeo" no detector de placas (precisa do componente instalado)."""
    lig = bool((d or {}).get("ligado"))
    if lig and not placa_video.instalado():
        _erro(400, "Instale antes o componente da placa de vídeo.")
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        cfg["usar_placa_video"] = lig
        config.salvar(cfg)
    try:
        from . import placas_ia
        placas_ia._sessoes.clear()                 # a próxima detecção abre do jeito novo
    except Exception:  # noqa: BLE001
        pass
    return placa_video.estado()


def _detector_em_uso() -> str:
    """Não troca o componente com o detector rodando (lote analisando/gerando ou o teste da placa)."""
    from .servidor import trabalho_ativo
    if placa_video.testando():
        return "Espere o teste da placa de vídeo terminar."
    if trabalho_ativo():
        return "Espere terminar o que está sendo processado (o desfoque das placas de carro pode estar usando o componente)."
    return ""


@router.post("/placa-video/instalar", status_code=202)
def instalar_componente():
    motivo = _detector_em_uso()
    if motivo:
        _erro(409, motivo)
    try:
        placa_video.instalar_em_segundo_plano()
    except ValueError as e:
        _erro(409, str(e))
    return placa_video.estado()


@router.delete("/placa-video/componente")
def remover_componente():
    motivo = _detector_em_uso()
    if motivo:
        _erro(409, motivo)
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        cfg["usar_placa_video"] = False
        config.salvar(cfg)
    placa_video.remover()
    return placa_video.estado()


@router.post("/placa-video/testar", status_code=202)
def testar_placa():
    from .servidor import trabalho_ativo
    if trabalho_ativo():
        _erro(409, "Espere terminar o que está sendo processado para testar (o teste mede a velocidade do PC).")
    try:
        placa_video.testar_em_segundo_plano()
    except ValueError as e:
        _erro(409, str(e))
    return placa_video.estado()


@router.get("/placa-video/relatorio")
def relatorio_placa():
    return {"texto": placa_video.relatorio_texto()}


# ---------------------------------------------------------------- ficha do PC, PC leve e primeiros passos
@lru_cache(maxsize=1)
def _hardware() -> dict:
    return placa_video.hardware()


def sugerir_pc_leve(cfg: dict, hw: dict, teste: dict | None) -> str:
    """"" (não sugerir) ou o motivo. Uma vez só (pc_leve_sugerido), pelo que foi MEDIDO quando há teste."""
    if cfg.get("pc_leve") or cfg.get("pc_leve_sugerido"):
        return ""
    res = (teste or {}).get("resumo") or {}
    if teste:
        return "medido" if res.get("pc_lento") else ""
    return "ficha" if placa_video.pc_modesto(hw) else ""


@router.get("/pc")
def ver_pc():
    cfg = config.carregar()
    hw = _hardware()
    teste = placa_video.ultimo_teste()
    from . import pacote_canal
    return {"hardware": hw, "modesto": placa_video.pc_modesto(hw), "sugerir_pc_leve": sugerir_pc_leve(cfg, hw, teste),
            "abrir_com_windows": abrir_com_windows.estado(),
            "primeiros_passos": {"tem_foto": pacote_canal._avatar() is not None,
                                 "pacote_importado": bool(cfg.get("pacote_importado_em")),
                                 "teste_feito": bool(teste), "pc_lento": bool(((teste or {}).get("resumo") or {})
                                                                               .get("pc_lento"))}}


@router.post("/pc/sugestao-pc-leve")
def responder_pc_leve(d: dict = Body(default={})):
    """{resposta: "ligar"|"agora_nao"}: a sugestão do modo PC leve não aparece de novo."""
    r = str((d or {}).get("resposta") or "")
    if r not in ("ligar", "agora_nao"):
        _erro(400, "Resposta desconhecida.")
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        cfg["pc_leve_sugerido"] = r
        if r == "ligar":
            cfg["pc_leve"] = True
        config.salvar(cfg)
    return {"ok": True, "pc_leve": r == "ligar"}


@router.put("/pc/abrir-com-windows")
def mudar_abrir_com_windows(d: dict = Body(default={})):
    try:
        if bool((d or {}).get("ligado")):
            abrir_com_windows.ligar()
        else:
            abrir_com_windows.desligar()
    except ValueError as e:
        _erro(400, str(e))
    return abrir_com_windows.estado()


# ---------------------------------------------------------------- atualizar quando terminar
_espera = {"ativa": False, "desde": 0.0, "th": None}


def ocupado_para_atualizar(agora: datetime | None = None) -> str:
    """Motivo para NÃO trocar o programa agora ("" = pode): vídeo/análise/download rodando, ou a fila da noite
    no meio (lote rodando ou na hora dela com lote esperando)."""
    from .servidor import trabalho_ativo
    if trabalho_ativo():
        return "Tem coisa sendo processada agora (análise, vídeos ou download)."
    if placa_video.testando():
        return "O teste da placa de vídeo está rodando."
    try:
        t = fila.para_tela(agora)
        if t.get("rodando"):
            return "A fila da noite está gerando agora."
        if t.get("itens") and (t.get("na_janela") or t.get("agora")):
            return "A fila da noite está na hora de rodar."
    except Exception:  # noqa: BLE001
        pass
    return ""


def esperar_e_atualizar(iniciar, intervalo: float = 20.0) -> None:
    """Fica de olho e chama `iniciar()` quando nada estiver rodando (uma vez)."""
    if _espera["ativa"]:
        return
    _espera.update(ativa=True, desde=time.time())

    def laco():
        try:
            while _espera["ativa"]:
                time.sleep(intervalo)
                if not _espera["ativa"]:
                    return
                if not ocupado_para_atualizar():
                    _espera["ativa"] = False
                    print("[atualização] terminou o trabalho: atualizando agora", flush=True)
                    try:
                        iniciar()
                    except Exception as e:  # noqa: BLE001
                        print(f"[atualização] não deu para começar: {e}", flush=True)
                    return
        finally:
            _espera["ativa"] = False
    _espera["th"] = threading.Thread(target=laco, daemon=True, name="atualizar-quando-terminar")
    _espera["th"].start()


@router.get("/atualizacao/espera")
def ver_espera():
    return {"esperando": _espera["ativa"], "desde": _espera["desde"] if _espera["ativa"] else None}


@router.delete("/atualizacao/espera")
def cancelar_espera():
    _espera["ativa"] = False
    return {"esperando": False}
