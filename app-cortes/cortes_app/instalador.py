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

# Saída do PowerShell num pipe vem na página de código do console (OEM, ex.: cp850): "oem" só existe no Windows.
_ENCODING_PS = "oem" if os.name == "nt" else None

# 1.6.2.3: ramo ESTÁVEL 8.1 (só recebe correções), não o "master" de desenvolvimento, que muda todo dia e já
# quebrou o app duas vezes (drawbox com t na 1.6.2.1; -vsync removido e grafo de placas lento em 12/2026).
# 1.6.3: pacote EXATO (tag datada do BtbN + SHA-256), não o "latest", que muda todo dia sem aviso. Tenta na ordem:
#  1) o build de 20/12/2026 (n8.1.4-43, o mesmo testado no Linux para a 1.6.3). O BtbN só guarda os builds diários
#     por ~2 semanas, então este endereço deve sair do ar no começo de 01/2027;
#  2) o build do fim de novembro (n8.1.3-1018): o BtbN guarda o build do último dia de cada mês por tempo
#     indeterminado (tags mensais desde 01/2025 ainda existem), então este continua valendo depois.
# Ao trocar: baixar o .zip, conferir bin/ffmpeg.exe e bin/ffprobe.exe e colar aqui o SHA-256 (sha256sum).
# 1.6.3: o repositório mudou de BtbN/FFmpeg-Builds para FFmpeg-Builds/FFmpeg-Builds (o antigo só redireciona).
# Conferido em 20/12 (curl -sIL): os dois pacotes respondem no endereço novo com o mesmo arquivo (mesmo id de
# anexo e tamanho), então os SHA-256 não mudam.
_BTBN = "https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/"
FFMPEG_PACOTES = (
    (_BTBN + "autobuild-2026-12-20-12-53/ffmpeg-n8.1.4-43-gfc652537fd-win64-gpl-8.1.zip",
     "2508c6a64519c9727c8d27765e7fa0ca2c7644f0cf93c70726b0f7ce51bdceab"),
    (_BTBN + "autobuild-2026-11-30-12-45/ffmpeg-n8.1.3-1018-g945159fc5b-win64-gpl-8.1.zip",
     "69f58130894c67902d03a475cc3faec8ed621118f803b32a954d430035762264"),
)
FFMPEG_ZIP = FFMPEG_PACOTES[0][0]   # nome antigo, mantido para quem só quer ler o endereço principal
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


def _sha256(arq: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(arq, "rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


def _baixar_ffmpeg(raiz: Path) -> Path:
    """Baixa o pacote exato do FFmpeg e confere o SHA-256. Pacote que não bate (download corrompido ou arquivo
    trocado no site) é apagado na hora e nunca é aberto; aí tenta o próximo endereço da lista."""
    import urllib.error
    destino = raiz / "tmp" / "ffmpeg.zip"
    problemas = []
    for url, sha in FFMPEG_PACOTES:
        try:
            zipp = _baixar(url, destino, "FFmpeg")
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):          # build antigo que o site já apagou: tenta o próximo
                problemas.append("saiu do ar")
                continue
            raise
        if _sha256(zipp) == sha.lower():
            return zipp
        zipp.unlink(missing_ok=True)
        problemas.append("veio diferente do esperado")
        print("   O arquivo do FFmpeg veio diferente do esperado e foi apagado. Tentando outro endereço...",
              flush=True)
    if "veio diferente do esperado" in problemas:
        raise RuntimeError("o arquivo do FFmpeg veio diferente do esperado (pode ser internet instável) e foi "
                           "apagado por segurança. Tente de novo mais tarde; se continuar, peça ajuda")
    raise RuntimeError("o FFmpeg desta versão saiu do site. Atualize o app (botão Atualizar) e tente de novo")


_FFMPEG_EXES = ("ffmpeg.exe", "ffprobe.exe")   # o ffplay.exe (~170 MB) vem no pacote, mas o app não usa


def _extrair_ffmpeg(zipp: Path, bin_destino: Path) -> None:
    achados = set()
    with zipfile.ZipFile(zipp) as z:
        for info in z.infolist():
            partes = Path(info.filename).parts
            if len(partes) >= 3 and partes[1] == "bin" and partes[2].lower() in _FFMPEG_EXES:
                bin_destino.mkdir(parents=True, exist_ok=True)
                with z.open(info) as src, open(bin_destino / partes[2], "wb") as dst:
                    shutil.copyfileobj(src, dst)
                if os.name != "nt":                       # testes no Linux: o .exe falso é um script
                    (bin_destino / partes[2]).chmod(0o755)
                achados.add(partes[2].lower())
    faltando = [n for n in _FFMPEG_EXES if n not in achados]
    if faltando:
        raise RuntimeError(f"o pacote do FFmpeg veio sem {', '.join(faltando)}")


MOVER_TENTATIVAS = 10      # 1.6.3: antivírus (Defender) examinando o ffmpeg.exe novo segura a pasta por segundos
MOVER_ESPERA = 1.0


def _mover(de: Path, para: Path) -> None:
    """Renomeia uma pasta, com até MOVER_TENTATIVAS tentativas (1 s entre elas) se o Windows recusar
    (PermissionError/OSError: antivírus ou o indexador com um arquivo aberto lá dentro)."""
    import time
    for n in range(MOVER_TENTATIVAS):
        try:
            de.replace(para)
            return
        except OSError:                                # PermissionError é um OSError
            if n == MOVER_TENTATIVAS - 1:
                raise
            time.sleep(MOVER_ESPERA)


def ffmpeg(raiz: Path) -> None:
    """Instala o FFmpeg estável 8.1 ou troca o "master" pelo estável.
    Quem já está num 8.1 (ou outra versão de lançamento) NÃO é trocado, mesmo que seja um build diferente do fixado
    aqui: o ramo 8.1 só recebe correções, então qualquer 8.1 serve, e baixar ~200 MB de novo a cada atualização do
    app pesaria na internet do Danilo sem ganho. Só o master (N-xxxxx) é trocado, porque ele já quebrou o app."""
    pasta = raiz / "ferramentas" / "ffmpeg"
    alvo = pasta / "bin" / "ffmpeg.exe"
    troca = alvo.exists()
    if troca:
        if not _ffmpeg_eh_master(alvo):
            print("   FFmpeg já instalado.")
            return
        # 1.6.3 (aprovado pela dona em 20/12): quem ficou com o "master" passa para o ramo estável 8.1.
        print("   Trocando o FFmpeg de desenvolvimento pela versão estável (uns 200 MB)...", flush=True)
    # O novo é montado ao lado e só troca de lugar no fim; se algo falhar, o antigo (ou nada) continua como estava,
    # e uma instalação interrompida no meio não deixa um ffmpeg.exe pela metade que pareceria "já instalado".
    novo, velho = raiz / "ferramentas" / "ffmpeg_novo", raiz / "ferramentas" / "ffmpeg_antigo"
    shutil.rmtree(novo, ignore_errors=True)
    if not alvo.exists() and (velho / "bin" / "ffmpeg.exe").exists():
        # 1.6.3: uma troca anterior parou no meio (PC desligou, antivírus segurando a pasta): o FFmpeg que
        # funcionava ficou em ffmpeg_antigo. Volta ele para o lugar em vez de apagar (o app continua abrindo).
        print("   Restaurando o FFmpeg anterior (a última troca parou no meio)...", flush=True)
        shutil.rmtree(pasta, ignore_errors=True)
        _mover(velho, pasta)
        if not _ffmpeg_eh_master(alvo):
            print("   FFmpeg já instalado.")
            return
        troca = True
    shutil.rmtree(velho, ignore_errors=True)
    zipp = _baixar_ffmpeg(raiz)
    try:
        _extrair_ffmpeg(zipp, novo / "bin")
        # O SHA-256 já garante o pacote; esta conferência só pega um endereço fixado errado (um master). Se o
        # ffmpeg.exe não abrir agora (antivírus examinando o arquivo novo, por exemplo), não barra a instalação.
        if _linha_versao(novo / "bin" / "ffmpeg.exe") and not _ffmpeg_eh_estavel(novo / "bin" / "ffmpeg.exe"):
            raise RuntimeError("o pacote baixado não tem o FFmpeg estável")
        if pasta.exists():
            _mover(pasta, velho)
        _mover(novo, pasta)
        shutil.rmtree(velho, ignore_errors=True)
    finally:
        zipp.unlink(missing_ok=True)
        shutil.rmtree(novo, ignore_errors=True)
        if not alvo.exists() and velho.exists():      # deu errado no meio da troca: volta o antigo
            try:
                if pasta.exists():
                    shutil.rmtree(pasta, ignore_errors=True)
                _mover(velho, pasta)
            except OSError as e:                      # fica em ffmpeg_antigo; a próxima instalação restaura
                print(f"   Não deu para voltar o FFmpeg anterior agora ({e}); ele volta na próxima instalação.",
                      flush=True)
    print("   FFmpeg estável pronto." if troca else "   FFmpeg pronto.")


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


NOME_APP = "Destaq"
ATALHO = "Destaq.lnk"
ATALHO_ANTIGO = "Estúdio de Cortes.lnk"           # até a 1.6.3: apagado só depois que o novo existe
BAT = "Abrir Destaq.bat"
BAT_ANTIGO = "Abrir Estudio de Cortes.bat"
CHAVE_REGISTRO = "EstudioDeCortes"                # fica com o nome antigo: é só a identidade interna da entrada
ICONE = "destaq.ico"                              # nome novo para o Windows não usar o ícone antigo do cache


def icone(raiz: Path) -> Path:
    return raiz / "app" / "cortes_app" / "recursos" / ICONE


def trocar_bat(raiz: Path) -> bool:
    """1.7.0: "Abrir Destaq.bat" na pasta do app (cópia do iniciar.bat) e, só depois que ele existe, apaga o antigo
    "Abrir Estudio de Cortes.bat". Devolve True se o novo existe no fim."""
    novo, antigo, origem = raiz / BAT, raiz / BAT_ANTIGO, raiz / "app" / "iniciar.bat"
    if origem.is_file():
        try:
            shutil.copy2(origem, novo)
        except OSError as e:
            print(f"   Não consegui criar o {BAT} ({e}).")
    if not novo.is_file():
        return False
    try:
        antigo.unlink(missing_ok=True)
    except OSError:
        pass   # em uso: fica para a próxima
    return True


def script_atalhos(raiz: Path) -> str:
    """PowerShell dos atalhos: cria "Destaq.lnk" (Área de Trabalho e Menu Iniciar) e só DEPOIS de salvo apaga o
    "Estúdio de Cortes.lnk" da mesma pasta; a entrada em Aplicativos instalados mantém a chave EstudioDeCortes e
    troca o nome, o publicador e o ícone."""
    alvo = raiz / "venv" / "Scripts" / "pythonw.exe"
    ico = icone(raiz)
    q = lambda p: str(p).replace("'", "''")     # noqa: E731 (aspas no PowerShell)
    return rf"""
$s = New-Object -ComObject WScript.Shell
foreach ($pasta in @($s.SpecialFolders('Desktop'), $s.SpecialFolders('Programs'))) {{
  $novo = Join-Path $pasta '{ATALHO}'
  $l = $s.CreateShortcut($novo)
  $l.TargetPath = '{q(alvo)}'
  $l.Arguments = '-m cortes_app.inicio'
  $l.WorkingDirectory = '{q(raiz / "app")}'
  $l.IconLocation = '{q(ico)},0'
  $l.Description = '{NOME_APP}'
  $l.Save()
  if (Test-Path -LiteralPath $novo) {{
    Remove-Item -LiteralPath (Join-Path $pasta '{ATALHO_ANTIGO}') -ErrorAction SilentlyContinue
  }}
}}
$k = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{CHAVE_REGISTRO}'
New-Item -Path $k -Force | Out-Null
Set-ItemProperty -Path $k -Name DisplayName -Value '{NOME_APP}'
Set-ItemProperty -Path $k -Name DisplayIcon -Value '{q(ico)}'
Set-ItemProperty -Path $k -Name InstallLocation -Value '{q(raiz)}'
Set-ItemProperty -Path $k -Name Publisher -Value '{NOME_APP}'
Set-ItemProperty -Path $k -Name UninstallString -Value '"{q(raiz / "desinstalar.bat")}"'
Set-ItemProperty -Path $k -Name NoModify -Value 1 -Type DWord
Set-ItemProperty -Path $k -Name NoRepair -Value 1 -Type DWord
"""


def atalhos(raiz: Path) -> None:
    """Atalho "Destaq" na Área de Trabalho e no Menu Iniciar (pythonw: sem janela preta) e a entrada em
    Configurações > Aplicativos instalados (só para este usuário, sem pedir administrador). Os atalhos são os
    únicos arquivos fora da pasta do app (~2 KB cada, onde o Windows guarda a Área de Trabalho). 1.7.0: troca o
    "Abrir Estudio de Cortes.bat" pelo "Abrir Destaq.bat" e o atalho antigo pelo novo (o antigo só sai depois)."""
    import subprocess
    trocar_bat(raiz)
    if os.name != "nt":
        print("   (só no Windows)")
        return
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script_atalhos(raiz)],
                       env=_env_original(), capture_output=True, text=True, timeout=120,
                       encoding=_ENCODING_PS, errors="replace")     # erro com acento não derruba a leitura
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[-300:])
    print("   Atalho Destaq criado na Área de Trabalho e no Menu Iniciar.")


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
