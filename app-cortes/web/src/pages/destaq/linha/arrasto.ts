// Um gesto de arrastar do começo ao fim: quem segura é a área que rola (não some nem é redesenhada), rola sozinho na borda,
// Esc cancela e soltar fora da janela vale como soltar.
export interface Ponto { x: number; y: number; alt: boolean }
export interface Gesto {
  area: HTMLElement
  /** quanto a área já rolou, sem perguntar à página (perguntar no meio do arrasto faz ela refazer as contas) */
  rolado: () => number
  rolarPara?: (x: number) => void
  /** largura da coluna de nomes, que não conta como borda */
  esquerda?: number
  /** px até virar arrasto; antes disso é clique */
  limiar?: number
  comecou?: () => void
  /** dx já soma o que a linha rolou */
  mover: (dx: number, p: Ponto) => void
  soltar: () => void
  clicou?: () => void
  /** sempre no fim, tenha dado certo ou não */
  acabou?: (cancelado: boolean) => void
}
const BORDA = 40
let atual: ((cancelar: boolean) => void) | null = null
/** Esc, segundo dedo ou a tela saindo */
export const cancelarArrasto = () => atual?.(true)

export function arrastar(e: PointerEvent, o: Gesto) {
  atual?.(true)
  const { area } = o, id = e.pointerId, x0 = e.clientX, y0 = e.clientY, r0 = o.rolado(), limiar = o.limiar ?? 4
  const caixa = area.getBoundingClientRect()
  let p: Ponto = { x: x0, y: y0, alt: e.altKey }, comecou = false, raf = 0, vivo = true
  try { area.setPointerCapture(id) } catch { /* o ponteiro já soltou */ }
  const passar = () => o.mover(p.x - x0 + o.rolado() - r0, p)
  const borda = () => {
    raf = 0
    if (!vivo || !comecou || !o.rolarPara) return
    const a = caixa.left + (o.esquerda ?? 0) + BORDA - p.x, b = p.x - (caixa.right - BORDA)
    const v = a > 0 ? -Math.min(a, 60) / 3 : b > 0 ? Math.min(b, 60) / 3 : 0
    if (!v) return
    const antes = o.rolado()
    o.rolarPara(antes + v)
    if (o.rolado() !== antes) { passar(); raf = requestAnimationFrame(borda) }
  }
  const fim = (cancelar: boolean) => {
    if (!vivo) return
    vivo = false
    atual = null
    cancelAnimationFrame(raf)
    area.removeEventListener('pointermove', move); area.removeEventListener('pointerup', solta)
    area.removeEventListener('pointercancel', some); area.removeEventListener('lostpointercapture', perdeu)
    window.removeEventListener('blur', perdeu); window.removeEventListener('keydown', tecla, true)
    try { area.releasePointerCapture(id) } catch { /* já soltou */ }
    document.documentElement.style.cursor = ''
    if (comecou) { if (!cancelar) o.soltar() } else if (!cancelar) o.clicou?.()
    o.acabou?.(cancelar)
  }
  const move = (ev: PointerEvent) => {
    if (ev.pointerId !== id) return
    if (ev.pointerType === 'mouse' && ev.buttons === 0) return fim(false)     // soltou onde a página não viu
    p = { x: ev.clientX, y: ev.clientY, alt: ev.altKey }
    if (!comecou) {
      if (Math.abs(p.x - x0) < limiar && Math.abs(p.y - y0) < limiar) return
      comecou = true
      o.comecou?.()
    }
    passar()
    if (!raf) raf = requestAnimationFrame(borda)
  }
  const solta = (ev: PointerEvent) => { if (ev.pointerId === id) fim(false) }
  const some = (ev: PointerEvent) => { if (ev.pointerId === id) fim(ev.pointerType === 'touch') }
  const perdeu = () => fim(!comecou)
  const tecla = (ev: KeyboardEvent) => { if (ev.key === 'Escape') { ev.preventDefault(); ev.stopImmediatePropagation(); fim(true) } }
  area.addEventListener('pointermove', move); area.addEventListener('pointerup', solta)
  area.addEventListener('pointercancel', some); area.addEventListener('lostpointercapture', perdeu)
  window.addEventListener('blur', perdeu); window.addEventListener('keydown', tecla, true)
  atual = fim
}
