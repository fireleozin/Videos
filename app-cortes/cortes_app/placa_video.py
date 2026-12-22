"""1.6.2 (G1) Placa de vídeo para o detector de placas (DirectML) e o "Testar minha placa de vídeo".

- DirectML (onnxruntime-directml, MIT, grátis) roda o modelo ONNX do detector de placas na placa de vídeo do Windows:
  AMD, NVIDIA ou Intel (qualquer placa com DirectX 12). Só no Windows.
- Não entra no requirements.txt: é instalado SOB PEDIDO (com confirmação na tela) numa pasta à parte dentro do app
  (dados/componentes/onnxruntime_directml, no D:), com `--no-deps` (as dependências já estão no venv por causa do
  onnxruntime comum). Assim o atualizador (que roda o requirements.txt) nunca mistura os dois pacotes.
- Só é usado com "Usar a placa de vídeo" ligado (config "usar_placa_video", desligado por padrão). Antes do primeiro
  `import onnxruntime`, a pasta entra na frente do sys.path (`preparar_import`).
- Qualquer falha da placa (não abre, erro no meio, driver velho) volta sozinha para o processador, sem aviso na tela;
  fica só no log (`registrar_falha`) e no relatório.
- O teste roda num processo à parte (`python -m cortes_app.placa_video testar <saida.json>`), com um vídeo sintético
  gerado na hora pelo FFmpeg (nunca mídia de verdade): compara processador × placa no detector e na exportação
  (h264_amf / h264_nvenc / h264_qsv), confere se o resultado é igual e mede a velocidade do PC (para sugerir o modo
  PC leve pelo que foi MEDIDO, não só pela ficha do PC).
- 1.6.3: a exportação do teste é de 60 s com o MESMO filtro do render dos cortes (layout "cinema": fundo desfocado,
  imagem ampliada com lanczos, overlay) e as mesmas opções de saída; o encoder "auto" (midia.escolher_encoder) passa
  a seguir o resultado (`encoder_pelo_teste`): se o processador ganhou, exporta pelo processador. O teste respeita o
  modo PC leve (prioridade baixa, metade dos núcleos e espera a outra tarefa pesada terminar).

Próximo passo (fora desta versão): Whisper com Vulkan (whisper.cpp) na placa; ver docs/PLANO_1.4_A_1.6.md.
"""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import config

# versão fixada e conferida pelo sha256 do wheel do Windows (Python 3.12, o do instalar.bat). Trocar só testando.
VERSAO_DML = "1.20.1"
SHA256_DML = "4b9a9f8349d68eef947fc692b3572e7a6490cb95effb151ace1a6ffc15884940"     # cp312 win_amd64 (PyPI)
PACOTE = f"onnxruntime-directml=={VERSAO_DML}"
SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TOL_NOTA = 0.05          # diferença máxima de nota entre processador e placa na mesma placa achada
TOL_IOU = 0.7            # a caixa da placa tem de cair no mesmo lugar
SSIM_MIN = 0.93          # exportação pela placa: qualidade parecida com a do processador
SEGUNDOS_TESTE = 60.0    # 1.6.3: clipe de 60 s (8 s não mostrava a placa esquentando nem o custo do filtro real)
SEGUNDOS_SSIM = 10.0     # a qualidade é comparada nos primeiros 10 s (o SSIM de 60 s em 1080x1920 pesa demais)
TETO_TESTE = 1800.0      # o processo do teste é parado se passar disto (sem contar a espera do modo PC leve)
PARADO_S = 120.0         # um FFmpeg do teste sem avançar por 120 s é encerrado (driver travado)
MARCA_ESPERA = "[placa de vídeo] esperando a outra tarefa"      # linhas que o processo do teste manda para o servidor
MARCA_COMECOU = "[placa de vídeo] teste começou"
FPS_LENTO = 20.0         # exportação 1080p pelo processador abaixo disso: PC mais simples (sugere o PC leve)
DRIVER_VELHO_DIAS = 2 * 365
# 1.6.3: o processador só "ganha" do teste se a placa for mais de 10% mais lenta (uma diferença pequena é ruído:
# outro programa abrindo, a placa esquentando) e o resultado vale por TESTE_VALIDADE_DIAS ou até a placa ou o
# driver mudarem.
MARGEM_PROCESSADOR = 1.10
TESTE_VALIDADE_DIAS = 60


def pasta() -> Path:
    return config.DADOS / "componentes" / "onnxruntime_directml"


def _arq_teste() -> Path:
    return config.DADOS / "placa_video.json"


def instalado() -> str | None:
    """Versão do onnxruntime-directml instalado na pasta do app, ou None."""
    p = pasta()
    if not (p / "onnxruntime").is_dir():
        return None
    for d in p.glob("onnxruntime_directml-*.dist-info"):
        m = re.match(r"onnxruntime_directml-([\w.]+)\.dist-info", d.name)
        if m:
            return m.group(1)
    return "?"


ENV_SEGURO = "CORTES_RENDER_SEGURO"   # 1.6.3: o processo do render está no modo seguro (pipeline.renderizar)


def ligado(cfg: dict | None = None) -> bool:
    """Usar a placa no detector: Windows, componente instalado e a opção ligada (desligada por padrão).
    1.6.3: nunca no modo seguro (cfg["render_seguro"] ou o processo do render marcado com CORTES_RENDER_SEGURO):
    lá tudo roda no processador."""
    if os.name != "nt" and not os.environ.get("CORTES_TESTE_DML"):
        return False
    if os.environ.get(ENV_SEGURO) or (cfg or {}).get("render_seguro"):
        return False
    try:
        cfg = cfg if cfg is not None else config.carregar()
    except Exception:  # noqa: BLE001
        return False
    return bool(cfg.get("usar_placa_video")) and instalado() is not None


def preparar_import() -> bool:
    """Põe o DirectML na frente do sys.path ANTES do primeiro import do onnxruntime. True se o DirectML vai ser usado."""
    if not ligado():
        return False
    if "onnxruntime" in sys.modules:
        mod = sys.modules["onnxruntime"]
        return str(pasta()) in str(getattr(mod, "__file__", "") or "")
    p = str(pasta())
    if p not in sys.path:
        sys.path.insert(0, p)
    return True


def desfazer_import() -> None:
    """O DirectML não abriu (DLL faltando): tira da frente e esquece o módulo, para o onnxruntime comum abrir."""
    p = str(pasta())
    while p in sys.path:
        sys.path.remove(p)
    for nome in [n for n in sys.modules if n == "onnxruntime" or n.startswith("onnxruntime.")]:
        sys.modules.pop(nome, None)


# ---------------------------------------------------------------- falhas (volta ao processador em silêncio)
_falhas: list = []


def registrar_falha(onde: str, erro: Exception | str) -> None:
    msg = f"[placa de vídeo] {onde}: {type(erro).__name__ if isinstance(erro, Exception) else ''} {erro}".strip()
    print(msg + " (seguindo no processador)", flush=True)
    _falhas.append({"quando": time.time(), "onde": onde, "erro": str(erro)[:300]})
    del _falhas[:-20]


def falhas() -> list:
    return list(_falhas)


# ---------------------------------------------------------------- instalar (sob pedido)
_inst = {"rodando": False, "erro": None, "log": ""}


def _uv() -> list | None:
    raiz = config.BASE.parent
    for c in (raiz / "ferramentas" / "uv" / "uv.exe", raiz / "ferramentas" / "uv" / "uv"):
        if c.exists():
            return [str(c), "pip"]
    w = shutil.which("uv")
    return [w, "pip"] if w else None


def _arq_requisito() -> Path:
    """requirements com o hash (o pip/uv recusa um arquivo diferente do conferido)."""
    arq = config.DADOS / "componentes" / "directml_requisito.txt"
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(f"{PACOTE} --hash=sha256:{SHA256_DML}\n", encoding="utf-8")
    return arq


def comando_instalar() -> list:
    """uv pip install --target <pasta do app> --no-deps --require-hashes -r <requisito com hash> (cache do uv no D:)."""
    uv = _uv()
    alvo = ["install", "--target", str(pasta()), "--no-deps", "--require-hashes", "-r", str(_arq_requisito())]
    if uv:
        return uv + ["install", "--python", sys.executable] + alvo[1:]     # o --python vai DEPOIS do "install"
    return [sys.executable, "-m", "pip"] + alvo + ["--no-cache-dir", "--disable-pip-version-check"]


_trava_inst = threading.Lock()


def _marcar_instalando() -> None:
    with _trava_inst:
        if _inst["rodando"]:
            raise ValueError("O componente já está sendo instalado.")
        _inst.update(rodando=True, erro=None, log="")


def instalar(_ja_marcado: bool = False) -> dict:
    """Bloqueia até terminar. Só no Windows."""
    if os.name != "nt" and not os.environ.get("CORTES_TESTE_DML"):
        raise ValueError("A placa de vídeo pelo DirectML só funciona no Windows.")
    if not _ja_marcado:
        _marcar_instalando()
    try:
        pasta().parent.mkdir(parents=True, exist_ok=True)
        tmp = pasta().with_name(pasta().name + ".novo")
        shutil.rmtree(tmp, ignore_errors=True)
        cmd = comando_instalar()
        cmd[cmd.index(str(pasta()))] = str(tmp)
        env = dict(os.environ)
        env.setdefault("UV_CACHE_DIR", str(config.BASE.parent / "cache" / "uv"))
        env.setdefault("PIP_CACHE_DIR", str(config.BASE.parent / "cache" / "pip"))
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800,
                           creationflags=SEM_JANELA, env=env)
        _inst["log"] = ((r.stdout or "") + (r.stderr or ""))[-3000:]
        if r.returncode != 0 or not (tmp / "onnxruntime").is_dir():
            print(f"[placa de vídeo] instalação falhou: {_inst['log'][-800:]}", flush=True)
            shutil.rmtree(tmp, ignore_errors=True)
            raise ValueError("Não deu para instalar o componente da placa de vídeo. Tente de novo; se continuar, "
                             "mande o \"Copiar diagnóstico\" para quem cuida do app.")
        shutil.rmtree(pasta(), ignore_errors=True)
        os.replace(tmp, pasta())
        print(f"[placa de vídeo] componente instalado ({instalado()})", flush=True)
        return estado()
    except subprocess.TimeoutExpired as e:
        _inst["erro"] = "A instalação demorou demais. Tente de novo mais tarde."
        raise ValueError(_inst["erro"]) from e
    except Exception as e:  # noqa: BLE001
        _inst["erro"] = str(e) if isinstance(e, ValueError) else f"Não deu para instalar ({type(e).__name__})."
        raise ValueError(_inst["erro"]) from e
    finally:
        _inst["rodando"] = False


def instalar_em_segundo_plano() -> None:
    _marcar_instalando()                       # "instalando" já antes do fio começar (dois cliques não instalam 2x)

    def rodar():
        try:
            instalar(_ja_marcado=True)
        except Exception:  # noqa: BLE001  (o erro fica em _inst para a tela)
            pass
    threading.Thread(target=rodar, daemon=True, name="instalar-directml").start()


def testando() -> bool:
    return bool(_teste["rodando"])


def remover() -> None:
    shutil.rmtree(pasta(), ignore_errors=True)


# ---------------------------------------------------------------- informações do PC (sem dados pessoais)
def _ps(cmd: str, timeout: float = 10) -> str:
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True,
                           timeout=timeout, creationflags=SEM_JANELA)
        return (r.stdout or "").strip()
    except Exception:  # noqa: BLE001
        return ""


def placas_do_pc() -> list:
    """[{nome, driver, data_driver(AAAA-MM-DD), fabricante}] no Windows; [] fora."""
    if os.name != "nt":
        return []
    txt = _ps("Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,"
              "@{n='Data';e={if($_.DriverDate){$_.DriverDate.ToString('yyyy-MM-dd')}}} | ConvertTo-Json -Compress")
    try:
        d = json.loads(txt) if txt else []
    except ValueError:
        return []
    d = d if isinstance(d, list) else [d]
    out = []
    for x in d:
        nome = str(x.get("Name") or "").strip()
        if not nome or "basic display" in nome.lower() or "remote" in nome.lower():
            continue
        out.append({"nome": nome, "driver": str(x.get("DriverVersion") or ""), "data_driver": str(x.get("Data") or ""),
                    "fabricante": fabricante(nome)})
    return out


def fabricante(nome: str) -> str:
    n = nome.lower()
    if "nvidia" in n or "geforce" in n or "rtx" in n or "gtx" in n:
        return "NVIDIA"
    if "amd" in n or "radeon" in n:
        return "AMD"
    if "intel" in n:
        return "Intel"
    return ""


def driver_velho(data: str, agora: float | None = None) -> bool:
    try:
        t = time.mktime(time.strptime(data[:10], "%Y-%m-%d"))
    except (ValueError, TypeError):
        return False
    return ((agora or time.time()) - t) / 86400 > DRIVER_VELHO_DIAS


def hardware() -> dict:
    """Núcleos físicos, lógicos e memória (GB). psutil; sem nada pessoal."""
    out = {"nucleos": os.cpu_count() or 0, "nucleos_fisicos": 0, "ram_gb": 0.0,
           "processador": platform.processor() or platform.machine()}
    try:
        import psutil
        out["nucleos_fisicos"] = int(psutil.cpu_count(logical=False) or 0)
        out["ram_gb"] = round(psutil.virtual_memory().total / 1024 ** 3, 1)
    except Exception:  # noqa: BLE001
        pass
    if os.name == "nt":
        nome = _ps("(Get-CimInstance Win32_Processor | Select-Object -First 1).Name", 6)
        if nome:
            out["processador"] = nome
    return out


def pc_modesto(hw: dict) -> bool:
    """Pela ficha: até 4 núcleos físicos ou até 8 GB de memória."""
    f = int(hw.get("nucleos_fisicos") or hw.get("nucleos") or 0)
    ram = float(hw.get("ram_gb") or 0)
    return (0 < f <= 4) or (0 < ram <= 8.5)


# ---------------------------------------------------------------- o teste (processo à parte)
def _ffmpeg() -> str:
    from . import midia
    return midia.FFMPEG


def _rodar(cmd: list, segundos: float):
    """FFmpeg do teste pelo midia.rodar: vigia de travamento (PARADO_S sem avançar) e, no modo PC leve, metade dos
    núcleos (leve.args_ffmpeg). O teto cresce com a duração (PC fraco exportando 60 s em 1080x1920)."""
    from . import midia
    return midia.rodar(cmd, timeout=300.0 + 20.0 * segundos, parado=PARADO_S, duracao=segundos)


def gerar_clipe(saida: Path, segundos: float = SEGUNDOS_TESTE, largura: int = 1920, altura: int = 1080) -> Path:
    """Vídeo sintético (lavfi): cena em movimento com 3 "placas" (retângulos claros com letras) andando. Nunca mídia
    real, nunca vai para o git."""
    # 1.6.2.1: as placas andam por overlay (x com t). O drawbox com "t" na posição foi recusado pelo FFmpeg novo
    # ("Position, size or thickness out of range" ao configurar), que é o que o instalador baixa no Windows.
    # 1.6.3: a cena entra por -f lavfi -i (e não só no -filter_complex) para o modo PC leve limitar os núcleos.
    partes = []
    for i, (x, y) in enumerate(((200, 700), (900, 820), (1400, 600))):
        dx = 60 + 30 * i
        x, y = int(x * largura / 1920), int(y * altura / 1080)
        partes.append(f"color=c=0xF0F0F0:s=210x64:r=30:d={segundos},drawbox=x=0:y=0:w=210:h=64:color=0x202020@1:t=3[p{i}]")
        partes.append(f"[b{i}][p{i}]overlay=x='{x}+t*{dx}':y={y}:shortest=1[b{i + 1}]")
    partes[1] = partes[1].replace("[b0]", "[0:v]", 1)
    partes.append("[b3]format=yuv420p[v]")
    cmd = [_ffmpeg(), "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i",
           f"testsrc2=s={largura}x{altura}:r=30:d={segundos}", "-filter_complex", ";".join(partes), "-map", "[v]",
           "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16", str(saida)]
    _rodar(cmd, segundos)
    return saida


def _quadros(clipe: Path, n: int = 24) -> list:
    import cv2
    cap = cv2.VideoCapture(str(clipe))
    tot = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0) or 240
    passo = max(1, tot // n)
    out, i = [], 0
    while len(out) < n:
        ok, img = cap.read()
        if not ok:
            break
        if i % passo == 0:
            out.append(img)
        i += 1
    cap.release()
    return out


def comparar_deteccoes(a: list, b: list) -> dict:
    """Detecções por quadro (processador × placa). Igual = mesma quantidade de placas e cada uma no mesmo lugar
    (IoU ≥ 0,7) com nota parecida (≤ 0,05)."""
    from .placas_ia import _iou
    dif_max, diferentes = 0.0, 0
    for da, db in zip(a, b):
        if len(da) != len(db):
            diferentes += 1
            continue
        usadas = set()
        for ca in da:
            melhor = max(((j, _iou(ca, cb)) for j, cb in enumerate(db) if j not in usadas), key=lambda x: x[1],
                         default=(None, 0.0))
            if melhor[0] is None or melhor[1] < TOL_IOU:
                diferentes += 1
                break
            usadas.add(melhor[0])
            dif_max = max(dif_max, abs(ca[4] - db[melhor[0]][4]))
            if abs(ca[4] - db[melhor[0]][4]) > TOL_NOTA:
                diferentes += 1
                break
    return {"igual": diferentes == 0 and len(a) == len(b), "quadros_diferentes": diferentes,
            "dif_nota_max": round(dif_max, 4), "placas_cpu": sum(len(x) for x in a),
            "placas_gpu": sum(len(x) for x in b)}


def _testar_detector(quadros: list, com_gpu: bool) -> dict:
    from . import placas_ia
    v = placas_ia.instalado()
    if v is None:
        return {"pulado": "sem_detector"}
    arq = str(placas_ia._arq(v))
    import onnxruntime as ort
    out = {"variante": v, "onnxruntime": getattr(ort, "__version__", "?"),
           "provedores": list(ort.get_available_providers()), "n_quadros": len(quadros)}

    def medir(sess):
        placas_ia.detectar_quadro(quadros[0], sess)                # aquece
        t0 = time.perf_counter()
        dets = [placas_ia.detectar_quadro(q, sess) for q in quadros]
        return dets, (time.perf_counter() - t0) / max(len(quadros), 1) * 1000
    cpu = placas_ia._sessao(arq, novo=True, gpu=False)
    d_cpu, ms_cpu = medir(cpu)
    out["cpu_ms"] = round(ms_cpu, 1)
    if not com_gpu or "DmlExecutionProvider" not in out["provedores"]:
        out["gpu"] = "indisponivel"
        return out
    try:
        gpu = placas_ia._sessao(arq, novo=True, gpu=True)
        if "DmlExecutionProvider" not in gpu.get_providers():
            out["gpu"] = "nao_abriu"
            return out
        d_gpu, ms_gpu = medir(gpu)
    except Exception as e:  # noqa: BLE001
        out["gpu"] = "erro"
        out["gpu_erro"] = f"{type(e).__name__}: {str(e)[:300]}"
        return out
    out.update(gpu="ok", gpu_ms=round(ms_gpu, 1), comparacao=comparar_deteccoes(d_cpu, d_gpu))
    return out


OW, OH, FPS_RENDER = 1080, 1920, 30      # o corte vertical que o app mais exporta


def filtro_render(largura: int, altura: int) -> str:
    """O grafo do render dos cortes para um vídeo deitado (renderizar._filtro_layout, modo "cinema": imagem ampliada
    com lanczos sobre o fundo desfocado), de [0:v] até [v] (1080x1920, yuv420p). Mesmo código do render real."""
    from . import midia, renderizar
    inf = midia.InfoVideo("teste", 0.0, largura, altura, float(FPS_RENDER), False, "", 8)
    return (f"[0:v]fps={FPS_RENDER},setpts=PTS-STARTPTS[s0];"
            + renderizar._filtro_layout(0, "cinema", inf, OW, OH, "", "", 0, 0)
            + ";[lay0]setsar=1,format=yuv420p[v]")


def _ssim(a: Path, clipe: Path, largura: int, altura: int, segundos: float) -> float | None:
    """SSIM do vídeo exportado contra o mesmo filtro aplicado ao clipe sem compressão (nos primeiros segundos)."""
    ref = filtro_render(largura, altura).replace("[0:v]", "[1:v]").replace("[v]", "[ref]")
    t = f"{min(segundos, SEGUNDOS_SSIM):.3f}"
    try:
        r = _rodar([_ffmpeg(), "-hide_banner", "-t", t, "-i", str(a), "-t", t, "-i", str(clipe), "-filter_complex",
                    f"{ref};[0:v]setsar=1,format=yuv420p[sai];[sai][ref]ssim", "-f", "null", "-"], float(t))
    except Exception as e:  # noqa: BLE001
        print(f"[placa de vídeo] SSIM falhou: {str(e)[-300:]}", flush=True)
        return None
    m = re.search(r"All:([\d.]+)", (r.stderr or b"").decode("utf-8", "replace"))
    return float(m.group(1)) if m else None


def comando_exportar(clipe: Path, saida: Path, args_enc: list, largura: int, altura: int) -> list:
    """O comando do render real (renderizar.renderizar_corte) sem áudio: decodificação (-hwaccel auto), grafo,
    encoder e as mesmas marcações de saída."""
    from . import midia
    return ([_ffmpeg(), "-hide_banner", "-loglevel", "error", "-y"] + list(midia.HWACCEL) + ["-i", str(clipe),
            "-filter_complex", filtro_render(largura, altura), "-map", "[v]", "-an"] + list(args_enc)
            + ["-pix_fmt", "yuv420p", *midia.TAGS_BT709, "-r", str(FPS_RENDER), "-movflags", "+faststart",
               str(saida)])


def _exportar(clipe: Path, saida: Path, args: list, largura: int = 1920, altura: int = 1080,
              segundos: float = SEGUNDOS_TESTE) -> float:
    t0 = time.perf_counter()
    _rodar(comando_exportar(clipe, saida, args, largura, altura), segundos)
    return time.perf_counter() - t0


def _testar_exportacao(clipe: Path, segundos: float, tmp: Path, largura: int = 1920, altura: int = 1080) -> dict:
    from . import leve, midia
    out: dict = {"segundos": segundos, "filtro": "render_cinema_1080x1920", "ffmpeg": midia.versao_ffmpeg(),
                 "pc_leve": leve.limitar_nucleos()}
    a_cpu = tmp / "cpu.mp4"
    t_cpu = _exportar(clipe, a_cpu, midia.args_encoder("libx264"), largura, altura, segundos)
    quadros = segundos * FPS_RENDER
    out["cpu_s"] = round(t_cpu, 2)
    out["cpu_fps"] = round(quadros / max(t_cpu, 1e-3), 1)
    gpu_enc = next((e for e in ("h264_amf", "h264_nvenc", "h264_qsv")
                    if e in midia.encoders_disponiveis() and midia._encoder_funciona(e)), None)
    if not gpu_enc:
        out["gpu"] = "indisponivel"
        return out
    a_gpu = tmp / "gpu.mp4"
    try:
        t_gpu = _exportar(clipe, a_gpu, midia.args_encoder(gpu_enc), largura, altura, segundos)
    except Exception as e:  # noqa: BLE001
        out.update(gpu="erro", encoder=gpu_enc, gpu_erro=str(e)[-300:])
        return out
    s_cpu = _ssim(a_cpu, clipe, largura, altura, segundos)
    s_gpu = _ssim(a_gpu, clipe, largura, altura, segundos)
    out.update(gpu="ok", encoder=gpu_enc, gpu_s=round(t_gpu, 2), gpu_fps=round(quadros / max(t_gpu, 1e-3), 1),
               ssim_cpu=s_cpu, ssim_gpu=s_gpu, igual=bool(s_gpu is not None and s_gpu >= SSIM_MIN))
    return out


def testar_aqui(saida: Path, segundos: float = SEGUNDOS_TESTE, largura: int = 1920, altura: int = 1080) -> dict:
    """O teste em si (chamado no processo à parte). Grava o resultado em `saida` (JSON).
    Modo PC leve: prioridade baixa, metade dos núcleos e espera a vez (uma tarefa pesada por vez, leve.vez)."""
    from . import leve
    leve.baixar_prioridade()

    def esperando():
        print(MARCA_ESPERA, flush=True)
    with leve.vez(esperando=esperando):
        print(MARCA_COMECOU, flush=True)
        return _testar_aqui(saida, segundos, largura, altura)


def _testar_aqui(saida: Path, segundos: float, largura: int, altura: int) -> dict:
    com_gpu = False
    if os.name == "nt" or os.environ.get("CORTES_TESTE_DML"):
        if instalado() and "onnxruntime" not in sys.modules:
            sys.path.insert(0, str(pasta()))
            com_gpu = True
    r: dict = {"quando": time.time(), "versao_app": _versao_app(), "sistema": f"{platform.system()} {platform.release()}",
               "python": platform.python_version(), "hardware": hardware(), "placas": placas_do_pc(),
               "directml": instalado()}
    tmp = config.DADOS / "tmp" / f"teste_placa_{os.getpid()}"
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        clipe = gerar_clipe(tmp / "clipe.mp4", segundos, largura, altura)
        try:
            r["detector"] = _testar_detector(_quadros(clipe), com_gpu)
        except ImportError as e:
            if com_gpu:                                   # o DirectML não abriu: tenta só o processador
                registrar_falha("teste", e)
                desfazer_import()
                r["detector"] = dict(_testar_detector(_quadros(clipe), False), gpu="nao_abriu",
                                     gpu_erro=str(e)[:300])
            else:
                r["detector"] = {"pulado": "sem_onnxruntime"}
        except Exception as e:  # noqa: BLE001
            r["detector"] = {"erro": f"{type(e).__name__}: {str(e)[:300]}"}
        try:
            r["exportacao"] = _testar_exportacao(clipe, segundos, tmp, largura, altura)
        except Exception as e:  # noqa: BLE001
            r["exportacao"] = {"erro": f"{type(e).__name__}: {str(e)[:300]}"}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    r["resumo"] = resumo(r)
    config.gravar_atomico(saida, json.dumps(r, ensure_ascii=False, indent=1))
    return r


def _versao_app() -> str:
    """Versão INSTALADA (versao_instalada.json, gravado pelo instalador/atualizador, ao lado da pasta do app); sem
    ele, o versao.json que veio com o código. (Bug 7 da 1.6.2.2: o relatório usava só o versao.json do código.)"""
    for arq in (config.BASE.parent / "versao_instalada.json", config.BASE / "versao.json"):
        try:
            d = json.loads(arq.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        v = str(d.get("versao") or "").strip() if isinstance(d, dict) else ""
        if v:
            return v
    return "?"


# ---------------------------------------------------------------- o resultado em português simples
def _vezes(cpu: float, gpu: float) -> float:
    return round(cpu / max(gpu, 1e-6), 1)


def _tem_canal_de_motorista() -> bool:
    """Algum canal deste PC é do tipo motorista (o do Danilo)? É onde o detector de placas à parte é oferecido."""
    from . import canais, config
    try:
        cfg = config.carregar()
        return any(canais.eh_motorista(cfg, c["id"]) for c in canais.lista(cfg))
    except Exception:  # noqa: BLE001
        return False


def resumo(r: dict) -> dict:
    """{frase, recomendado (ligar a placa no detector), detalhe_detector, detalhe_exportacao, pc_lento, driver}.
    Frases curtas, sem erro em vermelho nem termos técnicos (os detalhes ficam só no relatório)."""
    det, exp = r.get("detector") or {}, r.get("exportacao") or {}
    placas = r.get("placas") or []
    fab = next((p["fabricante"] for p in placas if p.get("fabricante")), "")
    velho = any(driver_velho(p.get("data_driver", "")) for p in placas)
    site = {"AMD": "da AMD", "NVIDIA": "da NVIDIA", "Intel": "da Intel"}.get(fab, "da fabricante da placa")
    recomendado = False
    if det.get("gpu") == "ok":
        comp = det.get("comparacao") or {}
        x = _vezes(det.get("cpu_ms") or 0, det.get("gpu_ms") or 1)
        if comp.get("igual") and x >= 1.2:
            recomendado = True
            frase_det = (f"Desfoque das placas de carro com a placa de vídeo: {str(x).replace('.', ',')}x mais rápido, "
                         "resultado igual. Recomendado ligar.")
        elif comp.get("igual"):
            frase_det = ("Desfoque das placas de carro com a placa de vídeo: resultado igual, mas não ficou mais rápido. "
                         "Pode deixar desligado.")
        else:
            frase_det = ("Desfoque das placas de carro com a placa de vídeo: o resultado saiu um pouco diferente. "
                         "Melhor deixar desligado.")
    elif det.get("pulado") == "sem_detector" and not _tem_canal_de_motorista():
        frase_det = ""        # 1.7.4: sem canal de motorista, o app não oferece o detector de placas à parte
    elif det.get("pulado") == "sem_detector":
        frase_det = ("Para testar o desfoque das placas de carro, baixe antes o detector de placas de carro melhor "
                     "(Configurações › Canal › Privacidade).")
    elif os.name != "nt" and not os.environ.get("CORTES_TESTE_DML"):
        frase_det = "Usar a placa de vídeo no desfoque das placas de carro só funciona no Windows."
    elif not r.get("directml"):
        frase_det = ("Para usar a placa de vídeo no desfoque das placas de carro, instale o componente da placa de "
                     "vídeo.")
    elif det.get("gpu") in ("nao_abriu", "erro", "indisponivel"):
        frase_det = ("A placa de vídeo não conseguiu rodar o desfoque das placas de carro" +
                     (f"; atualize o driver pelo site {site} e teste de novo." if velho or fab else ".") +
                     " O app continua no processador.")
    else:
        frase_det = "Não deu para medir o desfoque das placas de carro agora."
    if exp.get("gpu") == "ok" and _processador_ganhou(exp):
        frase_exp = ("Exportar os vídeos pela placa de vídeo: mais lenta que o processador. "
                     "No automático, o app exporta pelo processador.")
    elif exp.get("gpu") == "ok":
        x = _vezes(exp.get("cpu_s") or 0, exp.get("gpu_s") or 1)
        frase_exp = ((f"Exportar os vídeos pela placa de vídeo: {str(x).replace('.', ',')}x mais rápido" if x >= 1.1
                      else "Exportar os vídeos pela placa de vídeo: quase o mesmo tempo do processador")
                     + (", qualidade parecida." if exp.get("igual") else ", mas com qualidade um pouco menor."))
    elif exp.get("gpu") == "erro":
        frase_exp = (f"A placa de vídeo não conseguiu exportar os vídeos; atualize o driver pelo site {site}. "
                     "O app usa o processador.")
    elif exp.get("gpu") == "indisponivel":
        frase_exp = "Este PC exporta os vídeos pelo processador."
    else:
        frase_exp = ""
    lento = bool(exp.get("cpu_fps") and exp["cpu_fps"] < FPS_LENTO) or bool(
        det.get("cpu_ms") and det["cpu_ms"] > 400)
    frase = frase_det or frase_exp or "Teste terminado."
    return {"frase": frase, "recomendado": recomendado, "detalhe_detector": frase_det,
            "detalhe_exportacao": frase_exp if frase_det else "",          # a mesma frase não aparece duas vezes
            "pc_lento": lento, "driver_velho": velho,
            "driver": (f"O driver da placa de vídeo é antigo: atualize pelo site {site}." if velho else "")}


def _processador_ganhou(exp: dict) -> bool:
    """A placa exportou mais de 10% mais devagar que o processador (mesmo clipe, mesmo filtro)."""
    try:
        cpu = float(exp["cpu_s"])
        return cpu > 0 and float(exp["gpu_s"]) > cpu * MARGEM_PROCESSADOR
    except (KeyError, TypeError, ValueError):
        return False


_assinatura_cache: dict = {}


def _assinatura_placas(placas: list | None = None) -> tuple:
    """(nome, versão do driver) de cada placa, para saber se a placa ou o driver mudaram desde o teste. Sem
    argumento: as placas deste PC agora (lidas uma vez por processo; trocar driver pede reiniciar)."""
    if placas is None:
        if "agora" not in _assinatura_cache:
            try:
                _assinatura_cache["agora"] = _assinatura_placas(placas_do_pc())
            except Exception:  # noqa: BLE001
                _assinatura_cache["agora"] = ()
        return _assinatura_cache["agora"]
    return tuple(sorted((str(p.get("nome") or ""), str(p.get("driver") or "")) for p in placas
                        if isinstance(p, dict)))


def teste_vale(t: dict, agora: float | None = None) -> bool:
    """O resultado do teste ainda vale para decidir o encoder: tem menos de TESTE_VALIDADE_DIAS e a placa/o driver
    são os mesmos de quando ele foi feito (testes sem essas informações não são barrados por elas)."""
    quando = t.get("quando")
    if isinstance(quando, (int, float)) and quando > 0:
        if ((agora or time.time()) - float(quando)) / 86400 > TESTE_VALIDADE_DIAS:
            return False
    if isinstance(t.get("placas"), list):
        atual = _assinatura_placas()
        if atual and atual != _assinatura_placas(t["placas"]):
            return False
    return True


def encoder_pelo_teste(teste: dict | None = None) -> str | None:
    """Para o encoder "auto" (midia.escolher_encoder): "libx264" se o último teste mostrou o processador mais rápido
    que a placa (por mais de 10%), ou a placa falhando ao exportar (nesta versão do app); None se não há teste que
    valha (sem teste, teste antigo de 8 s, com mais de 60 dias, feito com outra versão do FFmpeg, outra placa ou outro
    driver, placa indisponível ou mais rápida): aí segue a escolha de sempre."""
    t = teste if teste is not None else ultimo_teste()
    exp = (t or {}).get("exportacao") or {}
    if not isinstance(exp, dict) or float(exp.get("segundos") or 0) < 30:
        return None                     # teste antigo (8 s, sem o filtro do render): não decide nada
    try:
        from . import midia
        v = int(exp.get("ffmpeg") or 0)
        if v and midia.versao_ffmpeg() and v != midia.versao_ffmpeg():
            return None                 # o FFmpeg mudou desde o teste (atualização): vale testar de novo
    except Exception:  # noqa: BLE001
        pass
    if not teste_vale(t or {}):
        return None                     # teste velho (60 dias) ou outra placa/driver: segue a escolha de sempre
    if exp.get("gpu") == "erro":
        # um erro da placa no teste não fixa o processador para sempre: depois de atualizar o app (driver e FFmpeg
        # costumam vir junto), a placa volta a ser tentada (o render cai sozinho no processador se falhar)
        feito_em = str((t or {}).get("versao_app") or "")
        if feito_em and feito_em != "?" and _versao_app() not in ("?", feito_em):
            return None
        return "libx264"
    if exp.get("gpu") == "ok" and _processador_ganhou(exp):
        return "libx264"
    return None


# ---------------------------------------------------------------- disparar o teste (servidor)
_teste = {"rodando": False, "inicio": 0.0, "erro": None, "proc": None, "esperando": False}


def ultimo_teste() -> dict | None:
    try:
        d = json.loads(_arq_teste().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def testar_em_segundo_plano() -> None:
    if _teste["rodando"]:
        raise ValueError("O teste já está rodando.")
    _teste.update(rodando=True, inicio=time.time(), erro=None, esperando=False)

    def rodar():
        try:
            from . import leve
            # leva a escolha do modo PC leve (CORTES_PC_LEVE) e, no Windows, já nasce com prioridade baixa
            env = leve.env_filho(dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8"))
            p = subprocess.Popen([sys.executable, "-m", "cortes_app.placa_video", "testar", str(_arq_teste())],
                                 cwd=str(config.BASE), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 creationflags=SEM_JANELA | leve.flags_criacao(), env=env)
            _teste["proc"] = p
            if not _acompanhar(p):
                _teste["erro"] = "O teste demorou demais e foi parado."
            elif p.returncode != 0:
                print(f"[placa de vídeo] o teste falhou: {''.join(_teste.get('saida') or [])[-1500:]}", flush=True)
                _teste["erro"] = "O teste não terminou. Tente de novo; se repetir, mande o “Copiar diagnóstico” para quem cuida do app."
        except Exception as e:  # noqa: BLE001
            _teste["erro"] = f"O teste não começou ({type(e).__name__})."
        finally:
            _teste.update(rodando=False, proc=None, esperando=False)
    threading.Thread(target=rodar, daemon=True, name="teste-placa-video").start()


def _acompanhar(p, teto: float = TETO_TESTE, passo: float = 1.0) -> bool:
    """Lê a saída do processo do teste (as marcas de espera do modo PC leve) e espera ele terminar. O teto só conta
    depois que o teste começou de verdade: esperar a vez no modo PC leve (um render longo) não é travamento.
    False se passou do teto (o processo é encerrado)."""
    linhas: list = []
    _teste["saida"] = linhas
    comecou = {"t": time.monotonic()}

    def ler():
        for b in iter(p.stdout.readline, b""):
            ln = b.decode("utf-8", "replace")
            linhas.append(ln)
            del linhas[:-200]
            if ln.startswith(MARCA_ESPERA):
                _teste["esperando"] = True
            elif ln.startswith(MARCA_COMECOU):
                _teste["esperando"] = False
                comecou["t"] = time.monotonic()
    th = threading.Thread(target=ler, daemon=True, name="teste-placa-saida")
    th.start()
    while True:
        try:
            p.wait(timeout=passo)
            break
        except subprocess.TimeoutExpired:
            if _teste.get("esperando"):
                comecou["t"] = time.monotonic()
            elif time.monotonic() - comecou["t"] > teto:
                try:
                    p.kill()
                    p.wait(10)
                except Exception:  # noqa: BLE001
                    pass
                th.join(5)
                return False
    th.join(5)
    return True


def estado(cfg: dict | None = None) -> dict:
    cfg = cfg if cfg is not None else config.carregar()
    t = ultimo_teste()
    return {"windows": os.name == "nt", "componente": instalado(), "instalando": _inst["rodando"],
            "erro_instalar": _inst["erro"], "ligado": bool(cfg.get("usar_placa_video")), "em_uso": ligado(cfg),
            "testando": _teste["rodando"], "teste_desde": _teste["inicio"] if _teste["rodando"] else None,
            # 1.6.3: modo PC leve, o teste esperando outra tarefa pesada terminar (a tela pode dizer "na fila")
            "teste_esperando": bool(_teste["rodando"] and _teste.get("esperando")),
            "erro_teste": _teste["erro"], "ultimo_teste": t, "resumo": (t or {}).get("resumo"),
            "falhas_recentes": len(_falhas)}


def relatorio_texto(r: dict | None = None) -> str:
    """Texto para "Copiar relatório": versões, placa, driver, tempos. Sem nomes, pastas nem chaves."""
    from . import diagnostico
    r = r if r is not None else (ultimo_teste() or {})
    hw = r.get("hardware") or hardware()
    linhas = ["=== Teste da placa de vídeo (Destaq) ===",
              f"Quando: {time.strftime('%d/%m/%Y %H:%M', time.localtime(r.get('quando') or time.time()))}",
              f"App: {r.get('versao_app') or _versao_app()} · {r.get('sistema') or platform.system()} · "
              f"Python {r.get('python') or platform.python_version()}",
              f"Processador: {hw.get('processador')} · {hw.get('nucleos_fisicos')} núcleos físicos / "
              f"{hw.get('nucleos')} lógicos · {hw.get('ram_gb')} GB de memória"]
    for p in r.get("placas") or []:
        linhas.append(f"Placa: {p.get('nome')} · driver {p.get('driver')} ({p.get('data_driver') or '?'})")
    linhas.append(f"Componente DirectML: {r.get('directml') or 'não instalado'}")
    det, exp = r.get("detector") or {}, r.get("exportacao") or {}
    linhas.append("Detector de placas: " + json.dumps(det, ensure_ascii=False))
    linhas.append("Exportação: " + json.dumps(exp, ensure_ascii=False))
    for f in falhas()[-5:]:
        linhas.append(f"Falha da placa ({time.strftime('%d/%m %H:%M', time.localtime(f['quando']))}): "
                      f"{f['onde']}: {f['erro']}")
    res = r.get("resumo") or {}
    if res:
        linhas.append(f"Resultado: {res.get('frase')} {res.get('detalhe_exportacao') or ''}".strip())
    return diagnostico.redigir("\n".join(linhas))


def main(argv: list) -> int:
    if len(argv) >= 2 and argv[0] == "testar":
        testar_aqui(Path(argv[1]))
        return 0
    print("uso: python -m cortes_app.placa_video testar <saida.json>")
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
