"""Baixa as ferramentas do app para dentro da pasta de instalação (Regra 0: nada no C:).

  python -m cortes_app.instalador <pasta_raiz>     (chamado pelo instalar.bat)

- FFmpeg (com suporte à placa AMD) em <raiz>/ferramentas/ffmpeg
- Claude Code (para usar a assinatura do Claude) em <raiz>/ferramentas/claude
- Modelo de transcrição (Whisper) em <raiz>/app/dados/modelos
- Emojis animados (Fluent Emoji, licença MIT) em <raiz>/app/emojis/animados (opcional: sem eles, usa os parados)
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

# 1.6.2.3: ramo ESTÁVEL 8.1 (só recebe correções), não o "master" de desenvolvimento, que muda todo dia e já
# quebrou o app duas vezes (drawbox com t na 1.6.2.1; -vsync removido e grafo de placas lento em 12/2026).
FFMPEG_ZIP = ("https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/"
              "ffmpeg-n8.1-latest-win64-gpl-8.1.zip")
DEEPFILTER_EXE = ("https://github.com/Rikorose/DeepFilterNet/releases/download/v0.5.6/"
                  "deep-filter-0.5.6-x86_64-pc-windows-msvc.exe")   # MIT/Apache-2.0
CLAUDE_PACOTE = "https://registry.npmjs.org/@anthropic-ai/claude-code-win32-x64/latest"
# Fluent Emoji animado da Microsoft (licença MIT). Os APNGs ficam no Git LFS, por isso o endereço "media".
FLUENT_BASE = "https://media.githubusercontent.com/media/microsoft/fluentui-emoji-animated/main/assets/"
FLUENT_LICENCA = "https://raw.githubusercontent.com/microsoft/fluentui-emoji-animated/main/LICENSE"
FLUENT_EMOJIS = {   # nosso nome -> caminho no repositório (o "pare" não tem placa animada: usa a mão levantada)
    "risada": "Face with tears of joy/animated/face_with_tears_of_joy_animated.png",
    "chorando_de_rir": "Rolling on the floor laughing/animated/rolling_on_the_floor_laughing_animated.png",
    "susto": "Face screaming in fear/animated/face_screaming_in_fear_animated.png",
    "fogo": "Fire/animated/fire_animated.png",
    "caveira": "Skull/animated/skull_animated.png",
    "choro": "Loudly crying face/animated/loudly_crying_face_animated.png",
    "vergonha": "Flushed face/animated/flushed_face_animated.png",
    "pensando": "Thinking face/animated/thinking_face_animated.png",
    "palmas": "Clapping hands/Default/animated/clapping_hands_animated_default.png",
    "carro": "Automobile/animated/automobile_animated.png",
    "dinheiro": "Money-mouth face/animated/money-mouth_face_animated.png",
    "coracao": "Red heart/animated/red_heart_animated.png",
    "raiva": "Pouting face/animated/pouting_face_animated.png",
    "olhos": "Eyes/animated/eyes_animated.png",
    "cem": "Hundred points/animated/hundred_points_animated.png",
    "pare": "Raised hand/Default/animated/raised_hand_animated_default.png",
}


def _baixar(url: str, destino: Path, nome: str, mostrar: bool = True) -> Path:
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
            if total and mostrar:
                pct = int(feito * 100 / total)
                if pct // 10 != ultimo:
                    ultimo = pct // 10
                    print(f"   {nome}: {pct}% ({feito / 1e6:.0f} de {total / 1e6:.0f} MB)", flush=True)
    parcial.replace(destino)
    return destino


def _linha_versao(exe: Path) -> str:
    """Primeira linha do "ffmpeg -version" ("" se não abrir)."""
    try:
        import subprocess
        r = subprocess.run([str(exe), "-hide_banner", "-version"], capture_output=True, timeout=30,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return (r.stdout or b"").decode("utf-8", "replace").splitlines()[0] if r.stdout else ""
    except Exception:  # noqa: BLE001
        return ""


def _ffmpeg_eh_master(exe: Path) -> bool:
    """O FFmpeg instalado é o "master" de desenvolvimento (versão "N-xxxxx")? Instalações até a 1.6.2.2 baixavam ele.
    Sem conseguir ler a versão, responde não (nada é trocado)."""
    return _linha_versao(exe).startswith("ffmpeg version N-")


def _ffmpeg_eh_estavel(exe: Path) -> bool:
    """Abre e é uma versão de lançamento ("ffmpeg version n8.1.4..." ou "8.1...")."""
    import re
    return re.match(r"ffmpeg version n?\d", _linha_versao(exe)) is not None


def _extrair_ffmpeg(zipp: Path, bin_destino: Path) -> None:
    with zipfile.ZipFile(zipp) as z:
        for info in z.infolist():
            partes = Path(info.filename).parts
            if len(partes) >= 3 and partes[1] == "bin" and partes[2].endswith(".exe"):
                bin_destino.mkdir(parents=True, exist_ok=True)
                with z.open(info) as src, open(bin_destino / partes[2], "wb") as dst:
                    shutil.copyfileobj(src, dst)
                if os.name != "nt":                       # testes no Linux: o .exe falso é um script
                    (bin_destino / partes[2]).chmod(0o755)


def ffmpeg(raiz: Path) -> None:
    pasta = raiz / "ferramentas" / "ffmpeg"
    alvo = pasta / "bin" / "ffmpeg.exe"
    if alvo.exists():
        if not _ffmpeg_eh_master(alvo):
            print("   FFmpeg já instalado.")
            return
        # 1.6.3 (aprovado pela dona em 20/12): quem ficou com o "master" passa para o ramo estável 8.1. O novo é
        # montado ao lado e só troca de lugar no fim; se algo falhar, o antigo continua como estava.
        print("   Trocando o FFmpeg de desenvolvimento pela versão estável (uns 200 MB)...", flush=True)
        novo, velho = raiz / "ferramentas" / "ffmpeg_novo", raiz / "ferramentas" / "ffmpeg_antigo"
        shutil.rmtree(novo, ignore_errors=True)
        shutil.rmtree(velho, ignore_errors=True)
        zipp = _baixar(FFMPEG_ZIP, raiz / "tmp" / "ffmpeg.zip", "FFmpeg")
        try:
            _extrair_ffmpeg(zipp, novo / "bin")
            if not _ffmpeg_eh_estavel(novo / "bin" / "ffmpeg.exe"):
                raise RuntimeError("o pacote baixado não tem o FFmpeg estável")
            pasta.replace(velho)
            novo.replace(pasta)
            shutil.rmtree(velho, ignore_errors=True)
        finally:
            zipp.unlink(missing_ok=True)
            shutil.rmtree(novo, ignore_errors=True)
            if not alvo.exists() and velho.exists():      # deu errado no meio da troca: volta o antigo
                velho.replace(pasta)
        print("   FFmpeg estável pronto.")
        return
    zipp = _baixar(FFMPEG_ZIP, raiz / "tmp" / "ffmpeg.zip", "FFmpeg")
    _extrair_ffmpeg(zipp, alvo.parent)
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


def emojis_animados(raiz: Path) -> None:
    """Baixa os 16 emojis animados (~33 MB) e a licença MIT para <raiz>/app/emojis/animados.
    Cada um é opcional: o que não baixar continua com o emoji parado."""
    from urllib.parse import quote
    pasta = raiz / "app" / "emojis" / "animados"
    pasta.mkdir(parents=True, exist_ok=True)
    licenca = pasta / "LICENCA-Fluent-Emoji-MIT.txt"
    if not licenca.exists():
        with urllib.request.urlopen(FLUENT_LICENCA, timeout=60) as r:
            texto = r.read().decode("utf-8", "replace")
        licenca.write_text("Fluent Emoji Animated - https://github.com/microsoft/fluentui-emoji-animated\n\n" + texto,
                           encoding="utf-8")
    faltando = [n for n in FLUENT_EMOJIS if not (pasta / f"{n}.png").exists()]
    if not faltando:
        print("   Emojis animados já instalados.")
        return
    falhas = []
    for nome in faltando:
        destino = pasta / f"{nome}.png"
        try:
            _baixar(FLUENT_BASE + quote(FLUENT_EMOJIS[nome]), destino, f"Emoji {nome}", mostrar=False)
            with open(destino, "rb") as f:   # sem o Git LFS o servidor devolve um "ponteiro" de texto
                if f.read(8) != b"\x89PNG\r\n\x1a\n":
                    raise RuntimeError("arquivo inválido")
        except Exception as e:
            destino.unlink(missing_ok=True)
            falhas.append(f"{nome} ({e})")
    if falhas:
        print(f"   Alguns emojis animados não baixaram (ficam os parados): {', '.join(falhas)}")
    else:
        print("   Emojis animados prontos.")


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


def _env_original() -> dict:
    """Ambiente com as pastas reais do Windows (o instalar.bat redireciona USERPROFILE/APPDATA para o D:)."""
    env = dict(os.environ)
    for var, orig in (("USERPROFILE", "CORTES_PERFIL_ORIGINAL"), ("APPDATA", "CORTES_APPDATA_ORIGINAL"),
                      ("LOCALAPPDATA", "CORTES_LOCALAPPDATA_ORIGINAL")):
        if env.get(orig):
            env[var] = env[orig]
    return env


def atalhos(raiz: Path) -> None:
    """Atalho "Estúdio de Cortes" na Área de Trabalho e no Menu Iniciar (pythonw: sem janela preta) e a entrada em
    Configurações > Aplicativos instalados (só para este usuário, sem pedir administrador). Os atalhos são os
    únicos arquivos fora da pasta do app (~2 KB cada, onde o Windows guarda a Área de Trabalho)."""
    import subprocess
    if os.name != "nt":
        print("   (só no Windows)")
        return
    alvo = raiz / "venv" / "Scripts" / "pythonw.exe"
    icone = raiz / "app" / "cortes_app" / "recursos" / "icone.ico"
    q = lambda p: str(p).replace("'", "''")     # noqa: E731 (aspas no PowerShell)
    ps = rf"""
$s = New-Object -ComObject WScript.Shell
foreach ($pasta in @($s.SpecialFolders('Desktop'), $s.SpecialFolders('Programs'))) {{
  $l = $s.CreateShortcut((Join-Path $pasta 'Estúdio de Cortes.lnk'))
  $l.TargetPath = '{q(alvo)}'
  $l.Arguments = '-m cortes_app.inicio'
  $l.WorkingDirectory = '{q(raiz / "app")}'
  $l.IconLocation = '{q(icone)},0'
  $l.Description = 'Estúdio de Cortes'
  $l.Save()
}}
$k = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\EstudioDeCortes'
New-Item -Path $k -Force | Out-Null
Set-ItemProperty -Path $k -Name DisplayName -Value 'Estúdio de Cortes'
Set-ItemProperty -Path $k -Name DisplayIcon -Value '{q(icone)}'
Set-ItemProperty -Path $k -Name InstallLocation -Value '{q(raiz)}'
Set-ItemProperty -Path $k -Name Publisher -Value 'Estúdio de Cortes'
Set-ItemProperty -Path $k -Name UninstallString -Value '"{q(raiz / "desinstalar.bat")}"'
Set-ItemProperty -Path $k -Name NoModify -Value 1 -Type DWord
Set-ItemProperty -Path $k -Name NoRepair -Value 1 -Type DWord
"""
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                       env=_env_original(), capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[-300:])
    print("   Atalho criado na Área de Trabalho e no Menu Iniciar.")


def main():
    if len(sys.argv) > 2 and sys.argv[2] == "--atalhos":
        atalhos(Path(sys.argv[1]).resolve())
        return
    raiz = Path(sys.argv[1]).resolve()
    if os.name == "nt" and str(raiz)[:2].upper() == "C:" and not (raiz / "aceito_disco_c.txt").exists():
        print("A pasta do app está no C: sem confirmação. Abra o instalar.bat e confirme, ou use outro disco.")
        sys.exit(1)
    (raiz / "tmp").mkdir(parents=True, exist_ok=True)
    falhas = []
    for nome, func in (("FFmpeg", ffmpeg), ("Claude Code", claude_code), ("Limpador de ruído", deepfilter),
                       ("Emojis animados", emojis_animados), ("Modelo de transcrição", modelo_whisper)):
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
