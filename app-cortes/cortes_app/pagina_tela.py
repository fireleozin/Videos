"""A página do app já com a cor e o fundo escolhidos escritos no <html>, para o primeiro desenho sair certo.

O navegador lembra a última escolha, mas essa lembrança é por endereço e por perfil: em outro navegador, em outra porta ou
depois de limpar os dados ela vem vazia, e a janela abriria escura para só depois ficar clara. Aqui quem manda é o
config.json. Quem lê estes dois atributos é o <script> do web/index.html, antes do CSS."""
from __future__ import annotations

from pathlib import Path

from fastapi.responses import FileResponse, HTMLResponse, Response

from . import config

TEMAS = ("faixa", "painel", "grafite", "brasa")
FUNDOS = ("escuro", "claro", "windows")
SEM_CACHE = {"Cache-Control": "no-cache"}
_HTML = '<html lang="pt-BR"'


def com_cores(html: str, cfg: dict) -> str:
    """Escreve data-tema e data-fundo-escolhido no <html>. Valor estranho ou config ilegível: não escreve nada (a página
    usa o que o navegador lembra, ou o coral no escuro)."""
    if cfg.get("_config_ilegivel"):
        return html
    tema, fundo = cfg.get("tema_interface"), cfg.get("fundo_interface")
    atributos = f' data-tema="{tema}"' if tema in TEMAS else ""
    atributos += f' data-fundo-escolhido="{fundo}"' if fundo in FUNDOS else ""
    return html.replace(_HTML, _HTML + atributos, 1)


def responder(index: Path) -> Response:
    try:
        return HTMLResponse(com_cores(index.read_text(encoding="utf-8"), config.carregar()), headers=SEM_CACHE)
    except Exception:  # noqa: BLE001 — a cor nunca impede o app de abrir
        return FileResponse(index, headers=SEM_CACHE)
