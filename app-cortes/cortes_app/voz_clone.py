"""Clonar voz (1.6.0): narração a partir de um texto, com a voz da PRÓPRIA pessoa.

Para que serve: consertar uma palavra errada na narração, narrar um vlog sem gravar, dizer de novo uma frase.

Onde gerar (a pessoa escolhe na tela "Voz"):
- **No meu PC (grátis):** um modelo aberto, com licença que permite uso comercial (o canal é monetizado), roda no
  processador (a RX 6600 não tem CUDA). Fica num ambiente separado em dados/voz/motor/<motor> (no D:, Regra 0),
  instalado só quando a pessoa pede (vários GB: a tela avisa o tamanho e o tempo antes). Ver voz_motor.py.
- **ElevenLabs (pago, sua chave ou seu login):** ver voz_elevenlabs.py.

Regras que valem para os dois:
- **Consentimento:** sem marcar "Esta voz é minha ou tenho autorização por escrito da pessoa" não há perfil.
- **Só neste PC:** perfis (gravação de referência) em dados/voz/perfis, nunca no GitHub.
- **Registro:** cada geração fica anotada em dados/voz/registro.jsonl (data, perfil, texto, onde gerou, arquivo)
  para a dona do app conferir.
- **Aviso de IA:** TikTok, YouTube e Instagram pedem para marcar conteúdo gerado/alterado por IA. O lote que usa uma
  voz clonada ganha a frase de aviso na descrição sugerida (descricao_com_aviso), e a tela lembra de ligar o
  selo de IA na hora de postar.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import unicodedata
import uuid
from pathlib import Path

from . import config, midia

CONSENTIMENTO = "Esta voz é minha ou tenho autorização por escrito da pessoa"
AVISO_DESCRICAO = "Aviso: conteúdo gerado/alterado por IA (narração com a voz do criador clonada por IA)."
REF_MIN, REF_MAX, REF_IDEAL = 6.0, 30.0, (10.0, 30.0)   # segundos da gravação de referência
LIMITE_UPLOAD = 60 * 1024 * 1024
LIMITE_TEXTO = 5000
VEL_MIN, VEL_MAX = 0.8, 1.25
EXT_REF = {".wav", ".mp3", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".flac", ".webm", ".mp4", ".mov", ".3gp", ".amr"}

# Modelos locais oferecidos no app (escolha da dona em 15/12, depois de ouvir a comparação com a voz do Danilo):
# só os de licença comercial no código E nos pesos (TERCEIROS.md). A pessoa instala um ou os dois e escolhe em cada
# geração. Medições do teste (CPU de 4 núcleos compartilhada, por isso mais lenta que um PC parado):
# - Chatterbox: voz mais parecida (0,95; outro trecho real dele dá 0,97), texto certo, ~12 s de CPU por 1 s de fala
#   com 1 núcleo;
# - VoxCPM2: voz parecida (0,93), mas pulou/acrescentou palavras com o texto inteiro de uma vez: por isso aqui vai
#   frase por frase (`por_frase`; assim o teste saiu com todas as palavras), só com a referência (o modo de
#   continuação emendava o fim da gravação na frase) e a fala é sempre conferida pelo Whisper (conferir_fala).
#   Usa ~6,5 GB de RAM.
# Qwen3-TTS (Apache-2.0) também foi testado, mas não é oferecido: mais lento e trocou palavras.
MOTORES = {
    "chatterbox": {
        "nome": "Chatterbox Multilingual", "autor": "Resemble AI", "licenca": "MIT (código e modelo)",
        "pacotes": ["chatterbox-tts==0.1.7", "setuptools<81"], "repo": "ResembleAI/chatterbox",
        "tamanho_gb": 4.7, "baixar_gb": 3.0, "precisa_texto_ref": False, "por_frase": False,
        "descricao": "A voz mais parecida com a original no teste, e fala o texto certinho.",
        "velocidade": "Médio: uns 3 a 5 s de espera para cada 1 s de fala num PC comum.", "carregar_s": 30,
        "nota": "Põe uma marca d'água inaudível (Perth) no áudio, que identifica fala feita por IA.",
    },
    "voxcpm2": {
        "nome": "VoxCPM2", "autor": "OpenBMB", "licenca": "Apache-2.0 (código e modelo)",
        "pacotes": ["voxcpm==2.0.3", "torch==2.8.0", "torchaudio==2.8.0"], "repo": "openbmb/VoxCPM2",
        "tamanho_gb": 7.2, "baixar_gb": 5.0, "precisa_texto_ref": False, "por_frase": True, "ram_gb": 8,
        "descricao": "Som limpo (48 kHz) e voz parecida; às vezes pula ou troca uma palavra, então o app confere.",
        "velocidade": "Mais pesado: leva uns 4 min para carregar e uns 4 a 8 s para cada 1 s de fala.",
        "carregar_s": 240,
        "nota": "Precisa de uns 8 GB de memória (RAM) livres enquanto fala: feche o render e outros programas pesados.",
    },
}
MOTOR_PADRAO = "chatterbox"
MOTOR_SCRIPT = Path(__file__).with_name("voz_motor.py")     # roda no Python do motor (ambiente separado)

_trava = threading.RLock()
_fila: list[str] = []
_tarefas: dict[str, dict] = {}
_trabalhador: threading.Thread | None = None
_proc: dict = {}                         # tarefa atual -> subprocess (para cancelar)
_instalacao: dict = {"rodando": False, "motor": None, "etapa": "", "progresso": 0.0, "erro": None, "log": []}


class ErroVoz(ValueError):
    def __init__(self, msg: str, status: int = 400):
        super().__init__(msg)
        self.status = status


# ---------------------------------------------------------------- pastas
def pasta() -> Path:
    return config.DADOS / "voz"


def _perfis() -> Path:
    return pasta() / "perfis"


def pasta_motor(motor: str) -> Path:
    return pasta() / "motor" / motor


def _registro() -> Path:
    return pasta() / "registro.jsonl"


def _estado_arq() -> Path:
    return pasta() / "estado.json"


def _ler_estado() -> dict:
    try:
        d = json.loads(_estado_arq().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _gravar_estado(d: dict) -> None:
    config.gravar_atomico(_estado_arq(), json.dumps(d, ensure_ascii=False, indent=1))


def preferencias() -> dict:
    e = _ler_estado()
    motor = e.get("motor") if e.get("motor") in MOTORES else MOTOR_PADRAO
    return {"provedor": e.get("provedor") if e.get("provedor") in ("local", "elevenlabs", "voicestudio") else "local",
            "motor": motor, "formato": e.get("formato") if e.get("formato") in ("wav", "m4a") else "m4a",
            "velocidade": float(e.get("velocidade") or 1.0), "rtf": e.get("rtf") or {}}


def salvar_preferencias(d: dict) -> dict:
    with _trava:
        e = _ler_estado()
        if d.get("provedor") in ("local", "elevenlabs", "voicestudio"):
            e["provedor"] = d["provedor"]
        if d.get("motor") in MOTORES:
            e["motor"] = d["motor"]
        if d.get("formato") in ("wav", "m4a"):
            e["formato"] = d["formato"]
        if "velocidade" in d:
            e["velocidade"] = _vel(d["velocidade"])
        _gravar_estado(e)
    return preferencias()


def _vel(v) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return 1.0
    return round(max(VEL_MIN, min(VEL_MAX, x)), 2) if x == x else 1.0


# ---------------------------------------------------------------- motor local (instalar sob demanda)
def _python_motor(motor: str) -> Path:
    v = pasta_motor(motor) / "venv"
    return v / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def _uv() -> str | None:
    achado = shutil.which("uv")
    if achado:
        return achado
    for c in (config.BASE.parent / "ferramentas" / "uv" / ("uv.exe" if os.name == "nt" else "uv"),):
        if c.exists():
            return str(c)
    return None


def _env_motor(motor: str) -> dict:
    """Tudo do motor fica na pasta dele (Regra 0: no D:). Nada de cache no C:."""
    base = pasta_motor(motor)
    env = dict(os.environ)
    env.update({"HF_HOME": str(base / "modelos"), "HF_HUB_DISABLE_TELEMETRY": "1", "HF_HUB_DISABLE_XET": "1",
                "HF_HUB_DISABLE_SYMLINKS_WARNING": "1", "TORCH_HOME": str(base / "torch"),
                "XDG_CACHE_HOME": str(base / "cache"), "TMP": str(base / "tmp"), "TEMP": str(base / "tmp"),
                "TMPDIR": str(base / "tmp"), "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
                "TOKENIZERS_PARALLELISM": "false", "TRANSFORMERS_VERBOSITY": "error",
                "UV_CACHE_DIR": env.get("UV_CACHE_DIR") or str(pasta() / "motor" / "cache-uv")})
    (base / "tmp").mkdir(parents=True, exist_ok=True)
    return env


def _tamanho(p: Path) -> int:
    total = 0
    for raiz, _, arqs in os.walk(p):
        for a in arqs:
            try:
                total += os.path.getsize(os.path.join(raiz, a))
            except OSError:
                pass
    return total


def _marca_pronto(motor: str) -> Path:
    return pasta_motor(motor) / "pronto.json"


def motor_pronto(motor: str) -> bool:
    return _marca_pronto(motor).exists() and _python_motor(motor).exists()


def estado_motores() -> dict:
    livre = None
    try:
        pasta().mkdir(parents=True, exist_ok=True)
        livre = round(shutil.disk_usage(pasta()).free / 1e9, 1)
    except OSError:
        pass
    lista = []
    for mid, m in MOTORES.items():
        pronto = motor_pronto(mid)
        lista.append({"id": mid, "nome": m["nome"], "autor": m["autor"], "licenca": m["licenca"],
                      "tamanho_gb": m["tamanho_gb"], "baixar_gb": m["baixar_gb"], "nota": m["nota"],
                      "precisa_texto_ref": m["precisa_texto_ref"], "instalado": pronto,
                      "descricao": m["descricao"], "velocidade": m["velocidade"], "monetizado": True,
                      "ram_gb": m.get("ram_gb"),
                      "exemplo_url": f"/api/voz/exemplo/{mid}" if exemplo(mid) else None,
                      "exemplo_estado": estado_exemplo(mid),
                      "ocupado_gb": round(_tamanho(pasta_motor(mid)) / 1e9, 1) if pronto else 0.0,
                      "rtf": preferencias()["rtf"].get(mid)})
    with _trava:
        inst = {k: v for k, v in _instalacao.items() if k != "log"}
    return {"motores": lista, "padrao": MOTOR_PADRAO, "instalacao": inst, "livre_gb": livre,
            "uv": bool(_uv()), "pasta": str(pasta() / "motor")}


def instalar_motor(motor: str) -> dict:
    if motor not in MOTORES:
        raise ErroVoz("Modelo de voz desconhecido.")
    from . import vcredist      # 1.6.1 (V2): sem o Visual C++ da Microsoft o PyTorch do modelo não abre
    if vcredist.falta():
        raise ErroVoz(vcredist.MOTIVO + " Instale o componente primeiro (o app pede a confirmação).", 428)
    with _trava:
        if _instalacao["rodando"]:
            raise ErroVoz("Já estou instalando um modelo de voz. Espere terminar.", 409)
        m = MOTORES[motor]
        try:
            pasta().mkdir(parents=True, exist_ok=True)
            livre = shutil.disk_usage(pasta()).free / 1e9
        except OSError:
            livre = 999
        ja_tem = _tamanho(pasta_motor(motor)) / 1e9      # instalação interrompida: o que já baixou não conta de novo
        if livre < max(0.0, m["tamanho_gb"] - ja_tem) + 1.0:
            precisa, tem = f"{m['tamanho_gb'] - ja_tem:.1f}".replace(".", ","), f"{livre:.1f}".replace(".", ",")
            raise ErroVoz(f"Falta espaço no disco do app: o modelo precisa de ~{precisa} GB e há {tem} GB livres. "
                          "Libere espaço (Configurações › Limpeza) e tente de novo.", 507)
        if not _uv():
            raise ErroVoz("Não achei o instalador de pacotes (uv) do app. Rode o instalar.bat de novo.", 500)
        _instalacao.update(rodando=True, motor=motor, etapa="Preparando", progresso=0.02, erro=None, log=[])
    threading.Thread(target=_instalar, args=(motor,), daemon=True, name=f"voz-instalar-{motor}").start()
    return estado_motores()


def _rodar_log(args: list, env: dict, etapa: str, ini: float, fim: float, teto: float) -> None:
    with _trava:
        _instalacao.update(etapa=etapa, progresso=ini)
    p = subprocess.Popen([str(a) for a in args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    _proc["instalacao"] = p
    t0 = time.time()
    for linha in p.stdout:
        txt = linha.decode("utf-8", "replace").strip()
        with _trava:
            _instalacao["log"] = (_instalacao["log"] + [txt])[-40:]
            # sem progresso de verdade do pip/hugging face aqui: anda devagar até perto do fim da etapa
            _instalacao["progresso"] = min(fim - 0.01, ini + (fim - ini) * (1 - 1 / (1 + (time.time() - t0) / 120)))
        if time.time() - t0 > teto:
            p.kill()
    p.wait()
    _proc.pop("instalacao", None)
    if p.returncode != 0:
        ult = " | ".join(_instalacao["log"][-4:])[-500:]
        raise RuntimeError(f"{etapa} falhou ({ult})")


def _instalar(motor: str) -> None:
    m = MOTORES[motor]
    base = pasta_motor(motor)
    env = _env_motor(motor)
    try:
        base.mkdir(parents=True, exist_ok=True)
        _marca_pronto(motor).unlink(missing_ok=True)
        uv = _uv()
        py = _python_motor(motor)
        if not py.exists():
            _rodar_log([uv, "venv", base / "venv", "--python", "3.12"], env, "Preparando o Python do modelo",
                       0.02, 0.06, 900)
        _rodar_log([uv, "pip", "install", "--python", py, *m["pacotes"]], env,
                   "Baixando as bibliotecas (PyTorch e o modelo, ~1,5 GB)", 0.06, 0.45, 3600)
        pedido = base / "tmp" / "baixar.json"
        pedido.write_text(json.dumps({"motor": motor, "acao": "baixar", "repo": m["repo"]}), encoding="utf-8")
        _rodar_log([py, MOTOR_SCRIPT, pedido], env,
                   f"Baixando o modelo de voz (~{m['baixar_gb']:.1f} GB)".replace(".", ","), 0.45, 0.98, 7200)
        _marca_pronto(motor).write_text(json.dumps({"motor": motor, "em": time.time(), "pacotes": m["pacotes"]}),
                                        encoding="utf-8")
        with _trava:
            _instalacao.update(rodando=False, etapa="Pronto", progresso=1.0, erro=None)
        salvar_preferencias({"motor": motor})
        try:
            gerar_exemplo(motor)                # "Ouvir exemplo" já pronto logo depois de instalar
        except ErroVoz:
            pass
    except Exception as e:  # noqa: BLE001
        msg = str(e)
        if "No space" in msg or "Errno 28" in msg:
            msg = "O disco do app encheu durante a instalação. Libere espaço e tente de novo."
        elif "Failed to fetch" in msg or "ConnectError" in msg or "getaddrinfo" in msg:
            msg = "A internet caiu durante a instalação. Tente de novo (o que já baixou é aproveitado)."
        with _trava:
            _instalacao.update(rodando=False, erro=msg[:600], etapa="Falhou")


def remover_motor(motor: str) -> dict:
    if motor not in MOTORES:
        raise ErroVoz("Modelo de voz desconhecido.")
    with _trava:
        if _instalacao["rodando"] and _instalacao["motor"] == motor:
            raise ErroVoz("Esse modelo está sendo instalado agora. Espere terminar.", 409)
        if any(t["estado"] in ("na_fila", "gerando") and t.get("motor") == motor for t in _tarefas.values()):
            raise ErroVoz("Há uma fala sendo gerada com esse modelo. Espere terminar ou cancele.", 409)
    shutil.rmtree(pasta_motor(motor), ignore_errors=True)
    ex = exemplo(motor)
    if ex:
        ex.unlink(missing_ok=True)
    if pasta_motor(motor).exists():
        raise ErroVoz("Não consegui apagar tudo (algum arquivo está aberto). Feche o app e apague a pasta "
                      f"{pasta_motor(motor)}.", 409)
    return estado_motores()


# ---------------------------------------------------------------- perfis de voz
def _id_valido(pid: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9]{6,20}", pid or ""))


def _arq_perfil(pid: str) -> Path:
    return _perfis() / pid / "perfil.json"


def _ler_perfil(pid: str) -> dict:
    if not _id_valido(pid):
        raise ErroVoz("Perfil de voz não encontrado.", 404)
    try:
        return json.loads(_arq_perfil(pid).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ErroVoz("Perfil de voz não encontrado.", 404) from None


def _gravar_perfil(p: dict) -> None:
    config.gravar_atomico(_arq_perfil(p["id"]), json.dumps(p, ensure_ascii=False, indent=1))


def esquecer_vozes_voicestudio() -> int:
    """VoiceStudio de dentro do app removido: tira o voicestudio_voice_id dos perfis (a voz não existe mais lá).
    Devolve quantos perfis mudaram."""
    n = 0
    if not _perfis().is_dir():
        return 0
    with _trava:
        for arq in _perfis().glob("*/perfil.json"):
            try:
                p = json.loads(arq.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if p.pop("voicestudio_voice_id", None) is not None:
                _gravar_perfil(p)
                n += 1
    return n


def _publico(p: dict) -> dict:
    dur = p.get("duracao") or 0
    aviso = None
    if dur < REF_IDEAL[0]:
        aviso = (f"A gravação tem {dur:.0f} s. Com 10 a 30 s de fala limpa a voz fica bem mais parecida.")
    return {"id": p["id"], "nome": p["nome"], "criado": p["criado"], "duracao": dur, "ref_texto": p.get("ref_texto") or "",
            "transcrevendo": bool(p.get("transcrevendo")), "consentimento": p.get("consentimento"),
            "elevenlabs": bool(p.get("elevenlabs_voice_id")), "voicestudio": bool(p.get("voicestudio_voice_id")),
            "aviso": aviso,
            "audio_url": f"/api/voz/perfis/{p['id']}/referencia"}


def perfis() -> list[dict]:
    lista = []
    if _perfis().exists():
        for d in _perfis().iterdir():
            try:
                lista.append(_publico(json.loads((d / "perfil.json").read_text(encoding="utf-8"))))
            except (OSError, ValueError, KeyError):
                continue
    return sorted(lista, key=lambda p: -p["criado"])


def duracao(caminho: str | Path) -> float:
    r = midia.rodar([midia.FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1",
                     str(caminho)], timeout=60)
    try:
        return float(r.stdout.decode().strip())
    except ValueError:
        pass
    # 1.7.7: a gravação feita no app (WebM do navegador) não traz a duração escrita: "N/A" virava 0,0 s e toda gravação era recusada.
    # Aí conta o som de verdade: PCM mono 8 kHz de 16 bits = 16000 bytes por segundo
    r = midia.rodar([midia.FFMPEG, "-v", "error", "-nostdin", "-i", str(caminho), "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                    timeout=120)
    return round(len(r.stdout) / 16000, 2)


def criar_perfil(nome: str, arquivo_tmp: Path, consentimento: bool, inicio: float = 0.0) -> dict:
    """Cria o perfil: confere o consentimento, converte a gravação para WAV mono 24 kHz (até 30 s), sem silêncio nas
    pontas e com volume igualado. A transcrição da referência (para os modelos que precisam) roda em seguida."""
    try:
        if consentimento is not True:
            raise ErroVoz(f"Para criar uma voz, marque: \"{CONSENTIMENTO}\". Clonar a voz de alguém sem "
                          "autorização é proibido (e pode ser crime).", 403)
        nome = re.sub(r"\s+", " ", str(nome or "")).strip()[:60]
        if not nome:
            raise ErroVoz("Dê um nome para a voz (ex.: \"Minha voz\").")
        try:
            dur_total = duracao(arquivo_tmp)
        except RuntimeError:
            raise ErroVoz("Não consegui ler esse arquivo de áudio. Envie um WAV, M4A ou MP3.") from None
        if dur_total < REF_MIN:
            raise ErroVoz(f"A gravação precisa ter pelo menos {REF_MIN:.0f} s de fala (ideal: 10 a 30 s). "
                          f"Essa tem {dur_total:.1f} s.")
        pid = uuid.uuid4().hex[:12]
        destino = _perfis() / pid
        destino.mkdir(parents=True, exist_ok=True)
        ref = destino / "referencia.wav"
        ini = max(0.0, min(float(inicio or 0.0), max(0.0, dur_total - REF_MIN)))
        # duas passadas: silenceremove + loudnorm no mesmo filtro trava o FFmpeg 6.1 em áudio sem silêncio no fim
        limpo = destino / "limpo.wav"
        try:
            midia.rodar([midia.FFMPEG, "-v", "error", "-nostdin", "-y", "-ss", f"{ini:.2f}", "-t", f"{REF_MAX:.2f}",
                         "-i", str(arquivo_tmp), "-vn", "-ac", "1", "-af",
                         "highpass=f=70,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.15:"
                         "stop_periods=-1:stop_duration=0.7:stop_threshold=-45dB", "-ar", "24000", str(limpo)],
                        timeout=180)
            midia.rodar([midia.FFMPEG, "-v", "error", "-nostdin", "-y", "-i", str(limpo), "-af",
                         "loudnorm=I=-18:TP=-2:LRA=11", "-ar", "24000", str(ref)], timeout=180)
        except RuntimeError:
            shutil.rmtree(destino, ignore_errors=True)
            raise ErroVoz("Não consegui converter a gravação. Confira se o arquivo tem som.") from None
        limpo.unlink(missing_ok=True)
        dur = duracao(ref)
        if dur < REF_MIN:
            shutil.rmtree(destino, ignore_errors=True)
            raise ErroVoz(f"Sobrou pouca fala depois de tirar o silêncio ({dur:.1f} s). Grave de novo falando "
                          "normalmente por 10 a 30 s.")
        p = {"id": pid, "nome": nome, "criado": time.time(), "duracao": round(dur, 1), "ref_texto": "",
             "transcrevendo": True,
             "consentimento": {"texto": CONSENTIMENTO, "marcado": True, "em": time.strftime("%Y-%m-%d %H:%M:%S")}}
        _gravar_perfil(p)
        _anotar({"acao": "perfil_criado", "perfil": pid, "nome": nome, "consentimento": CONSENTIMENTO})
    finally:
        try:
            Path(arquivo_tmp).unlink(missing_ok=True)
        except OSError:
            pass
    threading.Thread(target=_transcrever_ref, args=(pid,), daemon=True, name=f"voz-ref-{pid}").start()
    return _publico(p)


def _transcrever_ref(pid: str) -> None:
    texto = ""
    try:
        from . import transcrever
        cfg = config.carregar()
        res = transcrever.transcrever(str(_perfis() / pid / "referencia.wav"), cfg)
        texto = " ".join(s.get("texto", "").strip() for s in res.get("segmentos") or []).strip()
    except Exception:  # noqa: BLE001  sem Whisper: a pessoa digita o texto na tela
        texto = ""
    with _trava:
        try:
            p = _ler_perfil(pid)
        except ErroVoz:
            return
        if not p.get("ref_texto"):
            p["ref_texto"] = texto
        p["transcrevendo"] = False
        _gravar_perfil(p)


def editar_perfil(pid: str, d: dict) -> dict:
    with _trava:
        p = _ler_perfil(pid)
        if "nome" in d:
            nome = re.sub(r"\s+", " ", str(d["nome"] or "")).strip()[:60]
            if not nome:
                raise ErroVoz("O nome da voz não pode ficar vazio.")
            p["nome"] = nome
        if "ref_texto" in d:
            p["ref_texto"] = str(d["ref_texto"] or "").strip()[:2000]
            p["transcrevendo"] = False
        if "elevenlabs_voice_id" in d:      # voz criada no site da ElevenLabs e escolhida na lista da conta
            vid = str(d["elevenlabs_voice_id"] or "").strip()
            if vid and not re.fullmatch(r"[A-Za-z0-9]{6,64}", vid):
                raise ErroVoz("Voz da ElevenLabs inválida.")
            p["elevenlabs_voice_id"] = vid or None
        _gravar_perfil(p)
    return _publico(p)


def apagar_perfil(pid: str) -> dict:
    p = _ler_perfil(pid)
    with _trava:
        if any(t["estado"] in ("na_fila", "gerando") and t["perfil"] == pid for t in _tarefas.values()):
            raise ErroVoz("Essa voz está sendo usada numa geração agora. Espere terminar ou cancele.", 409)
    aviso = None
    if p.get("elevenlabs_voice_id"):
        try:
            from . import voz_elevenlabs as el
            if el.estado()["tem_chave"]:
                el.apagar_voz_com_chave(p["elevenlabs_voice_id"])
            else:
                aviso = "A cópia da voz na ElevenLabs continua lá: apague no site (Vozes › Minhas vozes)."
        except Exception:  # noqa: BLE001
            aviso = "Não consegui apagar a cópia da voz na ElevenLabs: apague no site (Vozes › Minhas vozes)."
    if p.get("voicestudio_voice_id"):
        try:
            from . import voz_voicestudio as vs
            if not vs.apagar_voz(p["voicestudio_voice_id"]) and not vs._cfg().get("gerenciado"):
                aviso = (aviso + " " if aviso else "") + "Se o VoiceStudio estava fechado, apague a voz lá também."
        except Exception:  # noqa: BLE001
            aviso = (aviso + " " if aviso else "") + "Se o VoiceStudio estava fechado, apague a voz lá também."
    shutil.rmtree(_perfis() / pid, ignore_errors=True)
    _anotar({"acao": "perfil_apagado", "perfil": pid, "nome": p.get("nome")})
    return {"ok": True, "aviso": aviso}


def referencia(pid: str) -> Path:
    _ler_perfil(pid)
    arq = _perfis() / pid / "referencia.wav"
    if not arq.exists():
        raise ErroVoz("A gravação dessa voz sumiu. Crie o perfil de novo.", 404)
    return arq


def clonar_na_elevenlabs(pid: str) -> dict:
    """Manda a gravação de referência para a ElevenLabs (clonagem instantânea) e guarda o voice_id no perfil."""
    from . import voz_elevenlabs as el
    p = _ler_perfil(pid)
    if not (p.get("consentimento") or {}).get("marcado"):
        raise ErroVoz("Esse perfil não tem o consentimento marcado.", 403)
    est = el.estado()
    nome = f"{p['nome']} (Destaq)"
    if est["tem_chave"]:
        vid, via = el.clonar_com_chave(nome, referencia(pid)), "chave"
    elif est["logado"]:
        vid, via = el.clonar_com_login(nome, referencia(pid)), "login"
    else:
        raise ErroVoz("Entre com a ElevenLabs ou adicione sua chave de API primeiro.")
    with _trava:
        p = _ler_perfil(pid)
        p["elevenlabs_voice_id"] = vid
        _gravar_perfil(p)
    _anotar({"acao": "voz_criada_elevenlabs", "perfil": pid, "nome": p["nome"], "via": via})
    return {**_publico(p), "via": via}


# ---------------------------------------------------------------- texto
def _limpar_texto(texto: str) -> str:
    t = unicodedata.normalize("NFC", str(texto or ""))
    t = re.sub(r"[​-‏  ﻿]", "", t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    return t


def partes(texto: str, maximo: int = 240, juntar: bool = True) -> list[str]:
    """Divide em blocos de até `maximo` letras (os modelos locais desandam em textos longos): junta frases inteiras
    até o limite (cada bloco custa a "partida" do modelo, então poucos blocos é mais rápido); frase longa demais quebra
    na vírgula, nunca no meio da palavra."""
    texto = _limpar_texto(texto)
    frases = [f.strip() for f in re.split(r"(?<=[.!?…])\s+|\n+", texto) if f.strip()]
    saida: list[str] = []
    for f in frases:
        while len(f) > maximo:
            corte = max(f.rfind(", ", 0, maximo), f.rfind("; ", 0, maximo))
            if corte < maximo // 3:
                corte = f.rfind(" ", 0, maximo)
            if corte <= 0:
                corte = maximo
            saida.append(f[:corte + 1].strip())
            f = f[corte + 1:].strip()
        if f:
            # cabe no mesmo bloco: junta (fala mais natural e mais rápido). Frase por frase (VoxCPM2: com o texto
            # todo de uma vez ele pula palavras) só junta pedacinho muito curto ("Fala rapaziada!")
            if saida and len(saida[-1]) + 1 + len(f) <= maximo and (juntar or len(saida[-1]) < 25):
                saida[-1] = f"{saida[-1]} {f}"
            else:
                saida.append(f)
    return saida


# ---------------------------------------------------------------- destino e registro
def _pasta_saida(destino: str) -> tuple[Path, str | None]:
    """("downloads" | "lote:<id>") -> (pasta, lote)."""
    if destino and destino.startswith("lote:"):
        lote = destino[5:]
        if not re.fullmatch(r"[\w\-]+", lote) or not (config.LOTES / lote / "lote.json").exists():
            raise ErroVoz("Lote não encontrado.", 404)
        return config.LOTES / lote / "voz_ia", lote
    cfg = config.carregar()
    base = Path(cfg.get("pasta_downloads") or (config.DADOS / "downloads"))
    return base / "Voz clonada", None


def _anotar(item: dict) -> None:
    item = {"em": time.strftime("%Y-%m-%d %H:%M:%S"), **item}
    try:
        pasta().mkdir(parents=True, exist_ok=True)
        with open(_registro(), "a", encoding="utf-8") as f:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    except OSError:
        pass


def registro(limite: int = 200) -> list[dict]:
    try:
        linhas = _registro().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    saida = []
    for ln in reversed(linhas):
        try:
            saida.append(json.loads(ln))
        except ValueError:
            continue
        if len(saida) >= limite:
            break
    return saida


def arquivos_gerados() -> set[str]:
    return {os.path.normcase(str(Path(r["arquivo"]))) for r in registro(100000)
            if r.get("acao") == "gerado" and r.get("arquivo")}


def marcar_lote(lote: str, arquivo: str | None = None) -> None:
    """O lote usa voz clonada: a descrição sugerida ganha o aviso de IA."""
    if not re.fullmatch(r"[\w\-]+", lote or "") or not (config.LOTES / lote).is_dir():
        return
    arq = config.LOTES / lote / "voz_ia.json"
    try:
        d = json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {"arquivos": []}
    if arquivo and arquivo not in d["arquivos"]:
        d["arquivos"].append(arquivo)
    d["em"] = time.time()
    config.gravar_atomico(arq, json.dumps(d, ensure_ascii=False, indent=1))


def lote_usa_voz_ia(lote: str) -> bool:
    if not re.fullmatch(r"[\w\-]+", lote or ""):
        return False
    if (config.LOTES / lote / "voz_ia.json").exists():
        return True
    try:                                     # narração do lote (narracao.py) feita com a voz clonada?
        from . import narracao
        est = narracao.ler_estado(lote) or {}
        arq = est.get("arquivo")
        return bool(arq) and os.path.normcase(str(Path(arq))) in arquivos_gerados()
    except Exception:  # noqa: BLE001
        return False


def descricao_com_aviso(descricao: str, lote: str) -> str:
    """Põe o aviso de IA no fim da descrição sugerida (uma vez só) quando o lote usa voz clonada."""
    descricao = descricao or ""
    if AVISO_DESCRICAO in descricao or "gerado/alterado por IA" in descricao or not lote_usa_voz_ia(lote):
        return descricao
    return f"{descricao.rstrip()}\n\n{AVISO_DESCRICAO}".strip()


def usar_como_narracao(arquivo: str, lote: str | None = None) -> dict:
    """"Usar voz clonada como narração": confere o arquivo pelo módulo da narração (se existir) e marca o lote."""
    p = Path(arquivo or "")
    if os.path.normcase(str(p)) not in arquivos_gerados() or not p.is_file():
        raise ErroVoz("Esse arquivo não é uma fala gerada pelo app.", 404)
    try:
        from . import narracao
        if hasattr(narracao, "validar_arquivo"):
            narracao.validar_arquivo(str(p))
        tem_narracao = True
    except ImportError:
        tem_narracao = False
    except ValueError as e:
        raise ErroVoz(str(e)) from None
    if lote:
        marcar_lote(lote, str(p))
    return {"ok": True, "caminho": str(p), "narracao_disponivel": tem_narracao,
            "como": "No Estúdio, escolha \"Edição completa\", depois \"Narração por cima\", e use este arquivo como "
                    "narração. O aviso de IA entra sozinho na descrição."}


# ---------------------------------------------------------------- gerar (fila, um por vez)
def _publico_tarefa(t: dict) -> dict:
    return {k: v for k, v in t.items() if not k.startswith("_")}


def tarefas() -> list[dict]:
    """As falas geradas, com as de antes de o app fechar (1.8.1: a lista esvaziava e a pessoa achava que a fala tinha sumido). A que já foi
    apagada (na Biblioteca ou na pasta) sai da lista."""
    with _trava:
        vivas = [t for t in _tarefas.values() if not (t["estado"] == "pronto" and t.get("arquivo") and not Path(t["arquivo"]).is_file())]
        ja = {os.path.normcase(str(t["arquivo"])) for t in vivas if t.get("arquivo")}
        todas = vivas + [t for t in _falas_de_antes() if os.path.normcase(t["arquivo"]) not in ja]
        return [_publico_tarefa(t) for t in sorted(todas, key=lambda t: -t["criado"])][:30]


def _falas_de_antes() -> list[dict]:
    """As últimas falas do registro que ainda estão no PC, no formato da lista."""
    out, vistos = [], set()
    for r in registro(200):
        arq = r.get("arquivo")
        if r.get("acao") != "gerado" or not isinstance(arq, str) or os.path.normcase(arq) in vistos:
            continue
        vistos.add(os.path.normcase(arq))
        try:
            criado = Path(arq).stat().st_mtime
        except OSError:
            continue
        lic = {"texto": r["licenca"], "comercial": None, "aviso": r.get("aviso_licenca")} if r.get("licenca") else None
        out.append({"id": f"antes-{hashlib.sha1(os.path.normcase(arq).encode('utf-8')).hexdigest()[:16]}", "estado": "pronto", "criado": criado,
                    "perfil": r.get("perfil") or "", "perfil_nome": r.get("nome") or "Voz", "provedor": r.get("provedor") or "local",
                    "motor": r.get("motor") or "", "via": r.get("via"), "texto": r.get("texto") or "", "velocidade": 1.0,
                    "formato": "wav" if arq.lower().endswith(".wav") else "m4a", "lote": r.get("lote"), "progresso": 1.0, "mensagem": "Pronto",
                    "arquivo": arq, "url": f"/api/voz/arquivo?{_q(arq)}", "duracao": r.get("duracao"), "erro": None, "conferencia": None,
                    "semente": 7, "licenca": lic})
        if len(out) >= 30:
            break
    return out


def excluir_tarefa(tid: str) -> dict:
    """"Excluir" na fala gerada (1.8.1): apaga o arquivo pela regra da Biblioteca (lote que ainda vai usar impede) e tira da lista."""
    antes = next((t for t in _falas_de_antes() if t["id"] == tid), None) if tid.startswith("antes-") else None
    with _trava:
        t = antes or _tarefas.get(tid)
        if not t:
            raise ErroVoz("Essa fala não está mais na lista.", 404)
        if t["estado"] in ("na_fila", "gerando"):
            raise ErroVoz("Essa fala ainda está sendo gerada. Cancele antes de excluir.", 409)
        arq = t.get("arquivo") if t["estado"] == "pronto" else None
    if arq and Path(arq).is_file():
        from . import acervo
        try:
            acervo.apagar(f"fala:{acervo._id_fala(arq)}")
        except acervo.NaoPode as e:
            raise ErroVoz(str(e), 409) from None
        except KeyError:
            raise ErroVoz("Não achei essa fala no registro do app. Apague pela pasta.", 404) from None
        except OSError as e:
            raise ErroVoz(f"O Windows não deixou apagar o arquivo ({e.strerror or e}).", 409) from None
    with _trava:
        _tarefas.pop(tid, None)
    return {"ok": True}


def estimativa(provedor: str, motor: str, texto: str) -> dict:
    n = len(_limitar_texto(texto))
    fala_s = n / 14.0                                    # ~14 caracteres por segundo de fala em PT-BR
    rtf = preferencias()["rtf"].get(motor) or {"chatterbox": 4.0, "voxcpm2": 6.0}.get(motor, 5.0)
    est = {"caracteres": n, "fala_s": round(fala_s, 1)}
    if provedor == "local":
        est["tempo_s"] = round(fala_s * rtf + MOTORES.get(motor, {}).get("carregar_s", 40) + 20)
    elif provedor == "voicestudio":
        from . import voz_voicestudio as vs
        lic = vs.licenca(motor or vs.estado()["motor"])
        est["licenca"] = lic["texto"]
        est["comercial"] = lic["comercial"]
    else:
        from . import voz_elevenlabs as el
        est.update(el.estimar(texto))
    return est


def _limitar_texto(texto: str) -> str:
    return _limpar_texto(texto)[:LIMITE_TEXTO]


def gerar(d: dict) -> dict:
    texto = _limpar_texto(d.get("texto"))
    if not texto:
        raise ErroVoz("Escreva o texto que a voz vai falar.")
    if len(texto) > LIMITE_TEXTO:
        raise ErroVoz(f"Texto grande demais ({len(texto)} caracteres). O máximo por vez é {LIMITE_TEXTO}: divida em "
                      "partes.")
    p = _ler_perfil(str(d.get("perfil") or ""))
    if not (p.get("consentimento") or {}).get("marcado"):
        raise ErroVoz("Esse perfil não tem o consentimento marcado.", 403)
    provedor = d.get("provedor") if d.get("provedor") in ("local", "elevenlabs", "voicestudio") else preferencias()["provedor"]
    motor = d.get("motor") if d.get("motor") in MOTORES else preferencias()["motor"]
    formato = d.get("formato") if d.get("formato") in ("wav", "m4a") else preferencias()["formato"]
    vel = _vel(d.get("velocidade", 1.0))
    saida, lote = _pasta_saida(str(d.get("destino") or "downloads"))
    if provedor == "local":
        if not motor_pronto(motor):
            raise ErroVoz(f"O modelo {MOTORES[motor]['nome']} ainda não está instalado. Instale na seção "
                          "\"Modelo de voz\".", 409)
        ram, livre = MOTORES[motor].get("ram_gb"), _ram_livre_gb()
        if ram and livre is not None and livre < ram - 1.5:     # sem isso o Windows mata o modelo no meio da fala
            livre_txt = str(round(livre, 1)).replace(".", ",")
            raise ErroVoz(f"Falta memória para o {MOTORES[motor]['nome']}: ele precisa de uns {ram} GB livres e agora há "
                          f"{livre_txt} GB. Feche o render e outros programas pesados, ou use o Chatterbox.", 507)
        if MOTORES[motor]["precisa_texto_ref"] and not p.get("ref_texto") and p.get("transcrevendo"):
            raise ErroVoz("Ainda estou transcrevendo a gravação dessa voz. Espere uns segundos.", 409)
    elif provedor == "voicestudio":
        from . import voz_voicestudio as vs
        est_vs = vs.estado()
        if not est_vs["configurado"]:
            raise ErroVoz("Conecte o VoiceStudio primeiro (seção \"Onde gerar\").")
        motor_vs = str(d.get("motor_vs") or est_vs["motor"] or "eleven_multilingual_v2")[:80]
        lic = vs.licenca(motor_vs)
        if lic["comercial"] is not True and not d.get("ciente_licenca"):
            raise ErroVoz(("Esse modelo do VoiceStudio é só para uso NÃO comercial" if lic["comercial"] is False else
                           "Não sei a licença desse modelo do VoiceStudio") +
                          f" ({lic['texto']}): não use em vídeo monetizado. Confirme para continuar.", 428)
    else:
        from . import voz_elevenlabs as el
        est = el.estado()
        if not (est["tem_chave"] or est["logado"]):
            raise ErroVoz("Entre com a ElevenLabs ou adicione sua chave de API primeiro.")
        if not p.get("elevenlabs_voice_id"):
            raise ErroVoz("Essa voz ainda não foi criada na ElevenLabs. Clique em \"Criar na ElevenLabs\" no perfil.",
                          409)
        conta = el.estimar(texto)
        if conta["confirmar"] and not d.get("confirmado"):
            raise ErroVoz(f"Esse texto gasta ~{conta['creditos']} créditos da ElevenLabs. Confirme para continuar.",
                          402)
    tid = uuid.uuid4().hex[:10]
    t = {"id": tid, "estado": "na_fila", "criado": time.time(), "perfil": p["id"], "perfil_nome": p["nome"],
         "provedor": provedor, "texto": texto,
         "motor": motor if provedor == "local" else motor_vs if provedor == "voicestudio" else "elevenlabs",
         "licenca": (None if provedor != "voicestudio" else
                     {"texto": lic["texto"], "comercial": lic["comercial"],
                      "aviso": None if lic["comercial"] is True else
                      "Modelo sem licença comercial: não use esta fala em vídeo monetizado."}),
         "velocidade": vel, "formato": formato, "lote": lote, "progresso": 0.0, "mensagem": "Na fila",
         "arquivo": None, "url": None, "duracao": None, "erro": None, "via": None, "conferencia": None,
         "semente": max(1, min(int(d.get("semente") or 7), 10 ** 6)) if str(d.get("semente") or "7").isdigit() else 7,
         "_saida": str(saida), "_cancelar": False}
    global _trabalhador
    with _trava:
        _tarefas[tid] = t
        _fila.append(tid)
        if not _trabalhador or not _trabalhador.is_alive():
            _trabalhador = threading.Thread(target=_trabalhar, daemon=True, name="voz-gerar")
            _trabalhador.start()
    salvar_preferencias({"provedor": provedor, "motor": motor, "formato": formato, "velocidade": vel})
    if provedor == "voicestudio":
        vs.escolher_motor(motor_vs)
    return _publico_tarefa(t)


def cancelar(tid: str) -> dict:
    with _trava:
        t = _tarefas.get(tid)
        if not t:
            raise ErroVoz("Geração não encontrada.", 404)
        if t["estado"] == "na_fila":
            _fila.remove(tid)
            t.update(estado="cancelado", mensagem="Cancelado")
        elif t["estado"] == "gerando":
            t["_cancelar"] = True
            pr = _proc.get(tid)
            if pr:
                try:
                    pr.kill()
                except OSError:
                    pass
    return _publico_tarefa(t)


def _trabalhar() -> None:
    while True:
        with _trava:
            if not _fila:
                return
            tid = _fila.pop(0)
            t = _tarefas[tid]
            t.update(estado="gerando", mensagem="Começando", progresso=0.02)
        try:
            _gerar_uma(t)
        except Exception as e:  # noqa: BLE001
            from . import voz_elevenlabs as el
            with _trava:
                if t["_cancelar"]:
                    t.update(estado="cancelado", mensagem="Cancelado", erro=None)
                else:
                    t.update(estado="erro", mensagem="Falhou", erro=el._sem_segredos(str(e))[:600])


def _gerar_uma(t: dict) -> None:
    from . import voz_elevenlabs as el
    p = _ler_perfil(t["perfil"])
    saida = Path(t["_saida"])
    saida.mkdir(parents=True, exist_ok=True)
    trab = Path(tempfile.mkdtemp(prefix="voz_", dir=str(_tmp())))
    try:
        if t["provedor"] == "local":
            pedacos = _gerar_local(t, p, trab)
            bruto = _juntar(pedacos, trab / "junto.wav")
        elif t["provedor"] == "voicestudio":
            from . import voz_voicestudio as vs
            vid = p.get("voicestudio_voice_id")
            if not vid:                            # 1ª vez: cria a voz no VoiceStudio (fica no mesmo PC)
                t.update(mensagem="Criando a voz no VoiceStudio", progresso=0.1)
                vid = vs.clonar(f"{p['nome']} (Destaq)", referencia(p["id"]))
                with _trava:
                    pp = _ler_perfil(p["id"])
                    pp["voicestudio_voice_id"] = vid
                    _gravar_perfil(pp)
            t.update(mensagem="Gerando no VoiceStudio", progresso=0.3)
            try:
                mp3 = vs.falar(vid, t["texto"], t["motor"], t["velocidade"], t.get("semente") or 7)
            except vs.ErroVS as e:
                if e.status != 404:
                    raise
                vid = vs.clonar(f"{p['nome']} (Destaq)", referencia(p["id"]))   # voz apagada lá: refaz
                with _trava:
                    pp = _ler_perfil(p["id"])
                    pp["voicestudio_voice_id"] = vid
                    _gravar_perfil(pp)
                mp3 = vs.falar(vid, t["texto"], t["motor"], t["velocidade"], t.get("semente") or 7)
            bruto = trab / "voicestudio.mp3"
            bruto.write_bytes(mp3)
        else:
            est = el.estado()
            t["mensagem"] = "Gerando na ElevenLabs"
            t["progresso"] = 0.2
            if est["tem_chave"]:
                mp3, t["via"] = el.falar_com_chave(p["elevenlabs_voice_id"], t["texto"], t["velocidade"]), "chave"
            else:
                mp3, t["via"] = el.falar_com_login(p["elevenlabs_voice_id"], t["texto"],
                                                   cancelado=lambda: t["_cancelar"]), "login"
            bruto = trab / "eleven.mp3"
            bruto.write_bytes(mp3)
        if t["_cancelar"]:
            raise ErroVoz("Cancelado.")
        t.update(mensagem="Ajustando o volume", progresso=0.95)
        nome = f"voz_{_slug(p['nome'])}_{time.strftime('%Y%m%d-%H%M%S')}.{t['formato']}"
        final = saida / nome
        # velocidade: na ElevenLabs e no VoiceStudio já vem aplicada; nos locais, atempo (muda o ritmo sem mudar o tom)
        filtros = []
        if t["provedor"] == "local" and abs(t["velocidade"] - 1.0) > 0.01:
            filtros.append(f"atempo={t['velocidade']:.3f}")
        filtros.append("loudnorm=I=-16:TP=-1.5:LRA=11")
        cod = ["-c:a", "aac", "-b:a", "192k"] if t["formato"] == "m4a" else ["-c:a", "pcm_s16le"]
        midia.rodar([midia.FFMPEG, "-v", "error", "-nostdin", "-y", "-i", str(bruto), "-af", ",".join(filtros), "-ar", "48000",
                     "-ac", "1", *cod, str(final)], timeout=600)
        dur = duracao(final)
        t.update(mensagem="Conferindo se a voz falou o texto certo", progresso=0.97)
        conf = conferir_fala(t["texto"], final)
        _anotar({"acao": "gerado", "perfil": p["id"], "nome": p["nome"], "provedor": t["provedor"],
                 "motor": t["motor"], "via": t.get("via"), "texto": t["texto"], "caracteres": len(t["texto"]),
                 "arquivo": str(final), "lote": t["lote"], "duracao": round(dur, 1),
                 "erro_texto": conf["wer"] if conf else None,
                 "licenca": (t.get("licenca") or {}).get("texto"),
                 "aviso_licenca": (t.get("licenca") or {}).get("aviso")})
        if t["lote"]:
            marcar_lote(t["lote"], str(final))
        with _trava:
            t.update(estado="pronto", progresso=1.0, mensagem="Pronto", arquivo=str(final), duracao=round(dur, 1),
                     url=f"/api/voz/arquivo?{_q(str(final))}", conferencia=conf)
    finally:
        shutil.rmtree(trab, ignore_errors=True)


# ---------------------------------------------------------------- conferência da fala (Whisper)
LIMITE_ERRO = 0.12          # acima disso (e com 2+ palavras diferentes) a tela avisa: "ouvir antes de usar"


def _palavras_norm(texto: str) -> list[str]:
    """Palavras comparáveis: sem acento nem pontuação, "R$ 340,00"/"trezentos e quarenta" → "340", "km" → quilometros."""
    from . import numeros
    t = unicodedata.normalize("NFKD", str(texto or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"r\$", " ", t)                                    # "R$ 340" e "340 reais" contam igual
    t = re.sub(r"(\d)[.,](\d{3})\b", r"\1\2", t)                 # 1.008 → 1008
    t = re.sub(r"(\d+),00\b", r"\1", t)                          # 340,00 → 340
    t = re.sub(r"(\d+)\s*km\b", r"\1 quilometros", t)
    t = re.sub(r"\bkm\b", "quilometros", t)
    toks = [w for w in re.findall(r"[a-z0-9]+", t) if w not in ("reais", "real")]
    saida, i = [], 0
    for n in numeros.numeros_no_texto(toks, dinheiro=False):
        saida += toks[i:n.i0]
        v = n.valor
        saida.append(str(int(v)) if v == int(v) else f"{v:.2f}")
        i = n.i1 + 1
    return saida + toks[i:]


def comparar_fala(texto: str, ouvido: str) -> dict:
    """{wer, faltou, sobrou, aviso}: o que o Whisper ouviu comparado com o texto pedido."""
    import difflib
    a, b = _palavras_norm(texto), _palavras_norm(ouvido)
    faltou, sobrou, erros = [], [], 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        erros += max(i2 - i1, j2 - j1)
        if i2 > i1:
            faltou.append(" ".join(a[i1:i2]))
        if j2 > j1:
            sobrou.append(" ".join(b[j1:j2]))
    wer = round(erros / max(1, len(a)), 3)
    return {"wer": wer, "faltou": faltou[:6], "sobrou": sobrou[:6], "ouvido": ouvido.strip()[:2000],
            "aviso": wer > LIMITE_ERRO and erros >= 2}


def _transcrever_saida(arquivo: Path) -> str:
    """O Whisper do app ouvindo a fala gerada (o mesmo modelo da transcrição dos vídeos)."""
    from . import transcrever
    cfg = config.carregar()
    modelo = transcrever._carregar_modelo(cfg.get("whisper_modelo", "large-v3-turbo"), int(cfg.get("whisper_threads") or 0))
    segs, _ = modelo.transcribe(midia.audio_16k(str(arquivo)), language="pt", beam_size=1, vad_filter=False,
                                condition_on_previous_text=False)
    return " ".join(sg.text.strip() for sg in segs)


def conferir_fala(texto: str, arquivo: Path) -> dict | None:
    """None quando não dá para conferir (Whisper não instalado, erro): a fala sai do mesmo jeito."""
    try:
        return comparar_fala(texto, _transcrever_saida(arquivo))
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------- exemplos ("Ouvir exemplo")
# Nada de áudio no repositório (é público): o exemplo é gerado no PC da pessoa, DEPOIS de instalar o modelo, com a voz
# padrão do próprio modelo (sem gravação de referência: não clona ninguém), e guardado em dados/voz/exemplos.
TEXTO_EXEMPLO = "Fala, pessoal! Este é um exemplo da voz gerada no seu computador, de graça e sem internet."
_exemplos: dict = {}                   # motor -> "gerando" | "erro: ..." (só na memória)


def exemplo(motor: str) -> Path | None:
    if motor not in MOTORES:
        return None
    arq = pasta() / "exemplos" / f"{motor}.mp3"
    return arq if arq.exists() else None


def estado_exemplo(motor: str) -> str | None:
    return _exemplos.get(motor)


def gerar_exemplo(motor: str) -> dict:
    if motor not in MOTORES:
        raise ErroVoz("Modelo de voz desconhecido.", 404)
    if not motor_pronto(motor):
        raise ErroVoz("O exemplo fica disponível depois de instalar o modelo.", 409)
    with _trava:
        if _exemplos.get(motor) == "gerando":
            return {"estado": "gerando"}
        _exemplos[motor] = "gerando"
    threading.Thread(target=_fazer_exemplo, args=(motor,), daemon=True, name=f"voz-exemplo-{motor}").start()
    return {"estado": "gerando"}


def _fazer_exemplo(motor: str) -> None:
    trab = Path(tempfile.mkdtemp(prefix="exemplo_", dir=str(_tmp())))
    try:
        pedido = trab / "pedido.json"
        pedido.write_text(json.dumps({"motor": motor, "acao": "exemplo", "repo": MOTORES[motor]["repo"],
                                      "partes": [TEXTO_EXEMPLO], "saida": str(trab), "semente": 3,
                                      "threads": _threads()}, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([str(_python_motor(motor)), str(MOTOR_SCRIPT), str(pedido)], capture_output=True,
                           env=_env_motor(motor), timeout=3600, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        wav = trab / "parte_000.wav"
        if r.returncode != 0 or not wav.exists():
            linhas = [ln for ln in r.stdout.decode("utf-8", "replace").splitlines() if ln.startswith("ERRO ")]
            raise RuntimeError(linhas[-1][5:] if linhas else "o modelo não gerou o exemplo")
        destino = pasta() / "exemplos" / f"{motor}.mp3"
        destino.parent.mkdir(parents=True, exist_ok=True)
        midia.rodar([midia.FFMPEG, "-v", "error", "-nostdin", "-y", "-i", str(wav), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                     "-ar", "44100", "-ac", "1", "-b:a", "96k", str(destino)], timeout=120)
        _exemplos.pop(motor, None)
    except Exception as e:  # noqa: BLE001
        _exemplos[motor] = f"erro: {str(e)[:300]}"
    finally:
        shutil.rmtree(trab, ignore_errors=True)


def _q(caminho: str) -> str:
    from urllib.parse import quote
    return "caminho=" + quote(caminho)


def _tmp() -> Path:
    d = pasta() / "tmp"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")[:30] or "voz"


def _ram_livre_gb() -> float | None:
    try:
        import psutil
        return psutil.virtual_memory().available / 1e9
    except Exception:  # noqa: BLE001
        return None


def _threads() -> int:
    """Núcleos para o modelo: os físicos; com o PC ocupado (render rodando), a metade. Mais threads que núcleos
    livres deixa o PyTorch MUITO mais lento (no teste, 4 threads disputando a CPU renderam menos que 1)."""
    try:
        import psutil
        n = psutil.cpu_count(logical=False) or os.cpu_count() or 2
        if psutil.cpu_percent(interval=0.3) > 50:
            n = max(1, n // 2)
        return int(n)
    except Exception:  # noqa: BLE001
        return 0                              # 0 = o PyTorch escolhe


def _gerar_local(t: dict, p: dict, trab: Path) -> list[Path]:
    motor = t["motor"]
    frases = partes(t["texto"], maximo=200 if MOTORES[motor].get("por_frase") else 240,
                    juntar=not MOTORES[motor].get("por_frase"))
    pedido = trab / "pedido.json"
    pedido.write_text(json.dumps({"motor": motor, "acao": "gerar", "repo": MOTORES[motor]["repo"],
                                  "referencia": str(referencia(p["id"])), "ref_texto": p.get("ref_texto") or "",
                                  "partes": frases, "saida": str(trab), "semente": int(t.get("semente") or 7),
                                  "threads": _threads()}, ensure_ascii=False),
                      encoding="utf-8")
    t.update(mensagem="Carregando o modelo de voz (leva ~1 min)", progresso=0.05)
    pr = subprocess.Popen([str(_python_motor(motor)), str(MOTOR_SCRIPT), str(pedido)],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=_env_motor(motor),
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    _proc[t["id"]] = pr
    err: list[bytes] = []
    threading.Thread(target=lambda: err.extend(pr.stderr.readlines()[-60:]), daemon=True).start()
    feitos, erro, t0, t_gen = [], None, time.time(), None
    for linha in pr.stdout:
        txt = linha.decode("utf-8", "replace").strip()
        if txt.startswith("PRONTO "):
            feitos.append(Path(txt.split(" ", 2)[1]))
            t_gen = t_gen or time.time()
        elif txt.startswith("PROG "):
            a, b = (int(x) for x in txt.split()[1:3])
            t.update(progresso=0.1 + 0.85 * a / max(1, b), mensagem=f"Falando a frase {min(a + 1, b)} de {b}"
                     if a < b else "Juntando as frases")
        elif txt.startswith("ERRO "):
            erro = txt[5:]
    pr.wait()
    _proc.pop(t["id"], None)
    if t["_cancelar"]:
        raise ErroVoz("Cancelado.")
    if pr.returncode != 0 or erro or len(feitos) != len(frases):
        if erro:
            raise ErroVoz(f"O modelo de voz falhou: {erro}"[:500])
        # morreu sem dizer nada (Windows/Linux fecharam o processo): quase sempre é falta de memória
        linhas = [ln for ln in b"".join(err).decode("utf-8", "replace").splitlines()
                  if ln.strip() and "it/s]" not in ln and "s/it]" not in ln and "%|" not in ln]
        ult = linhas[-1].strip() if linhas else ""
        if pr.returncode in (-9, 137, -6, 3221225477, 3221226505) or not ult or "Killed" in ult or "memory" in ult.lower():
            raise ErroVoz("O modelo de voz parou no meio, provavelmente por falta de memória (RAM). Feche o render e "
                          "outros programas pesados e tente de novo; se continuar, use o Chatterbox, que é mais leve.")
        raise ErroVoz(f"O modelo de voz falhou: {ult}"[:500])
    try:                                     # mede a velocidade deste PC para as próximas estimativas
        fala = sum(duracao(f) for f in feitos)
        if fala > 1:
            e = _ler_estado()
            e.setdefault("rtf", {})[motor] = round((time.time() - t0 - 30) / fala, 2)
            _gravar_estado(e)
    except Exception:  # noqa: BLE001
        pass
    return feitos


def _juntar(pedacos: list[Path], destino: Path) -> Path:
    """Junta as frases com 0,25 s de respiro entre elas."""
    if len(pedacos) == 1:
        return pedacos[0]
    lista = destino.with_suffix(".txt")
    silencio = destino.with_name("respiro.wav")
    midia.rodar([midia.FFMPEG, "-v", "error", "-nostdin", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "0.25",
                 str(silencio)], timeout=60)
    normais = []
    for i, p in enumerate(pedacos):
        n = destino.with_name(f"n_{i:03d}.wav")
        midia.rodar([midia.FFMPEG, "-v", "error", "-nostdin", "-y", "-i", str(p), "-ar", "24000", "-ac", "1", str(n)], timeout=120)
        normais.append(n)
    linhas = []
    for i, n in enumerate(normais):
        if i:
            linhas.append(f"file '{silencio.as_posix()}'")
        linhas.append(f"file '{n.as_posix()}'")
    lista.write_text("\n".join(linhas), encoding="utf-8")
    midia.rodar([midia.FFMPEG, "-v", "error", "-nostdin", "-y", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy",
                 str(destino)], timeout=300)
    return destino


def caminho_permitido(caminho: str) -> Path:
    """Só serve arquivos que o próprio app gerou (registro) e que ainda existem."""
    p = Path(caminho or "")
    if os.path.normcase(str(p)) not in arquivos_gerados() or not p.is_file():
        raise ErroVoz("Arquivo não encontrado.", 404)
    return p
