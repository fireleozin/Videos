"""Ver este momento: alguns segundos do vídeo PRONTO, montados de verdade, em 540p.

Não é "o mesmo projeto, mais curto": as decisões (tempo, lugar da legenda, efeitos, lugar de cada meme) são as do projeto
inteiro; só o pedaço é montado. Por isso usa a mesma conta (tempo.py), o mesmo .ass e os mesmos filtros do vídeo final.

A imagem e o som vêm da base leve quando ela está em corte["base"][video], ao lado de "enquadramento" e "placas":
  "partes": [{"de": s, "ate": s, "arquivo": caminho}]   o que base.fazer_pedaco gravou ("antes": a base com que foi feito)
  "som": caminho                                        o que base.fazer_som gravou
Falta parte (ou há desfoque à mão ali, que não está na base): aquele pedaço é feito na hora, do original, com placa borrada e
bipe. Diferenças conhecidas para o vídeo final: volume sem a conferência do fim, música de fundo que se repete ("o vídeo
todo") sempre do começo dela, e bipe também abaixado quando a pessoa abaixa o volume bem em cima dele.
"""
from __future__ import annotations

import math
import shutil
import tempfile
import time
import wave
from pathlib import Path

from . import base, efeitos_projeto, legenda_projeto, midia_imagem, midia_item, tempo

DUR_MAX_S = 30.0
PASSADA_INTEIRA_S = 1.0         # passada mais curta que isso entra inteira (e o excesso é cortado no fim)
FOLGA_PASSADA = 10              # quadros a mais de cada lado da passada cortada
PEDACOS_POR_VEZ = 12            # mais que isso (muitas pausas cortadas, 16x): a linha do tempo é montada em partes
QUADROS_POR_VEZ = 600           # o FFmpeg guarda na memória os pedaços que esperam a vez (0,8 MB por quadro)
FOLGA_SOM_S = 15.0              # s de cada lado: o volume é medido com o que vem em volta
SONS_POR_VEZ = 40
RECUO_EFEITO_S = 12.0           # efeito que começou antes da janela: monta desde o começo dele, até isso
FADE_EMENDA = 0.002


def _fps(cfg: dict, corte: dict, infos: dict) -> int:
    """Os quadros por segundo do vídeo final (a mesma regra do render): a grade do projeto depende disso."""
    f = str(cfg.get("fps_saida", "auto"))
    return int(f) if f.isdigit() else 60 if infos[corte["trechos"][0]["video"]].fps >= 50 else 30


def _passadas(calc: dict, f0: int, f1: int) -> tuple:
    """(passadas que cobrem [f0, f1] do final, quantos quadros sobram antes de f0). Passada comprida entra em parte, num
    ponto em que a conta de quadros fecha exata."""
    out, em, sobra = [], 0, 0
    for x, y, v, n, que in calc["passadas"]:
        if em < f1 and em + n > f0:
            u0, u1, m, fase = 0, n, y - x, None
            if n > PASSADA_INTEIRA_S * calc["fps"] and que in ("normal", "velocidade"):
                u0, u1 = max(f0 - em - FOLGA_PASSADA, 0), min(f1 - em + FOLGA_PASSADA, n)
                x0 = u0 * m // n                         # o corte pode cair no meio de um quadro da filmagem: `fase` diz quanto
                fase = (u0 * m / n - x0, m, n)
                x, y = x + x0, x + u1 if m == n else min(x + math.ceil(u1 * m / n) + 2, y)
            if not out:
                sobra = f0 - em - u0
            out.append((x, y, v, u1 - u0, que, fase))
        em += n
    return out, sobra


def _faixa(passadas: list, efeitos: list, total: int, fps: int) -> tuple:
    """[M0, M1) do montado que precisa ser feito: o das passadas e o começo dos efeitos que já estavam andando."""
    m0, m1 = min(p[0] for p in passadas), max(p[1] for p in passadas)
    mudou = True
    while mudou:
        mudou = False
        for e in efeitos:
            if e["q0"] < m0 < e["q1"] and e["q1"] - e["q0"] <= RECUO_EFEITO_S * fps:
                m0, mudou = e["q0"], True
            if e["tipo"] in ("congelar", "continua") and e["q0"] < m1 < e["q1"]:
                m1, mudou = min(e["q1"], total), e["q1"] <= total
    return m0, m1


def _pedacos(calc: dict, m0: int, m1: int) -> list:
    """[(video, s na origem, quadros, parado)] da linha do tempo entre m0 e m1."""
    fps, out, minimo, antes, ultimo = calc["fps"], [], tempo.quadros_minimos(calc["fps"]), None, 0
    for t, que, x, y, em in calc["linha"]:
        n = y if que == "parado" else y - x
        i0, i1 = max(em, m0), min(em + n, m1)
        if i1 > i0:
            # parado: a imagem é a última antes do ponto (a mesma do vídeo final)
            q = (ultimo if antes is t else x + minimo - 1) if que == "parado" else x + i0 - em
            out.append((t["video"], t["a"] + max(q, 0) / fps, i1 - i0, que == "parado"))
        if que != "parado":
            ultimo = y - 1                # o último quadro que ficou no vídeo (pode haver um corte logo antes do parado)
        elif antes is not t:
            ultimo = x + minimo - 1
        antes = t
    return out


def _tem_desfoque(corte: dict, video: str, a: float, b: float) -> bool:
    from .. import editor_render
    return any(d["video"] in (None, video) and (d["inicio"] is None or d["inicio"] < b) and (d["fim"] is None or d["fim"] > a)
               for d in editor_render.normalizar_desfoques(corte.get("desfoques")))


class _Fontes:
    """De onde sai a imagem e o som de cada pedaço: a base, ou um arquivo feito agora."""

    def __init__(self, corte, videos, falas, cfg, infos, pasta, cancelar, rodar):
        self.corte, self.videos, self.falas, self.cfg = corte, videos, falas, cfg
        self.infos, self.pasta, self.cancelar, self.novas, self.vale = infos, pasta, cancelar, {}, {}
        self.sons, self.rodar = {}, rodar

    def _confere(self, chave, conta) -> bool:
        """Arquivo da base feito com outra escolha (placa ou bipe ligados depois) não entra: aquele pedaço é feito na hora."""
        if chave not in self.vale:
            self.vale[chave] = conta()
        return self.vale[chave]

    def _partes(self, video: str) -> list:
        b = (self.corte.get("base") or {}).get(video) or {}
        out = [(float(p["de"]), float(p["ate"]), str(p["arquivo"]), p.get("antes")) for p in b.get("partes") or []
               if isinstance(p, dict) and p.get("arquivo") and Path(str(p["arquivo"])).is_file()]
        return sorted(out, key=lambda p: p[:3])

    def preparar(self, pedacos: list) -> None:
        """Faz agora o que a base não tem, juntando os pedaços vizinhos numa leitura só."""
        falta: dict = {}
        for v, s, n, parado, fps in pedacos:
            a, b = s, s + (1 if parado else n) / fps
            if self._da_base(v, a, b) is None:
                falta.setdefault(v, []).append((a, b))
        for v, lista in falta.items():
            juntos: list = []
            for a, b in sorted(lista):
                if juntos and a - juntos[-1][1] < 5.0:
                    juntos[-1][1] = max(juntos[-1][1], b)
                else:
                    juntos.append([a, b])
            for k, (a, b) in enumerate(juntos):
                de, ate = math.floor(a), min(b + 0.5, float(self.infos[v].duracao))
                arq = self.pasta / f"imagem_{len(self.novas)}_{k}.mp4"
                r = base.fazer_pedaco(self.videos[v], v, de, ate, self.corte, self.cfg, arq, self.cancelar, janela=True)
                self.novas.setdefault(v, []).append((float(r["de"]), float(r["ate"]), str(arq), None))

    def _da_base(self, video: str, a: float, b: float) -> list | None:
        """[(arquivo, começo no arquivo, s)] que cobrem [a, b], ou None."""
        for partes in ([] if _tem_desfoque(self.corte, video, a, b) else [self._partes(video)]) + [self.novas.get(video) or []]:
            out, t = [], a
            fim = min(b, float(self.infos[video].duracao)) - 1.5 / base.FPS       # o último quadro pode ser repetido
            for de, ate, arq, antes in partes:
                if de <= t + 1e-3 and ate > t + 1e-3 and (partes is self.novas.get(video) or self._confere(arq, lambda: (
                        base.pedaco_valido(self.videos[video], video, de, ate, self.corte, self.cfg, arq, antes)))):
                    out.append((arq, de, t, min(ate, b)))
                    t = ate
                    if t >= fim:
                        return out
        return None

    def imagem(self, video: str, a: float, b: float) -> list:
        r = self._da_base(video, a, b)
        if r is None:
            raise RuntimeError("Não deu para preparar a imagem deste momento.")
        return r

    def preparar_som(self, pedacos: list) -> None:
        """O som do que a base ainda não tem, de uma vez por região e com folga dos dois lados: normalizar o volume de cada
        pedacinho sozinho punha o ruído de uma pausa na altura da voz."""
        falta: dict = {}
        for v, s, n, parado, fps in pedacos:
            if parado or not self.infos[v].tem_audio:
                continue
            if not isinstance(self.falas.get(v), list) or not base._ouvido_ate(self.corte, v, s + n / fps):
                # palavrão e dado pessoal (telefone, endereço) só se acham na fala
                raise RuntimeError("Ainda estou ouvindo este vídeo: o momento sai assim que os bipes puderem entrar.")
            if self._som_da_base(v):            # só depois da conferência: o som feito antes de ouvir a fala está sem bipe
                continue
            falta.setdefault(v, []).append((s, s + n / fps))
        for v, lista in falta.items():
            regioes: list = []
            for a, b in sorted(lista):
                a, b = max(a - FOLGA_SOM_S, 0.0), b + FOLGA_SOM_S
                if regioes and a <= regioes[-1][1]:
                    regioes[-1][1] = max(regioes[-1][1], b)
                else:
                    regioes.append([a, b])
            for a, b in regioes:
                self.sons.setdefault(v, []).append((a, b, self._gravar_som(v, a, b)))

    def _gravar_som(self, video: str, a: float, b: float) -> str:
        """WAV de [a, b] do original: sem palavrão, com a voz limpa, no volume de publicação e com o bipe por cima."""
        from .. import midia
        inf, d = self.infos[video], b - a
        fx = [(x - a, y - a) for x, y in base._unir_exato(base.faixas_do_som(self.corte, video, self.falas[video], self.cfg,
                                                                             float(inf.duracao))) if x < b and y > a]
        env, bipe = base._rampas(fx), "0"
        if fx and str(self.cfg.get("ocultar_som", "bipe")).lower() != "silencio":
            bipe = f"0.1*sin(2*PI*1000*t)*min(1,{env})"
        limpa = "highpass=f=70,afftdn=nr=14:nf=-30," if self.cfg.get("limpar_audio", True) else ""
        # o bipe entra depois do volume, para sair sempre no mesmo nível
        cala = f"aeval=exprs='val(0)*(1-min(1,{env}))|val(1)*(1-min(1,{env}))':c=same," if fx else ""
        poe = f",aeval=exprs='val(0)+{bipe}|val(1)+{bipe}':c=same" if fx else ""
        relogio = base.SOM_NO_RELOGIO if any(base.atrasos(self.videos[video])) else ""
        k = sum(len(x) for x in self.sons.values())
        nome, arq = f"som_{k}.txt", self.pasta / f"som_{k}.wav"
        (self.pasta / nome).write_text(f"[0:a:0]{relogio}aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS,{cala}{limpa}"
                                       f"{base.LUFS},aresample=48000,asetpts=N/SR/TB{poe}[a]", encoding="utf-8")
        # sem -ss no zero: com a imagem começando depois, ele pularia o som de antes dela
        self.rodar([midia.FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + (["-ss", f"{a:.6f}"] if a > 0 else [])
                   + ["-t", f"{d:.3f}", "-vn", "-i", str(Path(self.videos[video]).resolve())] + midia.args_filtro_arquivo(nome)
                   + ["-map", "[a]", "-c:a", "pcm_s16le", str(arq)], duracao=d)
        return str(arq)

    def _som_da_base(self, video: str) -> str | None:
        pronto = ((self.corte.get("base") or {}).get(video) or {}).get("som")
        if pronto and Path(str(pronto)).is_file() and self._confere(str(pronto), lambda: (
                base.som_valido(self.videos[video], video, self.corte, self.cfg, pronto, self.falas))):
            return str(pronto)
        return None

    def som(self, video: str, a: float, n: int, fps: int) -> tuple:
        """(argumentos da entrada, filtro) do som de [a, a + n/fps], com o bipe."""
        d = n / fps
        f = f"aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS,atrim=end={d:.6f},apad=whole_dur={d:.6f},asetpts=N/SR/TB"
        if not self.infos[video].tem_audio:
            return ["-f", "lavfi", "-t", f"{d + 0.1:.3f}", "-i", "anullsrc=r=48000:cl=stereo"], f
        pronto, de = self._som_da_base(video), 0.0
        if not pronto:
            de, _, pronto = next(x for x in self.sons[video] if x[0] <= a + 1e-6 and a + d <= x[1] + 1e-6)
        return ["-ss", f"{max(a - de, 0.0):.6f}", "-t", f"{d + 0.1:.3f}", "-i", pronto], f


def _cortar_wav(arq: str, t0: float, t1: float) -> str:
    """O mesmo WAV, só com [t0, t1]."""
    with wave.open(str(arq), "rb") as w:
        p, sr = w.getparams(), w.getframerate()
        w.setpos(min(int(t0 * sr), w.getnframes()))
        dados = w.readframes(int((t1 - t0) * sr) + sr)
    with wave.open(str(arq), "wb") as w:
        w.setparams(p)
        w.writeframes(dados)
    return str(arq)


def _info_trechos(calc: dict, trechos: list) -> list:
    """Os trechos como midia_item e midia_imagem esperam (os do render, só com o tempo)."""
    fps, em, out = calc["fps"], 0, []
    for p in tempo.trechos_do_render(calc):
        t = trechos[p["k"]]
        out.append({"video": t["video"], "orig_a": p["a"], "orig_b": p["b"], "ints": [(x / fps, y / fps) for x, y in p["rel"]],
                    "offset": em / fps, "oi": t.get("_oi"), "id": t.get("id"), "copia": t.get("copia") or 0})
        em += sum(y - x for x, y in p["rel"]) + p["congela"]
    return out


def _sons_do_final(corte, calc, trechos, infos_t, falas, cfg, pasta, f0: float, d: float, pecas: list, ditos: list):
    """O Mistura com os sons, as músicas e a narração que tocam na janela, no relógio dela; None = nada."""
    from .. import editor_render, efeitos
    if not midia_item.tem_som(corte):
        return None
    ws = legenda_projeto.montar_palavras(corte, legenda_projeto._pecas(calc, trechos), falas, cfg, {})
    ws = legenda_projeto.por_narracao(corte, calc, falas, cfg, *ws)[0]
    falado = editor_render.mapear_faixas(pecas, [(w[0], w[1]) for w in ws])
    total = sum(p[3] for p in calc["passadas"]) / calc["fps"]
    tudo, m = efeitos.Mistura(total, pasta), efeitos.Mistura(d, pasta)
    if not midia_item.por_som(tudo, midia_imagem.som_protegido(corte, cfg, ditos, falas), infos_t, falado,
                              cfg, pasta, pecas, ditos, projeto=cfg.get("_projeto")):
        return None
    for arq, t, dur, g, comeco in tudo.itens:
        if t < f0 + d and t + dur > f0:
            pulo = max(f0 - t, 0.0)
            m.itens.append((arq, max(t - f0, 0.0), dur - pulo, g, comeco + pulo))
    for arq, g, a, b, comeco in tudo.musicas:
        if a < f0 + d and b > f0:
            pulo = max(f0 - a, 0.0)
            m.musicas.append((arq, g, max(a - f0, 0.0), min(b - f0, d), comeco + pulo))
    m.fundos = [(arq, g, max(a - f0, 0.0), min(b - f0, d)) for arq, g, a, b in tudo.fundos if a < f0 + d and b > f0]
    relogio = [(editor_render.mapear_tempo(pecas, tempo._f(e["linha"], 0.0)), tempo._f(e.get("dur"), 0.0),
                tempo._f(e.get("abaixar_original_db"), 0.0)) for e in legenda_projeto.narracoes(corte)]
    if m.musicas:
        fala = [(a - f0, b - f0) for a, b in falado + [(t, t + dn) for t, dn, _ in relogio] if a < f0 + d + 1 and b > f0 - 2]
        m.envelope = efeitos.envelope_ducking([(max(a, 0.0), b) for a, b in fala if b > 0], d, str(m.arquivo_novo("envelope", ".wav")),
                                              duck_db=-efeitos.DUCK_MUSICA_DB)
    baixa = [(t - f0, t + dn - f0, db) for t, dn, db in relogio if db < 0 and t < f0 + d + 1 and t + dn > f0 - 1]
    if baixa:
        m.baixar_voz = efeitos.envelope_original(baixa, d, str(m.arquivo_novo("envelope", ".wav")))
    return None if m.vazia() else m


def renderizar_janela(corte: dict, videos: dict, falas: dict, cfg: dict, t0: float, t1: float, ass, destino, cancelar=None,
                      avisos: list | None = None) -> Path:
    """[t0, t1] do vídeo FINAL (segundos, depois da velocidade) num .mp4 de 540p. `ass` = o de legenda_projeto.ass_do_projeto,
    do projeto inteiro (None = faz aqui). falas = {"V1": [[ini, fim, palavra, prob]]}; vídeo sem a chave = ainda não ouvido.
    corte["ouvido"] = {"V1": s}: fala ouvida só até ali (a mesma conta de tempo da tela).
    Obedece a `cancelar` (base.Cancelado) e só põe o destino no lugar quando está pronto. avisos: lista que
    recebe as frases para a pessoa (um meme que ficou de fora)."""
    from .. import config, editor_render, renderizar as R
    with editor_render.avisos_a_parte() as ditos:        # os avisos são deste pedido, e não de outro que corre junto
        try:
            return _renderizar(corte, videos, falas, cfg, t0, t1, ass, destino, cancelar, config, editor_render, R, ditos)
        finally:
            if avisos is not None:
                avisos += dict.fromkeys(ditos)


def _montar_parte(rodar, pasta: Path, k: int, ent: list, filtros: list, cat: str, quadros: int, fps: int) -> tuple:
    """(arquivo, quadros) da imagem de um punhado de pedaços: o comando e a memória não crescem com o tanto de cortes (no Windows,
    um comando com mais de 32 mil letras nem abre)."""
    from .. import midia
    nome, arq = f"parte_{k}.txt", pasta / f"parte_{k}.mkv"
    (pasta / nome).write_text(";\n".join([*filtros, f"{cat}concat=n={cat.count('[jv')}:v=1:a=0,settb=1/{fps},setpts=N[v]"]), encoding="utf-8")
    rodar([midia.FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + ent + midia.args_filtro_arquivo(nome)
          + ["-map", "[v]", "-r", str(fps), "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", str(arq)])
    return str(arq), quadros


def _som_da_linha(rodar, pasta: Path, sons: list, fps: int) -> Path:
    """O som da linha do tempo num WAV só, quadro a quadro com a imagem. sons = [(entrada, filtro, quadros)]."""
    from .. import midia
    prontos = []
    for k in range(0, len(sons), SONS_POR_VEZ):
        lote, ent, filtros = sons[k:k + SONS_POR_VEZ], [], []
        for j, (args, f, n) in enumerate(lote):
            ent += args
            filtros.append(f"[{j}:a]{f},afade=t=in:st=0:d={FADE_EMENDA},afade=t=out:st={max(n / fps - FADE_EMENDA, 0):.6f}:d={FADE_EMENDA}[ja{j}]")
        filtros.append("".join(f"[ja{j}]" for j in range(len(lote))) + f"concat=n={len(lote)}:v=0:a=1[a]")
        nome, arq = f"linha_{len(prontos)}.txt", pasta / f"linha_{len(prontos)}.wav"
        (pasta / nome).write_text(";\n".join(filtros), encoding="utf-8")
        rodar([midia.FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + ent + midia.args_filtro_arquivo(nome)
              + ["-map", "[a]", "-c:a", "pcm_s16le", str(arq)])
        prontos.append(arq)
    if len(prontos) == 1:
        return prontos[0]
    tudo = pasta / "linha.wav"
    with wave.open(str(tudo), "wb") as fora:
        for k, arq in enumerate(prontos):
            with wave.open(str(arq), "rb") as w:
                if not k:
                    fora.setparams(w.getparams())
                fora.writeframes(w.readframes(w.getnframes()))
    return tudo


def _varrer_sobras(pasta: Path) -> None:
    """Pastas de janelas que morreram no meio (o app fechou, faltou luz)."""
    for velha in pasta.glob(".janela_*"):
        try:
            if time.time() - velha.stat().st_mtime > 3600:
                shutil.rmtree(velha, ignore_errors=True)
        except OSError:
            continue


def _renderizar(corte, videos, falas, cfg, t0, t1, ass, destino, cancelar, config, editor_render, R, ditos: list) -> Path:
    corte = dict(corte, **R.MANTER_CORTE, manter_tudo=True, _plano_versao=2)
    cfg = dict(cfg, **R.MANTER_CFG)
    corte["trechos"] = [dict(t, id=t.get("id") or f"t{t['_oi'] + 1}") for t in legenda_projeto.trechos_validos(corte, videos)]
    trechos = corte["trechos"]
    if not trechos:
        raise RuntimeError("Não há nada na linha do tempo.")
    usados = list(dict.fromkeys(t["video"] for t in trechos))
    destino = Path(destino).resolve()
    editor_render.avisar_desfoque_estragado(corte)
    editor_render.avisar_bipe_estragado(corte)
    destino.parent.mkdir(parents=True, exist_ok=True)
    _varrer_sobras(destino.parent)
    with base._tarefa(videos[usados[0]], cancelar) as tar, \
            tempfile.TemporaryDirectory(dir=destino.parent, prefix=".janela_", ignore_cleanup_errors=True) as tmp:
        pasta = Path(tmp).resolve()
        infos = {v: base._info(videos[v]) for v in usados}
        fps = _fps(cfg, corte, infos)
        ouvidas = {v: x for v, x in falas.items() if isinstance(x, list)}         # as de verdade: quem ainda está sendo ouvido fica de fora
        editor_render.garantir_palavroes(corte, {v: {"palavras": ouvidas.get(v) or []} for v in usados}, cfg)
        durs = {v: i.duracao for v, i in infos.items()}
        calc = legenda_projeto.contar(corte, trechos, {v: ouvidas.get(v) or [] for v in usados}, durs, fps, corte.get("ouvido"))
        final = sum(p[3] for p in calc["passadas"])
        f0, f1 = max(tempo.quadro(float(t0), fps), 0), min(tempo.quadro(min(float(t1), float(t0) + DUR_MAX_S), fps), final)
        if f1 <= f0:
            raise ValueError("Esse momento está fora do vídeo.")
        efeitos_projeto.preparar(corte, calc, corte, ouvidas, legenda_projeto.infos_do_tempo(durs, corte.get("ouvido")))
        proj = corte["_proj"]
        passadas, sobra = _passadas(calc, f0, f1)
        m0, m1 = _faixa(passadas, proj["efeitos"], calc["total"], fps)
        ow, oh = base.TAMANHO[corte.get("formato", "vertical")]
        if ass is None:
            ass = legenda_projeto.ass_do_projeto(corte, falas, {v: {"dur": i.duracao, "w": i.largura, "h": i.altura,
                                                                    "ouvido": (corte.get("ouvido") or {}).get(v)}
                                                                for v, i in infos.items()}, cfg, pasta / "projeto.ass", fps)["ass"]
        tar.conferir()

        # 1) a linha do tempo, da base
        def rodar(cmd, **k):          # prévia parada por mais de 1 min é FFmpeg travado, e não PC lento
            tar.rodar(cmd, **{"timeout": 600.0, "parado": 60.0, "cwd": str(pasta), "minimo": 60.0, **k})
        fontes = _Fontes(corte, videos, falas, cfg, infos, pasta, tar.parou, rodar)
        pedacos = _pedacos(calc, m0, m1)
        fontes.preparar_som([(*p, fps) for p in pedacos])
        fontes.preparar([(*p, fps) for p in pedacos])
        ent, filtros, cat, n_ent, partes, sons = [], [], "", 0, [], []
        em_partes = len(pedacos) > PEDACOS_POR_VEZ
        for j, (v, s, n, parado) in enumerate(pedacos):
            b, feitos, rot = s + (1 if parado else n) / fps, 0, ""
            lista = fontes.imagem(v, s, b)
            for k, (arq, de, a, ate) in enumerate(lista):
                quantos = (n if k == len(lista) - 1 else tempo.quadro(ate - s, fps)) - feitos
                k0 = math.floor(a * base.FPS + 1e-3)                      # o quadro da base que está na tela em `a`
                ss = max(k0 / base.FPS - de - 0.01, 0.0)
                ent += ["-ss", f"{ss:.6f}", "-t", f"{(1 if parado else quantos) / fps + 0.3:.3f}", "-i", arq]
                um = "trim=end_frame=1," if parado else ""
                filtros.append(f"[{n_ent}:v]fps={fps},setpts=PTS-STARTPTS,{um}tpad=stop_mode=clone:stop_duration={n / fps + 1:.3f},"
                               f"trim=end_frame={quantos},setpts=PTS-STARTPTS,setsar=1,format=yuv420p[ji{j}_{k}]")
                rot += f"[ji{j}_{k}]"
                n_ent, feitos = n_ent + 1, feitos + quantos
            filtros.append(f"{rot}concat=n={len(lista)}:v=1:a=0[jv{j}]" if len(lista) > 1 else f"{rot}null[jv{j}]")
            if parado:
                args, f = ["-f", "lavfi", "-t", f"{n / fps + 0.1:.3f}", "-i", "anoisesrc=color=brown:amplitude=0.006:r=48000"], \
                    f"aformat=channel_layouts=stereo,atrim=end={n / fps:.6f},asetpts=N/SR/TB"
            else:
                args, f = fontes.som(v, s, n, fps)
            sons.append((args, f, n))
            cat += f"[jv{j}]"
            juntos = cat.count("[jv")
            quadros = sum(p[2] for p in pedacos[j + 1 - juntos:j + 1])
            if em_partes and (juntos >= PEDACOS_POR_VEZ or quadros >= QUADROS_POR_VEZ or j == len(pedacos) - 1):
                partes.append(_montar_parte(rodar, pasta, len(partes), ent, filtros, cat, quadros, fps))
                ent, filtros, cat, n_ent = [], [], "", 0
        if em_partes:
            for k, (arq, quantos) in enumerate(partes):
                ent += ["-i", arq]
                filtros.append(f"[{k}:v]setpts=N/({fps}*TB),settb=1/{fps},trim=end_frame={quantos}[jv{k}]")
                cat += f"[jv{k}]"
            n_ent = len(partes)
        filtros.append(f"{cat}concat=n={cat.count('[jv')}:v=1:a=0,settb=1/{fps},setpts=N[jv]")     # pedaço de 1 quadro: sem isto o seguinte cai em cima dele
        # imagem e som em comandos separados: juntos, com velocidade, um ficava esperando o outro e o FFmpeg travava
        ent_a, fil_a, n_a = ["-i", str(_som_da_linha(rodar, pasta, sons, fps))], ["[0:a]asetpts=N/SR/TB[ja]"], 1

        # 2) efeitos, memes e legenda, com as decisões do projeto inteiro
        aqui = dict(corte, _proj=dict(proj, total=m1 - m0, efeitos=[
            dict(e, q0=e["q0"] - m0, q1=e["q1"] - m0) for e in proj["efeitos"] if e["q0"] < m1 and max(e["q1"], e["q0"] + 1) > m0 - fps]))
        atual, n_ent, _ = efeitos_projeto.aplicar(aqui, "[jv]", ent, filtros, n_ent, ow, oh, pasta)
        infos_t = _info_trechos(calc, trechos)
        em_pe = {v: i.vertical for v, i in infos.items()}
        rostos = legenda_projeto.planos_e_rostos(corte, legenda_projeto._pecas(calc, trechos), em_pe)[1]
        W, H = R.TAMANHOS[corte.get("formato", "vertical")]
        atual, n_ent, _ = midia_imagem.aplicar(
            corte, atual, ent, filtros, n_ent, ow, oh, fps, calc["total"] / fps, pasta, infos_t,
            lambda a, b: [tuple(x * ow / W for x in c) for c in R._caixas_ass(Path(ass), a, b, W, H)],
            lambda a, b: [r for t, rs in rostos if a - 0.2 <= t <= b + 0.2 for r in rs],
            ditos, cfg.get("_projeto"), cfg=cfg, recorte=(m0 / fps, m1 / fps))
        shutil.copyfile(ass, pasta / "legendas.ass")
        shutil.copytree(config.FONTES, pasta / "fontes")
        filtros.append(f"{atual}settb=1/{fps},setpts=N+{m0},ass=legendas.ass:original_size={W}x{H}:fontsdir=fontes,setpts=N[jl]")

        # 3) volumes e sons dos efeitos (no montado)
        som = "[ja]"
        env = efeitos_projeto.envelope_volumes(corte, pasta / "volumes.wav")
        mist = efeitos_projeto.MisturaProjeto((m1 - m0) / fps, env and _cortar_wav(env, m0 / fps, m1 / fps),
                                              [x for x in efeitos_projeto.sons(aqui, pasta) if x[1] >= 0])
        if not mist.vazia():
            novas = mist.entradas()
            fil_a.append(mist.filtro(som, n_a, "jm"))
            ent_a, n_a, som = ent_a + novas, n_a + novas.count("-i"), "[jm]"

        # 4) velocidade, pausas e replay
        n = len(passadas)
        filtros.append(f"[jl]split={n}" + "".join(f"[vs{j}]" for j in range(n)) if n > 1 else "[jl]null[vs0]")
        fil_a.append(f"{som}asplit={n}" + "".join(f"[as{j}]" for j in range(n)) if n > 1 else f"{som}anull[as0]")
        for j, (x, y, v, q, que, fase) in enumerate(passadas):
            imagem, *audio = editor_render._filtro_passada(j, (x - m0, y - m0, v, q, que), fps, ow, oh, True, fase=fase)
            filtros.append(imagem)
            fil_a += audio
        d = (f1 - f0) / fps
        filtros.append("".join(f"[pv{j}]" for j in range(n)) + f"concat=n={n}:v=1:a=0,settb=1/{fps},setpts=N[jcv]")
        fil_a.append("".join(f"[pa{j}]" for j in range(n)) + f"concat=n={n}:v=0:a=1[jca]")
        filtros.append(f"[jcv]fps={fps},tpad=stop_mode=clone:stop_duration=0.2,trim=start_frame={sobra}:end_frame={sobra + f1 - f0},setpts=PTS-STARTPTS,format=yuv420p[vfim]")
        some = f",afade=t=out:st={max(d - R.FADE_FINAL, 0):.3f}:d={R.FADE_FINAL}" if f1 >= final - 1 else ""

        # 5) sons, músicas e narração (no final)
        fil_a.append(f"[jca]atrim=start={sobra / fps:.6f}:end={sobra / fps + d:.6f},asetpts=PTS-STARTPTS[jcf]")
        som, corte["_passadas"] = "[jcf]", calc["passadas"]
        m = _sons_do_final(corte, calc, trechos, infos_t, ouvidas, cfg, pasta, f0 / fps, d, editor_render.pecas_do_projeto(corte, fps), ditos)
        if m is not None:
            novas = m.entradas()
            fil_a.append(m.filtro(som, n_a, "jfm"))
            ent_a, som = ent_a + novas, "[jfm]"
        fil_a.append(f"{som}apad=whole_dur={d:.6f},atrim=end={d:.6f}{some}[afim]")

        from .. import midia
        (pasta / "filtro.txt").write_text(";\n".join(filtros), encoding="utf-8")
        (pasta / "filtro_som.txt").write_text(";\n".join(fil_a), encoding="utf-8")
        ff = [midia.FFMPEG, "-hide_banner", "-loglevel", "error", "-y"]
        rodar(ff + ent_a + midia.args_filtro_arquivo("filtro_som.txt") + ["-map", "[afim]", "-c:a", "pcm_s16le", "pronto.wav"])
        rodar(ff + ent + midia.args_filtro_arquivo("filtro.txt")
              + ["-map", "[vfim]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-g", str(fps),
                 "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                 "-color_range", "tv", "-r", str(fps), "pronto.mp4"], duracao=d)
        with base._gravando(destino, tar) as parcial:
            rodar(ff + ["-i", "pronto.mp4", "-i", "pronto.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
                        "-ar", "48000", "-movflags", "+faststart", "-f", "mp4", str(parcial)])
    return destino
