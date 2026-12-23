"""Rotas da narração gravada à parte e do tipo do vídeo da edição completa (1.4.1, N1/N2).
Contrato em docs/API.md ("Narração e tipo do vídeo"). A lógica fica em narracao.py; aqui só a validação e o HTTP."""
import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

from fastapi import APIRouter, Body, HTTPException

from . import config, narracao, pipeline

router = APIRouter(prefix="/api")
_trava_janela = threading.Lock()


def _erro(status: int, msg: str):
    raise HTTPException(status_code=status, detail=msg)


def _lote(lote: str) -> str:
    if not re.fullmatch(r"[\w\-]+", lote or "") or not (config.LOTES / lote / "lote.json").exists():
        _erro(404, "Lote não encontrado.")
    return lote


def _cfg(lote: str) -> dict:
    return pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json", {}) or {})


@router.get("/lotes/{lote}/narracao")
def ver(lote: str):
    """Tipo do vídeo, narração, âncoras e o resumo do plano (duração, velocidades, avisos)."""
    _lote(lote)
    plano = pipeline.ler(lote, "plano.json") or {}
    r = narracao.para_tela(lote, _cfg(lote))
    r["edicao"] = plano.get("modo") == "edicao"
    r.setdefault("tipo", "conversa")
    r.setdefault("nomes", narracao.NOMES)
    return r


@router.put("/lotes/{lote}/narracao")
def ajustar(lote: str, d: dict = Body(...)):
    """Muda o tipo, o deslocamento, o volume do som original, a legenda e as âncoras; refaz o plano só com o que
    já foi ouvido (nada de transcrever de novo)."""
    _lote(lote)
    if pipeline.status_real(lote).get("etapa") in pipeline.ETAPAS_ATIVAS:
        _erro(409, "O lote está sendo processado agora. Espere terminar para ajustar.")
    permitidos = {"tipo", "desloc", "volume_original_db", "abafar", "legenda_narracao", "esticar", "estender",
                  "ancoras", "nova_ancora", "apagar_ancora", "bipe_palavrao", "encurtar_silencios",
                  "abaixar_fala_antiga", "placas", "dispensar_visual", "original_mais_baixo", "cartoes"}
    mud = {k: v for k, v in (d or {}).items() if k in permitidos}
    try:
        r = narracao.ajustar(lote, mud, _cfg(lote))
    except ValueError as e:
        _erro(400, str(e))
    r["edicao"] = True
    return r


@router.post("/narracao/sugerir")
def sugerir(d: dict = Body(...)):
    """Sugestão do tipo do vídeo no Estúdio (antes de analisar): {caminhos, narracao?} -> {tipo, nome, motivo}."""
    caminhos = [str(c) for c in (d or {}).get("caminhos") or [] if isinstance(c, str)][:200]
    narr = (d or {}).get("narracao") or None
    if narr:
        try:
            narr = narracao.validar_arquivo(narr)
        except ValueError as e:
            _erro(400, str(e))
    validos = [c for c in caminhos if Path(c).is_absolute() and Path(c).exists()]
    r = narracao.sugerir_para_arquivos(validos, narr, config.carregar())
    from . import versao_curta            # 1.6.1: "já montado" de até 6 min sugere a versão curta (Reels/TikTok)
    r["destino_sugerido"] = versao_curta.destino_sugerido(r.get("tipo"), r.get("duracao_videos"))
    return r


@router.get("/narracao/arquivo")
def info_arquivo(caminho: str = ""):
    """Confere um arquivo de narração digitado/colado: {caminho, nome, duracao}."""
    try:
        c = narracao.validar_arquivo(caminho)
    except ValueError as e:
        _erro(400, str(e))
    return {"caminho": c, "nome": Path(c).name, "duracao": round(narracao.duracao(c), 1)}


@router.get("/narracao/audios_baixados")
def audios_baixados():
    """Áudios já baixados pelo app (Baixar mídia), para escolher como narração com um clique."""
    arq = config.DADOS / "downloads" / "downloads.json"
    try:
        lista = json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        lista = []
    out = []
    for x in lista if isinstance(lista, list) else []:
        a = x.get("arquivo") if isinstance(x, dict) else None
        if x.get("estado") == "pronto" and a and Path(a).exists() and narracao.e_audio(a):
            out.append({"caminho": a, "nome": Path(a).name, "duracao": x.get("duracao"), "criado": x.get("criado")})
    return sorted(out, key=lambda x: -(x.get("criado") or 0))[:20]


@router.post("/narracao/escolher_arquivo")
def escolher_arquivo():
    """Abre a janela do Windows para escolher o áudio da narração (começa no disco do app, nunca no C:)."""
    if not _trava_janela.acquire(blocking=False):
        _erro(409, "A janela de escolher arquivo já está aberta (veja na barra de tarefas).")
    try:
        cfg = config.carregar()
        ultima = cfg.get("ultima_pasta") or ""
        if not (ultima and Path(ultima).exists()):
            ultima = os.path.splitdrive(str(config.BASE.resolve()))[0] + os.sep if os.name == "nt" else ""
        script = (
            "import json,sys,tkinter\nfrom tkinter import filedialog\n"
            "r=tkinter.Tk();r.geometry('1x1+200+200');r.attributes('-alpha',0.0);r.attributes('-topmost',True)\n"
            "r.update();r.lift();r.focus_force()\n"
            "p=filedialog.askopenfilename(parent=r,title=sys.argv[1],initialdir=sys.argv[2] or None,"
            "filetypes=[('Áudio da narração','*.m4a *.mp3 *.wav *.aac *.ogg *.opus *.flac *.wma *.3ga *.3gp *.amr *.awb *.mp4 *.mov'),"
            "('Todos os arquivos','*.*')])\n"
            "r.destroy();sys.stdout.write(json.dumps({'p':p or ''}))\n")
        py = Path(sys.executable)
        if py.name.lower() == "pythonw.exe" and py.with_name("python.exe").exists():
            py = py.with_name("python.exe")
        r = subprocess.run([str(py), "-I", "-c", script, "Escolha o áudio da narração", ultima], capture_output=True,
                           text=True, env=pipeline.env_navegador(), timeout=3600, encoding="utf-8")
        caminho = json.loads((r.stdout or "").strip() or "{}").get("p", "")
    except Exception as e:  # noqa: BLE001
        _erro(500, f"Não consegui abrir a janela ({e}). Cole o caminho do arquivo no campo.")
    finally:
        _trava_janela.release()
    if not caminho:
        return {"caminho": ""}
    try:
        c = narracao.validar_arquivo(str(Path(caminho)))
    except ValueError as e:
        _erro(400, str(e))
    return {"caminho": c, "nome": Path(c).name, "duracao": round(narracao.duracao(c), 1)}
