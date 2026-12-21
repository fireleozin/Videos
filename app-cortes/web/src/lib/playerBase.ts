// Player da base leve do Destaq Cut: toca os pedaços que ficaram, em sequência, e dá os relógios de quem desenha por cima.
//
// A base é um vídeo leve por arquivo de origem (540p, já no formato do projeto, placa borrada e bipe aplicados), SEM
// cortes. O vídeo final é uma lista de pedaços dela. São três relógios, os mesmos do motor:
//   base     o do <video>, igual ao do vídeo de origem;
//   montado  os pedaços emendados, sem contar velocidade nem replay. É o do .ass: o motor queima a legenda ANTES de
//            acelerar e repetir (renderizar.py, filtro ass; editor_render.pos_processar vem depois);
//   final    o do vídeo pronto: agulha, régua, música.
//     montado = começo do pedaço no montado + (base - início do pedaço)
//     final   = começo do pedaço no final   + (base - início do pedaço) / velocidade
//
// Emenda sem engasgo: dois <video> se revezam. Enquanto um toca, o outro já espera parado no primeiro quadro do próximo
// pedaço, atrás dele. Na emenda, um passa para trás e o outro sai andando. Os dois tocam pelo mesmo AudioContext, então a
// saída de som nunca para e a troca tem uma rampa de 8 ms (sem estalo). Com um <video> só e um salto (currentTime = x) a
// imagem para e o som some por ~0,1 s a cada corte.
import { useCallback, useEffect, useRef, useState } from 'react'

export interface PedacoBase {
  /** endereço da base leve */
  url: string
  /** começo e fim na base, em segundos (o mesmo tempo do vídeo de origem) */
  inicio: number
  fim: number
  /** 1 = normal; 2 = pausa acelerada; 0.5 = câmera lenta (padrão 1) */
  velocidade?: number
  /** sem som neste pedaço */
  mudo?: boolean
  /** segundo do vídeo montado (o do .ass) no começo do pedaço. Só o replay informa, porque ele volta; os outros
   *  continuam de onde o anterior parou */
  montado?: number
}

export interface PedacoNoFinal extends Required<PedacoBase> {
  /** começo e duração no vídeo final */
  t0: number
  dur: number
}

/** Coloca os pedaços no tempo do vídeo final. Vizinhos que continuam um no outro viram um só (não há o que pular). */
export function montarPedacos(lista: PedacoBase[]): PedacoNoFinal[] {
  const saida: PedacoNoFinal[] = []
  let t0 = 0, m0 = 0
  for (const x of lista) {
    const velocidade = x.velocidade && x.velocidade > 0 ? x.velocidade : 1
    const mudo = !!x.mudo
    if (!(x.fim - x.inicio > 0.01)) continue
    const montado = x.montado ?? m0
    const ant = saida[saida.length - 1]
    if (ant && ant.url === x.url && ant.velocidade === velocidade && ant.mudo === mudo && Math.abs(ant.fim - x.inicio) < 0.002
      && Math.abs(montado - m0) < 0.002) {
      ant.fim = x.fim
      ant.dur = (ant.fim - ant.inicio) / velocidade
    } else {
      saida.push({ url: x.url, inicio: x.inicio, fim: x.fim, velocidade, mudo, montado, t0, dur: (x.fim - x.inicio) / velocidade })
    }
    const u = saida[saida.length - 1]
    t0 = u.t0 + u.dur
    m0 = u.montado + u.fim - u.inicio
  }
  return saida
}

export const duracaoFinal = (ps: PedacoNoFinal[]) => (ps.length ? ps[ps.length - 1].t0 + ps[ps.length - 1].dur : 0)

/** Segundo do vídeo final -> pedaço e segundo na base. */
export function naBase(ps: PedacoNoFinal[], t: number): { k: number; s: number } | null {
  if (!ps.length) return null
  let k = ps.findIndex((p) => t < p.t0 + p.dur)
  if (k < 0) k = ps.length - 1
  const p = ps[k]
  return { k, s: p.inicio + Math.min(Math.max(t - p.t0, 0), p.dur) * p.velocidade }
}

const dentro = (p: PedacoNoFinal, s: number) => Math.min(Math.max(s - p.inicio, 0), p.fim - p.inicio)
/** Segundo na base, dentro do pedaço -> segundo do vídeo final. */
export const noFinal = (p: PedacoNoFinal, s: number) => p.t0 + dentro(p, s) / p.velocidade
/** Segundo na base, dentro do pedaço -> segundo do vídeo montado (o do .ass). */
export const noMontado = (p: PedacoNoFinal, s: number) => p.montado + dentro(p, s)

export interface EstadoPlayer {
  tocando: boolean
  /** esperando o arquivo (disco lento, base ainda abrindo) */
  esperando: boolean
  duracao: number
  /** qual dos dois <video> aparece */
  ativo: 0 | 1
  erro: string | null
}

/** `tempo` = segundo do vídeo final (agulha); `montado` = segundo do .ass (legenda e textos) */
export type Ouvinte = (tempo: number, montado: number) => void

/** Rampa do som na emenda (s), igual à do motor. */
const RAMPA = 0.008

/** Um <video> só pode ser ligado a um AudioContext uma vez na vida: guarda para quando a tela montar de novo. */
const ligados = new WeakMap<HTMLVideoElement, { ctx: AudioContext; ganho: GainNode }>()

export class PlayerBase {
  private ps: PedacoNoFinal[] = []
  private a: 0 | 1 = 0
  private k = 0
  private t = 0
  private quer = false
  /** pedaço em que o <video> de trás já está parado no começo, com a imagem pronta (-1 = ainda não) */
  private pronto = -1
  /** hora em que a imagem ficou segura esperando o próximo pedaço (0 = não está) */
  private segurando = 0
  private raf = 0
  /** hora do último passo e de quanto em quanto tempo eles vêm (s): 60 Hz, 144 Hz ou PC engasgando */
  private antes = 0
  private ritmo = 1 / 60
  private vivo = true
  private ctx: AudioContext | null = null
  private ouvintes = new Set<Ouvinte>()
  private desligar: (() => void)[] = []
  private estado: EstadoPlayer = { tocando: false, esperando: false, duracao: 0, ativo: 0, erro: null }
  /** para medir: quantos ms cada emenda esperou o próximo pedaço (0 = ele já estava pronto) */
  readonly emendas: number[] = []

  constructor(private readonly videos: [HTMLVideoElement, HTMLVideoElement], private readonly aoMudar: (e: EstadoPlayer) => void) {
    videos.forEach((v, i) => {
      v.preload = 'auto'
      v.playsInline = true
      const ouvir = (nome: string, f: () => void) => {
        v.addEventListener(nome, f)
        this.desligar.push(() => v.removeEventListener(nome, f))
      }
      ouvir('seeked', () => this.chegou(i as 0 | 1))
      ouvir('loadeddata', () => this.chegou(i as 0 | 1))
      ouvir('waiting', () => { if (i === this.a && this.quer) this.mudar({ esperando: true }) })
      ouvir('playing', () => { if (i === this.a) this.mudar({ esperando: false }) })
      ouvir('error', () => {
        if (!v.getAttribute('src')) return
        this.pausar()
        this.mudar({ erro: 'Não consegui abrir a prévia deste vídeo.' })
      })
      this.vigiarQuadros(v, i as 0 | 1)
    })
    // janela minimizada ou coberta: o navegador para de chamar o `passo`, e o som seguiria por dentro do que foi cortado
    const sumiu = () => { if (document.hidden) this.pausar() }
    document.addEventListener('visibilitychange', sumiu)
    this.desligar.push(() => document.removeEventListener('visibilitychange', sumiu))
    this.mostrar()
  }

  // ---------------------------------------------------------------- o que a tela usa
  get tempo() { return this.t }
  get montado() {
    const p = this.ps[this.k]
    return p ? p.montado + Math.min(Math.max(this.t - p.t0, 0), p.dur) * p.velocidade : 0
  }
  get duracao() { return duracaoFinal(this.ps) }
  get pedacos(): readonly PedacoNoFinal[] { return this.ps }

  /** Recebe os relógios a cada quadro que aparece (e a cada salto com o player parado). */
  aoQuadro(f: Ouvinte): () => void {
    this.ouvintes.add(f)
    f(this.t, this.montado)
    return () => { this.ouvintes.delete(f) }
  }

  /** Troca a lista de pedaços (cortou, voltou, acelerou). Fica no mesmo ponto da ORIGEM se ele ainda existe. */
  definir(lista: PedacoBase[]) {
    const p = this.ps[this.k]
    const s = p ? p.inicio + (this.t - p.t0) * p.velocidade : 0
    this.ps = montarPedacos(lista)
    const j = p ? this.ps.findIndex((x) => x.url === p.url && s >= x.inicio - 1e-3 && s < x.fim) : -1
    this.mudar({ duracao: this.duracao, erro: null })
    if (p && j >= 0 && this.ps[j].velocidade === p.velocidade && !this.videos[this.a].seeking && !this.segurando) {
      // o ponto continua valendo: não mexe em quem está tocando (um salto daria um engasgo), só no que vem depois
      this.k = j
      this.t = noFinal(this.ps[j], s)
      this.som(this.a, this.ps[j].mudo ? 0 : 1)
      this.preparar()
      this.avisar()
    } else {
      this.ir(j >= 0 ? noFinal(this.ps[j], s) : this.t)
    }
  }

  ir(tempo: number) {
    const t = Math.min(Math.max(tempo, 0), Math.max(this.duracao - 0.001, 0))
    const alvo = naBase(this.ps, t)
    this.t = t
    if (!alvo) { this.avisar(); return }
    this.k = alvo.k
    this.segurando = 0
    const v = this.videos[this.a], p = this.ps[alvo.k]
    this.levar(v, p, alvo.s)
    this.som(this.a, p.mudo ? 0 : 1)
    this.preparar()
    this.avisar()
    if (this.quer) this.andar(v)
  }

  /** Chamar a partir de um clique ou tecla: é o gesto que libera o som no navegador. */
  tocar() {
    if (!this.ps.length || this.quer) return
    this.quer = true
    this.ligarSom()
    if (this.t >= this.duracao - 0.05) this.ir(0)
    else this.som(this.a, this.ps[this.k].mudo ? 0 : 1)
    this.andar(this.videos[this.a])
    this.mudar({ tocando: true })
    cancelAnimationFrame(this.raf)
    this.antes = 0
    this.raf = requestAnimationFrame(this.passo)
  }

  pausar() {
    this.quer = false
    this.segurando = 0
    cancelAnimationFrame(this.raf)
    this.videos.forEach((v) => v.pause())
    this.mudar({ tocando: false, esperando: false })
  }

  volume(v: number) { this.videos.forEach((x) => { x.volume = Math.min(Math.max(v, 0), 1) }) }

  destruir() {
    this.pausar()
    this.vivo = false
    this.desligar.forEach((f) => f())
    this.ouvintes.clear()
    this.videos.forEach((v) => { v.removeAttribute('src'); v.load() })
    this.ctx?.suspend().catch(() => undefined)
  }

  // ---------------------------------------------------------------- por dentro
  private get outro() { return (1 - this.a) as 0 | 1 }

  private mudar(e: Partial<EstadoPlayer>) {
    const novo = { ...this.estado, ...e }
    if ((Object.keys(novo) as (keyof EstadoPlayer)[]).every((c) => novo[c] === this.estado[c])) return
    this.estado = novo
    this.aoMudar(novo)
  }

  private avisar() { const m = this.montado; this.ouvintes.forEach((f) => f(this.t, m)) }

  private mostrar() {
    // os dois ficam desenhados (um atrás do outro): escondido com display/visibility, o navegador não prepara a imagem
    this.videos.forEach((v, i) => { v.style.zIndex = i === this.a ? '1' : '0' })
    this.mudar({ ativo: this.a })
  }

  private ligarSom() {
    try {
      const ctx = ligados.get(this.videos[0])?.ctx ?? new AudioContext({ latencyHint: 'interactive' })
      for (const v of this.videos) {
        if (ligados.has(v)) continue
        const ganho = ctx.createGain()
        ctx.createMediaElementSource(v).connect(ganho).connect(ctx.destination)
        ligados.set(v, { ctx, ganho })
        v.muted = false      // daqui em diante quem cala é o ganho
      }
      this.ctx = ctx
      this.som(this.outro, 0)
      ctx.resume().catch(() => undefined)
    } catch { /* sem AudioContext o som sai direto dos <video> (ver `som`) */ }
  }

  private som(i: 0 | 1, nivel: 0 | 1) {
    const x = ligados.get(this.videos[i])
    if (!x) { this.videos[i].muted = !nivel; return }
    const g = x.ganho.gain, t = x.ctx.currentTime
    g.cancelScheduledValues(t)
    g.setValueAtTime(g.value, t)
    g.linearRampToValueAtTime(nivel, t + RAMPA)
  }

  /** Leva um <video> parado ao segundo `s` do pedaço (abre o arquivo se for outro). */
  private levar(v: HTMLVideoElement, p: PedacoNoFinal, s: number) {
    if (v.getAttribute('src') !== p.url) { v.src = p.url; v.load() }
    v.defaultPlaybackRate = p.velocidade
    v.playbackRate = p.velocidade
    // 1 ms para dentro do quadro: no limite exato, alguns arquivos mostram o quadro de antes
    const alvo = Math.max(0, s) + 0.001
    if (Math.abs(v.currentTime - alvo) > 0.004 || v.seeking) v.currentTime = alvo
    else this.chegou(v === this.videos[0] ? 0 : 1)
  }

  /** Deixa o <video> de trás parado no primeiro quadro do próximo pedaço. */
  private preparar() {
    this.pronto = -1
    const prox = this.ps[this.k + 1], v = this.videos[this.outro]
    v.pause()
    this.som(this.outro, 0)
    if (prox) this.levar(v, prox, prox.inicio)
  }

  /** O <video> está no ponto pedido e já tem a imagem (o aviso de um salto antigo cai fora em `seeking`). */
  private chegou(i: 0 | 1) {
    const v = this.videos[i]
    if (v.seeking || v.readyState < 2) return
    if (i !== this.a) { this.pronto = this.k + 1 } else if (!this.quer) this.avisar()
  }

  private andar(v: HTMLVideoElement) {
    v.play().catch((e: unknown) => {
      if (this.vivo && this.quer && !(e instanceof DOMException && e.name === 'AbortError')) this.pausar()
    })
  }

  /** Relógio fino: o tempo do quadro que acabou de aparecer (e não o do áudio, que pode estar uns ms à frente). */
  private vigiarQuadros(v: HTMLVideoElement, i: 0 | 1) {
    const quadro = (_agora: number, m: VideoFrameCallbackMetadata) => {
      if (!this.vivo) return
      const p = this.ps[this.k]
      if (this.quer && i === this.a && p && !v.seeking) {
        this.t = noFinal(p, m.mediaTime)
        this.avisar()
      }
      v.requestVideoFrameCallback(quadro)
    }
    v.requestVideoFrameCallback(quadro)
  }

  private passo = (agora: number) => {
    if (!this.quer) return
    this.raf = requestAnimationFrame(this.passo)
    if (this.antes) this.ritmo += 0.2 * (Math.min(Math.max((agora - this.antes) / 1000, 0.004), 0.06) - this.ritmo)
    this.antes = agora
    const v = this.videos[this.a], p = this.ps[this.k]
    if (!p || v.seeking) return
    // a troca só aparece na tela uma a duas atualizações depois: pede um pouco antes, para não mostrar o que foi cortado
    if ((p.fim - v.currentTime) / p.velocidade > this.ritmo * 1.5 && !v.ended) return
    if (this.k + 1 >= this.ps.length) {
      this.pausar()
      this.t = this.duracao
      this.avisar()
    } else if (this.pronto === this.k + 1) {
      this.trocar()
    } else if (!this.segurando) {      // o próximo ainda não abriu: segura a última imagem do pedaço
      this.segurando = agora
      this.som(this.a, 0)
      v.pause()
    }
  }

  private trocar() {
    const velho = this.videos[this.a]
    this.emendas.push(this.segurando ? Math.round(performance.now() - this.segurando) : 0)
    if (this.emendas.length > 500) this.emendas.shift()
    this.segurando = 0
    this.a = this.outro
    this.k += 1
    const p = this.ps[this.k]
    this.andar(this.videos[this.a])
    this.mostrar()
    this.som(this.outro, 0)
    this.som(this.a, p.mudo ? 0 : 1)
    this.t = p.t0
    this.avisar()
    // o de trás só salta para o pedaço seguinte depois da rampa do som
    setTimeout(() => { if (this.vivo && this.videos[this.outro] === velho && this.pronto !== this.k + 1) this.preparar() }, RAMPA * 1000 + 4)
  }
}

/** Gancho: ligue `refA` e `refB` em dois <video> empilhados do mesmo tamanho. `aoQuadro` dá os relógios a cada quadro
 *  para a legenda e a agulha, sem passar pelo React; `tempo` e `montado` são os mesmos, 10 vezes por segundo. */
export function usePlayerBase(pedacos: PedacoBase[]) {
  const refA = useRef<HTMLVideoElement>(null)
  const refB = useRef<HTMLVideoElement>(null)
  const player = useRef<PlayerBase | null>(null)
  const espera = useRef(new Set<Ouvinte>())
  const [estado, setEstado] = useState<EstadoPlayer>({ tocando: false, esperando: false, duracao: 0, ativo: 0, erro: null })
  const [relogios, setRelogios] = useState({ tempo: 0, montado: 0 })
  const chave = JSON.stringify(pedacos)

  useEffect(() => {
    if (!refA.current || !refB.current) return
    const p = new PlayerBase([refA.current, refB.current], setEstado)
    player.current = p
    let ultimo = 0
    const soltar = [p.aoQuadro((tempo, montado) => {
      const agora = performance.now()
      if (agora - ultimo > 95 || tempo === 0) { ultimo = agora; setRelogios({ tempo, montado }) }
    }), ...[...espera.current].map((f) => p.aoQuadro(f))]
    return () => { soltar.forEach((f) => f()); p.destruir(); player.current = null }
  }, [])

  useEffect(() => { player.current?.definir(JSON.parse(chave) as PedacoBase[]) }, [chave])
  const acertar = useCallback(() => {
    if (player.current) setRelogios({ tempo: player.current.tempo, montado: player.current.montado })
  }, [])
  useEffect(() => { if (!estado.tocando) acertar() }, [estado.tocando, acertar])

  const aoQuadro = useCallback((f: Ouvinte) => {
    espera.current.add(f)
    const soltar = player.current?.aoQuadro(f)
    return () => { espera.current.delete(f); soltar?.() }
  }, [])
  const ir = useCallback((t: number) => { player.current?.ir(t); acertar() }, [acertar])
  const tocar = useCallback(() => player.current?.tocar(), [])
  const pausar = useCallback(() => player.current?.pausar(), [])
  return { refA, refB, player, ...estado, ...relogios, aoQuadro, ir, tocar, pausar }
}
