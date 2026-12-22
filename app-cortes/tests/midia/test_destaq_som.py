"""Destaq Cut: som posto pela pessoa (Mistura.itens), música por pedaço (Mistura.musicas) e o conserto do som pronto.
Tudo com som gerado na hora (lavfi, espeak-ng quando existe) e medido no resultado."""
import hashlib
import shutil
import subprocess
import threading
import time
from pathlib import Path

import numpy as np
import pytest

from conftest import FFMPEG
from cortes_app import efeitos, extras_corte, musica_yt, sfx
from cortes_app.destaq import acervo, midia_item

SR = 48000
# Receita COMPLETA (todos os recursos de antes juntos) tirada do git antes desta mudança: nenhuma letra pode mudar.
ENTRADAS_DE_ANTES = (
    "-i pop.wav -i ding.wav -i whoosh.wav -t 1.550 -i a.m4a -t 0.150 -i b c.wav -i m.mp3 -i m.mp3 -i m.mp3 "
    "-i m.mp3 -i env.wav")
FILTRO_DE_ANTES = (
    "[2:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume=-14.0dB,"
    "asplit=2[sx_pop0][sx_pop1];[sx_pop0]adelay=1000|1000[sy_pop0];[sx_pop1]adelay=9000|9000[sy_pop1];"
    "[3:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume=-16.0dB[sx_ding0];"
    "[sx_ding0]adelay=5500|5500[sy_ding0];[4:a]aresample=48000,"
    "aformat=sample_fmts=fltp:channel_layouts=stereo,volume=-24.0dB[sx_whoosh_leve0];"
    "[sx_whoosh_leve0]adelay=12250|12250[sy_whoosh_leve0];[5:a]aresample=48000,"
    "aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=0:1.500,asetpts=PTS-STARTPTS,volume=-4.50dB,"
    "afade=t=in:st=0:d=0.12,afade=t=out:st=1.350:d=0.15,adelay=3210|3210[sm0];[6:a]aresample=48000,"
    "aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=0:0.100,asetpts=PTS-STARTPTS,volume=2.00dB,"
    "afade=t=in:st=0:d=0.12,afade=t=out:st=0.000:d=0.15,adelay=0|0[sm1];"
    "aevalsrc=exprs='0.1*sin(2*PI*1000*t)*(clip((t-1.000)/0.01,0,1)*clip((1.500-t)/0.01,0,"
    "1))':s=48000:d=20.000,aformat=sample_fmts=fltp:channel_layouts=stereo[bipe];[7:a]aresample=48000,"
    "aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=start=0.6000:end=7.5000,asetpts=PTS-STARTPTS[mv0];"
    "[8:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=start=0.6000:end=7.5000,"
    "asetpts=PTS-STARTPTS[mv1];[9:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
    "atrim=start=0.6000:end=7.5000,asetpts=PTS-STARTPTS[mv2];[10:a]aresample=48000,"
    "aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=start=0.6000:end=7.5000,asetpts=PTS-STARTPTS[mv3];"
    "[mv0][mv1]acrossfade=d=0.400:c1=qsin:c2=qsin[mx1];[mx1][mv2]acrossfade=d=0.400:c1=qsin:c2=qsin[mx2];"
    "[mx2][mv3]acrossfade=d=0.400:c1=qsin:c2=qsin[mx3];[mx3]anull[musb];[musb]atrim=0:20.000,"
    "asetpts=PTS-STARTPTS,volume=-9.50dB,afade=t=in:st=0:d=0.8,afade=t=out:st=18.500:d=1.5[mus0];"
    "[11:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad=whole_dur=20.000,"
    "atrim=0:20.000[musenv];[mus0][musenv]amultiply[mus];"
    "[a][sy_pop0][sy_pop1][sy_ding0][sy_whoosh_leve0][sm0][sm1][bipe][mus]amix=inputs=9:normalize=0:duration="
    "first,alimiter=limit=0.75:level=disabled:latency=1,aresample=48000[am]")
# sha256 de "entradas\nfiltro" de cada recurso sozinho, tirado da mesma versão
DE_ANTES = {
    "sfx": "cfb8a80f67ef74a571c8375839e65cee023d1be402ddcb402bcbe1d00605eb3a",
    "extras": "4d03abb7ba340e0578471fa18a9737de814b2d664b0fe70b86b781699467b9c7",
    "bipes": "93a73e23f338910b672ed8a26cc0b1351a8a58234462bba6754f81bc90c67652",
    "musica": "952638cab1df85f83cacb8a2be1939b7d3330f136f802c7a852c2570be4762e2",
    "musica_curta": "03596059c3847b5eda3a91dbfe50caf6f994a3ae3871072267cc25d10b3cdb5d",
    "na_batida": "96fec14003add2afd0a0251f5167e14d99d7f97fa2a7d1f0db52f39edc64a84d",
    "tudo": "f2a35135bf59b03d6012f08b04fd48a797e80a373837bb8e0497e80f9b54a8e6",
}


def _ff(args):
    subprocess.run([FFMPEG, "-hide_banner", "-v", "error", "-y"] + [str(a) for a in args], check=True,
                   capture_output=True, timeout=180)


def _pcm(arq) -> np.ndarray:
    r = subprocess.run([FFMPEG, "-v", "error", "-i", str(arq), "-map", "0:a:0", "-ac", "2", "-ar", str(SR),
                        "-f", "f32le", "-"], capture_output=True, timeout=120, check=True)
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2)


def _db(x) -> float:
    return float(20 * np.log10(np.sqrt(np.mean(np.asarray(x, np.float64) ** 2)) + 1e-9))


def _tom(x, f, a, b) -> float:
    """Nível (dB) da frequência f entre a e b segundos."""
    y = x[int(a * SR):int(b * SR), 0].astype(np.float64)
    t = np.arange(len(y)) / SR
    return float(20 * np.log10(2 * abs(np.mean(y * np.exp(-2j * np.pi * f * t))) + 1e-9))


def _seno(arq, f, dur, amp=0.1, extra=()):
    _ff(["-f", "lavfi", "-i", f"aevalsrc='{amp}*sin(2*PI*{f}*t)|{amp}*sin(2*PI*{f}*t)':s={SR}:d={dur}", *extra, arq])
    return str(arq)


def _misturar(mist, tmp_path, fundo=None) -> np.ndarray:
    saida = tmp_path / "mix.wav"
    base = ["-i", fundo] if fundo else ["-f", "lavfi", "-t", mist.total, "-i", f"anullsrc=r={SR}:cl=stereo"]
    _ff(base + mist.entradas() + ["-filter_complex", mist.filtro("[0:a]", 1, "am"), "-map", "[am]", "-c:a", "pcm_f32le",
                                  saida])
    return _pcm(saida)


def _ataque(x, a=0.0, lim=0.02) -> float:
    return a + int(np.argmax(np.abs(x[int(a * SR):, 0]) > lim)) / SR


# ---------------------------------------------------------------- sem os campos novos: a mesma receita
def _casos():
    def m(total=20.0, **campos):
        x = efeitos.Mistura(total)
        for k, v in campos.items():
            setattr(x, k, v)
        return x
    toques = [(1.0, "pop"), (5.5, "ding"), (9.0, "pop"), (12.25, "whoosh_leve")]
    extras = [("a.m4a", 3.21, 1.5, -4.5), ("b c.wav", 0.0, 0.1, 2.0)]
    mus = ("m.mp3", -9.5, "env.wav")
    bat = [0.8 + 0.5 * k for k in range(14)]
    return {"sfx": m(sfx=toques), "extras": m(extras=extras), "bipes": m(bipes=[(1.0, 1.5), (4.0, 4.25)]),
            "musica": m(musica=mus), "musica_curta": m(total=5.0, musica=mus), "na_batida": m(musica=mus, batidas=bat),
            "tudo": m(sfx=toques, extras=extras, bipes=[(1.0, 1.5)], musica=mus, batidas=bat)}


def test_sem_campos_novos_comando_e_filtro_identicos(monkeypatch):
    monkeypatch.setattr(efeitos, "perfil_som", lambda a: (0.6, 7.75, None))
    monkeypatch.setattr(efeitos.Mistura, "_dur_musica", lambda s: 7.75)
    monkeypatch.setattr(efeitos, "juntar_sons", lambda *a, **k: pytest.fail("não era para juntar nada"))
    for nome, mist in _casos().items():
        ent = " ".join(a.replace("\\", "/").split("/")[-1] for a in mist.entradas())
        fil = mist.filtro("[a]", 2, "am")
        if nome == "tudo":
            assert ent == ENTRADAS_DE_ANTES and fil == FILTRO_DE_ANTES
        assert hashlib.sha256(f"{ent}\n{fil}".encode()).hexdigest() == DE_ANTES[nome], nome
    assert efeitos.Mistura(5.0).vazia()


# ---------------------------------------------------------------- itens
def test_item_no_milissegundo_com_ataque_inteiro(tmp_path):
    pop = str(sfx.caminho("pop"))
    mist = efeitos.Mistura(6.0, tmp_path / "saída com acento")
    mist.itens = [(pop, 1.234, 0.09, -6.0, 0.0), (pop, 4.0005, 0.09, -6.0, 0.0)]
    assert not mist.vazia()
    x, seco = _misturar(mist, tmp_path), _pcm(pop) * 10 ** (-6 / 20)
    for t in (1.234, 4.0005):
        i = int(round(t * SR))
        ataque = x[i:i + int(0.03 * SR)]
        assert abs(_ataque(x, t - 0.5) - t) < 0.002
        assert _db(ataque) > _db(seco[:len(ataque)]) - 1.5           # com a entrada de 120 ms sumiam 24 dB
        assert np.abs(ataque).max() > 0.75 * np.abs(seco).max()
    assert np.abs(x[int(1.4 * SR):int(3.9 * SR)]).max() < 1e-4


@pytest.mark.parametrize("ext,args", [("wav", ()), ("m4a", ("-c:a", "aac")), ("mp3", ("-c:a", "libmp3lame")),
                                      ("ogg", ("-c:a", "libopus"))])
def test_item_formatos_duracao_e_comeco(tmp_path, ext, args):
    """1 s de 400 Hz e depois 1200 Hz: começo no meio pega só o segundo tom, com a duração pedida e saída suave."""
    arq = tmp_path / f"som.{ext}"
    _ff(["-f", "lavfi", "-i", f"aevalsrc='0.2*sin(2*PI*if(lt(t,1),400,1200)*t)':s={SR}:d=3", "-ac", 2, *args, arq])
    mist = efeitos.Mistura(4.0, tmp_path)
    mist.itens = [(str(arq), 0.5, 1.0, 0.0, 1.2)]
    x = _misturar(mist, tmp_path)
    assert abs(_ataque(x) - 0.5) < 0.004
    fim = len(x) - int(np.argmax(np.abs(x[::-1, 0]) > 0.004))
    assert abs(fim / SR - 1.5) < 0.01
    assert _tom(x, 1200, 0.7, 1.2) > _tom(x, 400, 0.7, 1.2) + 30
    assert _db(x[int(1.485 * SR):int(1.5 * SR)]) < _db(x[int(1.0 * SR):int(1.3 * SR)]) - 9
    assert np.abs(np.diff(x[:, 0])).max() < 0.06                      # sem estalo na saída


def test_som_de_clipe_que_comeca_depois_da_imagem(tmp_path):
    clipe = tmp_path / "clipe.mp4"
    _ff(["-f", "lavfi", "-i", "color=s=64x64:d=2:r=30", "-itsoffset", 0.5, "-f", "lavfi", "-i", "sine=f=800:d=1",
         "-map", 0, "-map", 1, "-c:v", "libx264", "-c:a", "aac", clipe])
    mist = efeitos.Mistura(4.0, tmp_path)
    mist.itens = [(str(clipe), 1.0, 2.0, 0.0, 0.0)]
    assert abs(_ataque(_misturar(mist, tmp_path)) - 1.5) < 0.03


def test_item_sai_em_19_lufs_e_nao_abaixa_na_fala(tmp_path, monkeypatch, app_isolado):
    arq = _seno(tmp_path / "s.wav", 997, 3, 0.4)
    monkeypatch.setattr(midia_item, "_MEDIDAS", None)
    monkeypatch.setattr(acervo, "caminho", lambda o, r, p=None: Path(arq))
    ganho = midia_item.ganho_item({"origem": "meme", "ref": "x", "midia": "som"})
    mist = efeitos.Mistura(5.0, tmp_path)
    mist.itens = [(arq, 1.0, 3.0, ganho, 0.0)]
    mist.envelope = efeitos.envelope_ducking([(0, 5)], 5.0, str(tmp_path / "e.wav"))
    x = _misturar(mist, tmp_path)
    assert _tom(x, 997, 1.5, 3.5) == pytest.approx(-19.0, abs=0.3)      # seno estéreo: pico em dBFS = LUFS


def test_som_estragado_fica_de_fora_com_aviso(tmp_path):
    ruim = tmp_path / "ruim.m4a"
    ruim.write_bytes(b"isto nao e som" * 50)
    bom = _seno(tmp_path / "bom.wav", 700, 1)
    mist = efeitos.Mistura(3.0, tmp_path)
    mist.itens = [(str(ruim), 0.2, 1.0, 0, 0), (str(tmp_path / "sumiu.wav"), 0.2, 1.0, 0, 0), (bom, 1.0, 1.0, 0, 0)]
    mist.musicas = [(str(ruim), -6.0, 0.0, 2.0, 0.0)]
    x = _misturar(mist, tmp_path)
    assert _tom(x, 700, 1.2, 1.8) > -22 and len(mist.avisos) == 2 and "2 sons" in " ".join(mist.avisos)


# ---------------------------------------------------------------- música por pedaço
def test_pedaco_comeca_no_meio_com_pontas_e_abaixa_na_fala(tmp_path):
    mus = tmp_path / "m.wav"
    _ff(["-f", "lavfi", "-i", f"aevalsrc='{'|'.join(["0.2*sin(2*PI*if(lt(t,10),300,900)*t)"] * 2)}':s={SR}:d=30", mus])
    mist = efeitos.Mistura(16.0, tmp_path)
    mist.musicas = [(str(mus), 0.0, 2.0, 14.0, 10.0)]
    mist.envelope = efeitos.envelope_ducking([(6.0, 9.0)], 16.0, str(tmp_path / "e.wav"))
    x = _misturar(mist, tmp_path)
    cheio = _tom(x, 900, 3.0, 5.0)
    assert _tom(x, 300, 3.0, 5.0) < cheio - 40                         # o começo da faixa não toca
    assert cheio == pytest.approx(20 * np.log10(0.2) + efeitos.CURVA_DB, abs=0.3)
    assert _tom(x, 900, 7.0, 8.8) == pytest.approx(cheio - 8.0, abs=0.3)
    assert _tom(x, 900, 10.5, 12.5) == pytest.approx(cheio, abs=0.3)
    assert np.abs(x[:int(1.99 * SR)]).max() < 1e-4 and np.abs(x[int(14.01 * SR):]).max() < 1e-4
    assert _db(x[int(2.0 * SR):int(2.03 * SR)]) < cheio - 12 and _db(x[int(13.96 * SR):int(14 * SR)]) < cheio - 12


def test_pedaco_por_cima_faz_a_do_video_sair_e_voltar(tmp_path):
    env = efeitos.envelope_ducking([(12.0, 18.0)], 20.0, str(tmp_path / "e.wav"))
    mist = efeitos.Mistura(20.0, tmp_path)
    mist.musica = (_seno(tmp_path / "geral.wav", 300, 25), 0.0, env)
    mist.musicas = [(_seno(tmp_path / "um.wav", 900, 25), 0.0, 5.0, 10.0, 0.0)]
    x = _misturar(mist, tmp_path)
    assert _tom(x, 300, 2, 4) == pytest.approx(-23, abs=0.3) and _tom(x, 900, 2, 4) < -60
    assert _tom(x, 300, 6, 9) < -60 and _tom(x, 900, 6, 9) == pytest.approx(-23, abs=0.3)
    assert _tom(x, 300, 10.5, 11.5) == pytest.approx(-23, abs=0.3)
    assert _tom(x, 300, 13, 17) == pytest.approx(-31, abs=0.3)         # a mesma curva para todas
    na_troca = [_db(x[int(t * SR):int((t + 0.05) * SR)]) for t in np.arange(4.9, 5.6, 0.05)]
    assert max(na_troca) - min(na_troca) < 3.5                        # nem buraco nem pulo na passagem
    # sozinha, a música do vídeo todo continua pelo filtro de sempre
    mist.musicas = []
    assert "[mus0][musenv]amultiply" in mist.filtro("[0:a]", 1) and "[cima]" not in mist.filtro("[0:a]", 1)


def test_geral_junta_igual_ao_filtro_de_sempre(tmp_path):
    """A música do vídeo todo, em laço, soa igual pelos dois caminhos (longe do pedaço que entrou por cima)."""
    faixa = tmp_path / "m.wav"
    _ff(["-f", "lavfi", "-i", f"aevalsrc='0.2*sin(2*PI*(200+30*t)*t)':s={SR}:d=7.75", "-ac", 2, faixa])
    env = efeitos.envelope_ducking([(3.0, 6.0)], 24.0, str(tmp_path / "e.wav"))
    um, dois = efeitos.Mistura(24.0, tmp_path), efeitos.Mistura(24.0, tmp_path)
    um.musica = dois.musica = (str(faixa), -3.0, env)
    a = _misturar(um, tmp_path)
    dois.musicas = [(_seno(tmp_path / "z.wav", 900, 3), 0.0, 20.0, 21.0, 0.0)]
    b = _misturar(dois, tmp_path)
    n = int(19.5 * SR)
    assert _db(a[:n] - b[:n]) < _db(a[:n]) - 60


def test_pedaco_em_laco_na_batida(tmp_path, monkeypatch):
    mus = tmp_path / "clique.wav"
    _ff(["-f", "lavfi", "-i", f"aevalsrc='0.9*gte(t,0.3)*lt(mod(t-0.3,0.5),0.004)':s={SR}:d=7.75", "-ac", 2, mus])
    from cortes_app import ritmo
    monkeypatch.setattr(ritmo, "analisar",
                        lambda a: {"bpm": 120, "confianca": 1, "batidas": [0.3 + 0.5 * k for k in range(15)]})
    mist = efeitos.Mistura(30.0, tmp_path)
    mist.musicas = [(str(mus), -3.0, 1.0, 29.0, 3.3)]                 # a 1ª volta começa numa batida (3,3 s)
    x = _misturar(mist, tmp_path)
    alto = np.flatnonzero(np.abs(x[:, 0]) > 0.15) / SR
    at = alto[np.insert(np.diff(alto) > 0.1, 0, True)]
    at = at[(at > 1.6) & (at < 28)]
    assert len(at) > 50 and np.all(np.abs(np.diff(at) - 0.5) < 0.012), np.diff(at)
    assert abs((at[0] - 1.0) % 0.5) < 0.012 or abs((at[0] - 1.0) % 0.5 - 0.5) < 0.012


def test_faixa_curta_cobre_pedaco_longo(tmp_path):
    """Laço de uma faixa de 3 s por 6 min: passa das 80 voltas do plano e não para no meio."""
    mist = efeitos.Mistura(360.0, tmp_path)
    mist.musicas = [(_seno(tmp_path / "c.wav", 500, 3.0), 0.0, 0.0, 360.0, 0.0)]
    x = _misturar(mist, tmp_path)
    niveis = [_db(x[int(t * SR):int((t + 1) * SR)]) for t in range(2, 356, 3)]
    assert min(niveis) > max(niveis) - 6


# ---------------------------------------------------------------- muitos itens
class _Memoria(threading.Thread):
    """Pico de memória (MB) dos ffmpeg abertos por este teste. Só Linux (/proc)."""
    def __init__(self):
        super().__init__(daemon=True)
        self.pico, self.fim = 0.0, threading.Event()

    def run(self):
        meu = str(subprocess.os.getpid())
        while not self.fim.wait(0.02):
            soma = 0
            for p in Path("/proc").glob("[0-9]*/status"):
                try:
                    t = p.read_text()
                except OSError:
                    continue
                if f"\nPPid:\t{meu}\n" in t and "ffmpeg" in t.split("\n", 1)[0] and "VmRSS:" in t:
                    soma += int(t.split("VmRSS:")[1].split()[0])
            self.pico = max(self.pico, soma / 1024)


def test_40_itens_e_8_musicas(tmp_path):
    mist = efeitos.Mistura(180.0, tmp_path)
    longa = "pasta com um nome bem comprido e acentuação para pesar na linha de comando " * 2
    pasta = tmp_path / longa.strip()
    pasta.mkdir()
    sons = [_seno(pasta / f"som {k}.wav", 400 + 50 * k, 1.5) for k in range(5)]
    mus = [_seno(pasta / f"música {k}.wav", 3000 + 200 * k, 6.0, 0.05) for k in range(2)]
    mist.itens = [(sons[k % 5], 4.0 * k + 0.5, 1.5, -3.0, 0.0) for k in range(40)]
    mist.musicas = [(mus[k % 2], -3.0, 22.0 * k, 22.0 * k + 21.0, 2.0) for k in range(8)]
    mist.envelope = efeitos.envelope_ducking([(10, 60)], 180.0, str(tmp_path / "e.wav"))
    mem = _Memoria()
    if Path("/proc/self/status").exists():
        mem.start()
    t0 = time.monotonic()
    ent, fil = mist.entradas(), mist.filtro("[0:a]", 1, "am")
    gasto = time.monotonic() - t0
    x = _misturar(mist, tmp_path)
    mem.fim.set()
    print(f"juntar: {gasto:.1f} s; ffmpeg no pico: {mem.pico:.0f} MB; comando: {len(' '.join(ent)) + len(fil)} letras")
    assert ent.count("-i") == 1 and len(" ".join(ent)) + len(fil) < 2000      # o Windows aceita 32.767
    assert mem.pico < 700
    for k in (0, 17, 39):
        assert _tom(x, 400 + 50 * (k % 5), 4.0 * k + 0.7, 4.0 * k + 1.7) > -24, k
    for k in range(8):
        assert _tom(x, 3000 + 200 * (k % 2), 22.0 * k + 2.5, 22.0 * k + 3.5) > -42, k


# ---------------------------------------------------------------- conserto do som pronto (extras_corte)
def test_som_pronto_toca_inteiro(tmp_path):
    longo, curto = _seno(tmp_path / "l.wav", 700, 1.0), _seno(tmp_path / "c.wav", 700, 0.1)
    for k, (arq, dur, pede) in enumerate([(longo, 1.0, 1.05), (curto, 0.1, 0.15), (longo, 0.5, 0.5)]):
        wav, total, ganho = extras_corte._preparar_som(arq, tmp_path, k, pede)
        assert total == pytest.approx(dur + 0.45, abs=0.02)
        mist = efeitos.Mistura(4.0)
        mist.extras = [(wav, 1.0 - extras_corte.FOLGA_SOM_INI, total, ganho)]
        x = _misturar(mist, tmp_path)
        lim = 0.1 * np.abs(x).max()
        fim = len(x) - int(np.argmax(np.abs(x[::-1, 0]) > lim))
        assert abs(_ataque(x, lim=lim) - 1.0) < 0.004
        assert abs(fim / SR - 1.0 - dur) < 0.02, (dur, fim / SR)
        assert np.abs(np.diff(x[:, 0])).max() < 0.3 * np.abs(x).max()     # nada de parar seco (estalo)


def test_duracao_de_arquivo_so_de_som(tmp_path):
    assert efeitos.duracao_som(_seno(tmp_path / "a.wav", 500, 2.5)) == pytest.approx(2.5, abs=0.01)
    assert efeitos.duracao_som(str(tmp_path / "nao_tem.wav")) == 0.0


# ---------------------------------------------------------------- a chamada pronta para o motor
@pytest.fixture
def cena(tmp_path, monkeypatch, app_isolado):
    som, mus = _seno(tmp_path / "som.wav", 700, 1.0), _seno(tmp_path / "mus.wav", 2000, 60)
    monkeypatch.setattr(acervo, "caminho", lambda o, r, p=None: Path(som) if r == "s" else None)
    monkeypatch.setattr(musica_yt, "faixa", lambda f: {"id": f, "arquivo": mus} if f == "yt_teste1" else None)
    monkeypatch.setattr(midia_item, "_MEDIDAS", None)
    base = {"tipo": "midia", "video": "V1", "origem": "meme", "ref": "s", "midia": "som"}
    corte = {"edicoes": [dict(base, id="a", inicio=2.0, fim=3.0), dict(base, id="b", inicio=11.0, fim=12.0),
                         dict(base, id="c", inicio=6.0, fim=7.0, nome="Cortado"),
                         dict(base, id="d", inicio=2, fim=3, mudo=True),
                         dict(base, id="e", inicio=2, fim=3, ligado=False), dict(base, id="f", inicio=2, fim=3, ref="z",
                                                                                 nome="Sumiu"),
                         dict(base, id="g", inicio=2, fim=3, estado="esperando"), {"id": "z", "tipo": "zoom"}],
             "musicas": [{"id": "m1", "faixa": "yt_teste1", "video": "V1", "inicio": 7.0, "fim": 14.0,
                          "volume": "alto"},
                         {"id": "m2", "faixa": "yt_naotem", "video": "V1", "inicio": 0, "fim": 5, "nome": "Outra"}]}
    trechos = [{"video": "V1", "orig_a": 0.0, "offset": 0.0, "ints": [(0.0, 5.0)]},
               {"video": "V1", "orig_a": 8.0, "offset": 5.0, "ints": [(0.0, 7.0)]}]
    return corte, trechos


def test_por_som_no_tempo_montado(cena, tmp_path):
    corte, trechos = cena
    mist, avisos = efeitos.Mistura(12.0), []
    assert midia_item.tem_som(corte)
    assert midia_item.por_som(mist, corte, trechos, [(0.0, 1.0)], {}, tmp_path, avisos=avisos)
    assert [(i[1], i[2]) for i in mist.itens] == [(2.0, 1.0), (8.0, 1.0)]
    assert [(m[2], m[3]) for m in mist.musicas] == [(5.0, 11.0)] and mist.envelope
    texto = " ".join(avisos)
    assert all(n in texto for n in ("Cortado", "Sumiu", "Outra")) and len(avisos) == 3
    vazio = efeitos.Mistura(12.0)
    assert not midia_item.por_som(vazio, {"edicoes": []}, trechos, [], {}, tmp_path) and vazio.vazia()


def _md5_imagem(video) -> bytes:
    return subprocess.run([FFMPEG, "-v", "error", "-i", str(video), "-map", "0:v", "-c", "copy", "-f", "md5", "-"],
                          capture_output=True, timeout=60).stdout


def test_som_depois_da_velocidade(cena, tmp_path):
    """De 0 a 4 s a 2x: o som de 2 s vai para 1 s e o de 8 s para 6 s, com 1 s de duração cada (não aceleram)."""
    corte, trechos = cena
    corte["_pecas_tempo"] = [(0.0, 4.0, 2.0, False), (4.0, 12.0, 1.0, False)]
    video = tmp_path / "vídeo pronto.mp4"
    _ff(["-f", "lavfi", "-i", "color=s=64x64:d=10:r=30", "-f", "lavfi", "-i", f"anullsrc=r={SR}:cl=stereo", "-shortest",
         "-c:v", "libx264", "-c:a", "aac", video])
    antes = _md5_imagem(video)
    nome = midia_item.som_depois(video, {}, "x", [], 10.0, tmp_path, 10.0, corte, trechos, com_musica=False)
    assert nome == ""
    x = _pcm(video)
    for t in (1.0, 6.0):
        assert _tom(x, 700, t + 0.2, t + 0.8) > -21 and _tom(x, 700, t + 1.1, t + 1.6) < -50
    assert abs(_ataque(x, 0.5, 0.03) - 1.0) < 0.01
    assert _tom(x, 2000, 4.0, 5.5) > -30 and _tom(x, 2000, 1.0, 2.5) < -60
    assert antes == _md5_imagem(video)                                # a imagem não é refeita


@pytest.mark.skipif(not shutil.which("espeak-ng"), reason="sem voz sintética aqui")
def test_com_voz_de_verdade_o_som_nao_passa_da_voz(tmp_path):
    voz = tmp_path / "voz.wav"
    subprocess.run(["espeak-ng", "-v", "pt-br", "-w", str(voz), "Hoje eu fiz trezentos reais e ainda peguei chuva "
                    "no caminho de casa, mas valeu a pena demais."], check=True, timeout=30)
    pronta = tmp_path / "voz14.wav"
    _ff(["-i", voz, "-af", "loudnorm=I=-14:TP=-2,aresample=48000", "-ac", 2, pronta])
    dur = midia_item._num(efeitos.duracao_som(str(pronta)))
    mist = efeitos.Mistura(dur, tmp_path)
    mist.musicas = [(_seno(tmp_path / "m.wav", 2000, 20), efeitos.ganho_musica(-20.0, 18, {}), 0.0, dur, 0.0)]
    mist.envelope = efeitos.envelope_ducking([(0.0, dur)], dur, str(tmp_path / "e.wav"))
    x = _misturar(mist, tmp_path, str(pronta))
    assert np.abs(x).max() < 0.76
    assert efeitos.loudness(str(tmp_path / "mix.wav")) == pytest.approx(efeitos.loudness(str(pronta)), abs=0.7)
    assert _tom(x, 2000, 1.0, 3.0) == pytest.approx(-35.0, abs=1.5)     # o mesmo nível da música de hoje


# ------------------------------------------------ narração gravada, som no vídeo todo, arquivo que sumiu
UM = [{"video": "V1", "orig_a": 0.0, "offset": 0.0, "ints": [(0.0, 12.0)]}]


def _fundo(tmp_path, f=300, dur=12.0):
    return _seno(tmp_path / "video.wav", f, dur, 0.2)


@pytest.mark.parametrize("com_geral", [False, True])
def test_narracao_abaixa_o_video_e_a_musica(tmp_path, monkeypatch, app_isolado, com_geral):
    proj = tmp_path / "projeto"
    proj.mkdir()
    _seno(proj / "fala.wav", 1000, 3.0, 0.02)                         # microfone fraco: -34 LUFS
    mus = _seno(tmp_path / "mus.wav", 2000, 30)
    monkeypatch.setattr(musica_yt, "faixa", lambda f: {"id": f, "arquivo": mus})
    monkeypatch.setattr(midia_item, "_MEDIDAS", None)
    narra = {"id": "n", "tipo": "midia", "video": "V1", "inicio": 0, "fim": 3, "origem": "arquivo", "ref": "fala.wav",
             "midia": "som", "papel": "narracao", "linha": 4.0, "dur": 3.0, "abaixar_original_db": -12}
    corte = {"edicoes": [narra], "musicas": [] if com_geral else [{"faixa": "yt_teste1", "inteiro": True}]}
    mist, avisos = efeitos.Mistura(12.0), []
    if com_geral:
        assert efeitos.preparar_musica(mist, {"musica_arquivo": mus}, "x", [], tmp_path)
    assert midia_item.por_som(mist, corte, UM, [], {}, tmp_path, avisos=avisos, projeto=proj) and not avisos
    x = _misturar(mist, tmp_path, _fundo(tmp_path))
    assert _tom(x, 300, 4.1, 6.9) == pytest.approx(_tom(x, 300, 1, 3) - 12, abs=0.3)
    assert _tom(x, 300, 8, 11.5) == pytest.approx(_tom(x, 300, 1, 3), abs=0.1)          # volta, e vai até o fim
    assert _tom(x, 1000, 4.5, 6.5) == pytest.approx(-14.0, abs=0.4)                     # nível de fala
    assert _tom(x, 2000, 5, 6.8) == pytest.approx(_tom(x, 2000, 1.5, 3) - 8, abs=0.4)
    assert len(x) == pytest.approx(12 * SR, abs=1100)


def test_narracao_fora_do_video_muda_ou_desligada(tmp_path, app_isolado):
    (tmp_path / "p").mkdir()
    _seno(tmp_path / "p" / "f.wav", 1000, 1.0)
    base = {"tipo": "midia", "origem": "arquivo", "ref": "f.wav", "midia": "som", "papel": "narracao", "dur": 1.0,
            "abaixar_original_db": -60, "nome": "Fala"}
    mist, avisos = efeitos.Mistura(12.0), []
    corte = {"edicoes": [dict(base, linha=50.0), dict(base, linha=1.0, mudo=True), dict(base, linha=1.0, ligado=False)]}
    assert not midia_item.por_som(mist, corte, UM, [], {}, tmp_path, avisos=avisos, projeto=tmp_path / "p")
    assert mist.vazia() and len(avisos) == 1 and "acaba antes" in avisos[0]


def test_som_no_video_todo_se_repete_e_nao_abaixa(tmp_path, monkeypatch, app_isolado):
    som = _seno(tmp_path / "chuva.wav", 700, 2.0)
    monkeypatch.setattr(acervo, "caminho", lambda o, r, p=None: Path(som))
    monkeypatch.setattr(midia_item, "_MEDIDAS", None)
    e = {"tipo": "midia", "video": "V1", "inicio": 0, "fim": 12, "inteiro": True,
         "origem": "meme", "ref": "s", "midia": "som"}
    mist = efeitos.Mistura(12.0)
    assert midia_item.por_som(mist, {"edicoes": [e]}, UM, [(0, 12)], {}, tmp_path)
    x = _misturar(mist, tmp_path)
    niveis = [_db(x[int(t * SR):int((t + 0.5) * SR)]) for t in np.arange(0.1, 11.3, 0.5)]
    assert max(niveis) - min(niveis) < 4 and max(niveis) == pytest.approx(-22, abs=3)
    assert np.abs(np.diff(x[:, 0])).max() < 0.03


def test_arquivo_que_sumiu_nao_derruba_os_outros(tmp_path, monkeypatch, app_isolado):
    """Some antes de montar (aviso com o nome) e some entre montar e misturar (aviso geral): o resto toca."""
    bom, vai, mus = (_seno(tmp_path / f"{n}.wav", f, 6.0) for n, f in (("bom", 700), ("vai", 900), ("mus", 2000)))
    onde = {"bom": Path(bom), "vai": Path(vai), "foi": None}
    monkeypatch.setattr(acervo, "caminho", lambda o, r, p=None: onde[r])
    monkeypatch.setattr(musica_yt, "faixa",
                        lambda f: {"id": f, "arquivo": mus if f == "yt_tem" else str(tmp_path / "x")})
    monkeypatch.setattr(midia_item, "_MEDIDAS", None)
    base = {"tipo": "midia", "video": "V1", "origem": "meme", "midia": "som", "inicio": 2.0, "fim": 4.0}
    corte = {"edicoes": [dict(base, ref=r, nome=r.title()) for r in onde],
             "musicas": [{"faixa": "yt_tem", "inteiro": True}, {"faixa": "yt_foi", "inteiro": True, "nome": "Velha"}]}
    mist, avisos = efeitos.Mistura(12.0), []
    assert midia_item.por_som(mist, corte, UM, [], {}, tmp_path, avisos=avisos)
    assert "Foi" in " ".join(avisos) and "Velha" in " ".join(avisos) and len(avisos) == 2
    Path(vai).unlink()
    Path(mus).unlink()
    x = _misturar(mist, tmp_path)
    assert _tom(x, 700, 2.5, 3.5) > -26 and _tom(x, 900, 2.5, 3.5) < -60 and _tom(x, 2000, 5, 8) < -60
    assert len(avisos) == 4


def test_pasta_temporaria_e_a_do_app(tmp_path, app_isolado):
    mist = efeitos.Mistura(2.0)
    mist.itens = [(_seno(tmp_path / "a.wav", 500, 1.0), 0.0, 1.0, 0.0, 0.0)]
    pronto = Path(mist.entradas()[1])
    assert pronto.is_file() and app_isolado.dados.resolve() in pronto.resolve().parents


# ------------------------------------------------ crítico: mono, volume, arquivo preso, nome único, laço rápido
def _mono(arq, f, dur, amp=0.1):
    _ff(["-f", "lavfi", "-i", f"aevalsrc='{amp}*sin(2*PI*{f}*t)':s={SR}:d={dur}", arq])
    return str(arq)


@pytest.mark.parametrize("campo", ["itens", "fundos", "musicas"])
def test_mono_e_estereo_iguais_sem_perda(tmp_path, campo):
    """O navegador copia o mono inteiro para os dois lados: com o mesmo ganho, o vídeo faz igual."""
    niveis = []
    for n, faz in (("m", _mono), ("e", _seno)):
        arq = faz(tmp_path / f"{n}.wav", 700, 6.0)
        mist = efeitos.Mistura(5.0, tmp_path)
        setattr(mist, campo, {"itens": [(arq, 0.0, 5.0, 0.0, 0.0)], "fundos": [(arq, 0.0, 0.0, 5.0)],
                              "musicas": [(arq, 0.0, 0.0, 5.0, 0.0)]}[campo])
        niveis.append(_tom(_misturar(mist, tmp_path), 700, 1, 4))
    assert niveis[0] == pytest.approx(niveis[1], abs=0.05) and niveis[1] == pytest.approx(-20.0, abs=0.05)


def test_mono_tambem_sai_no_alvo(tmp_path, monkeypatch, app_isolado):
    arq = _mono(tmp_path / "m.wav", 997, 3, 0.3)
    monkeypatch.setattr(midia_item, "_MEDIDAS", None)
    monkeypatch.setattr(acervo, "caminho", lambda o, r, p=None: Path(arq))
    mist = efeitos.Mistura(4.0, tmp_path)
    mist.itens = [(arq, 0.5, 3.0, midia_item.ganho_item({"origem": "meme", "ref": "x", "midia": "som"}), 0.0)]
    assert _tom(_misturar(mist, tmp_path), 997, 1, 3) == pytest.approx(-19.0, abs=0.3)


def test_musica_mono_do_video_todo_continua_como_hoje(tmp_path):
    faixa = _mono(tmp_path / "m.wav", 500, 7.75)
    env = efeitos.envelope_ducking([(3.0, 6.0)], 24.0, str(tmp_path / "e.wav"))
    um, dois = efeitos.Mistura(24.0, tmp_path), efeitos.Mistura(24.0, tmp_path)
    um.musica = dois.musica = (faixa, -3.0, env)
    dois.musicas = [(_seno(tmp_path / "z.wav", 900, 3), 0.0, 20.0, 21.0, 0.0)]
    a, b, n = _misturar(um, tmp_path), _misturar(dois, tmp_path), int(19.5 * SR)
    assert _db(a[:n] - b[:n]) < _db(a[:n]) - 60


def test_volume_pedido_chega_no_video(tmp_path, monkeypatch, app_isolado):
    arq = _seno(tmp_path / "forte.wav", 700, 2.0, 0.9)
    monkeypatch.setattr(acervo, "caminho", lambda o, r, p=None: Path(arq))
    monkeypatch.setattr(midia_item, "_MEDIDAS", None)
    base = {"tipo": "midia", "video": "V1", "inicio": 2, "fim": 4, "origem": "meme", "ref": "s", "midia": "som"}
    nivel = {}
    for v in (0, 6, 12, -12, -30, -60):
        mist = efeitos.Mistura(12.0)
        entrou = midia_item.por_som(mist, {"edicoes": [dict(base, volume_db=v)]}, UM, [], {}, tmp_path)
        assert entrou == (v != -60)
        x = _misturar(mist, tmp_path) if entrou else np.zeros((12 * SR, 2))
        nivel[v] = _tom(x, 700, 2.5, 3.5)
        assert np.abs(x).max() < 0.76
    assert [round(nivel[v] - nivel[0]) for v in (6, 12, -12, -30)] == [6, 12, -12, -30] and nivel[-60] < -100


def _preso(monkeypatch, vezes):
    real, n = efeitos.os.replace, [0]

    def replace(a, b):
        n[0] += 1
        if n[0] <= vezes:
            raise PermissionError(13, "em uso", str(b))
        return real(a, b)
    monkeypatch.setattr(efeitos.os, "replace", replace)


def test_arquivo_preso_no_windows_por_um_tempo(tmp_path, monkeypatch, app_isolado):
    arq = _seno(tmp_path / "s.wav", 700, 1.0)
    monkeypatch.setattr(acervo, "caminho", lambda o, r, p=None: Path(arq))
    monkeypatch.setattr(midia_item, "_MEDIDAS", None)
    monkeypatch.setattr(efeitos.time, "sleep", lambda s: None)
    midia_item.ganho_item({"origem": "meme", "ref": "s"})             # mede antes (o cache também usa replace)
    video, pasta = tmp_path / "v.mp4", tmp_path / "trab"
    _ff(["-f", "lavfi", "-i", "color=s=64x64:d=6:r=30", "-f", "lavfi", "-i", f"anullsrc=r={SR}:cl=stereo", "-shortest",
         "-c:a", "aac", video])
    corte = {"edicoes": [{"tipo": "midia", "video": "V1", "origem": "meme", "ref": "s", "midia": "som",
                          "inicio": 1, "fim": 2}]}
    _preso(monkeypatch, 20)
    avisos = []
    assert midia_item.som_depois(video, {}, "x", [], 6.0, pasta, 6.0, corte, UM, False, avisos) == "" and not avisos
    assert _tom(_pcm(video), 700, 1.2, 1.8) > -25
    monkeypatch.undo()
    monkeypatch.setattr(efeitos.time, "sleep", lambda s: None)
    _preso(monkeypatch, 10 ** 6)                                       # preso para sempre: avisa e não deixa sobra
    mist = efeitos.Mistura(5.0, tmp_path / "outra")
    mist.itens = [(arq, 1.0, 1.0, 0.0, 0.0)]
    assert mist.entradas() == [] and mist.avisos and not list((tmp_path / "outra").iterdir())


def test_duas_misturas_na_mesma_pasta(tmp_path):
    arq = _seno(tmp_path / "s.wav", 700, 1.0)
    a, b = efeitos.Mistura(5.0, tmp_path), efeitos.Mistura(5.0, tmp_path)
    a.itens, b.itens = [(arq, 1.0, 1.0, 0.0, 0.0)], [(arq, 3.0, 1.0, 0.0, 0.0)]
    assert a.entradas() != b.entradas()
    x = _misturar(a, tmp_path)
    assert _tom(x, 700, 1.2, 1.8) > -21 and _tom(x, 700, 3.2, 3.8) < -60
    pronto = Path(a.entradas()[1])
    assert pronto.is_file()
    del a
    assert not pronto.exists() and Path(b.entradas()[1]).is_file()     # some quando a mistura acaba


def test_comeco_depois_do_fim_do_som(tmp_path, monkeypatch, app_isolado):
    arq = _seno(tmp_path / "s.wav", 700, 2.0)
    monkeypatch.setattr(acervo, "caminho", lambda o, r, p=None: Path(arq))
    monkeypatch.setattr(musica_yt, "faixa", lambda f: {"id": f, "arquivo": arq, "titulo": "Curtinha"})
    monkeypatch.setattr(midia_item, "_MEDIDAS", None)
    e = {"tipo": "midia", "video": "V1", "inicio": 1, "fim": 2, "origem": "meme", "ref": "s", "midia": "som",
         "comeco": 9.0, "nome": "Risada"}
    mist, avisos = efeitos.Mistura(12.0), []
    corte = {"edicoes": [e], "musicas": [{"faixa": "yt_x", "inteiro": True, "comeco": 90}]}
    midia_item.por_som(mist, corte, UM, [], {}, tmp_path, avisos=avisos)
    assert not mist.itens and mist.musicas[0][4] == 0.0
    assert "Risada" in avisos[0] and "mais curto" in avisos[0] and "Curtinha" in avisos[1] and "do início" in avisos[1]


def test_som_curto_no_video_todo_abre_um_ffmpeg_so(tmp_path, monkeypatch):
    arq = _seno(tmp_path / "s.wav", 700, 1.0)
    real, abertos = efeitos._abrir_pcm, []
    monkeypatch.setattr(efeitos, "_abrir_pcm", lambda *a: abertos.append(a[0]) or real(*a))
    mist = efeitos.Mistura(300.0, tmp_path)
    mist.fundos = [(arq, 0.0, 0.0, 300.0)]
    x = _misturar(mist, tmp_path)
    assert len(abertos) == 1
    niveis = [_db(x[int(t * SR):int((t + 1) * SR)]) for t in range(1, 298, 7)]
    assert min(niveis) > max(niveis) - 3 and np.abs(np.diff(x[:, 0])).max() < 0.03


def test_som_curtinho_no_video_todo_avisa(tmp_path, monkeypatch, app_isolado):
    arq = _seno(tmp_path / "clique.wav", 900, 0.09)
    monkeypatch.setattr(acervo, "caminho", lambda o, r, p=None: Path(arq))
    monkeypatch.setattr(midia_item, "_MEDIDAS", None)
    e = {"tipo": "midia", "video": "V1", "inicio": 0, "fim": 12, "inteiro": True, "origem": "meme", "ref": "s",
         "midia": "som", "nome": "Clique"}
    mist, avisos = efeitos.Mistura(12.0), []
    assert midia_item.por_som(mist, {"edicoes": [e]}, UM, [], {}, tmp_path, avisos=avisos)
    assert len(mist.itens) == 1 and not mist.fundos and "Clique" in avisos[0] and "uma vez" in avisos[0]
    assert np.abs(_misturar(mist, tmp_path)[: int(0.1 * SR)]).max() > 0.01


def test_pop_com_o_mesmo_pico_da_previa(tmp_path):
    for n in ("pop", "ding", "whoosh"):
        arq, g = str(sfx.caminho(n)), midia_item.ganho_item({"origem": "som", "ref": n, "midia": "som"})
        r = subprocess.run([FFMPEG, "-v", "error", "-i", arq, "-f", "f32le", "-"], capture_output=True, check=True)
        previa = 20 * np.log10(np.abs(np.frombuffer(r.stdout, np.float32)).max()) + g
        mist = efeitos.Mistura(3.0, tmp_path)
        mist.itens = [(arq, 1.0, 1.5, g, 0.0)]
        x = _misturar(mist, tmp_path)
        assert 20 * np.log10(np.abs(x).max()) == pytest.approx(previa, abs=0.4), n


def test_curtinho_que_comeca_alto_nao_estala(tmp_path):
    """Som cortado seco no pico (cosseno): a entrada de 1 ms ainda tira o degrau."""
    arq = tmp_path / "seco.wav"
    _ff(["-f", "lavfi", "-i", f"aevalsrc='0.5*cos(2*PI*300*t)|0.5*cos(2*PI*300*t)':s={SR}:d=0.2", arq])
    mist = efeitos.Mistura(2.0, tmp_path)
    mist.itens = [(str(arq), 0.5, 0.2, 0.0, 0.0)]
    x = _misturar(mist, tmp_path)
    assert np.abs(np.diff(x[:, 0])).max() < 0.05


def test_arquivo_preso_avisa_uma_vez_so(tmp_path, monkeypatch, app_isolado):
    arq = _seno(tmp_path / "s.wav", 700, 1.0)
    monkeypatch.setattr(acervo, "caminho", lambda o, r, p=None: Path(arq))
    monkeypatch.setattr(efeitos.time, "sleep", lambda s: None)
    video = tmp_path / "v.mp4"
    _ff(["-f", "lavfi", "-i", "color=s=64x64:d=3:r=30", "-f", "lavfi", "-i", f"anullsrc=r={SR}:cl=stereo", "-shortest",
         "-c:a", "aac", video])
    antes = video.read_bytes()
    _preso(monkeypatch, 10 ** 6)
    corte, avisos = {"edicoes": [{"tipo": "midia", "video": "V1", "origem": "meme", "ref": "s", "midia": "som",
                                  "inicio": 1, "fim": 2}]}, []
    midia_item.som_depois(video, {}, "x", [], 3.0, tmp_path / "t", 3.0, corte, UM, False, avisos)
    assert avisos == [efeitos.AVISO_SONS] and video.read_bytes() == antes
