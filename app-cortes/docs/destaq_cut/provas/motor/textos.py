"""(b) protótipo do tipo "texto" só com o que legendas.py já tem. Entrada em tempo MONTADO (depois do _janela)."""
import os, sys, math
sys.path.insert(0, "/home/user/wt/rascunho/motor/" + os.environ.get("APP", "app2"))
from cortes_app import legendas as L

# estilo -> (fonte ASS, arquivo da fonte, tamanho base 9:16, tamanho base 16:9)
ESTILOS_TEXTO = {"contorno": ("Inter Black", "Inter-Black.otf", 96, 72), "verde": ("Inter Black", "Inter-Black.otf", 112, 84),
                 "tarja": ("Inter Black", "Inter-Black.otf", 80, 60)}
FAIXA = {True: {"alta": (.22, .26, .30, .18), "media": (.45, .41, .49, .37, .53), "baixa": (.58, .55, .61, .52)},
         False: {"alta": (.16, .20, .24), "media": (.48, .42, .54), "baixa": (.70, .66, .62)}}
ANIM = {"pop": L._ANIM_GANCHO, "aparecer": "\\fad(180,180)", "nenhuma": ""}

def textos_na_tela(textos, W, H, ocupado, rostos_tempo, fim, cor_dinheiro=L.COR_VERDE):
    """(eventos, cede): cede = [(t0, t1, y0, y1)] para _legenda_cede. Só o texto em x,y livre (ou sem lugar) faz a legenda ceder."""
    vertical, ev, cede = H > W, [], []
    for t in sorted(textos, key=lambda x: x["t0"]):
        t0, t1 = t["t0"], min(t["t1"], fim)
        txt = L.texto_tela(t["texto"])
        if not txt or t1 - t0 < 0.1:
            continue
        fonte, arq, tv, th = ESTILOS_TEXTO.get(t.get("estilo"), ESTILOS_TEXTO["contorno"])
        fs0 = int((tv if vertical else th) * min(max(t.get("tamanho", 100), 40), 250) / 100)
        linhas, fs = L._linhas_cabendo(txt, fs0, W * (.84 if vertical else .7), arq, 3, 34)
        f = L._fonte_pil(fs, arq)
        al = fs * 1.16
        px, py = (fs * .5, fs * .3) if t.get("estilo") == "tarja" else (fs * .15, fs * .1)
        bw, bh = max(L._largura(f, l) for l in linhas) + 2 * px, al * len(linhas) + 2 * py
        livre = t.get("x") is not None and t.get("y") is not None
        if livre:
            cx = min(max(t["x"] * W, bw / 2), W - bw / 2); cy = min(max(t["y"] * H, bh / 2), H - bh / 2)
        else:
            cx = W / 2
            zonas = [z for tm, rs in rostos_tempo or [] if t0 - .3 <= tm <= t1 + .3 for z in L.zonas_rosto(rs, W, H)]
            def custo(cy):
                y0, y1 = cy - bh / 2, cy + bh / 2
                n = 10 * sum(1 for a, b, ta, tb in ocupado if ta < t1 and t0 < tb and y0 < b + 12 and a - 12 < y1)
                return n + sum(1 for zx0, zx1, zy0, zy1 in zonas if cx - bw / 2 < zx1 and zx0 < cx + bw / 2 and y0 < zy1 and zy0 < y1)
            cand = [min(max(p * H, bh / 2 + (230 if vertical else 40)), H - bh / 2) for p in FAIXA[vertical].get(t.get("posicao"), FAIXA[vertical]["alta"])]
            cy = min(cand, key=custo)
        if livre or any(ta < t1 and t0 < tb and cy - bh / 2 < b and a < cy + bh / 2 for a, b, ta, tb in ocupado):
            cede.append((t0, t1, cy - bh / 2, cy + bh / 2))
        ocupado.append((cy - bh / 2, cy + bh / 2, t0, t1))
        T, an = f"{L._ts(t0)},{L._ts(t1)}", ANIM.get(t.get("animacao"), ANIM["pop"])
        cor = {"verde": cor_dinheiro, "tarja": "#111111"}.get(t.get("estilo"), t.get("cor") or "#FFFFFF")
        if t.get("estilo") == "tarja":
            ev.append(f"Dialogue: 12,{T},Caixa,,0,0,0,,{{\\an5\\pos({cx:.0f},{cy:.0f})\\c&H{L._cor_tag('#FFE14D')}&\\bord0\\shad0{an}\\p1}}"
                      f"{L._ret_arredondado(0, 0, bw, bh, fs * .28)}")
        borda = "\\bord0\\shad0" if t.get("estilo") == "tarja" else f"\\bord{fs * .075:.1f}\\3c&H000000&\\shad{fs * .03:.1f}\\4c&H000000&\\4a&H70&"
        for n, l in enumerate(linhas):
            y = cy - al * len(linhas) / 2 + al * (n + .5) + fs * .04
            ev.append(f"Dialogue: 13,{T},Pop,,0,0,0,,{{\\an5\\pos({cx:.0f},{y:.0f})\\fn{fonte}\\b1\\fs{fs}\\c&H{L._cor_tag(cor)}&{borda}{an}}}{L._esc(l)}")
    return ev, cede

if __name__ == "__main__":
    from pathlib import Path
    import subprocess
    from cortes_app import config
    B = Path("/home/user/wt/rascunho/motor/saida"); fontes = "/home/user/wt/rascunho/motor/app2/fontes"
    pal = [(0.2, 0.5, "hoje", 0), (0.5, 0.8, "eu", 0), (0.8, 1.2, "ganhei", 0), (1.2, 1.8, "trezentos", 0), (1.8, 2.3, "no", 0), (2.3, 2.8, "bolso", 0)]
    ap = config.aparencia({"aparencia": {"titulo": {"mostrar": False}, "legenda": {"estilo": "branca"}}})
    for nome, W, H in (("v", 1080, 1920), ("h", 1920, 1080)):
        p = B / f"texto_{nome}.ass"
        L.gerar_ass(pal, 3.0, "", ap, "", {}, str(p), largura=W, altura=H, rostos_tempo=[], planos=[(0.0, "cinema")])
        s = p.read_text(encoding="utf-8").rstrip("\n").split("\n")
        k = s.index("[Events]") + 2
        cab, ev = s[:k], s[k:]
        occ = [(H * .68 - 70, H * .68 + 70, 0, 3.0)] if H > W else [(H - 190, H, 0, 3.0)]
        tx = [dict(t0=0.0, t1=3.0, texto="R$ 300 no bolso", estilo="verde", posicao="alta"),
              dict(t0=0.0, t1=3.0, texto="Essa parte aqui é importante, presta atenção", estilo="contorno", posicao="media"),
              dict(t0=0.0, t1=3.0, texto="segunda, 7h da manhã", estilo="tarja", posicao="baixa")]
        novos, cede = textos_na_tela(tx, W, H, occ, [], 3.0)
        for c in cede: ev = L._legenda_cede(ev, *c)
        p.write_text("\n".join(cab + ev + novos) + "\n", encoding="utf-8")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x5a6a7a:s={W//2}x{H//2}:r=30:d=3", "-vf",
                        f"ass={p}:fontsdir={fontes}", "-ss", "1.5", "-frames:v", "1", str(B / f"texto_{nome}.png")], check=True)
        print(nome, "eventos novos", len(novos), "legenda cede", cede)
