"""Gera um par de chaves Ed25519 para assinar as versões do Destaq (1.7.2).

    python scripts/gerar_chaves.py --privada "E:\\cofre\\destaq-principal.chave"
    python scripts/gerar_chaves.py --privada "E:\\cofre\\destaq-reserva.chave" --nome reserva

- A chave PRIVADA vai só para o arquivo indicado, que precisa ficar FORA do repositório (o repositório é público).
  O script se recusa a gravar dentro de uma pasta do git ou por cima de um arquivo que já existe.
- Só a chave PÚBLICA aparece na tela: é ela que vai em cortes_app/assinatura.py (CHAVES_PUBLICAS).
- Gere duas: a "principal" (assina as versões) e a "reserva" (guardada fora do PC: pen drive num lugar seguro,
  cofre de senhas). Se a principal se perder ou vazar, a próxima versão sai assinada pela reserva.
- Perder as DUAS = ninguém recebe mais atualização pelo app (só pelo instalar.bat). Faça cópia da privada.
"""
import argparse
import base64
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cortes_app import assinatura  # noqa: E402

CABECALHO = "# Chave PRIVADA de assinatura do Destaq (Ed25519). NUNCA no repositório, e-mail, WhatsApp ou nuvem aberta.\n"


def dentro_de_git(caminho: Path) -> Path | None:
    """Repositório git que contém `caminho` (None se nenhum). Só os testes automáticos (que rodam numa pasta dentro do
    próprio repositório, REGRA 0) ignoram UM repositório, nomeado em DESTAQ_TESTE_REPO_IGNORADO."""
    ignorado = os.environ.get("DESTAQ_TESTE_REPO_IGNORADO", "")
    for p in [caminho.parent, *caminho.parent.parents]:
        if (p / ".git").exists() and not (ignorado and p == Path(ignorado).resolve()):
            return p
    return None


def ler_privada(caminho) -> bytes:
    """A semente de 32 bytes de um arquivo gerado por este script."""
    for linha in Path(caminho).read_text(encoding="utf-8").splitlines():
        if linha.startswith("ed25519-semente:"):
            semente = base64.b64decode(linha.split(":", 1)[1].strip(), validate=True)
            if len(semente) != 32:
                break
            return semente
    raise SystemExit(f"{caminho}: não parece uma chave privada do Destaq (linha 'ed25519-semente:' faltando).")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Gera um par Ed25519 e imprime só a chave pública.")
    ap.add_argument("--privada", required=True, help="arquivo onde gravar a chave PRIVADA (fora do repositório)")
    ap.add_argument("--nome", default="principal", choices=("principal", "reserva"))
    a = ap.parse_args(argv)
    destino = Path(a.privada).expanduser().resolve()
    repo = dentro_de_git(destino)
    if repo is not None:
        print(f"Recusado: {destino} está dentro de um repositório git ({repo}). A chave privada fica FORA dele.",
              file=sys.stderr)
        return 2
    if destino.exists():
        print(f"Recusado: {destino} já existe (não sobrescrevo uma chave).", file=sys.stderr)
        return 2
    semente = os.urandom(32)
    publica = base64.b64encode(assinatura.publica_de(semente)).decode("ascii")
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(destino), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(CABECALHO)
        f.write(f"nome: {a.nome}\n")
        f.write(f"publica: {publica}\n")
        f.write(f"ed25519-semente: {base64.b64encode(semente).decode('ascii')}\n")
    print(f"Chave privada ({a.nome}) gravada em: {destino}")
    print("Chave PÚBLICA (cole em cortes_app/assinatura.py, CHAVES_PUBLICAS):")
    print(publica)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
