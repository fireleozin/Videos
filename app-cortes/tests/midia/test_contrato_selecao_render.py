"""Contrato seleção -> render (1.4.0, plano versão 2): os campos que a seleção grava (docs/API.md, "Campos novos da
1.4.0") no formato EXATO de lá, conferidos no ASS e no áudio que o render gera de verdade (prévia, vídeo sintético):

- ocultar {video, inicio, fim, motivo, acao, texto}: "bipar" põe bipe de 1 kHz no áudio e "•••" na legenda;
  "mascarar" só "•••"; "sem_legenda" tira a palavra da legenda; item em ocultar_liberado fica sem bipe;
- abrir_com {video, inicio, fim, texto, t_no_corte, motivo} + abrir_com_ligado: a abertura forte entra só ligada;
- selos [{t, trecho, video, inicio, texto, papel}] + selos_ligado: com False, nenhum selo é desenhado.
"""
import copy
import re
import subprocess

import pytest

from conftest import FFMPEG
from cortes_app import config, renderizar as rend

DUR = 12.0


def _palavras():
    """30 palavras de 0,5 a 11,5 s (palavra0 ... palavra29), cada uma com 0,33 s."""
    out, passo = [], 11.0 / 30
    for k in range(30):
        t = 0.5 + k * passo
        out.append([round(t, 2), round(t + passo * 0.9, 2), f"palavra{k}" + ("." if k % 6 == 5 else ""), 0.9])
    return out


def _corte(**extra) -> dict:
    """Corte de plano versão 2, como a seleção grava."""
    c = {
        "id": "C1", "titulo_gancho": "Contrato", "modo": "auto", "formato": "vertical", "tirar_pausas": True,
        "trechos": [{"video": "V1", "inicio": 0.0, "fim": DUR}],
        "sugerido_por": "heuristica",
        "ocultar": [
            {"video": "V1", "inicio": 2.0, "fim": 2.7, "motivo": "endereço", "acao": "bipar", "texto": "rua X 10"},
            {"video": "V1", "inicio": 8.1, "fim": 8.8, "motivo": "telefone", "acao": "bipar", "texto": "9999"},
            {"video": "V1", "inicio": 4.3, "fim": 4.6, "motivo": "baixa_confianca", "acao": "mascarar",
             "texto": "palavra10", "prob": 0.1},
            {"video": "V1", "inicio": 6.2, "fim": 6.6, "motivo": "gps", "acao": "sem_legenda", "texto": "vire"},
        ],
        # a pessoa clicou em "Tirar bipe" no telefone: nunca bipa
        "ocultar_liberado": [{"video": "V1", "inicio": 8.1, "acao": "bipar", "texto": "9999"}],
        "abrir_com": {"video": "V1", "inicio": 5.0, "fim": 6.6, "texto": "palavra12 palavra13", "t_no_corte": 5.0,
                      "motivo": "frase mais forte"},
        "abrir_com_ligado": True, "cold_open": True,
        "selos": [{"t": 0.0, "trecho": 0, "video": "V1", "inicio": 0.0, "texto": "06:17 · META", "papel": "setup"}],
        "selos_ligado": True,
    }
    c.update(extra)
    return c


@pytest.fixture
def cena(app_isolado, video_sintetico, tmp_path):
    v = video_sintetico("deitado", nome="GH010580.MP4", dur=DUR)
    tr = {"duracao": DUR, "segmentos": [], "palavras": _palavras()}
    cfg = config.carregar()
    cfg["encoder"] = "libx264"
    return {"videos": {"V1": str(v)}, "trs": {"V1": tr}, "cfg": cfg, "tmp": tmp_path}


def _render(cena, nome, corte):
    trab = cena["tmp"] / f"trab_{nome}"
    saida = cena["tmp"] / f"{nome}.mp4"
    dur = rend.renderizar_corte(corte, cena["videos"], cena["trs"], copy.deepcopy(cena["cfg"]), trab, saida,
                                previa=True)
    ass = (trab / "legendas.ass").read_text(encoding="utf-8")
    return dur, ass, saida


def _rms_1khz(arquivo, t0: float, t1: float) -> float:
    """Nível (dB) da faixa de 1 kHz em [t0, t1] do áudio do vídeo pronto."""
    r = subprocess.run([FFMPEG, "-hide_banner", "-ss", f"{t0:.3f}", "-t", f"{max(t1 - t0, 0.05):.3f}", "-i",
                        str(arquivo), "-vn", "-af", "bandpass=f=1000:width_type=q:w=8,astats", "-f", "null", "-"],
                       capture_output=True, timeout=120)
    m = re.findall(r"RMS level dB:\s*(-?[\d.]+|-inf)", r.stderr.decode("utf-8", "replace"))
    return float(m[-1]) if m and m[-1] != "-inf" else -120.0


def _textos(ass: str) -> str:
    """Texto visível das linhas Dialogue (sem as tags {...})."""
    return "\n".join(re.sub(r"\{[^}]*\}", "", ln.split(",,", 1)[-1]) for ln in ass.splitlines()
                     if ln.startswith("Dialogue:"))


def test_contrato_v2_ligado(cena):
    c = _corte()
    _, ass, saida = _render(cena, "ligado", c)
    ef = c["efeitos_usados"]
    txt = _textos(ass)

    # bipar: "•••" na legenda e bipe de 1 kHz no áudio, só no item NÃO liberado
    assert "•••" in txt
    assert len(ef["ocultos"]) == 1, ef["ocultos"]              # o telefone liberado não entra
    b0, b1 = ef["ocultos"][0]
    bipe = _rms_1khz(saida, b0 + 0.1, b1 - 0.1)
    fora = _rms_1khz(saida, b1 + 1.0, b1 + 1.8)
    assert bipe > fora + 8, (bipe, fora)
    # o telefone liberado: palavra visível e sem bipe
    assert "PALAVRA20" in txt                                  # 8,1-8,8 s = palavra20/palavra21
    # sem_legenda (gps, 6,2-6,6 s = palavra16): o áudio fica, a palavra não aparece
    assert "PALAVRA16" not in txt

    # abertura forte ligada: entra no começo, com o chicote para a história
    assert ef["cold_open"] is not None
    assert any(tr[1] == "chicote" for tr in ef["transicoes"])

    # selo do trecho 0 desenhado
    assert "06:17 · META" in txt


def test_contrato_v2_desligado(cena):
    c = _corte(abrir_com_ligado=False, cold_open=False, selos_ligado=False)
    _, ass, _ = _render(cena, "desligado", c)
    ef = c["efeitos_usados"]
    assert ef["cold_open"] is None                             # abertura desligada: não entra
    assert "06:17 · META" not in _textos(ass)                  # selos_ligado False: nenhum selo


def test_contrato_formato_antigo_e_padrao(cena):
    """Formato antigo ({ini, fim, motivo} e cold_open) continua valendo; sem a chave no corte, a abertura forte
    vem de aparencia.memes.abertura_forte (padrão desligado)."""
    c = _corte(ocultar=[{"ini": 2.0, "fim": 2.7, "motivo": "nome"}], ocultar_liberado=[])
    c.pop("abrir_com_ligado")
    c.pop("cold_open")
    c["abrir_com"] = {"video": "V1", "ini": 5.0, "fim": 6.6}
    _, ass, _ = _render(cena, "antigo", c)
    assert "•••" in _textos(ass)
    assert len(c["efeitos_usados"]["ocultos"]) == 1
    assert c["efeitos_usados"]["cold_open"] is None            # padrão da config: desligado


def test_selo_formato_rodada3_video_tempo(cena):
    """Rodada 3 da seleção: selos {video, tempo, texto} (tempo do vídeo de origem, convertido pelo corte das pausas)."""
    c = _corte(abrir_com_ligado=False, cold_open=False,
               selos=[{"video": "V1", "tempo": 9.0, "texto": "09:12 · CORRIDA", "papel": "meio"}])
    _, ass, _ = _render(cena, "rodada3", c)
    linhas = [ln for ln in ass.splitlines() if ln.startswith("Dialogue:") and "09:12 · CORRIDA" in ln]
    assert linhas
    ini = linhas[0].split(",")[1]                    # 9 s no original; as pausas que saíram adiantam um pouco
    h, m, seg = ini.split(":")
    assert 7.0 <= float(seg) + 60 * int(m) <= 9.3, ini


def test_abertura_forte_ligada_na_config_vale_para_o_padrao_da_selecao(cena):
    """A seleção grava abrir_com_ligado: false e cold_open: null por padrão (não é decisão da pessoa): com a abertura
    forte ligada em Configurações, o corte que tem abrir_com abre com ela. A revisão desligando (cold_open: false)
    continua mandando."""
    cfg = copy.deepcopy(cena["cfg"])
    cfg["aparencia"] = config.mesclar(config.APARENCIA, {"memes": {"abertura_forte": True}})
    c = _corte(abrir_com_ligado=False, cold_open=None, selos_ligado=False)
    trab, saida = cena["tmp"] / "trab_padrao", cena["tmp"] / "padrao.mp4"
    rend.renderizar_corte(c, cena["videos"], cena["trs"], copy.deepcopy(cfg), trab, saida, previa=True)
    assert c["efeitos_usados"]["cold_open"] is not None
    c2 = _corte(abrir_com_ligado=False, cold_open=False, selos_ligado=False)
    rend.renderizar_corte(c2, cena["videos"], cena["trs"], copy.deepcopy(cfg), cena["tmp"] / "trab_off",
                          cena["tmp"] / "off.mp4", previa=True)
    assert c2["efeitos_usados"]["cold_open"] is None
