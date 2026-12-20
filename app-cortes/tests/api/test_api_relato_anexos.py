"""Relatar problema com anexos (prints colados, arquivos): pasta do relato, .zip, nomes perigosos, limites e limpeza.
Só arquivos sintéticos (bytes gerados aqui), nunca mídia real."""
import io
import time
import zipfile

from cortes_app import config, diagnostico as dg

PNG = b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 8      # "print" sintético


def _enviar(cliente, arquivos, descricao="travou no 40%"):
    return cliente.post("/api/diagnostico/relato", data={"descricao": descricao},
                        files=[("anexos", (n, io.BytesIO(b), "application/octet-stream")) for n, b in arquivos])


def test_relato_com_anexos_cria_pasta_e_zip(cliente):
    r = _enviar(cliente, [("print_1.png", PNG), ("log do app.txt", b"linha 1\nlinha 2\n")])
    assert r.status_code == 200, r.text
    j = r.json()
    pasta = config.DADOS / "relatos" / j["id"]
    assert (pasta / "relato.txt").is_file()
    assert (pasta / "anexos" / "print_1.png").read_bytes() == PNG
    assert [a["nome"] for a in j["anexos"]] == ["print_1.png", "log do app.txt"]
    assert j["anexos"][0]["tipo"] == "imagem" and j["anexos"][1]["tipo"] == "arquivo"
    txt = (pasta / "relato.txt").read_text(encoding="utf-8")
    assert "travou no 40%" in txt and "anexos/print_1.png" in txt and "Anexos (2)" in txt
    assert "anexos/print_1.png" in j["texto"]
    with zipfile.ZipFile(pasta / j["zip"]) as z:
        nomes = set(z.namelist())
        assert {f"{j['id']}/relato.txt", f"{j['id']}/anexos/print_1.png", f"{j['id']}/anexos/log do app.txt"} <= nomes
        assert z.read(f"{j['id']}/anexos/print_1.png") == PNG


def test_relato_sem_anexos_json_continua(cliente):
    r = cliente.post("/api/diagnostico/relato", json={"descricao": "sem print"})
    assert r.status_code == 200
    j = r.json()
    assert j["anexos"] == [] and "(nenhum)" in j["texto"]
    assert (config.DADOS / "relatos" / j["id"] / j["zip"]).is_file()


def test_nomes_perigosos_ficam_dentro_da_pasta(cliente):
    r = _enviar(cliente, [("..\\..\\x.png", PNG), ("CON.png", PNG), ("../../y.png", PNG), ("a<b>:c?.webp", PNG),
                          ("x.png", PNG)])
    assert r.status_code == 200, r.text
    j = r.json()
    nomes = [a["nome"] for a in j["anexos"]]
    assert nomes == ["x.png", "_CON.png", "y.png", "a_b__c_.webp", "x_2.png"]
    anexos = config.DADOS / "relatos" / j["id"] / "anexos"
    assert sorted(p.name for p in anexos.iterdir()) == sorted(nomes)
    assert not (config.DADOS / "x.png").exists() and not (config.DADOS / "relatos" / "x.png").exists()


def test_extensao_proibida(cliente):
    antes = set((config.DADOS / "relatos").glob("relato_*")) if (config.DADOS / "relatos").exists() else set()
    r = _enviar(cliente, [("print.png", PNG), ("programa.exe", b"MZ" + b"\0" * 100)])
    assert r.status_code == 415 and "programa.exe" in r.json()["detail"]
    r = _enviar(cliente, [("sem_extensao", b"abc")])
    assert r.status_code == 415
    depois = set((config.DADOS / "relatos").glob("relato_*"))
    assert depois == antes, "relato recusado não deixa pasta pela metade"


def test_limites(cliente, monkeypatch):
    r = _enviar(cliente, [(f"p{i}.png", PNG) for i in range(7)])
    assert r.status_code == 400 and "6 anexos" in r.json()["detail"]
    r = _enviar(cliente, [("grande.png", b"\0" * (dg.LIMITE_IMAGEM + 1))])
    assert r.status_code == 413 and "10 MB" in r.json()["detail"]
    r = _enviar(cliente, [("vazio.png", b"")])
    assert r.status_code == 400 and "vazio" in r.json()["detail"]
    # total: baixa os limites para não gerar 60 MB no teste
    monkeypatch.setattr(dg, "LIMITE_TOTAL", 3000)
    r = _enviar(cliente, [("a.png", PNG), ("b.png", PNG)])            # 2 × 2056 bytes > 3000
    assert r.status_code == 413 and "máximo" in r.json()["detail"]


def test_audio_e_video_aceitos(cliente):
    r = _enviar(cliente, [("gravacao.m4a", b"\0" * 500), ("voz.opus", b"\1" * 300), ("tela.mp4", b"\2" * 400),
                          ("Áudio WhatsApp.3ga", b"\3" * 50), ("erro.pdf", b"%PDF-1.4"), ("pacote.zip", b"PK\5\6" + b"\0" * 18)])
    assert r.status_code == 200, r.text
    assert len(r.json()["anexos"]) == 6


def test_abrir_relato(cliente):
    j = _enviar(cliente, [("print_1.png", PNG)]).json()
    r = cliente.post(f"/api/diagnostico/relato/{j['id']}/abrir")
    assert r.status_code == 200 and r.json()["caminho"].endswith(j["id"])
    assert cliente.post("/api/diagnostico/relato/relato_20000101_000000/abrir").status_code == 404
    assert cliente.post("/api/diagnostico/relato/..%5C..%5Cdados/abrir").status_code in (404, 405)
    assert cliente.post("/api/diagnostico/relato/lotes/abrir").status_code == 404


def test_limpeza_guarda_30_incluindo_formato_antigo(cliente):
    base = config.DADOS / "relatos"
    base.mkdir(parents=True, exist_ok=True)
    import shutil
    for p in base.glob("relato_*"):
        shutil.rmtree(p) if p.is_dir() else p.unlink()
    for i in range(20):                                  # formato antigo: .txt soltos
        (base / f"relato_2020010{i // 10}_{i:06d}.txt").write_text("velho", encoding="utf-8")
    for i in range(15):                                  # formato novo: pasta com .zip
        p = base / f"relato_20210101_{i:06d}"
        (p / "anexos").mkdir(parents=True)
        (p / f"{p.name}.zip").write_bytes(b"PK")
    (base / "relato_20190101_000000.zip").write_bytes(b"PK")     # .zip solto antigo
    (base / "outra_coisa.txt").write_text("não mexe", encoding="utf-8")
    j = _enviar(cliente, [("print_1.png", PNG)]).json()
    restantes = sorted(p.name for p in base.glob("relato_*"))
    assert len(restantes) == 30
    assert j["id"] in restantes
    assert not (base / "relato_20190101_000000.zip").exists()
    assert sum(1 for n in restantes if n.endswith(".txt")) == 14      # 20 antigos - 6 apagados
    assert (base / "outra_coisa.txt").exists()


def test_dois_relatos_no_mesmo_segundo(cliente, monkeypatch):
    original = time.strftime
    monkeypatch.setattr(time, "strftime", lambda f, *a: "relato_20991231_235959" if f.startswith("relato_")
                        else original(f, *a))
    a = _enviar(cliente, [("p.png", PNG)]).json()
    b = _enviar(cliente, [("p.png", PNG)]).json()
    assert a["id"] == "relato_20991231_235959" and b["id"] == "relato_20991231_235959_2"
