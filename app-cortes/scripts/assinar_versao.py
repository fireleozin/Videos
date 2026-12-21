"""Assina a versão marcada no versao.json e grava o versao.sig ao lado dele (1.7.2).

    python scripts/assinar_versao.py --chave-privada "E:\\cofre\\destaq-principal.chave"
    python scripts/assinar_versao.py --chave-privada ... --conferir-github     (baixa o zip do GitHub e confere)

Passo a passo da publicação (também no LEIAME, "Atualização assinada"):
 1. commit da versão (código pronto) -> anote o sha;
 2. atualize app-cortes/versao.json com a versão e esse commit;
 3. rode este script (ele lê o versao.json, monta o manifesto do app-cortes/ NAQUELE commit direto do git e assina);
 4. commit do versao.json + versao.sig juntos e push.

O script se recusa a assinar se:
 - a chave privada estiver dentro do repositório;
 - o commit do versao.json não existir neste repositório;
 - o app daquele commit não trouxer, em CHAVES_PUBLICAS, a chave pública desta chave privada (quem instalar essa
   versão não conseguiria conferir a próxima).
"""
import argparse
import ast
import base64
import io
import json
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
from cortes_app import assinatura  # noqa: E402
from gerar_chaves import dentro_de_git, ler_privada  # noqa: E402

SUBPASTA = "app-cortes"


def git(repo: Path, *args, entrada: bytes | None = None) -> bytes:
    r = subprocess.run(["git", "-C", str(repo), *args], input=entrada, capture_output=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} falhou: {r.stderr.decode('utf-8', 'replace').strip()}")
    return r.stdout


def itens_do_commit(repo: Path, commit: str, subpasta: str = SUBPASTA) -> list:
    """[(caminho relativo à subpasta, sha256)] de todos os arquivos da subpasta naquele commit, lidos do git."""
    import hashlib
    saida = git(repo, "ls-tree", "-r", "-z", "--full-tree", commit, "--", subpasta)
    entradas = []
    for reg in saida.split(b"\0"):
        if not reg:
            continue
        meta, caminho = reg.split(b"\t", 1)
        modo, tipo, sha = meta.split(b" ")
        if tipo != b"blob":                    # submódulo: o zip do GitHub não traz o conteúdo
            continue
        entradas.append((caminho.decode("utf-8"), sha.decode("ascii")))
    if not entradas:
        raise SystemExit(f"O commit {commit} não tem a pasta {subpasta}/.")
    lote = "".join(f"{sha}\n" for _, sha in entradas).encode("ascii")
    bruto = git(repo, "cat-file", "--batch", entrada=lote)
    itens, pos = [], 0
    prefixo = subpasta.rstrip("/") + "/"
    for caminho, sha in entradas:
        fim_cab = bruto.index(b"\n", pos)
        tam = int(bruto[pos:fim_cab].split(b" ")[2])
        conteudo = bruto[fim_cab + 1: fim_cab + 1 + tam]
        pos = fim_cab + 1 + tam + 1
        itens.append((caminho[len(prefixo):], hashlib.sha256(conteudo).hexdigest()))
    return itens


def chaves_do_commit(repo: Path, commit: str) -> tuple:
    """CHAVES_PUBLICAS do cortes_app/assinatura.py daquele commit (lido como texto, sem executar)."""
    try:
        fonte = git(repo, "show", f"{commit}:{SUBPASTA}/cortes_app/assinatura.py").decode("utf-8")
    except SystemExit:
        return ()
    for no in ast.walk(ast.parse(fonte)):
        alvo = None
        if isinstance(no, ast.AnnAssign) and isinstance(no.target, ast.Name):
            alvo, valor = no.target.id, no.value
        elif isinstance(no, ast.Assign) and len(no.targets) == 1 and isinstance(no.targets[0], ast.Name):
            alvo, valor = no.targets[0].id, no.value
        if alvo == "CHAVES_PUBLICAS":
            return tuple(ast.literal_eval(valor))
    return ()


def conferir_zip_github(repo_github: str, commit: str, manifesto: str) -> None:
    url = f"https://codeload.github.com/{repo_github}/zip/{commit}"
    print(f"Baixando {url} para conferir…")
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Destaq-assinatura"}),
                                timeout=300) as r:
        dados = r.read()
    import hashlib
    itens = []
    with zipfile.ZipFile(io.BytesIO(dados)) as z:
        for info in z.infolist():
            partes = info.filename.split("/", 1)
            if info.is_dir() or len(partes) < 2 or not partes[1].startswith(SUBPASTA + "/"):
                continue
            itens.append((partes[1][len(SUBPASTA) + 1:], hashlib.sha256(z.read(info)).hexdigest()))
    obtido = assinatura.manifesto_de_itens(itens)
    if obtido != manifesto:
        raise SystemExit(f"ATENÇÃO: o zip do GitHub NÃO bate com o manifesto do git ({obtido[:16]}… ≠ "
                         f"{manifesto[:16]}…). Não publique: o atualizador recusaria esta versão.")
    print("Zip do GitHub confere com o manifesto assinado.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Gera o versao.sig da versão marcada no versao.json.")
    ap.add_argument("--chave-privada", required=True, help="arquivo da chave PRIVADA (fora do repositório)")
    ap.add_argument("--repo", default=str(AQUI.parent.parent), help="raiz do repositório git (padrão: este)")
    ap.add_argument("--versao-json", default="", help="padrão: <repo>/app-cortes/versao.json")
    ap.add_argument("--saida", default="", help="padrão: versao.sig ao lado do versao.json")
    ap.add_argument("--conferir-github", default="", metavar="DONO/REPO",
                    help="baixa o zip do commit no GitHub e confere com o manifesto (ex.: fireleozin/Videos)")
    a = ap.parse_args(argv)
    repo = Path(a.repo).resolve()
    privada = Path(a.chave_privada).expanduser().resolve()
    if dentro_de_git(privada) is not None:
        print(f"Recusado: a chave privada ({privada}) está dentro de um repositório git. Tire de lá.", file=sys.stderr)
        return 2
    semente = ler_privada(privada)
    publica = base64.b64encode(assinatura.publica_de(semente)).decode("ascii")
    vj_arq = Path(a.versao_json) if a.versao_json else repo / SUBPASTA / "versao.json"
    vj = json.loads(vj_arq.read_text(encoding="utf-8-sig"))
    versao, commit = str(vj.get("versao") or ""), str(vj.get("commit") or "").lower()
    if not versao or len(commit) != 40:
        print("Recusado: o versao.json precisa ter a versão e o commit completo (40 letras).", file=sys.stderr)
        return 2
    git(repo, "cat-file", "-e", f"{commit}^{{commit}}")
    chaves = chaves_do_commit(repo, commit)
    if publica not in chaves:
        print("Recusado: o app do commit " + commit[:10] + " não traz esta chave pública em CHAVES_PUBLICAS "
              f"(cortes_app/assinatura.py). Quem instalar essa versão não conseguiria conferir a próxima.\n"
              f"Chave pública desta privada: {publica}", file=sys.stderr)
        return 2
    # quem está na versão publicada ANTES desta confere com as chaves DAQUELA versão (troca de chave: assine com uma
    # chave que a versão anterior já conhecia, normalmente a reserva)
    try:
        anterior = json.loads(git(repo, "show", f"HEAD:{SUBPASTA}/versao.json").decode("utf-8-sig"))
    except (SystemExit, ValueError):
        anterior = {}
    ant_commit = str(anterior.get("commit") or "").lower()
    if len(ant_commit) == 40 and ant_commit != commit:
        chaves_ant = chaves_do_commit(repo, ant_commit)
        if chaves_ant and publica not in chaves_ant:
            print(f"Recusado: quem está na {anterior.get('versao')} só confere com as chaves daquela versão, e esta "
                  "chave não está lá. Assine com uma chave que ela conhece (a reserva, numa troca de chave).",
                  file=sys.stderr)
            return 2
    nome = assinatura.NOMES_CHAVES[chaves.index(publica)] if chaves.index(publica) < 2 else "outra"
    manifesto = assinatura.manifesto_de_itens(itens_do_commit(repo, commit))
    sig = assinatura.montar_sig(vj, manifesto, semente, nome)
    conf = assinatura.conferir(vj, sig, chaves)
    if not conf["ok"]:
        print(f"Erro interno: a assinatura recém-feita não confere ({conf['motivo']}).", file=sys.stderr)
        return 3
    if a.conferir_github:
        conferir_zip_github(a.conferir_github, commit, manifesto)
    saida = Path(a.saida) if a.saida else vj_arq.with_name("versao.sig")
    saida.write_text(json.dumps(sig, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"versao.sig gravado em {saida}: versão {versao}, commit {commit[:10]}, chave {nome}, "
          f"manifesto {manifesto[:16]}…")
    print("Agora: git add app-cortes/versao.json app-cortes/versao.sig, commit e push (os dois juntos).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
