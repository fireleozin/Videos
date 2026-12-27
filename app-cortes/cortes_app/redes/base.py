"""O que todas as redes usam: erro com destino certo, relógio trocável nos testes e gravação que sobrevive a queda de luz."""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from pathlib import Path

from .. import config

TRAVA = threading.RLock()


def agora() -> float:
    return time.time()


def pasta() -> Path:
    return config.DADOS / "redes"


class ErroRede(RuntimeError):
    """`tipo`: "passa" (internet, rede fora do ar: tenta de novo), "conta" (entrar de novo), "video" (o arquivo não serve), "limite" (cota do
    dia) ou "pessoa" (alguém precisa olhar). A mensagem vai para a tela: nunca leva chave."""

    def __init__(self, msg: str, tipo: str = "pessoa"):
        super().__init__(msg)
        self.tipo = tipo


def _gravar_uma(caminho: Path, texto: str) -> None:
    tmp = caminho.with_name(f"{caminho.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(texto)
            f.flush()
            os.fsync(f.fileno())
        for tentativa in range(25):                  # antivírus e indexador do Windows às vezes seguram o arquivo um pouco
            try:
                os.replace(tmp, caminho)
                return
            except PermissionError:
                if tentativa == 24:
                    raise
                time.sleep(min(0.02 * (tentativa + 1), 0.25))
    finally:
        tmp.unlink(missing_ok=True)


def _copia(arq: Path) -> Path:
    return arq.with_name(arq.stem + ".copia" + arq.suffix)


def ler_firme(arq: Path, vazio: dict) -> dict:
    """A cópia boa de `rev` maior. As duas estragadas = erro: fila vazia aqui faria o app esquecer (ou repetir) uma postagem."""
    achados, existe = [], False
    for p in (arq, _copia(arq)):
        try:
            texto = p.read_text(encoding="utf-8")
        except FileNotFoundError:
            continue
        except OSError:
            existe = True
            continue
        existe = True
        try:
            d = json.loads(texto)
            if isinstance(d, dict) and isinstance(d.get("rev"), int):
                achados.append(d)
        except ValueError:
            continue
    if achados:
        return max(achados, key=lambda d: d["rev"])
    if existe:
        raise ErroRede("A lista de postagens não abriu. Nada vai ser postado até isso se resolver: feche e abra o Destaq; se continuar, use Pedir ajuda.")
    return {"rev": 0, **vazio}


def gravar_firme(arq: Path, dados: dict) -> None:
    """Duas cópias IGUAIS, uma depois da outra, cada uma com fsync e troca. Só depois das duas o app dá um passo sem volta. (Com uma cópia "da
    versão anterior", uma queda fazia o app reler o passado e postar de novo.)"""
    dados["rev"] = int(dados.get("rev") or 0) + 1
    texto = json.dumps(dados, ensure_ascii=False, indent=1)
    arq.parent.mkdir(parents=True, exist_ok=True)
    _gravar_uma(arq, texto)
    _gravar_uma(_copia(arq), texto)
