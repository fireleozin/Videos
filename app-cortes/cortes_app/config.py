"""Configurações do app de cortes (salvas em dados/config.json)."""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DADOS = BASE / "dados"
LOTES = DADOS / "lotes"
CACHE = DADOS / "cache"
MODELOS = DADOS / "modelos"
FONTES = BASE / "fontes"
MARCA = BASE / "marca"
REGRAS = BASE / "regras.md"
CONFIG_FILE = DADOS / "config.json"

PADRAO = {
    # Claude (escolha dos momentos). Sem chave aqui, o SDK usa ANTHROPIC_API_KEY
    # ou o login feito com `ant auth login`.
    "anthropic_api_key": "",
    "modelo_claude": "claude-opus-5-5",
    "esforco": "high",
    # Transcrição
    "whisper_modelo": "large-v3-turbo",   # "small" é mais rápido, menos preciso
    "whisper_threads": 0,                  # 0 = automático
    # Lote
    "cortes_por_lote": 5,
    "cortes_longos": 2,                    # quantos devem passar de 1 min (monetização)
    "duracao_longa_min": 62.0,             # conteúdo mínimo do corte longo (+ tela final ≈ 65 s)
    "horarios": ["09:00", "12:00", "15:00", "18:00", "21:00"],
    # Identidade do canal (provisória até o Danilo definir)
    "nome_canal": "SEU CANAL",
    "arroba": "@seucanal",
    "marca_dagua": "SEU CANAL",
    "hashtags": "#motoristadeaplicativo #uber #99pop #humor #fyp",
    "cor_destaque": "#FFE14D",            # cor da palavra ativa na legenda
    "usar_tela_final": True,
    # Edição
    "desfocar_padrao": False,              # desfoque de rostos de passageiros
    "tirar_pausas": True,                  # cortes secos nos silêncios (mantém risadas/reações)
    "pausa_max_cortes": 0.6,               # silêncio máximo mantido nos cortes (s)
    "pausa_max_edicao": 0.9,               # silêncio máximo mantido na edição completa (s)
    "duracao_edicao_min": 8,               # edição completa: alvo em minutos
    "duracao_edicao_max": 15,
    "limpar_audio": True,                  # reduz ronco do motor e chiado do carro
    "legendas_edicao": True,               # legendas também no vídeo longo
    "critico_editorial": True,             # Claude revisa as sugestões antes da revisão humana
    "critico_visual": True,                # Claude confere os quadros do vídeo final
    "encoder": "auto",                     # auto | h264_amf | libx264
    "fps_saida": "auto",                   # auto | 30 | 60
    "censura": {
        "caralho": "c*ralho", "porra": "p*rra", "puta": "p*ta", "foda": "f*da",
        "fodeu": "f*deu", "fudeu": "f*deu", "fudido": "f*dido", "fode": "f*de",
        "merda": "m*rda", "cu": "c*", "buceta": "b*ceta", "viado": "v*ado",
    },
}


def carregar() -> dict:
    cfg = dict(PADRAO)
    if CONFIG_FILE.exists():
        try:
            cfg.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            pass
    return cfg


def salvar(cfg: dict) -> None:
    DADOS.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def garantir_pastas() -> None:
    for p in (DADOS, LOTES, CACHE, MODELOS, MARCA):
        p.mkdir(parents=True, exist_ok=True)
