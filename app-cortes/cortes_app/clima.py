"""Previsão do tempo da tela Hoje (Open-Meteo).

O Open-Meteo é grátis só para uso NÃO comercial (ver ROADMAP: antes de vender o app, trocar por plano pago ou
MET Norway). Nenhum dado pessoal sai do PC além das coordenadas da cidade escolhida: o User-Agent é genérico e não
há chave nem cookie.

- buscar_cidades(q): sugestões da geocodificação (cidades do Brasil primeiro), para Configurações › Canal.
- previsao(cidade): previsão resumida para a tela, com cache em dados/clima.json (30 min). Sem internet, devolve o
  último cache com desatualizado=True; sem cache, levanta SemPrevisao (a rota responde 503, nunca 500).

O resumo é refeito a partir da resposta bruta guardada a cada pedido: um cache de ontem ainda separa "hoje" e
"amanhã" pelo relógio de agora (no fuso da cidade, pelo utc_offset_seconds do próprio Open-Meteo; não depende do
banco de fusos do Windows).
"""
import json
import math
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

from . import config

URL_PREVISAO = "https://api.open-meteo.com/v1/forecast"
URL_CIDADES = "https://geocoding-api.open-meteo.com/v1/search"
CACHE = config.DADOS / "clima.json"
VALIDADE_S = 30 * 60              # previsão nova a cada 30 min
ESPERA_APOS_FALHA_S = 120         # sem internet: não tenta de novo a cada pedido (cada tentativa espera até 8 s)
TIMEOUT_S = 8
AGENTE = "EstudioDeCortes/1.3"    # genérico: nada de nome, e-mail ou cidade
LIMITE_BYTES = 2 * 1024 * 1024
FUSO_PADRAO = "America/Sao_Paulo"
OFFSET_PADRAO = -3 * 3600         # horário de Brasília (o Brasil não tem horário de verão desde 2019)
VERSAO_CACHE = 1

CAMPOS_ATUAL = "temperature_2m,weather_code,precipitation,is_day"
CAMPOS_HORA = "temperature_2m,precipitation_probability,precipitation,weather_code"
CAMPOS_DIA = "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum"

DIAS_SEMANA = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]


class SemPrevisao(Exception):
    """Não deu para conseguir a previsão (nem do cache). A mensagem já vem pronta para a tela."""


# ---------------------------------------------------------------- códigos WMO
# código -> (descrição em pt, ícone de dia, ícone de noite). Os ícones são nomes que a tela troca por ícones lucide:
# sol, lua, sol-nuvem, lua-nuvem, nuvem, neblina, garoa, chuva, chuva-forte, neve, trovoada, granizo
WMO = {
    0: ("Céu limpo", "sol", "lua"),
    1: ("Poucas nuvens", "sol", "lua"),
    2: ("Parcialmente nublado", "sol-nuvem", "lua-nuvem"),
    3: ("Nublado", "nuvem", "nuvem"),
    45: ("Neblina", "neblina", "neblina"),
    48: ("Neblina com geada", "neblina", "neblina"),
    51: ("Garoa fraca", "garoa", "garoa"),
    53: ("Garoa", "garoa", "garoa"),
    55: ("Garoa forte", "garoa", "garoa"),
    56: ("Garoa congelante fraca", "garoa", "garoa"),
    57: ("Garoa congelante", "garoa", "garoa"),
    61: ("Chuva fraca", "chuva", "chuva"),
    63: ("Chuva moderada", "chuva", "chuva"),
    65: ("Chuva forte", "chuva-forte", "chuva-forte"),
    66: ("Chuva congelante fraca", "chuva", "chuva"),
    67: ("Chuva congelante forte", "chuva-forte", "chuva-forte"),
    71: ("Neve fraca", "neve", "neve"),
    73: ("Neve moderada", "neve", "neve"),
    75: ("Neve forte", "neve", "neve"),
    77: ("Grãos de neve", "neve", "neve"),
    80: ("Pancadas de chuva fracas", "chuva", "chuva"),
    81: ("Pancadas de chuva", "chuva", "chuva"),
    82: ("Pancadas de chuva fortes", "chuva-forte", "chuva-forte"),
    85: ("Pancadas de neve fracas", "neve", "neve"),
    86: ("Pancadas de neve fortes", "neve", "neve"),
    95: ("Trovoada", "trovoada", "trovoada"),
    96: ("Trovoada com granizo", "granizo", "granizo"),
    99: ("Trovoada com granizo forte", "granizo", "granizo"),
}


def descricao(codigo) -> str:
    c = _inteiro(codigo)
    return WMO[c][0] if c in WMO else "Sem descrição"


def icone(codigo, dia: bool = True) -> str:
    c = _inteiro(codigo)
    if c not in WMO:
        return "nuvem"
    return WMO[c][1] if dia else WMO[c][2]


# ---------------------------------------------------------------- números seguros
def _numero(v):
    """float finito ou None (o Open-Meteo manda null quando falta o dado)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    v = float(v)
    return v if math.isfinite(v) else None


def _inteiro(v):
    n = _numero(v)
    return int(round(n)) if n is not None else None


def _um_decimal(v):
    n = _numero(v)
    return round(n, 1) if n is not None else None


def _item(lista, i):
    return lista[i] if isinstance(lista, list) and 0 <= i < len(lista) else None


# ---------------------------------------------------------------- cidade da configuração
_FUSO_OK = re.compile(r"^[A-Za-z][A-Za-z0-9_+\-]*(/[A-Za-z0-9_+\-]+){0,2}$")


def normalizar_cidade(d) -> dict | None:
    """Cidade gravada em config["cidade_clima"] (nome, admin1, latitude, longitude, timezone) ou None se inválida."""
    if not isinstance(d, dict):
        return None
    nome = str(d.get("nome") or "").strip()[:80]
    lat, lon = _numero(d.get("latitude")), _numero(d.get("longitude"))
    if not nome or lat is None or lon is None or not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
        return None
    fuso = str(d.get("timezone") or "").strip()
    return {"nome": nome, "admin1": str(d.get("admin1") or "").strip()[:80],
            "latitude": round(lat, 4), "longitude": round(lon, 4),
            "timezone": fuso if len(fuso) <= 64 and _FUSO_OK.match(fuso) else ""}


def cidade_da_config(cfg: dict) -> dict | None:
    return normalizar_cidade((cfg or {}).get("cidade_clima"))


def sem_cidade() -> dict:
    """Resposta da rota quando nenhuma cidade foi escolhida (a tela mostra o convite)."""
    return {"cidade": None, "timezone": FUSO_PADRAO, "utc_offset": OFFSET_PADRAO, "atualizado_em": None,
            "desatualizado": False, "atual": None, "horas": [], "dias": []}


# ---------------------------------------------------------------- rede
def _baixar_json(url: str, params: dict) -> dict:
    req = urllib.request.Request(f"{url}?{urllib.parse.urlencode(params)}",
                                 headers={"User-Agent": AGENTE, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
        corpo = r.read(LIMITE_BYTES + 1)
    if len(corpo) > LIMITE_BYTES:
        raise ValueError("resposta grande demais")
    dados = json.loads(corpo.decode("utf-8"))
    if not isinstance(dados, dict):
        raise ValueError("resposta inesperada")
    if dados.get("error"):
        raise ValueError(str(dados.get("reason") or "erro do serviço"))
    return dados


# Falhas de rede/serviço que viram "sem internet" (nunca 500): HTTPError e URLError são OSError;
# http.client.HTTPException cobre conexão cortada no meio.
def _falhas():
    import http.client
    return (OSError, ValueError, http.client.HTTPException, json.JSONDecodeError, UnicodeDecodeError)


# ---------------------------------------------------------------- busca de cidades
_cidades_memoria: dict = {}


def _sem_acento(t: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn").casefold()


def buscar_cidades(q: str, baixar=_baixar_json) -> list:
    """Até 8 sugestões, cidades do Brasil primeiro (na ordem de relevância do Open-Meteo)."""
    termo = re.sub(r"\s+", " ", str(q or "")).strip()[:80]
    if len(termo) < 2:
        return []
    chave = _sem_acento(termo)
    if chave in _cidades_memoria:
        return [dict(c) for c in _cidades_memoria[chave]]
    try:
        dados = baixar(URL_CIDADES, {"name": termo, "count": 8, "language": "pt", "format": "json"})
    except _falhas() as e:
        raise SemPrevisao("Sem internet agora: não deu para buscar as cidades. Tente de novo daqui a pouco.") from e
    vistos, br, fora = set(), [], []
    for r in dados.get("results") or []:
        if not isinstance(r, dict):
            continue
        c = normalizar_cidade({"nome": r.get("name"), "admin1": r.get("admin1"), "latitude": r.get("latitude"),
                               "longitude": r.get("longitude"), "timezone": r.get("timezone")})
        if not c:
            continue
        codigo = str(r.get("country_code") or "").upper()[:2]
        c.update(pais=str(r.get("country") or "").strip()[:60], pais_codigo=codigo)
        marca = (_sem_acento(c["nome"]), _sem_acento(c["admin1"]), codigo)
        if marca in vistos:
            continue
        vistos.add(marca)
        (br if codigo == "BR" else fora).append(c)
    lista = (br + fora)[:8]
    if len(_cidades_memoria) > 200:
        _cidades_memoria.clear()
    _cidades_memoria[chave] = lista
    return [dict(c) for c in lista]


# ---------------------------------------------------------------- resumo para a tela
def _offset(bruto: dict) -> int:
    n = _inteiro(bruto.get("utc_offset_seconds"))
    return n if n is not None and abs(n) <= 14 * 3600 else OFFSET_PADRAO


def resumir(bruto: dict, cidade: dict, baixado_em: float, desatualizado: bool, agora: float | None = None) -> dict:
    """Transforma a resposta do Open-Meteo no que a tela Hoje mostra."""
    agora = time.time() if agora is None else agora
    off = _offset(bruto)
    fuso = str(bruto.get("timezone") or "").strip()
    if not (len(fuso) <= 64 and _FUSO_OK.match(fuso)):
        fuso = cidade.get("timezone") or FUSO_PADRAO
    local = datetime.fromtimestamp(agora, timezone.utc).replace(tzinfo=None) + timedelta(seconds=off)
    hoje, amanha = local.date(), local.date() + timedelta(days=1)
    rotulo = {hoje.isoformat(): "hoje", amanha.isoformat(): "amanha"}

    # hora a hora de hoje e de amanhã
    h = bruto.get("hourly") if isinstance(bruto.get("hourly"), dict) else {}
    horas = []
    for i, t in enumerate(h.get("time") or []):
        if not isinstance(t, str) or len(t) < 13 or t[:10] not in rotulo:
            continue
        try:
            hora = int(t[11:13])
        except ValueError:
            continue
        cod = _inteiro(_item(h.get("weather_code"), i))
        chance = _inteiro(_item(h.get("precipitation_probability"), i))
        mm = _um_decimal(_item(h.get("precipitation"), i))
        horas.append({"data": t[:10], "dia": rotulo[t[:10]], "hora": hora,
                      "temperatura": _um_decimal(_item(h.get("temperature_2m"), i)),
                      "chance": max(0, min(100, chance)) if chance is not None else None,
                      "mm": max(0.0, mm) if mm is not None else None,
                      "codigo": cod, "icone": icone(cod, 6 <= hora < 18)})

    # 7 dias (a partir de hoje: um cache de ontem não mostra o dia que já passou)
    d = bruto.get("daily") if isinstance(bruto.get("daily"), dict) else {}
    dias = []
    for i, t in enumerate(d.get("time") or []):
        try:
            dia = date.fromisoformat(str(t)[:10])
        except ValueError:
            continue
        if dia < hoje:
            continue
        cod = _inteiro(_item(d.get("weather_code"), i))
        chance = _inteiro(_item(d.get("precipitation_probability_max"), i))
        mm = _um_decimal(_item(d.get("precipitation_sum"), i))
        dias.append({"data": dia.isoformat(), "dia_semana": DIAS_SEMANA[dia.weekday()],
                     "max": _um_decimal(_item(d.get("temperature_2m_max"), i)),
                     "min": _um_decimal(_item(d.get("temperature_2m_min"), i)),
                     "chance": max(0, min(100, chance)) if chance is not None else None,
                     "mm": max(0.0, mm) if mm is not None else None,
                     "codigo": cod, "icone": icone(cod), "descricao": descricao(cod)})
        if len(dias) == 7:
            break

    # agora: o "current" da resposta; se o cache já é velho (sem internet), a hora atual da previsão é mais fiel
    c = bruto.get("current") if isinstance(bruto.get("current"), dict) else {}
    atual = None
    if c:
        cod = _inteiro(c.get("weather_code"))
        de_dia = _numero(c.get("is_day"))
        de_dia = (6 <= local.hour < 18) if de_dia is None else bool(de_dia)
        atual = {"temperatura": _um_decimal(c.get("temperature_2m")), "codigo": cod, "descricao": descricao(cod),
                 "icone": icone(cod, de_dia), "mm": _um_decimal(c.get("precipitation")), "de_dia": de_dia}
    if agora - baixado_em > 90 * 60:
        agora_h = next((x for x in horas if x["dia"] == "hoje" and x["hora"] == local.hour), None)
        if agora_h and agora_h["temperatura"] is not None:
            de_dia = 6 <= local.hour < 18
            atual = {"temperatura": agora_h["temperatura"], "codigo": agora_h["codigo"],
                     "descricao": descricao(agora_h["codigo"]), "icone": icone(agora_h["codigo"], de_dia),
                     "mm": agora_h["mm"], "de_dia": de_dia}
    if atual and atual["temperatura"] is None:
        atual = None

    return {"cidade": {"nome": cidade["nome"], "admin1": cidade.get("admin1", "")},
            "timezone": fuso, "utc_offset": off, "atualizado_em": int(baixado_em),
            "desatualizado": bool(desatualizado), "atual": atual, "horas": horas, "dias": dias,
            "fonte": "Open-Meteo"}


# ---------------------------------------------------------------- cache + previsão
_trava = threading.Lock()
_ultima_falha: dict = {}          # chave da cidade -> quando falhou


def _chave(cidade: dict) -> str:
    return f"{cidade['latitude']:.2f},{cidade['longitude']:.2f}"


def _ler_cache(cidade: dict) -> dict | None:
    """Cache só vale para a MESMA cidade (trocar de cidade sem internet não mostra o tempo da antiga)."""
    try:
        c = json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(c, dict) or c.get("versao") != VERSAO_CACHE or not isinstance(c.get("bruto"), dict):
        return None
    baixado = _numero(c.get("baixado_em"))
    if baixado is None or c.get("chave") != _chave(cidade):
        return None
    c["baixado_em"] = baixado
    return c


def _gravar_cache(cidade: dict, bruto: dict, baixado_em: float) -> None:
    try:
        config.gravar_atomico(CACHE, json.dumps({"versao": VERSAO_CACHE, "chave": _chave(cidade),
                                                 "baixado_em": baixado_em, "bruto": bruto}, ensure_ascii=False))
    except OSError:
        pass                      # disco cheio / arquivo preso: a previsão vale do mesmo jeito, só não fica guardada


def _do_cache(cache: dict, cidade: dict, desatualizado: bool, agora: float) -> dict | None:
    try:
        return resumir(cache["bruto"], cidade, cache["baixado_em"], desatualizado, agora)
    except Exception:             # cache estragado: como se não houvesse
        return None


def previsao(cidade: dict, baixar=_baixar_json, agora: float | None = None) -> dict:
    agora = time.time() if agora is None else agora
    with _trava:
        cache = _ler_cache(cidade)
        idade = agora - cache["baixado_em"] if cache else None
        if cache and -300 <= idade < VALIDADE_S:
            r = _do_cache(cache, cidade, False, agora)
            if r:
                return r
        falhou = _ultima_falha.get(_chave(cidade))
        if falhou is None or not (0 <= agora - falhou < ESPERA_APOS_FALHA_S):
            params = {"latitude": cidade["latitude"], "longitude": cidade["longitude"],
                      "current": CAMPOS_ATUAL, "hourly": CAMPOS_HORA, "daily": CAMPOS_DIA,
                      "timezone": "auto", "forecast_days": 7}
            try:
                bruto = baixar(URL_PREVISAO, params)
                if not isinstance(bruto.get("hourly"), dict) or not isinstance(bruto.get("daily"), dict):
                    raise ValueError("previsão sem as horas ou os dias")
                r = resumir(bruto, cidade, agora, False, agora)
                _gravar_cache(cidade, bruto, agora)
                _ultima_falha.pop(_chave(cidade), None)
                return r
            except Exception:     # rede, serviço fora, resposta estranha: nunca 500
                _ultima_falha[_chave(cidade)] = agora
        if cache:
            r = _do_cache(cache, cidade, True, agora)
            if r:
                return r
    raise SemPrevisao(f"Sem internet agora e ainda não há previsão guardada para {cidade['nome']}. "
                      "O app tenta de novo sozinho daqui a pouco.")
