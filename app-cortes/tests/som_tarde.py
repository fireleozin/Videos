"""Som que começa 0,4 s depois da imagem: clarão e apito juntos aos 2 s. Mede quanto o apito sai adiantado no vídeo pronto."""
import sys, subprocess, tempfile
from pathlib import Path
raiz = sys.argv[1]      # pasta app-cortes a medir; mais um argumento qualquer = como projeto
sys.path.insert(0,raiz)
import numpy as np
from cortes_app import config, midia, renderizar
d=Path(tempfile.mkdtemp(prefix="som_tarde_")); f=d/"tarde.mp4"; ATRASO=0.4
subprocess.run([midia.FFMPEG,"-v","error","-y","-f","lavfi","-i","color=gray:s=640x360:r=30:d=8","-itsoffset",str(ATRASO),"-f","lavfi","-i",
 f"aevalsrc=0.4*sin(2*PI*1000*t)*between(t\\,{2-ATRASO}\\,{2.2-ATRASO})+0.003*random(0):s=48000:d=7.6","-vf","drawbox=c=white:t=fill:enable='between(t,1.99,2.19)'",
 "-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac",str(f)],check=True)
def medir(a):
    v=np.frombuffer(subprocess.run([midia.FFMPEG,"-v","error","-i",str(a),"-vf","fps=30,scale=16:16,format=gray","-f","rawvideo","-"],capture_output=True).stdout,np.uint8).reshape(-1,256).mean(1)
    s=np.abs(np.frombuffer(subprocess.run([midia.FFMPEG,"-v","error","-i",str(a),"-af","aresample=async=1:first_pts=0,bandpass=f=1000:w=100","-ac","1","-ar","48000","-f","f32le","-"],capture_output=True).stdout,np.float32))
    return round(float(np.argmax(v>v.max()*.6)/30),3), round(float(np.argmax(s>s.max()*.5)/48000),3)
print("original",medir(f))
cfg=config.carregar(); cfg.update({"canal":"x","canal_atual":"x","desfocar_placas":False,"limpar_audio":False})
for nome,ini in (("trecho do zero",0),("trecho de 1 s",1.0)):
    c={"id":"E1","edicao":True,"titulos":["a"],"titulo":"a","formato":"horizontal","modo":"cinema","tirar_pausas":False,"legendas":False,"trechos":[{"video":"V1","inicio":ini,"fim":6}]}
    if len(sys.argv)>2: c["manter_tudo"]=True
    o=d/f"s{ini}.mp4"; renderizar.renderizar_corte(c,{"V1":str(f)},{"V1":{"palavras":[],"segmentos":[]}},cfg,d/f"t{ini}",o,previa=True)
    v,s=medir(o); print(nome,"imagem",v,"som",s,"adiantado",round(v-s,3))
