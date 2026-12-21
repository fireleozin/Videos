"""(a) prova com vídeo sintético: o que o motor mexe sozinho numa Edição completa de 1 trecho, tirar_pausas=false."""
import sys, time, shutil, subprocess, json
from pathlib import Path
sys.path.insert(0, "/home/user/wt/rascunho/motor/app")
from cortes_app import config, midia, renderizar as r
B = Path("/home/user/wt/rascunho/motor/saida"); B.mkdir(exist_ok=True)
v = B / "sint.mp4"
if not v.exists():
    # 0-6 s imagem, 6-8 s preto (sem fala), 8-20 s imagem; som: tom só onde "fala"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=20", "-f", "lavfi", "-i",
                    "aevalsrc='0.3*sin(2*PI*300*t)*(between(t,0.5,5)+between(t,9,13.5))+0.002*random(0)':s=48000:d=20",
                    "-vf", "drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill:enable='between(t,6,8)'", "-c:v", "libx264", "-preset",
                    "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(v)], check=True)
falas = [(0.5, "hoje"), (1.0, "eu"), (1.3, "ganhei"), (1.8, "trezentos"), (2.4, "reais"), (3.0, "caraca"), (3.8, "mano"), (4.4, "né"),
         (9.0, "rodei"), (9.5, "duzentos"), (10.0, "quilômetros"), (10.8, "no"), (11.0, "total"), (12.0, "é"), (12.4, "isso"), (13.0, "aí.")]
pal = [[t, round(min(t + 0.45, falas[i + 1][0] if i + 1 < len(falas) else t + 0.45), 2), w] for i, (t, w) in enumerate(falas)]
trs = {"V1": {"palavras": pal, "segmentos": []}}
def roda(nome, extra_corte=None, extra_cfg=None, ap=None, formato="horizontal", dur=20.0):
    cfg = config.carregar()
    cfg.update({"canal": "x", "canal_atual": "x", "modo_lote": "edicao"}, **(extra_cfg or {}))
    if ap is not None:
        cfg["aparencia"] = ap
    corte = {"id": "E1", "titulos": ["a"], "titulo": "a", "titulo_gancho": "", "formato": formato, "modo": "auto",
             "trechos": [{"video": "V1", "inicio": 0.0, "fim": dur, "capitulo": ""}], "tirar_pausas": False, "legendas": True}
    corte.update(extra_corte or {})
    trab = B / f"trab_{nome}"; shutil.rmtree(trab, ignore_errors=True)
    t0 = time.time()
    d = r.renderizar_corte(corte, {"V1": str(v)}, trs, cfg, trab, B / f"{nome}.mp4", previa=True)
    ef = corte.get("efeitos_usados") or {}
    print(f"\n[{nome}] fonte=20.00 s -> vídeo {midia.info(str(B / f'{nome}.mp4')).duracao:.2f} s ({time.time()-t0:.1f} s de render) "
          f"modos={corte.get('modos_usados')}")
    print("   popups", ef.get("popups"), "| enfases", ef.get("enfases"), "| sfx", ef.get("sfx"), "| respiro_final", ef.get("respiro_final"),
          "| planos", ef.get("planos"))
    shutil.rmtree(trab, ignore_errors=True)
    return corte
roda("1_padrao")
LIMPO_AP = {"titulo": {"mostrar": False}, "memes": {"emojis": False, "zoom": False, "popup_dinheiro": False, "zoom_enfase": False,
            "popup_numeros": False, "comentarios": False, "punch_in": False, "auto": False, "comentarios_auto": False, "abertura_forte": False}}
LIMPO_CFG = {"sfx_edicao": False, "musica_edicao": False, "jcut_edicao": False, "transicao_capitulos": False, "usar_tela_final": False,
             "selo_serie_lote": "", "ocultar_dados_pessoais": False}
LIMPO_CORTE = {"_plano_versao": 2, "sem_emojis": True, "memes_auto": False, "comentarios_auto": False, "comentarios": [], "selos": [],
               "selos_ligado": False}
roda("2_tudo_desligado", LIMPO_CORTE, LIMPO_CFG, LIMPO_AP)
roda("3_vert_tudo_desligado", dict(LIMPO_CORTE, modo="cinema"), LIMPO_CFG, LIMPO_AP, formato="vertical")
# vídeo cortado em dois pela agulha: 0-10 e 10-20 (a pessoa só dividiu)
c = roda("4_dividido", dict(LIMPO_CORTE, trechos=[{"video": "V1", "inicio": 0.0, "fim": 5.5}, {"video": "V1", "inicio": 5.5, "fim": 20.0}]),
         LIMPO_CFG, LIMPO_AP)
print("   inicios_trechos do dividido:", c.get("inicios_trechos"))
