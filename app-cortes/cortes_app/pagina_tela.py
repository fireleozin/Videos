"""A página do app já com a cor e o fundo escolhidos escritos no <html>, para o primeiro desenho sair certo.

O navegador lembra a última escolha, mas essa lembrança é por endereço e por perfil: em outro navegador, em outra porta ou
depois de limpar os dados ela vem vazia, e a janela abriria escura para só depois ficar clara. Aqui quem manda é o
config.json. Quem lê estes dois atributos é o <script> do web/index.html, antes do CSS.

O <meta name="color-scheme"> vai logo no começo do <head>: é ele que diz ao navegador com que cor pintar a janela enquanto o
resto da página não chega."""
from __future__ import annotations

from pathlib import Path

from fastapi.responses import FileResponse, HTMLResponse, Response

from . import config

TEMAS = ("faixa", "painel", "grafite", "brasa")
ESQUEMA = {"escuro": "dark", "claro": "light", "windows": "light dark"}      # os dois = o navegador segue o Windows
SEM_CACHE = {"Cache-Control": "no-cache"}
_HTML = '<html lang="pt-BR"'
_HEAD = "<head>"


def com_cores(html: str, cfg: dict) -> str:
    """Escreve data-tema e data-fundo-escolhido no <html>. Valor estranho ou config ilegível: não escreve nada (a página
    usa o que o navegador lembra, ou o coral no escuro)."""
    if cfg.get("_config_ilegivel"):
        return html
    tema, fundo = cfg.get("tema_interface"), cfg.get("fundo_interface")
    atributos = f' data-tema="{tema}"' if tema in TEMAS else ""
    if isinstance(fundo, str) and fundo in ESQUEMA:
        atributos += f' data-fundo-escolhido="{fundo}"'
        html = html.replace(_HEAD, f'{_HEAD}\n    <meta name="color-scheme" content="{ESQUEMA[fundo]}" />', 1)
    return html.replace(_HTML, _HTML + atributos, 1)


def responder(index: Path) -> Response:
    try:
        return HTMLResponse(com_cores(index.read_text(encoding="utf-8"), config.carregar()), headers=SEM_CACHE)
    except Exception:  # noqa: BLE001 — a cor nunca impede o app de abrir
        return FileResponse(index, headers=SEM_CACHE)
