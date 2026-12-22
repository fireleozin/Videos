"""Quadros do Destaq Cut para conferir com os olhos, no FFmpeg que estiver no PATH (use o mesmo que o app instala).

    python3 tests/olhar_destaq.py <pasta de saída>        (~1 min; não grava nada no repositório)

Gera empe.png e deitado.png, com 5 quadros cada, na ordem de MOMENTOS, e diz o que cada um tem de mostrar. As provas
automáticas rodam com:  python3 -m pytest -q tests/midia -k destaq"""
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI.parent), str(AQUI)]
# (segundos na cena de origem; None = 1,5 s antes do fim do vídeo pronto, o que olhar)
MOMENTOS = [(3.0, "zoom que fica: a imagem cresce em volta do CENTRO (nada foge para um canto), legenda parada"),
            (5.6, "raiva: vermelho, tremor e borda escura; sem faixa preta nas bordas"),
            (9.6, "trecho a 2x, logo depois da pausa a 3x: imagem inteira, sem quadro verde, preto ou repetido de outro lugar"),
            (12.0, "meme com borda branca e emoji com fundo transparente, sem cobrir o texto, a legenda nem um ao outro"),
            (None, "to be continued: sépia (não esverdeada), imagem parada, seta e texto inteiros")]


def main(saida: Path) -> None:
    import ensaio_seco as seco
    from cortes_app import config
    saida.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        config.DADOS, config.CACHE = tmp / "dados", tmp / "dados" / "cache"
        config.CONFIG_FILE = config.DADOS / "config.json"
        config.CACHE.mkdir(parents=True)
        from cortes_app import midia, renderizar
        from cortes_app.destaq import acervo, tempo

        def ff(*a):
            subprocess.run([midia.FFMPEG, "-v", "error", "-y", *map(str, a)], check=True)
        print(subprocess.run([midia.FFMPEG, "-version"], capture_output=True, text=True).stdout.splitlines()[0])
        ff("-f", "lavfi", "-i", "mandelbrot=s=1280x720:r=30:end_scale=0.05", "-f", "lavfi", "-i", "sine=f=200:d=14", "-t", 14, "-c:v",
           "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", tmp / "cena.mp4")
        ff("-f", "lavfi", "-i", "smptebars=s=480x270:r=30:d=2", "-f", "lavfi", "-i", "sine=f=600:d=2", "-c:v", "libx264", "-pix_fmt",
           "yuv420p", "-c:a", "aac", tmp / "meme.mp4")
        original = acervo.caminho
        acervo.caminho = lambda o, r, projeto=None: tmp / "meme.mp4" if o == "meme" else original(o, r, projeto)

        def e(i, t, a, b, **k):
            return dict(id=i, tipo=t, video="V1", inicio=a, fim=b, ligado=True, **k)
        for nome, formato in (("empe", "vertical"), ("deitado", "horizontal")):
            corte = {"id": "E1", "edicao": True, "manter_tudo": True, "titulos": ["a"], "titulo": "a", "formato": formato, "modo": "cinema",
                     "tirar_pausas": False, "riscos": [], "trechos": [{"id": "t1", "video": "V1", "inicio": 0, "fim": 14}],
                     "pausas_regra": {"jeito": "acelerar", "velocidade": 3.0, "minimo_s": 0.7, "excecoes": []},
                     "aparencia": {"legenda": {"prefixo_dinheiro": True}}, "edicoes": [
                         e("z", "zoom", 0.5, 4, fica=True, intensidade="media"), e("r", "raiva", 5, 6.5),
                         e("v", "velocidade", 9, 10, velocidade=2),
                         e("m", "midia", 10.5, 13, origem="meme", ref="x", midia="video", nome="m", pos={"modo": "auto"}),
                         e("j", "midia", 10.5, 13, origem="emoji", ref="chorando_de_rir", midia="imagem", nome="j", pos={"modo": "auto"}),
                         e("t", "texto", 10.5, 13, texto="Caiu de novo", estilo="contorno", pos={"modo": "alta"}), e("c", "continua", 14, 17)]}
            cfg = config.carregar()
            cfg.update({"canal": "x", "canal_atual": "x", "desfocar_placas": False})
            pronto = tmp / f"{nome}.mp4"
            renderizar.renderizar_corte(corte, {"V1": str(tmp / "cena.mp4")}, {"V1": {"palavras": seco.PALAVRAS, "segmentos": []}}, cfg,
                                        tmp / f"trab_{nome}", pronto, previa=True)
            for a in corte["relatorio_render"]["avisos"]:
                print("AVISO:", a)
            relogio = tempo.montar_tempo(corte, {"V1": seco.PALAVRAS}, {"V1": {"dur": midia.info(str(tmp / "cena.mp4")).duracao}}, 30)
            ent = []
            for k, (s, _) in enumerate(MOMENTOS):
                t = relogio["total_final"] - 1.5 if s is None else tempo.para_final(relogio, tempo.para_montado(relogio, "V1", s))
                ff("-ss", t, "-i", pronto, "-frames:v", 1, "-vf", "scale=-2:480", tmp / f"{nome}{k}.png")
                ent += ["-i", tmp / f"{nome}{k}.png"]
            ff(*ent, "-filter_complex", f"hstack={len(MOMENTOS)}", saida / f"{nome}.png")
            print(saida / f"{nome}.png")
    for k, (_, o_que) in enumerate(MOMENTOS, 1):
        print(f"{k}º quadro: {o_que}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.gettempdir()) / "olhar_destaq")
