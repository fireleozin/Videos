"""clima: resumo da previsão (resposta no formato real do Open-Meteo, sem rede), cache e sem internet, busca de
cidades, prazo total do download (servidor local que "pinga" 1 byte por vez) e cache estragado."""
import calendar
import json
import socket
import threading
import time
from datetime import datetime, timedelta

import pytest

from cortes_app import clima

CIDADE = {"nome": "Campinas", "admin1": "São Paulo", "latitude": -22.90556, "longitude": -47.06083,
          "timezone": "America/Sao_Paulo"}
AGORA = calendar.timegm((2026, 12, 14, 1, 58, 0))        # 13/12/2026 22:58 em Brasília


def resposta_real(inicio: str = "2026-12-13") -> dict:
    """Mesmo formato do Open-Meteo /v1/forecast com timezone=auto (horas locais, sem offset na string)."""
    import math
    d0 = datetime.fromisoformat(inicio)
    horas = [(d0 + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(7 * 24)]
    temp = [round(20 + 6 * math.sin((i % 24 - 9) / 24 * 6.283), 1) for i in range(len(horas))]
    prob, mm, cod = [5] * len(horas), [0.0] * len(horas), [2] * len(horas)
    for h, p, m, c in ((17, 85, 4.2, 65), (18, 90, 6.1, 95), (19, 55, 0.4, 61)):
        prob[h], mm[h], cod[h] = p, m, c
    for h, p, m in ((24 + 6, 70, 1.6), (24 + 7, 75, 1.1)):
        prob[h], mm[h], cod[h] = p, m, 63
    prob[24 + 12], mm[24 + 12], cod[24 + 12] = 80, 0.1, 51
    prob[30] = None
    dias = [(d0 + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7)]
    return {
        "latitude": -22.875, "longitude": -47.0, "generationtime_ms": 0.42, "utc_offset_seconds": -10800,
        "timezone": "America/Sao_Paulo", "timezone_abbreviation": "GMT-3", "elevation": 680.0,
        "current": {"time": "2026-12-13T22:45", "interval": 900, "temperature_2m": 21.3, "weather_code": 3,
                    "precipitation": 0.0, "is_day": 0},
        "hourly": {"time": horas, "temperature_2m": temp, "precipitation_probability": prob, "precipitation": mm,
                   "weather_code": cod},
        "daily": {"time": dias, "weather_code": [95, 63, 2, 3, 80, 0, 1],
                  "temperature_2m_max": [29.1, 27.4, 30.2, 28.0, 26.5, 31.0, 30.4],
                  "temperature_2m_min": [18.2, 17.9, 19.0, 18.5, 17.0, 19.8, 20.1],
                  "precipitation_probability_max": [90, 75, 10, 20, 65, 0, None],
                  "precipitation_sum": [10.7, 2.7, 0.0, 0.2, 5.5, 0.0, 0.0]},
    }


GEO = {"results": [
    {"id": 1, "name": "Campinas", "latitude": 42.5, "longitude": -8.2, "country_code": "ES", "country": "Espanha",
     "admin1": "Galiza", "timezone": "Europe/Madrid", "population": 300},
    {"id": 3467865, "name": "Campinas", "latitude": -22.90556, "longitude": -47.06083, "country_code": "BR",
     "timezone": "America/Sao_Paulo", "population": 1031554, "country": "Brasil", "admin1": "São Paulo"},
    {"id": 3467866, "name": "Campinas", "latitude": -22.9, "longitude": -47.06, "country_code": "BR",
     "country": "Brasil", "admin1": "São Paulo", "timezone": "America/Sao_Paulo"},
    {"id": 3, "name": "Campinas do Sul", "latitude": -27.71, "longitude": -52.62, "country_code": "BR",
     "country": "Brasil", "admin1": "Rio Grande do Sul", "timezone": "America/Sao_Paulo"},
], "generationtime_ms": 0.9}


@pytest.fixture
def cl(app_isolado, rede_falsa):
    rede_falsa.respostas = {"forecast": resposta_real(), "geocoding": GEO}
    return rede_falsa


def test_resumo():
    r = clima.resumir(resposta_real(), CIDADE, AGORA, False, AGORA)
    assert r["timezone"] == "America/Sao_Paulo" and r["utc_offset"] == -10800
    hoje = [h for h in r["horas"] if h["dia"] == "hoje"]
    amanha = [h for h in r["horas"] if h["dia"] == "amanha"]
    assert len(hoje) == 24 and len(amanha) == 24
    assert hoje[0]["data"] == "2026-12-13" and amanha[0]["data"] == "2026-12-14"
    assert (hoje[17]["chance"], hoje[17]["mm"], hoje[17]["icone"]) == (85, 4.2, "chuva-forte")
    assert hoje[18]["icone"] == "trovoada"
    assert amanha[6]["chance"] is None
    assert (r["atual"]["temperatura"], r["atual"]["icone"], r["atual"]["descricao"]) == (21.3, "nuvem", "Nublado")
    assert len(r["dias"]) == 7 and r["dias"][0]["dia_semana"] == "Dom" and r["dias"][1]["dia_semana"] == "Seg"
    assert r["dias"][0]["descricao"] == "Trovoada" and r["dias"][6]["chance"] is None
    json.dumps(r)


def test_icones():
    assert clima.icone(0, False) == "lua" and clima.icone(2, False) == "lua-nuvem" and clima.icone(999) == "nuvem"


def test_cache_velho_anda_com_o_relogio():
    r2 = clima.resumir(resposta_real(), CIDADE, AGORA - 86400, True, AGORA + 86400)
    assert r2["horas"][0]["data"] == "2026-12-14" and r2["dias"][0]["data"] == "2026-12-14" and len(r2["dias"]) == 6
    assert r2["atual"]["temperatura"] == r2["horas"][22]["temperatura"]


def test_fuso_lisboa_fim_do_horario_de_verao():
    cl_ = clima.normalizar_cidade({"nome": "Lisboa", "latitude": 38.72, "longitude": -9.14,
                                   "timezone": "Europe/Lisbon"})
    agora = datetime(2026, 11, 5, 23, 30).replace(tzinfo=__import__("datetime").timezone.utc).timestamp()
    b = resposta_real("2026-11-05")
    b.update(utc_offset_seconds=3600, timezone="Europe/Lisbon")
    r = clima.resumir(b, cl_, agora - 10 * 86400, True, agora)
    assert r["dias"][0]["data"] == "2026-11-05" and r["utc_offset"] == 0


def test_cache_e_sem_internet(cl):
    c = clima.normalizar_cidade(CIDADE)
    p = clima.previsao(c, cl, AGORA)
    assert len(cl.pedidos) == 1 and not p["desatualizado"] and clima.CACHE.exists()
    params = cl.pedidos[0][1]
    assert params["timezone"] == "auto" and params["forecast_days"] == 7
    cache = json.loads(clima.CACHE.read_text(encoding="utf-8"))
    assert cache["versao"] == 1 and cache["chave"] == "-22.91,-47.06" and "hourly" in cache["bruto"]
    cl.modo = "sem_rede"
    assert not clima.previsao(c, cl, AGORA + 20 * 60)["desatualizado"] and len(cl.pedidos) == 1
    p = clima.previsao(c, cl, AGORA + 31 * 60)
    assert len(cl.pedidos) == 2 and p["desatualizado"] and p["atualizado_em"] == int(AGORA)
    p = clima.previsao(c, cl, AGORA + 32 * 60)
    assert len(cl.pedidos) == 2 and p["desatualizado"], "logo depois da falha não tenta de novo"
    cl.modo = "ok"
    assert not clima.previsao(c, cl, AGORA + 40 * 60)["desatualizado"] and len(cl.pedidos) == 3


def test_outra_cidade_sem_cache(cl):
    cl.modo = "sem_rede"
    outra = clima.normalizar_cidade({"nome": "Campina Grande", "admin1": "Paraíba", "latitude": -7.23,
                                     "longitude": -35.88, "timezone": "America/Fortaleza"})
    with pytest.raises(clima.SemPrevisao, match="Campina Grande"):
        clima.previsao(outra, cl, AGORA)


@pytest.mark.parametrize("conteudo", [
    "", "{{", "[]", "{estragado",
    json.dumps({"versao": 1, "chave": "-22.91,-47.06", "baixado_em": 0, "bruto": "x"}),
    json.dumps({"versao": 1, "chave": "-22.91,-47.06", "baixado_em": 0, "bruto": {"hourly": {"time": 5}, "daily": {}}}),
    json.dumps({"versao": 1, "chave": "-22.91,-47.06", "baixado_em": "NaN", "bruto": {}}),
    json.dumps({"versao": 1, "chave": "-22.91,-47.06", "baixado_em": 0,
                "bruto": {"hourly": {"time": [None, "x" * 20]}, "daily": {"time": [None, 3, "2026-02-30"]}}}),
])
def test_cache_estragado_sem_rede_nunca_da_500(cl, conteudo):
    clima.CACHE.write_text(conteudo, encoding="utf-8")
    cl.modo = "sem_rede"
    try:
        r = clima.previsao(clima.normalizar_cidade(CIDADE), cl, AGORA)
        assert isinstance(r["horas"], list) and isinstance(r["dias"], list)
    except clima.SemPrevisao:
        pass                                              # vira 503 amigável


def test_resposta_estranha(cl):
    cl.modo = "estranho"
    with pytest.raises(clima.SemPrevisao):
        clima.previsao(clima.normalizar_cidade(CIDADE), cl, AGORA)


def test_cache_do_futuro_e_sem_horas(cl):
    c = clima.normalizar_cidade(CIDADE)
    clima.previsao(c, cl, AGORA)
    cache = json.loads(clima.CACHE.read_text(encoding="utf-8"))
    cache["baixado_em"] = AGORA + 2 * 86400
    clima.CACHE.write_text(json.dumps(cache), encoding="utf-8")
    clima._ultima_falha.clear()
    cl.modo = "sem_rede"
    r = clima.previsao(c, cl, AGORA)
    assert r["desatualizado"] and r["atualizado_em"] == int(AGORA)
    cache["bruto"]["hourly"]["time"], cache["baixado_em"] = [], AGORA
    clima.CACHE.write_text(json.dumps(cache), encoding="utf-8")
    clima._ultima_falha.clear()
    with pytest.raises(clima.SemPrevisao):
        clima.previsao(c, cl, AGORA)


def test_durante_o_download_os_outros_recebem_o_cache(cl):
    c = clima.normalizar_cidade(CIDADE)
    clima.previsao(c, cl, AGORA)

    def lento(url, params):
        time.sleep(2)
        return resposta_real()
    res = {}
    th = threading.Thread(target=lambda: res.update(a=clima.previsao(c, lento, AGORA + 40 * 60)))
    th.start()
    time.sleep(0.3)
    cl.modo = "sem_rede"
    t0 = time.monotonic()
    r = clima.previsao(c, cl, AGORA + 40 * 60)
    assert time.monotonic() - t0 < 0.5 and not r["desatualizado"]
    th.join()
    assert not res["a"]["desatualizado"]


def test_cinco_pedidos_ao_mesmo_tempo_sem_internet(cl):
    """Sem internet e sem cache: só UM vai à rede; os outros não ficam esperando cada um o seu prazo."""
    c = clima.normalizar_cidade(CIDADE)
    cl.modo, cl.demora = "sem_rede", 1.5
    tempos = []

    def um():
        t = time.time()
        try:
            clima.previsao(c, cl)
        except clima.SemPrevisao:
            pass
        tempos.append(time.time() - t)
    ths = [threading.Thread(target=um) for _ in range(5)]
    for t in ths:
        t.start()
    for t in ths:
        t.join(30)
    assert len(tempos) == 5 and max(tempos) < 5 and len(cl.pedidos) <= 2, (tempos, len(cl.pedidos))


def test_normalizar_cidade():
    assert clima.normalizar_cidade({"nome": "X", "latitude": 99, "longitude": 0}) is None
    assert clima.normalizar_cidade("Campinas") is None and clima.normalizar_cidade(None) is None
    assert clima.normalizar_cidade(dict(CIDADE, timezone="../../etc"))["timezone"] == ""


def test_busca_de_cidades(cl):
    s = clima.buscar_cidades("  Campinas ", cl)
    assert [x["pais_codigo"] for x in s] == ["BR", "BR", "ES"] and s[0]["admin1"] == "São Paulo"
    assert cl.pedidos[0][1] == {"name": "Campinas", "count": 8, "language": "pt", "format": "json"}
    clima.buscar_cidades("campinas", cl)
    assert len(cl.pedidos) == 1, "segunda busca igual vem da memória"
    assert clima.buscar_cidades("a", cl) == []
    cl.modo = "sem_rede"
    with pytest.raises(clima.SemPrevisao, match="Sem internet"):
        clima.buscar_cidades("Recife", cl)
    cl.modo = "ok"
    with pytest.raises(clima.SemPrevisao):
        clima.buscar_cidades("Olinda", cl)
    assert len(cl.pedidos) == 2, "depois de falhar espera 2 min sem ir à rede"
    clima._cidades_falha[0] = 0.0
    assert clima.buscar_cidades("Nada", lambda u, p: {"generationtime_ms": 1}) == []
    assert "nada" not in clima._cidades_memoria


@pytest.mark.parametrize("q", ["Itaquaquecetuba & cia #1 %", "  a  ", "😀😀", "Muriaé"])
def test_busca_termos_estranhos(cl, q):
    assert isinstance(clima.buscar_cidades(q, lambda u, p: {}), list)


def _servidor_local(modo):
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    s.listen(5)

    def run():
        try:
            c, _ = s.accept()
            c.recv(4096)
            if modo == "pinga":
                c.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 100000\r\n\r\n{")
                for _ in range(20):
                    time.sleep(0.5)
                    c.sendall(b" ")
            else:
                time.sleep(15)
        except OSError:
            pass
    threading.Thread(target=run, daemon=True).start()
    return f"http://127.0.0.1:{s.getsockname()[1]}/x"


@pytest.mark.parametrize("modo", ["pinga", "mudo"])
def test_prazo_total_do_download(monkeypatch, modo):
    """Servidor que pinga 1 byte de vez em quando (ou não responde): o pedido para no prazo TOTAL."""
    monkeypatch.setattr(clima, "PRAZO_TOTAL_S", 2)
    monkeypatch.setattr(clima, "TIMEOUT_S", 1.5)
    url = _servidor_local(modo)
    t0 = time.monotonic()
    with pytest.raises((TimeoutError, OSError)):
        clima._baixar_json(url, {"a": 1})
    assert time.monotonic() - t0 < 4


def test_agente_generico():
    assert "@" not in clima.AGENTE and "Danilo" not in clima.AGENTE
