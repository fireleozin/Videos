"""Respostas no formato real do Open-Meteo (sem rede), usadas pelos testes do clima."""
from datetime import datetime, timedelta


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
