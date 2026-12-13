"""Atualizador do Estúdio de Cortes (roda sozinho, fora do app, só com a biblioteca padrão do Python).

Passos (registro em <RAIZ>/tmp/atualizacao.log):
 1. espera o app fechar;
 2. baixa o zip do commit marcado como pronto e confere se está inteiro;
 3. se as bibliotecas mudaram, instala ANTES de trocar qualquer coisa (se falhar, nada é trocado);
 4. troca a pasta app inteira de uma vez (app -> app.antigo, nova -> app) e devolve os dados da usuária
    (dados/, marca/, regras.md, emojis/animados) para a pasta nova;
 5. reabre o app e confere se ele respondeu; se não, volta para a versão anterior e reabre a antiga.
"""
import argparse
import json
import os
import shutil
import subprocess
import time
import urllib.request
import zipfile
from pathlib import Path

SEM_JANELA = 0x08000000 if os.name == "nt" else 0
# o que é da usuária (ou baixado pelo instalador) e nunca vem do GitHub
DA_USUARIA = ["dados", "marca", "regras.md", "emojis/animados", "modelos"]


def main() -> None:
    ap = argparse.ArgumentParser()
    for a in ("--raiz", "--commit", "--versao", "--de", "--pid", "--porta", "--repo"):
        ap.add_argument(a, required=True)
    a = ap.parse_args()
    raiz = Path(a.raiz)
    app, antigo, nova = raiz / "app", raiz / "app.antigo", raiz / "tmp" / "app.novo"
    logf = raiz / "tmp" / "atualizacao.log"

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
        subprocess.Popen([str(py), "-m", "cortes_app.inicio"], cwd=str(app), creationflags=SEM_JANELA,
                         close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)

    def respondeu(segundos: int = 90) -> bool:
        fim = time.time() + segundos
        while time.time() < fim:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{a.porta}/api/saude", timeout=2) as r:
                    if json.loads(r.read()).get("app") == "estudio-de-cortes":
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

    log(f"===== atualizando {a.de} -> {a.versao} ({a.commit[:10]}) =====")
    # 1) espera o app fechar (até 2 min)
    fim = time.time() + 120
    while time.time() < fim:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{a.porta}/api/saude", timeout=1)
            time.sleep(1)
        except Exception:
            break
    time.sleep(2)

    try:
        # 2) baixa e extrai
        zipf = raiz / "tmp" / "atualizacao.zip"
        url = f"https://codeload.github.com/{a.repo}/zip/{a.commit}"
        for tentativa in range(4):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "EstudioDeCortes"})
                with urllib.request.urlopen(req, timeout=120) as r, open(zipf, "wb") as f:
                    shutil.copyfileobj(r, f, 1024 * 1024)
                with zipfile.ZipFile(zipf) as z:
                    if z.testzip() is not None:
                        raise OSError("zip corrompido")
                break
            except Exception as e:
                log(f"download falhou ({e}); tentando de novo")
                if tentativa == 3:
                    raise RuntimeError("Não consegui baixar a atualização. Confira a internet.") from e
                time.sleep(5 * (tentativa + 1))
        extr = raiz / "tmp" / "atualizacao"
        shutil.rmtree(extr, ignore_errors=True)
        shutil.rmtree(nova, ignore_errors=True)
        with zipfile.ZipFile(zipf) as z:
            z.extractall(extr)
        pacote = next((p / "app-cortes" for p in extr.iterdir() if (p / "app-cortes" / "cortes_app").is_dir()), None)
        if pacote is None:
            raise RuntimeError("O pacote da atualização veio incompleto.")
        mover(pacote, nova)
        log("pacote baixado e conferido")

        # 3) bibliotecas novas, antes de trocar qualquer coisa
        req_nova, req_velha = nova / "requirements.txt", app / "requirements.txt"
        if not req_velha.exists() or req_nova.read_bytes() != req_velha.read_bytes():
            uv = raiz / "ferramentas" / "uv" / ("uv.exe" if os.name == "nt" else "uv")
            pyv = raiz / "venv" / "Scripts" / "python.exe"
            log("instalando bibliotecas novas")
            r = subprocess.run([str(uv), "pip", "install", "--python", str(pyv), "-r", str(req_nova)],
                               capture_output=True, text=True, creationflags=SEM_JANELA, timeout=1800)
            log(r.stdout[-2000:] + r.stderr[-2000:])
            if r.returncode != 0:
                raise RuntimeError("Não consegui instalar as bibliotecas da versão nova (nada foi trocado).")

        # 4) troca a pasta inteira e devolve o que é da usuária
        if antigo.exists():
            shutil.rmtree(antigo, ignore_errors=True)
        mover(app, antigo)
        try:
            mover(nova, app)
            for item in DA_USUARIA:
                de = antigo / item
                if de.exists():
                    para = app / item
                    if para.exists():
                        shutil.rmtree(para) if para.is_dir() else para.unlink()
                    mover(de, para)
            for bat, nome in (("instalar.bat", "instalar.bat"), ("iniciar.bat", "Abrir Estudio de Cortes.bat"),
                              ("entrar_claude.bat", "Entrar no Claude.bat")):
                if (app / bat).exists():
                    shutil.copy2(app / bat, raiz / nome)
        except Exception:
            log("falhou ao trocar a pasta; voltando a anterior")
            if app.exists() and antigo.exists():
                for item in DA_USUARIA:               # devolve os dados para a pasta antiga antes de voltar
                    if (app / item).exists() and not (antigo / item).exists():
                        mover(app / item, antigo / item)
                shutil.rmtree(app, ignore_errors=True)
            if antigo.exists() and not app.exists():
                mover(antigo, app)
            raise
        (raiz / "versao_instalada.json").write_text(
            json.dumps({"versao": a.versao, "commit": a.commit, "quando": time.time()}), encoding="utf-8")
        resultado(True)
        log("arquivos trocados; reabrindo")

        # 5) reabre e confere
        abrir_app()
        if respondeu():
            log("app novo respondeu: atualização concluída")
            for p in (zipf,):
                p.unlink(missing_ok=True)
            shutil.rmtree(extr, ignore_errors=True)
            return
        log("o app novo não respondeu: voltando para a versão anterior")
        try:                                          # fecha o app novo que não respondeu (pid gravado por ele)
            pid = int((app / "dados" / "app.pid").read_text().strip())
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True,
                               creationflags=SEM_JANELA)
            else:
                os.kill(pid, 9)
        except Exception:
            pass
        time.sleep(3)
        falhou = raiz / "tmp" / "app.falhou"
        shutil.rmtree(falhou, ignore_errors=True)
        for item in DA_USUARIA:
            if (app / item).exists():
                if (antigo / item).exists():
                    shutil.rmtree(antigo / item) if (antigo / item).is_dir() else (antigo / item).unlink()
                mover(app / item, antigo / item)
        mover(app, falhou)
        mover(antigo, app)
        (raiz / "versao_instalada.json").write_text(json.dumps({"versao": a.de, "commit": ""}), encoding="utf-8")
        resultado(False, "A versão nova não abriu; o app voltou para a versão anterior.")
        abrir_app()
    except Exception as e:
        log(f"ERRO: {e}")
        resultado(False, str(e)[:300])
        if (app / "cortes_app").is_dir():
            abrir_app()


if __name__ == "__main__":
    main()
