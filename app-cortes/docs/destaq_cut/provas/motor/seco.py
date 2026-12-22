"""Ensaio SECO (sem render): roda o _renderizar_corte inteiro com o FFmpeg de montagem trocado por nada e lê o que ele
decidiu (duração, trechos, pop-ups, legendas.ass, filtro.txt). Clipe de teste minúsculo (320x180, 10 fps)."""
import sys, subprocess, shutil, re, time
from pathlib import Path
import os; sys.path.insert(0, "/home/user/wt/rascunho/motor/" + os.environ.get("APP", "app"))
from cortes_app import config, midia, renderizar as r, editor_render as er
B = Path("/home/user/wt/rascunho/motor/saida"); B.mkdir(exist_ok=True)
v = B / "mini.mp4"
if not v.exists():
    # 0-6 s imagem, 6-8 s preto (sem fala), 8-12 s imagem, 12-13 s preto (COM fala), 13-20 s imagem
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=10:d=20", "-f", "lavfi", "-i",
                    "aevalsrc='0.3*sin(2*PI*300*t)*(between(t,0.5,5)+between(t,9,13.5))+0.002*random(0)':s=16000:d=20",
                    "-vf", "drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill:enable='between(t,6,8)+between(t,12,13)'", "-c:v", "libx264",
                    "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(v)], check=True)
falas = [(0.5, "hoje"), (1.0, "eu"), (1.3, "ganhei"), (1.8, "trezentos"), (2.4, "reais"), (3.0, "caraca"), (3.8, "mano"), (4.4, "né"),
         (9.0, "rodei"), (9.5, "duzentos"), (10.0, "quilômetros"), (10.8, "no"), (11.0, "total"), (12.0, "é"), (12.4, "isso"), (13.0, "aí.")]
pal = [[t, round(min(t + 0.45, falas[i + 1][0] if i + 1 < len(falas) else t + 0.45), 2), w] for i, (t, w) in enumerate(falas)]
trs = {"V1": {"palavras": pal, "segmentos": []}, "V2": {"palavras": pal, "segmentos": []}}
r._executar = lambda *a, **k: {"encoder": "seco"}
r._ajustar_loudness = lambda *a, **k: {}
r._trocar_arquivo = lambda a, b: b
def seco(nome, extra_corte=None, extra_cfg=None, ap=None, formato="horizontal", trechos=None):
    cfg = config.carregar(); cfg.update({"canal": "x", "canal_atual": "x", "modo_lote": "edicao", "limpar_audio": False}, **(extra_cfg or {}))
    if ap is not None: cfg["aparencia"] = ap
    corte = {"id": "E1", "titulos": ["a"], "titulo": "a", "titulo_gancho": "", "formato": formato, "modo": "auto",
             "trechos": trechos or [{"video": "V1", "inicio": 0.0, "fim": 20.0, "capitulo": ""}], "tirar_pausas": False, "legendas": True}
    corte.update(extra_corte or {})
    trab = B / f"seco_{nome}"; shutil.rmtree(trab, ignore_errors=True)
    t0 = time.time()
    d = r.renderizar_corte(corte, {"V1": str(v), "V2": str(v)}, trs, cfg, trab, B / f"{nome}.mp4", previa=True)
    ef = corte["efeitos_usados"]
    filtro = (trab / "filtro.txt").read_text()
    ass = (trab / "legendas.ass").read_text()
    falado = [re.sub(r"\{[^}]*\}", "", l.split(",", 9)[-1]) for l in ass.splitlines() if l.startswith("Dialogue")]
    print(f"[{nome}] fonte 20.0 -> {d} s | popups {ef['popups']} | enfases {ef['enfases']} | trans {ef['transicoes']} | sfx {ef['sfx']} "
          f"| inicios {corte.get('inicios_trechos')} | congela {'tpad' in filtro or 'loop=' in filtro} | {time.time()-t0:.2f} s")
    return corte, ass, filtro, falado
AP0 = {"titulo": {"mostrar": False}, "memes": {k: False for k in ("emojis", "zoom", "popup_dinheiro", "zoom_enfase", "popup_numeros",
       "comentarios", "punch_in", "auto", "comentarios_auto", "abertura_forte")}}
CF0 = {"sfx_edicao": False, "musica_edicao": False, "jcut_edicao": False, "transicao_capitulos": False, "usar_tela_final": False,
       "selo_serie_lote": "", "ocultar_dados_pessoais": False}
CO0 = {"_plano_versao": 2, "sem_emojis": True, "memes_auto": False, "comentarios_auto": False, "comentarios": [], "selos": [], "selos_ligado": False}
if __name__ == "__main__":
    c, ass, f, fal = seco("padrao"); print("   ", fal[:6])
    c, ass, f, fal = seco("desligado", CO0, CF0, AP0); print("   ", fal[:6])
    seco("vert_desligado", dict(CO0, modo="cinema"), CF0, AP0, "vertical")
    dois = [{"video": "V1", "inicio": 0.0, "fim": 5.5}, {"video": "V1", "inicio": 5.5, "fim": 20.0}]
    seco("dividido", dict(CO0, trechos=dois), CF0, AP0)
    seco("dividido_trans", dict(CO0, trechos=dois, edicoes=[{"id": "t", "tipo": "transicao", "video": "V1", "trecho": 1, "inicio": 5.5,
         "fim": 5.5, "estilo": "flash"}]), CF0, AP0)
    c, *_ = c, 0
    seco("dois_videos_padrao", {"trechos": [{"video": "V1", "inicio": 0.0, "fim": 20.0, "capitulo": ""}, {"video": "V2", "inicio": 0.0, "fim": 20.0, "capitulo": ""}]})
    seco("dois_videos_deslig", dict(CO0, trechos=[{"video": "V1", "inicio": 0.0, "fim": 20.0}, {"video": "V2", "inicio": 0.0, "fim": 20.0}]), CF0, AP0)
