"""Atualizador do Destaq (antes "Estúdio de Cortes") (roda sozinho, fora do app, só com a biblioteca padrão do Python).

Passos (registro em <RAIZ>/tmp/atualizacao.log):
 1. espera o processo do app terminar de verdade (não só a porta fechar);
 2. baixa o zip do commit marcado como pronto e confere se está inteiro; 1.7.2: com --manifesto (o app conferiu a
    assinatura Ed25519 do versao.sig), confere também que o conteúdo do app-cortes/ baixado é EXATAMENTE o assinado
    (mesmo cálculo de assinatura.manifesto_de_pasta); se não for, nada é trocado;
 3. se as bibliotecas mudaram, instala ANTES de trocar qualquer coisa (se falhar, nada é trocado);
 4. troca SÓ o código, item por item (cortes_app, web, sfx...). Os dados da usuária (dados/, marca/,
    regras.md, emojis/animados, modelos/) nunca saem do lugar. O código antigo vai para
    <RAIZ>/tmp/versoes/<data>/ (guarda as 2 últimas);
 5. reabre o app e confere se ele respondeu; se não, devolve o código antigo e reabre.
"""
import argparse
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

SEM_JANELA = 0x08000000 if os.name == "nt" else 0
NUNCA_TROCAR = {"dados", "marca", "regras.md", "modelos", ".gitignore"}   # da usuária / baixado no PC
SUBPASTA_DA_USUARIA = {"emojis": "animados"}                                # emojis/animados vem do instalador


def _processo_vivo(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        h = k.OpenProcess(0x00100000 | 0x1000, False, pid)        # SYNCHRONIZE | QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            return k.WaitForSingleObject(h, 0) == 0x102            # WAIT_TIMEOUT = ainda rodando
        finally:
            k.CloseHandle(h)
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def manifesto_de_pasta(pasta: Path) -> str:
    """Cópia de assinatura.manifesto_de_pasta (este arquivo roda sozinho, só com a biblioteca padrão; um teste garante
    que os dois dão o mesmo resultado)."""
    import hashlib
    itens = []
    for raiz, _dirs, arquivos in os.walk(pasta):
        for nome in arquivos:
            arq = Path(raiz) / nome
            h = hashlib.sha256()
            with open(arq, "rb") as f:
                for bloco in iter(lambda: f.read(1024 * 1024), b""):
                    h.update(bloco)
            itens.append((arq.relative_to(pasta).as_posix(), h.hexdigest()))
    texto = "".join(f"{sha}  {cam}\n" for cam, sha in sorted(itens, key=lambda x: x[0].encode("utf-8")))
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def env_instalador() -> dict:
    """Ambiente do instalador chamado depois da troca do código. 1.6.3: o filho escreve em UTF-8 (sem isso, com a
    saída redirecionada, o Python do Windows usa a página de código antiga e os acentos chegam trocados no log, ou
    um caractere fora dela derruba o print no meio da instalação)."""
    return dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    for a in ("--raiz", "--commit", "--versao", "--de", "--pid", "--porta", "--repo"):
        ap.add_argument(a, required=True)
    ap.add_argument("--manifesto", default="")              # 1.7.2: SHA-256 do manifesto assinado (vazio = sem conferir)
    a = ap.parse_args()
    raiz = Path(a.raiz)
    app = raiz / "app"
    tmp = raiz / "tmp"
    os.chdir(tmp)                                               # nunca segurar a pasta do app
    logf = tmp / "atualizacao.log"
    backup = tmp / "versoes" / time.strftime("%Y%m%d-%H%M%S")

    def log(msg: str) -> None:
        with open(logf, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")

    def resultado(ok: bool, erro: str = "") -> None:
        alvo = app / "dados" / "ultima_atualizacao.json"
        try:
            alvo.parent.mkdir(parents=True, exist_ok=True)
            alvo.write_text(json.dumps({"de": a.de, "para": a.versao, "ok": ok, "erro": erro,
                                        "quando": time.time()}, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    def abrir_app() -> None:
        py = raiz / "venv" / "Scripts" / ("pythonw.exe" if os.name == "nt" else "python")
        if not py.exists():
            py = raiz / "venv" / "bin" / "python"
        env = dict(os.environ, CORTES_ATUALIZANDO="1")     # sem caixas de mensagem enquanto o atualizador confere
        env.pop("CORTES_GH_TOKEN", None)                    # a chave não vai para o app nem para outros programas
        subprocess.Popen([str(py), "-m", "cortes_app.inicio"], cwd=str(app), creationflags=SEM_JANELA, env=env,
                         close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)

    def respondeu(segundos: int = 120) -> bool:
        fim = time.time() + segundos
        while time.time() < fim:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{a.porta}/api/saude", timeout=2) as r:
                    d = json.loads(r.read())
                    if d.get("app") == "estudio-de-cortes" and d.get("versao") == a.versao:
                        return True
            except Exception:
                pass
            time.sleep(2)
        return False

    def mover(origem: Path, destino: Path) -> None:
        """os.replace com novas tentativas (antivírus e o Explorador seguram arquivos por alguns segundos)."""
        for i in range(20):
            try:
                destino.parent.mkdir(parents=True, exist_ok=True)
                os.replace(origem, destino)
                return
            except OSError:
                if i == 19:
                    raise
                time.sleep(1.5)

    def fechar_app_novo() -> None:
        try:
            info = json.loads((app / "dados" / "app.pid").read_text())
            pid = int(info["pid"] if isinstance(info, dict) else info)
            if pid != int(a.pid) and _processo_vivo(pid):
                if os.name == "nt":
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True,
                                   creationflags=SEM_JANELA)
                else:
                    os.kill(pid, 9)
        except Exception:
            pass

    log(f"===== atualizando {a.de} -> {a.versao} ({a.commit[:10]}) =====")
    # 1) espera o processo do app sair. Ele já entregou a vez (pediu esta atualização) e o servidor dele já parou:
    #    se em 60 s ainda estiver vivo, travou ao fechar (ex.: ícone da bandeja) e é encerrado. Só ele, sem /T:
    #    vídeo ou análise rodando em segundo plano não são tocados. Se nem assim sair, não mexe em nada.
    fim = time.time() + 60
    while _processo_vivo(int(a.pid)) and time.time() < fim:
        time.sleep(1)
    if _processo_vivo(int(a.pid)):
        log("o app não fechou em 60 s; encerrando o processo antigo")
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/PID", str(a.pid)], capture_output=True, creationflags=SEM_JANELA)
            else:
                os.kill(int(a.pid), 9)
        except Exception as e:
            log(f"não consegui encerrar o processo antigo: {e}")
        fim = time.time() + 20
        while _processo_vivo(int(a.pid)) and time.time() < fim:
            time.sleep(1)
    if _processo_vivo(int(a.pid)):
        log("o app não fechou; atualização cancelada (nada foi trocado)")
        resultado(False, "O app não fechou a tempo. Feche pelo ícone perto do relógio (Sair) e tente de novo.")
        return
    time.sleep(2)

    trocados: list = []
    try:
        # 2) baixa e extrai
        zipf = tmp / "atualizacao.zip"
        token = os.environ.get("CORTES_GH_TOKEN", "").strip()
        url = (f"https://api.github.com/repos/{a.repo}/zipball/{a.commit}" if token
               else f"https://codeload.github.com/{a.repo}/zip/{a.commit}")
        for tentativa in range(4):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "EstudioDeCortes"})
                if token:      # só no GitHub: o redirecionamento para o download leva uma chave temporária própria
                    req.add_unredirected_header("Authorization", f"Bearer {token}")
                with urllib.request.urlopen(req, timeout=120) as r, open(zipf, "wb") as f:
                    shutil.copyfileobj(r, f, 1024 * 1024)
                with zipfile.ZipFile(zipf) as z:
                    if z.testzip() is not None:
                        raise OSError("zip corrompido")
                break
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 404):          # chave errada/vencida/sem acesso: não adianta repetir
                    raise RuntimeError("O GitHub recusou a chave (errada, vencida ou sem acesso). "
                                       "Cole uma chave nova em Configurações › Atualizações.") from e
                log(f"download falhou (GitHub {e.code}); tentando de novo")
                if tentativa == 3:
                    raise RuntimeError("Não consegui baixar a atualização. Tente mais tarde.") from e
                time.sleep(5 * (tentativa + 1))
            except Exception as e:
                log(f"download falhou ({e}); tentando de novo")
                if tentativa == 3:
                    raise RuntimeError("Não consegui baixar a atualização. Confira a internet.") from e
                time.sleep(5 * (tentativa + 1))
        extr = tmp / "atualizacao"
        shutil.rmtree(extr, ignore_errors=True)
        with zipfile.ZipFile(zipf) as z:
            z.extractall(extr)
        nova = next((p / "app-cortes" for p in extr.iterdir() if (p / "app-cortes" / "cortes_app").is_dir()), None)
        if nova is None:
            raise RuntimeError("O pacote da atualização veio incompleto.")
        if a.manifesto:
            obtido = manifesto_de_pasta(nova)
            if obtido != a.manifesto.strip().lower():
                log(f"manifesto não confere: esperado {a.manifesto[:16]}…, baixado {obtido[:16]}…")
                raise RuntimeError("O pacote baixado não é o que foi assinado (pode ter sido alterado no caminho). "
                                   "Nada foi trocado. Tente de novo mais tarde; se continuar, avise quem te passou o app.")
            log("assinatura conferida: o pacote é exatamente o assinado")
        log("pacote baixado e conferido")

        # 3) bibliotecas novas, antes de trocar qualquer coisa
        req_nova, req_velha = nova / "requirements.txt", app / "requirements.txt"
        if not req_velha.exists() or req_nova.read_bytes() != req_velha.read_bytes():
            uv = raiz / "ferramentas" / "uv" / ("uv.exe" if os.name == "nt" else "uv")
            pyv = raiz / "venv" / "Scripts" / "python.exe"
            log("instalando bibliotecas novas")
            env_uv = {k: v for k, v in os.environ.items() if k != "CORTES_GH_TOKEN"}
            r = subprocess.run([str(uv), "pip", "install", "--python", str(pyv), "-r", str(req_nova)],
                               capture_output=True, text=True, creationflags=SEM_JANELA, timeout=1800, env=env_uv)
            log(r.stdout[-2000:] + r.stderr[-2000:])
            if r.returncode != 0:
                raise RuntimeError("Não consegui instalar as bibliotecas da versão nova (o código não foi trocado).")

        # 4) troca só o código, item por item
        for item in sorted(nova.iterdir()):
            if item.name in NUNCA_TROCAR:
                continue
            atual = app / item.name
            guardado = backup / item.name
            if atual.exists():
                mover(atual, guardado)
            trocados.append(item.name)
            mover(item, atual)
            sub = SUBPASTA_DA_USUARIA.get(item.name)
            if sub and (guardado / sub).exists():                 # devolve emojis/animados
                if (atual / sub).exists():
                    shutil.rmtree(atual / sub, ignore_errors=True)
                mover(guardado / sub, atual / sub)
        if not (app / "regras.md").exists() and (nova / "regras.md").exists():
            shutil.copy2(nova / "regras.md", app / "regras.md")
        for bat, nome in (("instalar.bat", "instalar.bat"), ("iniciar.bat", "Abrir Destaq.bat"),
                          ("entrar_claude.bat", "Entrar no Claude.bat"), ("desinstalar.bat", "desinstalar.bat")):
            if (app / bat).exists():
                try:
                    shutil.copy2(app / bat, raiz / nome)
                except OSError:
                    pass
        if (raiz / "Abrir Destaq.bat").exists():                  # 1.7.0: o .bat com o nome antigo sai
            try:
                (raiz / "Abrir Estudio de Cortes.bat").unlink(missing_ok=True)
            except OSError:
                pass
        (raiz / "versao_instalada.json").write_text(
            json.dumps({"versao": a.versao, "commit": a.commit, "quando": time.time()}), encoding="utf-8")
        log(f"código trocado ({', '.join(trocados)}); ferramentas e atalhos")

        # ferramentas novas e atalho (não impedem a atualização se falharem)
        pyv = raiz / "venv" / "Scripts" / "python.exe"
        env_filho = env_instalador()
        for extra in (([], ["--atalhos"]) if os.name == "nt" else ()):
            try:
                r = subprocess.run([str(pyv), "-m", "cortes_app.instalador", str(raiz), *extra], cwd=str(app), env=env_filho,
                                   capture_output=True, text=True, encoding="utf-8", errors="replace",
                                   creationflags=SEM_JANELA, timeout=1800)
                log(((r.stdout or "") + (r.stderr or ""))[-1500:])
            except Exception as e:
                log(f"instalador {extra}: {e}")

        # 5) reabre e confere
        resultado(True)
        abrir_app()
        if respondeu():
            log("app novo respondeu: atualização concluída")
            zipf.unlink(missing_ok=True)
            shutil.rmtree(extr, ignore_errors=True)
            versoes = sorted((tmp / "versoes").iterdir()) if (tmp / "versoes").exists() else []
            for velha in versoes[:-2]:                            # guarda só as 2 últimas
                shutil.rmtree(velha, ignore_errors=True)
            return
        log("o app novo não respondeu: voltando para a versão anterior")
        fechar_app_novo()
        time.sleep(3)
        raise RuntimeError("A versão nova não abriu; o app voltou para a versão anterior.")
    except Exception as e:
        log(f"ERRO: {e}")
        # devolve o código antigo, item por item (os dados nunca saíram do lugar)
        for nome in reversed(trocados):
            try:
                guardado = backup / nome
                atual = app / nome
                if not guardado.exists():
                    continue
                sub = SUBPASTA_DA_USUARIA.get(nome)
                if sub and (atual / sub).exists() and not (guardado / sub).exists():
                    mover(atual / sub, guardado / sub)
                falhou = tmp / "versao_que_falhou" / nome
                shutil.rmtree(falhou, ignore_errors=True)
                if atual.exists():
                    mover(atual, falhou)
                mover(guardado, atual)
            except Exception as e2:
                log(f"não consegui devolver {nome}: {e2}")
        if trocados:
            (raiz / "versao_instalada.json").write_text(json.dumps({"versao": a.de, "commit": ""}), encoding="utf-8")
        resultado(False, str(e)[:300])
        if (app / "cortes_app").is_dir():
            abrir_app()


if __name__ == "__main__":
    main()
