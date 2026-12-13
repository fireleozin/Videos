"""Baixa as ferramentas do app para dentro da pasta de instalação (Regra 0: nada no C:).

  python -m cortes_app.instalador <pasta_raiz>     (chamado pelo instalar.bat)

- FFmpeg (com suporte à placa AMD) em <raiz>/ferramentas/ffmpeg
- Claude Code (para usar a assinatura do Claude) em <raiz>/ferramentas/claude
- Modelo de transcrição (Whisper) em <raiz>/app/dados/modelos
"""
import io
import json
import os
import shutil
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

FFMPEG_ZIP = ("https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/"
              "ffmpeg-master-latest-win64-gpl.zip")
DEEPFILTER_EXE = ("https://github.com/Rikorose/DeepFilterNet/releases/download/v0.5.6/"
                  "deep-filter-0.5.6-x86_64-pc-windows-msvc.exe")   # MIT/Apache-2.0
CLAUDE_PACOTE = "https://registry.npmjs.org/@anthropic-ai/claude-code-win32-x64/latest"


def _baixar(url: str, destino: Path, nome: str) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(destino.name + ".parcial")
    with urllib.request.urlopen(url, timeout=60) as r, open(parcial, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        feito, ultimo = 0, -1
        while True:
            bloco = r.read(1024 * 1024)
            if not bloco:
                break
            f.write(bloco)
            feito += len(bloco)
            if total:
                pct = int(feito * 100 / total)
                if pct // 10 != ultimo:
                    ultimo = pct // 10
                    print(f"   {nome}: {pct}% ({feito / 1e6:.0f} de {total / 1e6:.0f} MB)", flush=True)
    parcial.replace(destino)
    return destino


def ffmpeg(raiz: Path) -> None:
    alvo = raiz / "ferramentas" / "ffmpeg" / "bin" / "ffmpeg.exe"
    if alvo.exists():
        print("   FFmpeg já instalado.")
        return
    zipp = _baixar(FFMPEG_ZIP, raiz / "tmp" / "ffmpeg.zip", "FFmpeg")
    with zipfile.ZipFile(zipp) as z:
        for info in z.infolist():
            partes = Path(info.filename).parts
            if len(partes) >= 3 and partes[1] == "bin" and partes[2].endswith(".exe"):
                (alvo.parent).mkdir(parents=True, exist_ok=True)
                with z.open(info) as src, open(alvo.parent / partes[2], "wb") as dst:
                    shutil.copyfileobj(src, dst)
    zipp.unlink(missing_ok=True)
    print("   FFmpeg pronto.")


def claude_code(raiz: Path) -> None:
    pasta = raiz / "ferramentas" / "claude"
    alvo = pasta / "claude.exe"
    with urllib.request.urlopen(CLAUDE_PACOTE, timeout=60) as r:
        meta = json.loads(r.read())
    versao, url = meta["version"], meta["dist"]["tarball"]
    marca = pasta / "versao.txt"
    if alvo.exists() and marca.exists() and marca.read_text().strip() == versao:
        print(f"   Claude Code {versao} já instalado.")
        return
    tgz = _baixar(url, raiz / "tmp" / "claude.tgz", f"Claude Code {versao}")
    pasta.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tgz, "r:gz") as t:
        membro = next(m for m in t.getmembers() if m.name.endswith("claude.exe"))
        with t.extractfile(membro) as src, open(alvo.with_suffix(".novo"), "wb") as dst:
            shutil.copyfileobj(src, dst)
    alvo.with_suffix(".novo").replace(alvo)
    marca.write_text(versao)
    tgz.unlink(missing_ok=True)
    print(f"   Claude Code {versao} pronto.")


def deepfilter(raiz: Path) -> None:
    alvo = raiz / "ferramentas" / "deepfilter" / "deep-filter.exe"
    if alvo.exists():
        print("   Limpador de ruído já instalado.")
        return
    _baixar(DEEPFILTER_EXE, alvo, "Limpador de ruído (DeepFilterNet)")
    print("   Limpador de ruído pronto.")


def modelo_whisper(raiz: Path) -> None:
    sys.path.insert(0, str(raiz / "app"))
    from cortes_app import config
    cfg = config.carregar()
    nome = cfg.get("whisper_modelo", "large-v3-turbo")
    print(f"   Modelo de transcrição ({nome}, ~1,6 GB na primeira vez)…", flush=True)
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    from faster_whisper.utils import download_model
    config.MODELOS.mkdir(parents=True, exist_ok=True)
    download_model(nome, cache_dir=str(config.MODELOS))
    print("   Modelo pronto.")


def main():
    raiz = Path(sys.argv[1]).resolve()
    if os.name == "nt" and str(raiz)[:2].upper() == "C:" and not (raiz / "aceito_disco_c.txt").exists():
        print("A pasta do app está no C: sem confirmação. Abra o instalar.bat e confirme, ou use outro disco.")
        sys.exit(1)
    (raiz / "tmp").mkdir(parents=True, exist_ok=True)
    falhas = []
    for nome, func in (("FFmpeg", ffmpeg), ("Claude Code", claude_code), ("Limpador de ruído", deepfilter),
                       ("Modelo de transcrição", modelo_whisper)):
        print(f" - {nome}", flush=True)
        try:
            func(raiz)
        except Exception as e:   # uma falha não impede as outras; o app avisa o que falta
            falhas.append(f"{nome}: {e}")
            print(f"   Não consegui agora ({e}). Rode o instalar.bat de novo mais tarde.", flush=True)
    if falhas and any(f.startswith("FFmpeg") for f in falhas):
        sys.exit(1)   # sem FFmpeg o app não funciona


if __name__ == "__main__":
    main()
