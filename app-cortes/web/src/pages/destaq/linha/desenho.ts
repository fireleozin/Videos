// O que é desenhado em <canvas>: régua, miniaturas do vídeo e palavras. Milhares de coisas pequenas que, em elementos da
// página, deixariam a rolagem lenta.
import { useEffect, useMemo, useState } from 'react'
import type { Preparo, TiraMiniaturas } from '../../../api/tiposDestaq'
import type { PedacoFinal } from '../../../lib/destaq/edl.ts'
import { duracao, mmssCurto, mmssd } from '../nomes'
import { POR_SEGUNDO } from './onda'
import { busca } from './tempo'
import type { Bloco, Emenda, PalavrasNaLinha, PausaNaLinha } from './tempo'

export type CorDoTema = (nome: string, alfa?: number) => string
/** var(--x) não vale no canvas (ele ignora calado): lê o valor de verdade e relê quando o tema muda. */
export function useCores(): CorDoTema {
  const [vez, setVez] = useState(0)
  useEffect(() => {
    const o = new MutationObserver(() => setVez((v) => v + 1))
    o.observe(document.documentElement, { attributes: true, attributeFilter: ['data-tema'] })
    void document.fonts?.ready.then(() => setVez((v) => v + 1))
    return () => o.disconnect()
  }, [])
  return useMemo(() => {
    void vez
    const est = getComputedStyle(document.documentElement), lidas = new Map<string, string>()
    return (nome, alfa = 1) => {
      let v = lidas.get(nome)
      if (v === undefined) { v = est.getPropertyValue(`--${nome}`).trim() || '128 128 128'; lidas.set(nome, v) }
      return `rgb(${v} / ${alfa})`
    }
  }, [vez])
}

export interface TiraPronta { img: CanvasImageSource; t: TiraMiniaturas; colunas: number }
export type Tiras = Record<string, TiraPronta>
const guardadas = new Map<string, Promise<TiraPronta | null>>()
function carregar(t: TiraMiniaturas): Promise<TiraPronta | null> {
  let p = guardadas.get(t.url)
  if (!p) {
    p = new Promise((ok) => {
      const img = new Image()
      img.onload = async () => {
        // a tira pode vir em várias linhas (vídeo comprido passa da largura máxima de um JPEG)
        const colunas = Math.max(1, Math.round(img.naturalWidth / t.w))
        ok({ img: await createImageBitmap(img).catch(() => img), t, colunas })
      }
      img.onerror = () => { guardadas.delete(t.url); ok(null) }
      img.src = t.url
    })
    guardadas.set(t.url, p)
  }
  return p
}
export function useTiras(preparo: Preparo): Tiras {
  const [tiras, setTiras] = useState<Tiras>({})
  const lista = Object.entries(preparo).flatMap(([v, p]) => (p.tira?.url ? [[v, p.tira] as const] : []))
  const chave = lista.map(([v, t]) => `${v} ${t.url.length} ${t.url.slice(0, 200)} ${t.n}`).join('|')
  useEffect(() => {
    let vivo = true
    for (const [v, t] of lista) void carregar(t).then((x) => { if (x && vivo) setTiras((a) => (a[v] === x ? a : { ...a, [v]: x })) })
    return () => { vivo = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chave])
  return tiras
}

/** Acerta o tamanho do canvas para a tela (só quando muda) e devolve o pincel já limpo. */
export function pincel(c: HTMLCanvasElement | null, larg: number, alt: number): CanvasRenderingContext2D | null {
  const g = c?.getContext('2d')
  if (!c || !g) return null
  const d = window.devicePixelRatio || 1, w = Math.max(1, Math.round(larg * d)), h = Math.max(1, Math.round(alt * d))
  if (c.width !== w || c.height !== h) { c.width = w; c.height = h; c.style.width = `${larg}px`; c.style.height = `${alt}px` }
  g.setTransform(d, 0, 0, d, 0, 0)
  g.clearRect(0, 0, larg, alt)
  g.textBaseline = 'middle'
  return g
}
const FONTE = (px: number, peso = 500) => `${peso} ${px}px "Inter Variable", Inter, system-ui, sans-serif`

const PASSOS = [0.1, 0.2, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1200, 3600]
export function desenharRegua(g: CanvasRenderingContext2D, o: { x0: number; larg: number; alt: number; pxs: number; dur: number; cor: CorDoTema }) {
  const { x0, larg, alt, pxs, dur, cor } = o
  const passo = PASSOS.find((s) => s * pxs >= 72) ?? 3600
  const sub = [passo / 10, passo / 5, passo / 4, passo / 2].find((s) => s * pxs >= 8) ?? passo
  g.font = FONTE(12)
  const n0 = Math.max(0, Math.floor(x0 / pxs / sub)), n1 = Math.min(Math.floor(dur / sub + 1e-6), Math.ceil((x0 + larg) / pxs / sub))
  const porPasso = Math.round(passo / sub)
  for (let n = n0; n <= n1; n++) {
    const x = Math.round(n * sub * pxs - x0), forte = n % porPasso === 0
    g.fillStyle = cor(forte ? 'texto3' : 'linha2')
    g.fillRect(x, forte ? alt - 9 : alt - 5, 1, forte ? 9 : 5)
    if (forte) { g.fillStyle = cor('texto2'); g.fillText(passo < 1 ? mmssd(n * sub) : mmssCurto(n * sub), x + (n === 0 ? 10 : 4), alt / 2 - 1) }
  }
}

export function desenharTira(g: CanvasRenderingContext2D, o: { blocos: Bloco[]; pedacos: PedacoFinal[]; tiras: Tiras; x0: number; larg: number; alt: number; pxs: number; cor: CorDoTema }) {
  const { blocos, pedacos, tiras, x0, larg, alt, pxs, cor } = o
  let k = 0
  for (const b of blocos) {
    const X = b.a * pxs - x0, F = b.b * pxs - x0
    if (F < 0 || X > larg) continue
    const e = Math.max(X, 0), d = Math.min(F, larg)
    g.fillStyle = cor('tl-fala', 0.45)
    g.fillRect(e, 0, d - e, alt)
    const t = tiras[b.video]
    if (!t) continue
    const tw = (alt * t.t.w) / t.t.h
    // junto do começo do pedaço: a mesma miniatura não anda quando a linha rola
    for (let i = Math.max(0, Math.floor(-X / tw)); ; i++) {
      const x = X + i * tw
      if (x >= d) break
      const f = (x + x0) / pxs
      while (k > 0 && pedacos[k].em > f) k--
      while (k + 1 < pedacos.length && pedacos[k + 1].em <= f + 1e-6) k++
      const p = pedacos[k]
      const s = p.parado ? p.ini : p.ini + (f - p.em) * p.vel
      const q = Math.min(t.t.n - 1, Math.max(0, Math.floor(s / t.t.passo_s)))
      const w = Math.min(tw, F - x)
      g.drawImage(t.img, (q % t.colunas) * t.t.w, Math.floor(q / t.colunas) * t.t.h, Math.max(1, (t.t.w * w) / tw), t.t.h, x, 0, w, alt)
    }
  }
}

/** Um risco a cada 3 px, do tamanho do som mais alto daquele instante. `de` = segundo da gravação na beira esquerda. */
export function desenharOnda(g: CanvasRenderingContext2D, o: { picos: Uint8Array; de: number; larg: number; alt: number; pxs: number; cor: CorDoTema }) {
  const { picos, de, larg, alt, pxs, cor } = o, passo = 3, k0 = Math.floor((de * pxs) / passo)
  g.fillStyle = cor('texto2', 0.55)
  for (let k = k0; ; k++) {          // preso ao segundo da gravação: a onda não "ferve" quando a linha rola
    const x = k * passo - de * pxs
    if (x >= larg) break
    const a = Math.max(0, Math.floor(((k * passo) / pxs) * POR_SEGUNDO)), b = Math.max(a + 1, Math.floor((((k + 1) * passo) / pxs) * POR_SEGUNDO))
    let m = 0
    for (let i = a; i < b && i < picos.length; i++) if (picos[i] > m) m = picos[i]
    const h = Math.max(1, (m / 255) * (alt - 4))
    g.fillRect(x, (alt - h) / 2, 2, h)
  }
}

export interface AvisoFala { a: number; b: number; texto: string }
export function desenharFala(g: CanvasRenderingContext2D, o: {
  palavras: PalavrasNaLinha; pausas: PausaNaLinha[]; emendas: Emenda[]; avisos: AvisoFala[]; escolhida: (p: PausaNaLinha) => boolean; riscoEscolhido: string | null
  velPausa: number; /** px até escrever o aviso outra vez: a largura da vista, para nunca haver dois à mostra */ repete: number; frases: boolean; x0: number; larg: number; alt: number; pxs: number; cor: CorDoTema
}) {
  const { palavras: w, x0, larg, alt, pxs, cor } = o
  const t0 = x0 / pxs, t1 = (x0 + larg) / pxs, m = 3, h = alt - 2 * m, meio = alt / 2 + 0.5
  for (const a of o.avisos) {
    if (a.b < t0 || a.a > t1) continue
    const X = a.a * pxs - x0, L = (a.b - a.a) * pxs
    g.save(); g.beginPath(); g.rect(X, 0, L, alt); g.clip()
    g.font = FONTE(12); g.fillStyle = cor('texto3')
    const vao = Math.min(10, Math.max(3, L - g.measureText(a.texto).width - 3))      // com respiro, se houver lugar
    for (let x = X + vao; x < Math.min(X + L, larg); x += o.repete) if (x > -200) g.fillText(a.texto, x, meio)     // repete: rolando, sempre há um à vista
    g.restore()
  }
  g.font = FONTE(12)
  for (const p of o.pausas) {
    if (p.b < t0 || p.a > t1) continue
    const x = p.a * pxs - x0, L = Math.max((p.b - p.a) * pxs, 3), rapida = p.jeito === 'acelerar', esc = o.escolhida(p)
    g.fillStyle = cor('tl-grade', rapida ? 0.65 : 0.28)
    g.fillRect(x, m, L, h)
    if (rapida) {       // risquinhos inclinados: passa depressa
      g.save(); g.beginPath(); g.rect(x, m, L, h); g.clip()
      g.strokeStyle = cor('texto2', 0.5); g.lineWidth = 1; g.beginPath()
      for (let q = x - h; q < x + L; q += 6) { g.moveTo(q, m + h); g.lineTo(q + h, m) }
      g.stroke(); g.restore()
    }
    if (esc) { g.strokeStyle = cor('primario-borda'); g.lineWidth = 2; g.strokeRect(x + 1, m, Math.max(L - 2, 1), h) }
    const s = duracao(p.fim - p.inicio), nome = L > 84 ? (rapida ? `pausa ${String(o.velPausa).replace('.', ',')}x` : `pausa ${s}`) : rapida ? `${String(o.velPausa).replace('.', ',')}x` : s
    const wt = g.measureText(nome).width
    if (L > wt + 8) {
      if (rapida) { g.fillStyle = cor('tl-fundo', 0.85); g.fillRect(x + (L - wt) / 2 - 3, m + 1, wt + 6, h - 2) }
      g.fillStyle = cor('texto2'); g.fillText(nome, x + (L - wt) / 2, meio)
    }
  }
  const letra = cor('texto'), barra = cor('tl-fala', 0.8), fraca = cor('tl-fala', 0.35)
  for (let i = Math.max(0, busca(w.ini, t0) - 1); i < w.ini.length && w.ini[i] < t1; i++) {
    const x = w.ini[i] * pxs - x0, L = Math.max((w.fim[i] - w.ini[i]) * pxs - 1, 1)
    g.fillStyle = w.some[i] ? fraca : barra
    g.fillRect(x, m, L, h)
    if (L > (o.frases ? 30 : 16) && w.txt[i]) {
      g.fillStyle = letra
      if (g.measureText(w.txt[i]).width <= L - 5) g.fillText(w.txt[i], x + 3, meio)
      else { g.save(); g.beginPath(); g.rect(x, 0, L - 1, alt); g.clip(); g.fillText(w.txt[i], x + 3, meio); g.restore() }
    }
  }
  for (const e of o.emendas) {
    if (e.t < t0 || e.t > t1) continue
    const x = Math.round(e.t * pxs - x0), esc = !!e.risco && e.risco === o.riscoEscolhido
    g.fillStyle = cor(esc ? 'primario-borda' : 'erro', esc ? 1 : 0.9)
    g.fillRect(x - 1, 1, 2, alt - 2)
    g.beginPath(); g.moveTo(x - 4, 0); g.lineTo(x + 4, 0); g.lineTo(x, 5); g.fill()
  }
}
