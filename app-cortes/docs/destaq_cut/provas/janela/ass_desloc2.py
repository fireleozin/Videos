"""O .ass do projeto INTEIRO queimado só na janela, com o relógio deslocado, dá os mesmos quadros? (fundo sintético)"""
import pickle, re, subprocess, time, json
import base
R = pickle.loads((base.TRAB / "seco_janelas.pkl").read_bytes())
res = {}
for f, W, H in (("v", 540, 960), ("h", 960, 540)):
    T = R[f"todo_{f}"]
    (base.TRAB / f"todo_{f}.ass").write_text(T["ass"], encoding="utf-8")
    m = re.search(r"ass=[^\[\];]*", T["filtro"]).group(0)
    fd = re.search(r"fontsdir=[^:,\[\];]*", m)
    filtro = f"ass={base.TRAB}/todo_{f}.ass:fontsdir=/home/user/Videos/app-cortes/fontes"
    print(m[:200])
    for t0 in (31.0, 52.0):
        n0 = round(t0 * 30); t0 = n0 / 30
        src = f"testsrc2=s={W}x{H}:r=30:d={t0 + 10:.4f}"
        q = {}
        for nome, vf in (("todo", f"{filtro},trim=start_frame={n0}:end_frame={n0 + 300}"),
                         ("janela", f"trim=start_frame={n0}:end_frame={n0 + 300},setpts=PTS-STARTPTS,setpts=PTS+{t0:.6f}/TB,{filtro},setpts=PTS-{t0:.6f}/TB")):
            c0 = base._cpu(); t = time.time()
            r = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", src, "-vf", vf, "-f", "framemd5", "-"], capture_output=True, text=True, cwd=str(base.TRAB))
            q[nome] = [l.split(",")[-1].strip() for l in r.stdout.splitlines() if not l.startswith("#")]
            q[nome + "_cpu"] = round(base._cpu() - c0, 1)
            if r.returncode: print(r.stderr[-300:])
        r0 = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", src, "-vf", f"trim=start_frame={n0}:end_frame={n0 + 300}", "-f", "framemd5", "-"], capture_output=True, text=True)
        lim = [l.split(",")[-1].strip() for l in r0.stdout.splitlines() if not l.startswith("#")]
        print("quadros com algo desenhado", sum(a != b for a, b in zip(lim, q["janela"])))
        dif = sum(a != b for a, b in zip(q["todo"], q["janela"]))
        res[f"{f}_{t0:.1f}"] = {"quadros": [len(q["todo"]), len(q["janela"])], "diferentes": dif}
        print(f, round(t0, 2), res[f"{f}_{t0:.1f}"], q["todo_cpu"], q["janela_cpu"], flush=True)
base.guardar("ass_desloc_fontes", res)
