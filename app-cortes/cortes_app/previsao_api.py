"""1.6.2: previsão de quando a fila da noite termina ("termina por volta das 4h", "não cabe antes das 7h").
Lógica em previsao.fila; a fila em si (fila.py) não muda."""
from datetime import datetime

from fastapi import APIRouter

from . import previsao

router = APIRouter(prefix="/api")


@router.get("/fila/previsao")
def previsao_fila():
    from . import fila
    d = fila._ler()
    itens = [it for it in d.get("itens") or [] if isinstance(it, dict) and it.get("lote")]
    agora = datetime.now()
    try:
        inicio = fila.proximo_inicio(agora, fila.hora())
    except Exception:  # noqa: BLE001
        inicio = agora
    if not itens:
        return {"termina": None, "segundos": 0, "cabe": True, "limite": f"{previsao.HORA_LIMITE_FILA:02d}:00",
                "aprendido": False, "por_lote": []}
    return previsao.fila(itens, inicio)
