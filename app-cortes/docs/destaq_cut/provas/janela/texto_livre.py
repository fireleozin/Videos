"""Protótipo do TEXTO LIVRE na tela (Destaq Cut): um texto que a pessoa escreve -> eventos ASS do mesmo jeito do motor.
Usa só o que já existe em legendas.py: _linhas_cabendo/_quebrar_titulo (quebra que não separa "R$ 340"), _fonte_pil
(medida igual à do libass), _ret_arredondado (tarja), _claro (letra escura ou branca na tarja), texto_tela/_esc."""
import base
from cortes_app import legendas as L

# entrada: 85% -> 103% -> 100% em 0,24 s e saída em 0,25 s (a do gancho, _ANIM_GANCHO)
ENTRADAS = {
    "pulo": L._ANIM_GANCHO,
    "suave": "\\fad(120,200)",
    "seco": "",
}
# medidas num vídeo de lado menor 1080 (fs = Fontsize do libass, que é a altura usWin da fonte)
RECEITAS = {
    "contorno": dict(fonte="Montserrat Black", arq="Montserrat-Black.ttf", fs=124, fs169=104, bord=6.5, shad=3.0,
                     sombra_alfa="70", caixa_alta=False, entrelinha=0.80, cor="#FFFFFF", contorno="#000000"),
    "dinheiro": dict(fonte="Montserrat Black", arq="Montserrat-Black.ttf", fs=150, fs169=124, bord=7.0, shad=4.0,
                     sombra_alfa="60", caixa_alta=True, entrelinha=0.80, cor=L.COR_VERDE, contorno="#04140B"),
    "tarja": dict(fonte="Inter Black", arq="Inter-Black.otf", fs=76, fs169=64, bord=0.0, shad=0.0,
                  sombra_alfa="FF", caixa_alta=False, entrelinha=1.12, cor=None, contorno="#000000"),
}
LARG_MAX = {True: 0.84, False: 0.70}      # vertical: 84% (cabe entre os botões); deitado: 70%


def texto_ass(texto, estilo, t0, t1, W, H, x_pct=50.0, y_pct=None, tam_pct=100.0, cor_canal="#FFE14D",
              entrada="pulo", receitas=RECEITAS, max_linhas=3):
    """(eventos, caixa) — caixa = (x0, y0, x1, y1) em px de W x H: a mesma que a tela usa para as alças."""
    r = receitas[estilo]
    vertical = H >= W
    k = min(W, H) / 1080
    limpo = L.texto_tela(texto)
    if r["caixa_alta"]:
        limpo = limpo.upper()
    fs0 = int((r["fs"] if vertical else r["fs169"]) * tam_pct / 100 * k)
    larg = W * LARG_MAX[vertical]
    linhas, fs = L._linhas_cabendo(limpo, fs0, larg, r["arq"], max_linhas, int(34 * k))
    f = L._fonte_pil(fs, r["arq"])
    alt_l = fs * r["entrelinha"]
    larg_txt = max(L._largura(f, l) for l in linhas)
    alt = alt_l * len(linhas)
    if y_pct is None:
        y_pct = 20.5 if vertical else 14.0       # acima da testa num rosto em close; abaixo do topo dos apps
    cx, cy = W * x_pct / 100, H * y_pct / 100
    T = f"{L._ts(t0)},{L._ts(t1)}"
    anim = ENTRADAS[entrada]
    ev = []
    if estilo == "tarja":
        px, py = 0.42 * fs, 0.20 * fs
        bw, bh = larg_txt + 2 * px, alt + 2 * py
        letra = "#111111" if L._claro(cor_canal) else "#FFFFFF"
        ev.append(f"Dialogue: 8,{T},Caixa,,0,0,0,,{{\\an5\\pos({cx:.0f},{cy:.0f})\\c&H{L._cor_tag(cor_canal)}&\\bord0"
                  f"\\shad0{anim}\\p1}}{L._ret_arredondado(0, 0, bw, bh, 0.24 * fs)}")
        for n, l in enumerate(linhas):
            y = cy - alt / 2 + alt_l * (n + 0.5) + fs * 0.035          # centro óptico da letra na tarja
            ev.append(f"Dialogue: 9,{T},Tit,,0,0,0,,{{\\an5\\pos({cx:.0f},{y:.0f})\\fs{fs}\\c&H{L._cor_tag(letra)}&"
                      f"\\bord0\\shad0{anim}}}{L._esc(l)}")
        return ev, (cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2)
    for n, l in enumerate(linhas):
        y = cy - alt / 2 + alt_l * (n + 0.5)
        ev.append(f"Dialogue: 9,{T},Tit,,0,0,0,,{{\\an5\\pos({cx:.0f},{y:.0f})\\fn{r['fonte']}\\fs{fs}"
                  f"\\c&H{L._cor_tag(r['cor'])}&\\3c&H{L._cor_tag(r['contorno'])}&\\bord{r['bord'] * k:.1f}"
                  f"\\4c&H000000&\\4a&H{r['sombra_alfa']}&\\shad{r['shad'] * k:.1f}{anim}}}{L._esc(l)}")
    b = r["bord"] * k + r["shad"] * k
    return ev, (cx - larg_txt / 2 - b, cy - alt / 2 - b, cx + larg_txt / 2 + b, cy + alt / 2 + b)


def cabecalho(W, H):
    """O mesmo cabeçalho do gerar_ass (mesmos estilos), tirado de um .ass vazio do motor."""
    p = base.TRAB / f"cab_{W}x{H}.ass"
    L.gerar_ass([], 10.0, "", base.config.aparencia(base.cfg_do()), "rosto", {}, str(p), largura=W, altura=H)
    return p.read_text(encoding="utf-8").rstrip("\n") + "\n"
