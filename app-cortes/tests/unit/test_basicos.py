"""Testes rápidos que não precisam de FFmpeg: todos os módulos importam, privacidade (•••), pausas, tom de voz
(_f0) e regras do repositório (Regra 0, nada de mídia ou dados pessoais versionados)."""
import importlib
import pkgutil
import re
from pathlib import Path

import numpy as np
import pytest

import cortes_app
from cortes_app import pausas, privacidade, vozes

APP = Path(cortes_app.__file__).resolve().parent.parent
MODULOS = sorted(m.name for m in pkgutil.iter_modules(cortes_app.__path__)
                 if m.name not in {"janela", "inicio", "instalador"})   # abrem janela/instalam: testados à parte


@pytest.mark.parametrize("nome", MODULOS)
def test_modulo_importa(nome):
    importlib.import_module(f"cortes_app.{nome}")


def test_modulos_de_janela_existem():
    for nome in ("janela", "inicio", "instalador"):
        assert (APP / "cortes_app" / f"{nome}.py").exists()
        compile((APP / "cortes_app" / f"{nome}.py").read_text(encoding="utf-8"), nome, "exec")


# ---------------------------------------------------------------- privacidade
def _pal(texto):
    return [[i * 0.5, i * 0.5 + 0.4, w, 0.9] for i, w in enumerate(texto.split())]


@pytest.mark.parametrize("texto,tipo", [
    ("deixa eu na rua Horácio de Carvalho, 160 por favor", "endereço"),
    ("meu número é 11 91234-5678 tá", "telefone"),
    ("o cpf 123.456.789-09 aqui", "cpf"),
    ("a placa ABC1D23 do carro", "placa"),
    ("cep 13010-000 ali", "cep"),
    ("desembarque de Mariana agora", "nome"),
])
def test_privacidade_acha_dado_pessoal(texto, tipo):
    tr = privacidade.trechos_sensiveis(_pal(texto))
    assert tr and tr[0][2] == tipo
    assert privacidade.dentro(tr[0][0] + 0.06, tr)


def test_privacidade_fala_normal_fica():
    assert privacidade.trechos_sensiveis(_pal("hoje eu fiz trezentos reais na rua")) == []
    assert privacidade.trechos_sensiveis([]) == []


# ---------------------------------------------------------------- pausas
def test_pausas_tira_silencio_longo():
    pal = [[0.0, 0.4, "oi", .9], [0.5, 0.9, "tudo", .9], [1.0, 1.4, "bem", .9],
           [5.0, 5.4, "vamos", .9], [5.5, 5.9, "lá", .9]]
    ints = pausas.intervalos(0.0, 6.0, pal, None, max_pausa=0.6)
    total = sum(b - a for a, b in ints)
    assert total < 4.0 and ints[0][0] == 0.0, ints
    assert all(b > a for a, b in ints)
    assert pausas.mapear(5.2, ints) is not None and pausas.mapear(3.0, ints) is None
    assert "between(t," in pausas.expr_select(ints, 0.0)


def test_pausas_cena_sem_fala_fica_inteira():
    assert pausas.intervalos(0, 10, [], None) == [(0, 10)]


# ---------------------------------------------------------------- tom de voz (sem FFmpeg)
SR = 16000


def voz(f0, dur, ruido=0.02, seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(int(dur * SR)) / SR
    fase = 2 * np.pi * np.cumsum(f0 * (1 + 0.02 * np.sin(2 * np.pi * 5 * t))) / SR
    x = sum((0.5 / k) * np.sin(k * fase) for k in range(1, 6))
    return (0.3 * x + ruido * rng.standard_normal(len(t))).astype(np.float32)


@pytest.mark.parametrize("f0", [95, 120, 150, 210, 260, 330])
def test_f0_acerta_o_tom(f0):
    b = vozes._f0(voz(f0, 1.3, seed=f0))
    assert b is not None and abs(b - f0) < 0.05 * f0


def test_f0_curto_ou_mudo():
    assert vozes._f0(np.zeros(100, np.float32)) is None and vozes._f0(np.zeros(SR, np.float32)) is None


def test_janelas_com_segmentos_estranhos():
    segs = [{"ini": 5, "fim": 3}, {"ini": -2, "fim": 1}, {"ini": 1e6, "fim": 1e6 + 2}, {"ini": "10.5", "fim": "12"}]
    jan = vozes._janelas(segs)
    assert all(a >= 0 and b - a <= vozes.JANELA for a, b, _ in jan)
    segs_h = [{"ini": i * 6.0, "fim": i * 6.0 + 5} for i in range(600)]          # 1 h de fala contínua
    jh = vozes._janelas(segs_h)
    assert max(b - a for a, b, _ in jh) <= vozes.JANELA and len(jh) <= 40


def test_limiares_de_voz():
    assert vozes.LIMIAR * 100 < 150 < vozes.TOM_MIN, "homem gritando (150 Hz) não vira 'outra voz'"


# ---------------------------------------------------------------- regras do repositório
def _versionados():
    import subprocess
    try:
        r = subprocess.run(["git", "ls-files"], cwd=APP, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        pytest.skip("git não disponível")
    if r.returncode != 0:
        pytest.skip("fora de um repositório git")
    return [APP / p for p in r.stdout.splitlines()]


def test_sem_midia_pesada_versionada():
    """Lote real e memes baixados nunca vão para o GitHub (é público)."""
    pesados = [p for p in _versionados() if p.suffix.lower() in {".mp4", ".mov", ".m4a", ".mp3", ".wav", ".mkv"}
               and p.parent.name != "sfx"]                    # sfx/: efeitos gerados pelo próprio app (pequenos)
    assert not pesados, pesados


def test_sem_chave_de_api_versionada():
    padrao = re.compile(r"sk-ant-[A-Za-z0-9_\-]{20,}")
    for p in _versionados():
        if p.suffix.lower() in {".py", ".md", ".json", ".bat", ".ts", ".tsx", ".txt", ".yml", ".toml"} and p.is_file():
            assert not padrao.search(p.read_text(encoding="utf-8", errors="replace")), p


def test_regra0_bats_forcam_o_d():
    """Regra 0: iniciar.bat e instalar.bat apontam TEMP/caches para a pasta do app, nunca para o C:."""
    for nome in ("iniciar.bat", "instalar.bat"):
        txt = (APP / nome).read_text(encoding="utf-8", errors="replace").upper()
        assert "TEMP" in txt and "TMP" in txt, f"{nome} não força o TEMP"
        comandos = [ln.strip() for ln in txt.splitlines() if ln.strip() and not ln.strip().startswith(("REM", "::"))]
        assert not [ln for ln in comandos if re.match(r"^(CALL\s+)?WINGET\b", ln)], f"{nome} usa winget (grava no C:)"
        assert re.search(r'SET\s+"?TEMP=%RAIZ%', txt), f"{nome}: TEMP fora da pasta do app"
