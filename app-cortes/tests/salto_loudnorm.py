"""Mostra o salto que o loudnorm deixa no relógio do som (lido nos pacotes, sem aresample, que o esconderia).
python3 tests/salto_loudnorm.py [ffmpeg] [ffprobe]"""
import subprocess, sys, tempfile, os
PASTA=tempfile.mkdtemp()
FF=sys.argv[1] if len(sys.argv)>1 else "ffmpeg"; FP=sys.argv[2] if len(sys.argv)>2 else "ffprobe"
print(subprocess.run([FF,"-version"],capture_output=True,text=True).stdout.split("\n")[0])
src=r"aevalsrc=0.5*sin(2*PI*1000*t)*lt(mod(t\,0.5)\,0.05):s=48000:d=13"
def salto(nome,af,dur_v,cv="libx264",ext="mp4",v=True):
    out=os.path.join(PASTA, f"min.{ext}")
    a=[FF,"-v","error","-y"]+(["-f","lavfi","-i",f"color=gray:s=64x64:r=30:d={dur_v}"] if v else [])+["-f","lavfi","-i",src,"-filter_complex",f"[{1 if v else 0}:a]{af}[a]"]+(["-map","0:v"] if v else [])+["-map","[a]","-c:a","aac",out]
    r=subprocess.run(a,capture_output=True,text=True)
    if r.returncode: print(nome,"ERRO",r.stderr[-200:]); return
    p=[float(x.strip(",")) for x in subprocess.run([FP,"-v","error","-select_streams","a","-show_entries","packet=pts_time","-of","csv=p=0",out],capture_output=True,text=True).stdout.split()]
    print(f"{nome:46}",[(round(x,3),round(1000*(y-x-1024/48000),1)) for x,y in zip(p,p[1:]) if abs(y-x-1024/48000)>.002] or "sem salto")
L="loudnorm=I=-14:TP=-2.0:LRA=11"
for d in (12.0,12.034,12.067,20.04):
    c=f"atrim=end={d},asetpts=PTS-STARTPTS,"
    salto(f"{d} loudnorm,aresample",c+L+",aresample=48000",d)
    salto(f"{d} + afade",c+L+",aresample=48000,afade=t=in:st=0:d=0.03",d)
    salto(f"{d} + asetpts",c+L+",aresample=48000,asetpts=N/SR/TB",d)
salto("12.034 aevalsrc curto, sem atrim",L+",aresample=48000",12.034)
