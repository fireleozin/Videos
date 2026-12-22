"""1.7.2 — atualização assinada (Ed25519).

Vetores da RFC 8032 (7.1), assinatura válida/inválida, versão/commit/novidades adulterados, chave de reserva,
manifesto do pacote (o do app e o do atualizador batem), os scripts de chave/assinatura com um repositório git de
teste e a TRANSIÇÃO: sem chaves no app, atualiza como antes; com chaves, versão sem assinatura válida não instala;
o atualizador recusa um pacote que não é o assinado sem trocar nada. Pares de chave gerados na hora (nunca reais).
"""
import base64
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from cortes_app import assinatura, atualizacao, atualizador

APP = Path(__file__).resolve().parents[2]
SCRIPTS = APP / "scripts"

# RFC 8032, seção 7.1 (TEST 1, 2, 3 e SHA(abc))
VETORES = [
    ("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
     "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a", "",
     "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe2"
     "4655141438e7a100b"),
    ("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
     "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c", "72",
     "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302ae"
     "eb00d291612bb0c00"),
    ("c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7",
     "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025", "af82",
     "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28"
     "dc027beceea1ec40a"),
    ("833fe62409237b9d62ec77587520911e9a759cec1d19755b7da901b96dca3d42",
     "ec172b93ad5e563bf4932c70e1245034c35467ef2efd4d64ebf819683467e2bf", hashlib.sha512(b"abc").hexdigest(),
     "dc2a4459e7369633a52b1bf277839a00201009a3efbf3ecb69bea2186c26b58909351fc9ac90b3ecfdfbc7c66431e0303dca179c138ac17"
     "ad9bef1177331a704"),
]


@pytest.mark.parametrize("sk,pk,msg,sig", VETORES)
def test_vetores_rfc8032(sk, pk, msg, sig):
    sk, pk, msg, sig = map(bytes.fromhex, (sk, pk, msg, sig))
    assert assinatura.publica_de(sk) == pk
    assert assinatura.assinar(sk, msg) == sig
    assert assinatura.verificar(pk, msg, sig)
    ruim = bytearray(sig)
    ruim[5] ^= 1
    assert not assinatura.verificar(pk, msg, bytes(ruim))
    assert not assinatura.verificar(pk, msg + b"x", sig)


def test_recusa_s_maior_que_l_e_tamanhos_errados():
    sk, pk, msg, sig = map(bytes.fromhex, VETORES[1])
    s = int.from_bytes(sig[32:], "little") + assinatura._L      # assinatura "maleável": tem que ser recusada
    assert not assinatura.verificar(pk, msg, sig[:32] + int.to_bytes(s, 32, "little"))
    assert not assinatura.verificar(pk[:31], msg, sig) and not assinatura.verificar(pk, msg, sig[:63])


def test_compativel_com_a_biblioteca_cryptography_se_existir():
    ed = pytest.importorskip("cryptography.hazmat.primitives.asymmetric.ed25519")
    semente = os.urandom(32)
    chave = ed.Ed25519PrivateKey.from_private_bytes(semente)
    msg = b"Destaq teste"
    assert assinatura.assinar(semente, msg) == chave.sign(msg)


# ------------------------------------------------------------------------------------------------ versao.sig
def _par():
    semente = os.urandom(32)
    return semente, base64.b64encode(assinatura.publica_de(semente)).decode()


VJ = {"versao": "1.7.3", "commit": "a" * 40, "data": "2027-01-05", "novidades": ["Exemplo"]}
MANIFESTO = hashlib.sha256(b"manifesto de teste").hexdigest()


def test_assinatura_valida_principal_e_reserva():
    (s1, p1), (s2, p2) = _par(), _par()
    sig = assinatura.montar_sig(VJ, MANIFESTO, s1)
    r = assinatura.conferir(VJ, sig, (p1, p2))
    assert r["ok"] and r["estado"] == "ok" and r["chave"] == "principal" and r["manifesto"] == MANIFESTO
    sig2 = assinatura.montar_sig(VJ, MANIFESTO, s2, "reserva")
    r = assinatura.conferir(VJ, sig2, (p1, p2))
    assert r["ok"] and r["chave"] == "reserva"


def test_assinatura_de_chave_desconhecida_e_recusada():
    (s1, p1), (s_outra, _p) = _par(), _par()
    r = assinatura.conferir(VJ, assinatura.montar_sig(VJ, MANIFESTO, s_outra), (p1,))
    assert not r["ok"] and r["estado"] == "invalida"


@pytest.mark.parametrize("campo,valor", [("versao", "1.7.4"), ("commit", "b" * 40), ("novidades", ["Outra coisa"]),
                                         ("data", "2027-02-01")])
def test_versao_json_adulterado(campo, valor):
    s1, p1 = _par()
    sig = assinatura.montar_sig(VJ, MANIFESTO, s1)
    adulterado = dict(VJ, **{campo: valor})
    r = assinatura.conferir(adulterado, sig, (p1,))
    assert not r["ok"] and r["estado"] == "invalida"


def test_sig_adulterado_manifesto_ou_assinatura():
    s1, p1 = _par()
    sig = assinatura.montar_sig(VJ, MANIFESTO, s1)
    for mudar in ({"manifesto": hashlib.sha256(b"outro").hexdigest()}, {"assinatura": "@@@"},
                  {"formato": "x"}, {"assinatura": base64.b64encode(b"\0" * 64).decode()}):
        assert not assinatura.conferir(VJ, dict(sig, **mudar), (p1,))["ok"]


def test_sem_sig_e_sem_chaves():
    _s, p1 = _par()
    assert assinatura.conferir(VJ, None, (p1,))["estado"] == "ausente"
    # sem chaves no app (TODO não preenchido): verificação desligada, não trava ninguém
    r = assinatura.conferir(VJ, None, ())
    assert r["ok"] and r["estado"] == "desligada"


def test_constante_das_chaves_publicas_bem_formada():
    """Quando a dona preencher CHAVES_PUBLICAS, cada uma precisa ser uma chave Ed25519 válida (32 bytes, ponto da
    curva); vazia é aceita (verificação desligada até a publicação)."""
    for pub in assinatura.CHAVES_PUBLICAS:
        b = base64.b64decode(pub, validate=True)
        assert len(b) == 32 and assinatura._descomprime(b) is not None
    assert len(assinatura.CHAVES_PUBLICAS) in (0, 2)


# ------------------------------------------------------------------------------------------------ manifesto
def _pasta_app(raiz: Path) -> Path:
    app = raiz / "app-cortes"
    (app / "cortes_app").mkdir(parents=True)
    (app / "cortes_app" / "__init__.py").write_text("", encoding="utf-8")
    (app / "cortes_app" / "x.py").write_text("print('olá')\n", encoding="utf-8")
    (app / "versao.json").write_text('{"versao": "1.7.3"}', encoding="utf-8")
    (app / "web" / "dist").mkdir(parents=True)
    (app / "web" / "dist" / "índice ç.js").write_bytes(b"\x00\x01binario")
    return app


def test_manifesto_do_app_e_do_atualizador_batem(tmp_path):
    app = _pasta_app(tmp_path)
    m = assinatura.manifesto_de_pasta(app)
    assert m == atualizador.manifesto_de_pasta(app)
    (app / "cortes_app" / "x.py").write_text("print('outro')\n", encoding="utf-8")
    assert assinatura.manifesto_de_pasta(app) != m                  # arquivo trocado
    (app / "cortes_app" / "x.py").write_text("print('olá')\n", encoding="utf-8")
    assert assinatura.manifesto_de_pasta(app) == m
    (app / "cortes_app" / "malicioso.py").write_text("x", encoding="utf-8")
    assert assinatura.manifesto_de_pasta(app) != m                  # arquivo a mais


# ------------------------------------------------------------------------------------------------ scripts
def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


def _repo_de_teste(tmp_path, chaves: tuple) -> tuple:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "teste@exemplo.invalid")
    _git(repo, "config", "user.name", "Teste")
    app = _pasta_app(repo)
    (app / "cortes_app" / "assinatura.py").write_text(f"CHAVES_PUBLICAS: tuple = {tuple(chaves)!r}\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "versão")
    commit = _git(repo, "rev-parse", "HEAD")
    (app / "versao.json").write_text(json.dumps({"versao": "1.7.3", "commit": commit, "data": "2027-01-05",
                                                 "novidades": ["Teste"]}), encoding="utf-8")
    return repo, app, commit


def _rodar(script, *args, ignorar_repo=True):
    """Os temporários dos testes ficam dentro do repositório (REGRA 0): o script ignora só o repositório do app."""
    env = dict(os.environ)
    env.pop("DESTAQ_TESTE_REPO_IGNORADO", None)
    if ignorar_repo:
        env["DESTAQ_TESTE_REPO_IGNORADO"] = str(APP.parent.resolve())
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True,
                          env=env)


def test_gerar_chaves_recusa_dentro_do_repositorio_e_imprime_so_a_publica(tmp_path):
    r = _rodar("gerar_chaves.py", "--privada", APP / "dados" / "tmp_testes" / "nao.chave", ignorar_repo=False)
    assert r.returncode == 2 and "repositório" in r.stderr
    fora = tmp_path / "cofre" / "destaq.chave"
    r = _rodar("gerar_chaves.py", "--privada", fora)
    assert r.returncode == 0, r.stderr
    semente_b64 = [ln.split(":", 1)[1].strip() for ln in fora.read_text(encoding="utf-8").splitlines()
                   if ln.startswith("ed25519-semente:")][0]
    assert semente_b64 not in r.stdout                               # a privada nunca vai para a tela
    publica = r.stdout.strip().splitlines()[-1]
    assert publica == base64.b64encode(assinatura.publica_de(base64.b64decode(semente_b64))).decode()
    assert _rodar("gerar_chaves.py", "--privada", fora).returncode == 2   # não sobrescreve


def test_assinar_versao_com_repositorio_de_teste(tmp_path):
    cofre = tmp_path / "cofre"
    r1 = _rodar("gerar_chaves.py", "--privada", cofre / "p.chave")
    r2 = _rodar("gerar_chaves.py", "--privada", cofre / "r.chave", "--nome", "reserva")
    pub1, pub2 = r1.stdout.strip().splitlines()[-1], r2.stdout.strip().splitlines()[-1]
    repo, app, commit = _repo_de_teste(tmp_path, (pub1, pub2))
    r = _rodar("assinar_versao.py", "--chave-privada", cofre / "p.chave", "--repo", repo)
    assert r.returncode == 0, r.stderr
    sig = json.loads((app / "versao.sig").read_text(encoding="utf-8"))
    vj = json.loads((app / "versao.json").read_text(encoding="utf-8"))
    conf = assinatura.conferir(vj, sig, (pub1, pub2))
    assert conf["ok"] and conf["chave"] == "principal"
    # o manifesto assinado é o mesmo que o atualizador calcula do pacote do commit (git archive = zip do GitHub)
    zipf = tmp_path / "pacote.zip"
    # sem autocrlf: o zip do GitHub sai com os bytes do commit; o git do Windows trocaria os fins de linha
    _git(repo, "-c", "core.autocrlf=false", "archive", "--format=zip", f"--prefix=dono-repo-{commit[:7]}/", "-o", str(zipf), commit)
    extr = tmp_path / "extr"
    with zipfile.ZipFile(zipf) as z:
        z.extractall(extr)
    assert atualizador.manifesto_de_pasta(next(extr.iterdir()) / "app-cortes") == conf["manifesto"]
    # reserva também assina
    r = _rodar("assinar_versao.py", "--chave-privada", cofre / "r.chave", "--repo", repo)
    assert r.returncode == 0 and json.loads((app / "versao.sig").read_text(encoding="utf-8"))["chave"] == "reserva"


def test_assinar_recusa_commit_sem_a_chave_publica(tmp_path):
    cofre = tmp_path / "cofre"
    _rodar("gerar_chaves.py", "--privada", cofre / "p.chave")
    repo, app, _ = _repo_de_teste(tmp_path, ())                       # app do commit sem CHAVES_PUBLICAS
    r = _rodar("assinar_versao.py", "--chave-privada", cofre / "p.chave", "--repo", repo)
    assert r.returncode == 2 and "CHAVES_PUBLICAS" in r.stderr and not (app / "versao.sig").exists()


# ------------------------------------------------------------------------------------------------ transição
class _Resp:
    def __init__(self, dados):
        self._d = json.dumps(dados).encode()
        self.headers = {}

    def read(self, n=-1):
        return self._d

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _servir(monkeypatch, vj, sig):
    import urllib.error

    def urlopen(req, timeout=None):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        if "versao.sig" in url:
            if sig is None:
                raise urllib.error.HTTPError(url, 404, "nao", {}, None)
            return _Resp(sig)
        return _Resp(vj)
    monkeypatch.setattr(atualizacao.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(atualizacao, "chave", lambda: "")
    monkeypatch.setattr(atualizacao, "instalada", lambda: {"versao": "1.7.2", "commit": ""})
    atualizacao._cache.update(quando=0.0, dados=None, sig=None)


@pytest.fixture
def popen(monkeypatch, tmp_path):
    chamadas = []
    monkeypatch.setattr(atualizacao.subprocess, "Popen", lambda args, **kw: chamadas.append(args))
    monkeypatch.setattr(atualizacao, "RAIZ", tmp_path)
    return chamadas


def test_transicao_sem_chaves_no_app_atualiza_como_antes(app_isolado, monkeypatch, popen):
    """(a) app sem chaves públicas (versão sem verificação / TODO vazio): versão nova sem versao.sig é oferecida e
    instalada como sempre, sem --manifesto."""
    monkeypatch.setattr(assinatura, "CHAVES_PUBLICAS", ())
    _servir(monkeypatch, VJ, None)
    info = atualizacao.verificar(forcar=True)
    assert info["ha_nova"] and info["assinatura"]["estado"] == "desligada" and not info["bloqueada"]
    atualizacao.iniciar(8765)
    assert popen and "--manifesto" not in popen[0]


def test_com_chaves_versao_assinada_instala_e_passa_o_manifesto(app_isolado, monkeypatch, popen):
    s1, p1 = _par()
    monkeypatch.setattr(assinatura, "CHAVES_PUBLICAS", (p1,))
    _servir(monkeypatch, VJ, assinatura.montar_sig(VJ, MANIFESTO, s1))
    info = atualizacao.verificar(forcar=True)
    assert info["ha_nova"] and info["assinatura"]["estado"] == "ok" and info["erro"] is None
    atualizacao.iniciar(8765)
    args = popen[0]
    assert args[args.index("--manifesto") + 1] == MANIFESTO


@pytest.mark.parametrize("caso", ["sem_sig", "chave_errada", "adulterada"])
def test_com_chaves_versao_sem_assinatura_valida_nao_instala(app_isolado, monkeypatch, popen, caso):
    (s1, p1), (s2, _p2) = _par(), _par()
    monkeypatch.setattr(assinatura, "CHAVES_PUBLICAS", (p1,))
    sig = {"sem_sig": None, "chave_errada": assinatura.montar_sig(VJ, MANIFESTO, s2),
           "adulterada": assinatura.montar_sig(dict(VJ, versao="1.7.0"), MANIFESTO, s1)}[caso]
    _servir(monkeypatch, VJ, sig)
    info = atualizacao.verificar(forcar=True)
    assert not info["ha_nova"] and info["bloqueada"] == "1.7.3"
    assert "conferência de segurança" in info["erro"] and "instalar.bat" in info["erro"]
    with pytest.raises(RuntimeError):
        atualizacao.iniciar(8765)
    assert not popen


def test_atualizador_recusa_pacote_que_nao_e_o_assinado(tmp_path, monkeypatch):
    """O zip baixado tem um arquivo diferente do assinado: nada é trocado e o resultado diz o porquê."""
    raiz = tmp_path / "CortesApp"
    app = raiz / "app"
    (app / "dados").mkdir(parents=True)
    (app / "marcador.txt").write_text("código antigo", encoding="utf-8")
    (raiz / "tmp").mkdir()
    origem = _pasta_app(tmp_path / "origem")
    manifesto_assinado = atualizador.manifesto_de_pasta(origem)
    (origem / "cortes_app" / "x.py").write_text("import os  # trocado no caminho\n", encoding="utf-8")
    zipf = tmp_path / "pacote.zip"
    with zipfile.ZipFile(zipf, "w") as z:
        for p in origem.rglob("*"):
            if p.is_file():
                z.write(p, "dono-repo-abc/app-cortes/" + p.relative_to(origem).as_posix())

    class R:
        def __enter__(self):
            self.f = open(zipf, "rb")
            return self.f

        def __exit__(self, *a):
            self.f.close()
    monkeypatch.setattr(atualizador.urllib.request, "urlopen", lambda req, timeout=None: R())
    monkeypatch.setattr(atualizador.time, "sleep", lambda s: None)
    monkeypatch.setattr(sys, "argv", ["atualizador.py", "--raiz", str(raiz), "--commit", "c" * 40, "--versao", "1.7.3",
                                      "--de", "1.7.2", "--pid", "0", "--porta", "1", "--repo", "dono/repo",
                                      "--manifesto", manifesto_assinado])
    cwd = os.getcwd()
    try:
        atualizador.main()
    finally:
        os.chdir(cwd)
    res = json.loads((app / "dados" / "ultima_atualizacao.json").read_text(encoding="utf-8"))
    assert res["ok"] is False and "não é o que foi assinado" in res["erro"]
    assert (app / "marcador.txt").read_text(encoding="utf-8") == "código antigo"
    assert not (app / "cortes_app").exists()
    assert "manifesto não confere" in (raiz / "tmp" / "atualizacao.log").read_text(encoding="utf-8")
