"""RECEITA de riscar palavra e acelerar pausa num só grafo do FFmpeg (uma passada, som e imagem com a mesma duração).
riscar  = fusão de 4 quadros na imagem (3 misturados) + fusão de 24 ms (qsin) no som, no ponto mais quieto perto da borda.
acelerar = imagem 4x (tmix + setpts) + som de fundo do próprio lugar em velocidade normal (começo + fim da pausa)."""
import json, subprocess, sys, time, wave
import numpy as np
import base
from audio_util import X, SR, P, medir, ponto_quieto, db, rms

FPS, D4, H = 30, 4, 0.012                      # quadros da fusão, meia fusão do som


def borda(i):
    """(qa, qb) quietos em volta da palavra i, com a duração tirada em quadros inteiros."""
    a, b = P[i][0], P[i][1]
    ma, mb = min(.10, (P[i - 1][1] - P[i - 1][0]) / 2), min(.10, (P[i + 1][1] - P[i + 1][0]) / 2)
    qa = ponto_quieto(a, max(ma, min(a - P[i - 1][1], .3)), .06)
    qb = ponto_quieto(b, .06, max(mb, min(P[i + 1][0] - b, .3)))
    n = max(round((qb - qa) * FPS), 1)
    s = n / FPS - (qb - qa)
    return qa - s / 2, n


def grafo(src_v, a0, b0, riscos, rapidas, motor=False, fps=FPS):
    """a0/b0 na origem. riscos: índices de palavras. rapidas: [(ini, fim, vezes)] na origem."""
    ev = []
    for i in riscos:
        qa, n = borda(i)
        ya = round((qa - a0) * fps)             # quadro em que a imagem corta (na grade do trecho)
        ev.append(("risco", ya, ya + n, qa - a0 - ya / fps))
    for p0, p1, v in rapidas:
        i0, i1 = int(np.ceil((p0 - a0) * fps)), int(np.floor((p1 - a0) * fps))
        ev.append(("rapida", i0, i1, v))
    ev.sort(key=lambda e: e[1])
    f, pv, pa, emendas = [], [], [], []
    total = round((b0 - a0) * fps)
    cur, out, k = 0, 0, 0
    nv = na = 0
    usos_v, usos_a = [], []
    def vid(x, y, extra=""):
        nonlocal nv
        r = f"v{nv}"; nv += 1
        usos_v.append((r, f"trim=start_frame={x}:end_frame={y},setpts=PTS-STARTPTS{extra}"))
        return r
    def aud(x, y, extra=""):
        nonlocal na
        r = f"a{na}"; na += 1
        usos_a.append((r, f"atrim=start={x / fps:.6f}:end={y / fps:.6f},asetpts=PTS-STARTPTS{extra}"))
        return r
    cadeia = []
    h = D4 // 2
    fd = .008
    for tipo, x, y, z in ev:
        if tipo == "risco" and motor:              # como o motor faz hoje: corte seco e 8 ms para baixo/para cima
            i = [j for j in riscos if abs(round((borda(j)[0] - a0) * fps) - x) < 1][0]
            x, y = round((P[i][0] - a0) * fps), round((P[i][1] - a0) * fps)
            cadeia.append((vid(cur, x), aud(cur, x, f",afade=t=out:st={(x - cur) / fps - fd:.4f}:d={fd}"
                                            + (f",afade=t=in:d={fd}" if cur else ""))))
            out += x - cur; emendas.append(out / fps); cur = y
            continue
        if tipo == "risco":
            cadeia.append((vid(cur, x - h), aud(cur, x - h)))
            out += x - h - cur
            va, vb = vid(x - h, x + h, f",settb=1/{fps}"), vid(y - h, y + h, f",settb=1/{fps}")
            c = h / fps + z                         # centro da fusão do som dentro dos 4 quadros
            # som em amostras (1 quadro = 1600): A vai até c + H, B começa em c - H; a fusão de 2H deixa exatamente 4 quadros
            am = lambda t: int(round(t * SR))
            r1, r2 = f"a{na}", f"a{na + 1}"; na += 2
            usos_a.append((r1, f"atrim=start_sample={am((x - h) / fps)}:end_sample={am((x - h) / fps) + am(c + H)},asetpts=PTS-STARTPTS"))
            usos_a.append((r2, f"atrim=start_sample={am((y - h) / fps) + am(c + H) - am(2 * H)}:end_sample={am((y + h) / fps)},asetpts=PTS-STARTPTS"))
            f.append(f"[{r1}][{r2}]acrossfade=ns={am(2 * H)}:c1=qsin:c2=qsin,asetpts=N/SR/TB[xa{k}]")
            f.append(f"[{va}][{vb}]xfade=transition=fade:duration={D4 / fps:.6f}:offset=0,settb=1/{fps}[xv{k}]")
            cadeia.append((f"xv{k}", f"xa{k}")); k += 1
            emendas.append(out / fps + c)
            out += D4; cur = y + h
        else:
            v = z
            m = y - x
            q = max(round(m / v), 2)
            cadeia.append((vid(cur, x), aud(cur, x)))
            out += x - cur
            mist = f",tmix=frames={int(v)}" if v >= 3 else ""
            cadeia.append((vid(x, y, f"{mist},setpts=PTS*{q}/{m},fps={fps},trim=end_frame={q},setpts=PTS-STARTPTS"), None))
            q1 = q / 2 / fps
            f0, f1 = x / fps, y / fps
            usos_a.append((f"a{na}", f"atrim=start={f0:.6f}:end={f0 + q1 + .02:.6f},asetpts=PTS-STARTPTS")); r1 = f"a{na}"; na += 1
            usos_a.append((f"a{na}", f"atrim=start={f1 - q1 - .02:.6f}:end={f1:.6f},asetpts=PTS-STARTPTS")); r2 = f"a{na}"; na += 1
            f.append(f"[{r1}][{r2}]acrossfade=d=0.04:c1=qsin:c2=qsin,atrim=end={q / fps:.6f},apad=whole_dur={q / fps:.6f},asetpts=N/SR/TB[xa{k}]")
            cadeia[-1] = (cadeia[-1][0], f"xa{k}"); k += 1
            emendas += [out / fps, out / fps + q1, (out + q) / fps]
            out += q; cur = y
    cadeia.append((vid(cur, total), aud(cur, total, f",afade=t=in:d={fd}" if motor else "")))
    out += total - cur
    cab = [f"[0:v]fps={fps},setpts=PTS-STARTPTS,setsar=1,format=yuv420p,split={nv}" + "".join(f"[s{r}]" for r, _ in usos_v),
           f"[0:a]aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS,asplit={na}" + "".join(f"[s{r}]" for r, _ in usos_a)]
    corpo = [f"[s{r}]{c}[{r}]" for r, c in usos_v + usos_a]
    fim = "".join(f"[{v}][{a}]" for v, a in cadeia) + f"concat=n={len(cadeia)}:v=1:a=1[v][a]"
    return ";\n".join(cab + corpo + f + [fim]), out, emendas


def rodar(nome, src, a0, b0, riscos, rapidas, motor=False):
    g, quadros, em = grafo(src, a0, b0, riscos, rapidas, motor)
    (base.TRAB / f"{nome}.txt").write_text(g)
    s = base.SAIDAS / f"{nome}.mkv"
    t0, c0 = time.perf_counter(), base._cpu()
    r = subprocess.run(["taskset", "-c", "0,1", "ffmpeg", "-v", "error", "-y", "-ss", f"{a0:.3f}", "-t", f"{b0 - a0 + .1:.3f}", "-i", str(src),
                        "-ss", f"{a0:.3f}", "-t", f"{b0 - a0 + .1:.3f}", "-i", str(base.AQUI / "audio/584.wav"),
                        "-filter_complex", g.replace("[0:a]", "[1:a]"), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "20", "-c:a", "pcm_s16le", str(s)], capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-1500:]); raise SystemExit(1)
    return s, quadros, em, time.perf_counter() - t0, base._cpu() - c0


if __name__ == "__main__":
    import glob
    LEVE = sorted(glob.glob(str(base.SESSAO / "dados/tmp/copia_leve/*_1280x720.mp4")))[0]
    riscos, rapidas = [47, 49, 57, 67, 78], [(32.03, 33.28, 4), (42.97, 44.10, 4)]
    out = {}
    for nome, motor in (("riscar_receita", False), ("riscar_motor", True)):
        s, q, em, t, c = rodar(nome, LEVE, 30.0, 55.0, riscos, [] if motor else rapidas, motor)
        so = base.sonda(s)
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(s), "-ac", "1", "-f", "f32le", "-"], capture_output=True)
        y = np.frombuffer(r.stdout, np.float32).astype(np.float64)
        med = [medir(y, int(round(e * SR))) for e in em if 0.3 < e < len(y) / SR - 0.3]
        nq = int(subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v", "-show_entries",
                                 "stream=nb_read_packets", "-of", "csv=p=0", str(s)], capture_output=True, text=True).stdout.strip().strip(","))
        out[nome] = {"quadros_pedidos": q, "quadros_no_arquivo": nq, "som_s": round(len(y) / SR, 4), "imagem_s": round(nq / FPS, 4),
                     "estalo_dB(max)": round(max(m[0] for m in med), 1), "buraco_dB(min)": round(min(m[1] for m in med), 1),
                     "por_emenda": [[round(v, 1) for v in m[:2]] for m in med], "segundos": round(t, 1), "cpu": round(c, 1), "emendas": [round(e, 2) for e in em]}
    print(json.dumps(out, ensure_ascii=False, indent=0))
    base.guardar("receita_riscar", out)
