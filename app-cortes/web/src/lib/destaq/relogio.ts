// Relógio do editor, fora do React: quem precisa de 60 quadros por segundo (agulha, legenda, régua) assina e mexe no DOM.
// `t` é o segundo do vídeo FINAL. Quem manda no tempo é o player (`ligarMotor`); sem player (vídeo ainda preparando, ou o
// modo de exemplo) o relógio anda sozinho.
export interface MotorRelogio { ir(t: number): void; tocar(): void; pausar(): void }
export interface Relogio {
  readonly t: number
  readonly tocando: boolean
  duracao: number
  /** `sozinho`: foi o app que andou, não a pessoa (não conta em `gestos`) */
  ir(t: number, sozinho?: boolean): void
  tocar(): void
  pausar(): void
  alternar(): void
  /** quantas vezes a pessoa andou, tocou ou parou: quem quer levar a agulha confere se ela não mexeu no meio */
  readonly gestos: number
  /** recebe o tempo já (na hora de assinar) e a cada mudança */
  assinar(f: (t: number) => void): () => void
  /** tocou ou parou */
  assinarEstado(f: (tocando: boolean) => void): () => void
  /** o player assume o tempo; devolve quem solta */
  ligarMotor(m: MotorRelogio): () => void
  /** só para o player: o quadro que está na tela e se está tocando */
  doMotor(t: number, tocando: boolean): void
}

export function criarRelogio(duracao = 0): Relogio {
  const ouvintes = new Set<(t: number) => void>()
  const deEstado = new Set<(v: boolean) => void>()
  let t = 0, tocando = false, dur = duracao, motor: MotorRelogio | null = null, raf = 0, antes = 0, gestos = 0
  const prender = (x: number) => Math.min(Math.max(Number.isFinite(x) ? x : 0, 0), Math.max(dur, 0))
  const por = (x: number) => { t = x; for (const f of [...ouvintes]) f(t) }
  const estado = (v: boolean) => { if (v !== tocando) { tocando = v; for (const f of [...deEstado]) f(v) } }
  const passo = (agora: number) => {
    if (!tocando || motor) return
    const x = t + (antes ? (agora - antes) / 1000 : 0)
    antes = agora
    if (x >= dur) { por(dur); estado(false); return }
    por(x)
    raf = requestAnimationFrame(passo)
  }
  const r: Relogio = {
    get t() { return t },
    get tocando() { return tocando },
    get gestos() { return gestos },
    get duracao() { return dur },
    set duracao(d) { dur = Math.max(0, d || 0); if (t > dur) r.ir(dur, true) },
    ir(x, sozinho) {
      if (!sozinho) gestos++
      const alvo = prender(x)
      if (motor) motor.ir(alvo)
      por(alvo)
    },
    tocar() {
      if (tocando || dur <= 0) return
      gestos++
      if (motor) { motor.tocar(); return }
      if (t >= dur - 0.05) por(0)
      antes = 0
      estado(true)
      raf = requestAnimationFrame(passo)
    },
    pausar() {
      if (tocando) gestos++
      if (motor) { motor.pausar(); return }
      cancelAnimationFrame(raf)
      estado(false)
    },
    alternar() { if (tocando) r.pausar(); else r.tocar() },
    assinar(f) { ouvintes.add(f); f(t); return () => { ouvintes.delete(f) } },
    assinarEstado(f) { deEstado.add(f); f(tocando); return () => { deEstado.delete(f) } },
    ligarMotor(m) {
      cancelAnimationFrame(raf)
      estado(false)
      motor = m
      m.ir(t)
      return () => { if (motor === m) { motor = null; estado(false) } }
    },
    doMotor(x, v) { if (x !== t) por(prender(x)); estado(v) },
  }
  return r
}
