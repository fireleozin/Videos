import { Libass, libassFunciona } from '../src/lib/libass'

let motor: Libass | null = null
const palco = document.getElementById('palco')!
const prova = {
  funciona: libassFunciona,
  isolado: () => ({ isolado: globalThis.crossOriginIsolated, sab: typeof SharedArrayBuffer }),
  async abrir(o: { ass: string; fontes: string[]; W: number; H: number; fundo?: string }) {
    motor?.fechar()
    palco.innerHTML = ''
    palco.style.width = o.W + 'px'; palco.style.height = o.H + 'px'
    if (o.fundo) {
      const im = new Image(); im.src = o.fundo; await im.decode(); palco.append(im)
    }
    const c = document.createElement('canvas'); palco.append(c)
    const t0 = performance.now()
    motor = await Libass.abrir({ canvas: c, ass: o.ass, fontes: o.fontes, largura: o.W, altura: o.H })
    return performance.now() - t0
  },
  async desenhar(t: number, forcar = true) {
    await motor!.desenhar(t, forcar)
    const ms = motor!.ultimoMs
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))
    return ms
  },
  async trocar(ass: string, fontes: string[], t: number) {
    const t0 = performance.now(); await motor!.trocar(ass, fontes, t); return performance.now() - t0
  },
  async tamanho(W: number, H: number, t: number) {
    palco.style.width = W + 'px'; palco.style.height = H + 'px'
    await motor!.tamanho(W, H, t)
  },
  /** desenha a sequência inteira a `fps` o mais rápido que der e devolve os ms de cada quadro */
  async corrida(de: number, ate: number, fps: number) {
    const ms: number[] = []
    for (let t = de; t < ate; t += 1 / fps) { await motor!.desenhar(t, false); ms.push(motor!.ultimoMs) }
    return ms
  },
}
declare global { interface Window { prova: typeof prova } }
window.prova = prova
document.title = 'pronta'
