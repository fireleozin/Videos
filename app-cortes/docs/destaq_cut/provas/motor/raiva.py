"""(f) "raiva" = vermelho + tremor num _ramo só (editor_render._ramo de verdade), em 540x960, clipe sintético de 2 s."""
import sys, subprocess, time
sys.path.insert(0, "/home/user/wt/rascunho/motor/app")
from cortes_app import editor_render as er
ow, oh, t0, t1 = 540, 960, 0.6, 1.6
d, esc = t1 - t0, ow / 1080
A = er.TREMOR_PX["media"] * esc
W2 = int(ow + 2.6 * A) // 2 * 2 + 2; H2 = int(oh * W2 / ow) // 2 * 2 + 2
tremor = (f",scale={W2}:{H2}:flags=bicubic,crop={ow}:{oh}:x='({W2}-{ow})/2+{A:.1f}*sin(2*PI*t*13)*(1-0.6*t/{d:.3f})':"
          f"y='({H2}-{oh})/2+{A:.1f}*cos(2*PI*t*17)*(1-0.6*t/{d:.3f})'")
verm = ",colorchannelmixer=rr=1.15:gg=0.45:bb=0.42,eq=contrast=1.15:saturation=1.1,vignette=angle=PI/4.5"
filtros = []
fim = er._ramo("[0:v]", 0, t0, t1, er._corte(t0, t1) + tremor + verm, filtros)
filtros.append(f"{fim}null[v]")
B = "/home/user/wt/rascunho/motor/saida"
for nome, seek in (("raiva_antes", 0.3), ("raiva_durante", 1.0)):
    t = time.time()
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s={ow}x{oh}:r=30:d=2,format=yuv420p", "-filter_complex",
                        ";".join(filtros), "-map", "[v]", "-ss", str(seek), "-frames:v", "1", f"{B}/{nome}.png"], capture_output=True, text=True)
    print(nome, "código", r.returncode, r.stderr.strip()[-200:], f"{time.time()-t:.2f} s")
