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
//
// Pedaço sem endereço (o arquivo ainda está sendo preparado) e pedaço parado (congelar) andam pelo relógio de parede. O som
// pode vir de outro arquivo (a base não tem som): cada <video> ganha um <audio> companheiro, que segue o tempo dele.
import { useCallback, useEffect, useRef, useState } from 'react'

export interface PedacoBase {
  /** endereço da base leve; '' = ainda não há vídeo deste pedaço (o tempo anda sozinho) */
  url: string
  /** começo e fim no vídeo de origem, em segundos */
  inicio: number
  fim: number
  /** 1 = normal; 2 = pausa acelerada; 0.5 = câmera lenta (padrão 1). Acima de 4x não há som */
  velocidade?: number
  /** sem som neste pedaço */
  mudo?: boolean
  /** segundo do vídeo montado (o do .ass) no começo do pedaço. Só o replay informa, porque ele volta; os outros
   *  continuam de onde o anterior parou */
  montado?: number
  /** de que vídeo é: acha o mesmo ponto quando o endereço muda (a base ficou pronta). Sem isto, vale o endereço */
  origem?: string
  /** segundo da origem em que o arquivo começa (a base chega em partes; padrão 0) */
  desloc?: number
  /** nome da parte da base. Mudou só o endereço dela (foi refeita): quem está tocando a antiga vai até o fim com ela */
  parte?: string
  /** segura a imagem de `inicio` por tantos segundos do montado (congelar) */
  parado?: number
  /** o som vem deste arquivo, no tempo da origem ('' = o do próprio vídeo) */
  som?: string
  /** volume por faixa da origem: [de, até, ganho] (1 = como gravado, 0 = mudo) */
  ganhos?: [number, number, number][]
  /** começo no vídeo final, quando quem monta já sabe (senão, continua de onde o anterior parou) */
  final?: number
}

export interface PedacoNoFinal extends Required<Omit<PedacoBase, 'final'>> {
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
    const parado = Math.max(0, x.parado ?? 0)
    const conta = parado || x.fim - x.inicio
    if (!(conta > 0.01)) continue
    const montado = x.montado ?? m0
    const novo: PedacoNoFinal = {
      url: x.url, inicio: x.inicio, fim: parado ? x.inicio : x.fim, velocidade, mudo: !!x.mudo, montado, origem: x.origem ?? x.url, desloc: x.desloc ?? 0, parte: x.parte ?? '',
      parado, som: x.som ?? '', ganhos: x.ganhos ?? [], t0: x.final ?? t0, dur: conta / velocidade,
    }
    const ant = saida[saida.length - 1]
    if (ant && !ant.parado && !parado && ant.url === novo.url && ant.origem === novo.origem && ant.desloc === novo.desloc && ant.som === novo.som
      && ant.velocidade === velocidade && ant.mudo === novo.mudo && Math.abs(ant.fim - x.inicio) < 0.002 && Math.abs(montado - m0) < 0.002) {
      ant.fim = x.fim
      ant.dur = (ant.fim - ant.inicio) / velocidade
      if (x.ganhos) ant.ganhos = [...ant.ganhos, ...x.ganhos.filter((g) => !ant.ganhos.includes(g))]
    } else {
      // o app arredonda cada passada para o quadro: o fim de uma encosta no começo da outra, sem buraco nem sobra
      if (ant && Math.abs(novo.t0 - ant.t0 - ant.dur) < 0.05) ant.dur = Math.max(0.001, novo.t0 - ant.t0)
      saida.push(novo)
    }
    const u = saida[saida.length - 1]
    t0 = u.t0 + u.dur
    m0 = u.montado + (u.parado || u.fim - u.inicio)
  }
  return saida
}

export const duracaoFinal = (ps: PedacoNoFinal[]) => (ps.length ? ps[ps.length - 1].t0 + ps[ps.length - 1].dur : 0)

/** Segundo do vídeo final dentro do pedaço -> segundo da origem. */
const naOrigem = (p: PedacoNoFinal, t: number) => (p.parado ? p.inicio : Math.min(p.inicio + Math.min(Math.max(t - p.t0, 0), p.dur) * p.velocidade, p.fim))

/** Segundo do vídeo final -> pedaço e segundo na base. */
export function naBase(ps: PedacoNoFinal[], t: number): { k: number; s: number } | null {
  if (!ps.length) return null
  let a = 0, b = ps.length - 1
  while (a < b) { const m = (a + b) >> 1; if (t < ps[m].t0 + ps[m].dur) b = m; else a = m + 1 }
  return { k: a, s: naOrigem(ps[a], t) }
}

const dentro = (p: PedacoNoFinal, s: number) => Math.min(Math.max(s - p.inicio, 0), p.fim - p.inicio)
/** Segundo na base, dentro do pedaço -> segundo do vídeo final. */
export const noFinal = (p: PedacoNoFinal, s: number) => p.t0 + Math.min(dentro(p, s) / p.velocidade, p.dur)
/** Segundo na base, dentro do pedaço -> segundo do vídeo montado (o do .ass). */
export const noMontado = (p: PedacoNoFinal, s: number) => p.montado + dentro(p, s)

/** O pedaço seguinte continua o mesmo som, sem pular nada (de uma parte da base para a outra): o som nem percebe a emenda. */
const somSegue = (a: PedacoNoFinal, b: PedacoNoFinal) => !!a.som && a.som === b.som && !a.parado && !b.parado && a.velocidade === b.velocidade
  && b.velocidade <= VEL_COM_SOM && Math.abs(b.inicio - a.fim) < 0.025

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
/** o som do próximo pedaço começa a rodar, calado, um pouco antes da emenda: abrir o som na hora da troca comeria o começo */
const ADIANTA = 0.12
/** acima disto não há som (igual ao vídeo pronto) */
const VEL_COM_SOM = 4
/** no meio da troca de arquivo (a base ficou pronta com o player andando), quanto tempo o novo tem para abrir */
const FOLGA_TROCA = 0.8

// ------------------------------------------------------------------ saída de som, uma só para a prévia inteira
let saida: { ctx: AudioContext; mestre: GainNode } | null = null
let volumeGeral = 1
/** Fala, memes e música saem por aqui. null = navegador sem WebAudio (o som sai direto dos <video>). */
export function saidaDeSom(): { ctx: AudioContext; mestre: GainNode } | null {
  if (saida) return saida
  try {
    const ctx = new AudioContext({ latencyHint: 'interactive' })
    const mestre = ctx.createGain()
    mestre.gain.value = volumeGeral
    mestre.connect(ctx.destination)
    saida = { ctx, mestre }
  } catch { /* fica sem */ }
  return saida
}
/** Um <video> ou <audio> só pode ser ligado ao WebAudio uma vez na vida: guarda para quando a tela montar de novo. */
const ligados = new WeakMap<HTMLMediaElement, GainNode>()
export function ligarNoSom(el: HTMLMediaElement): GainNode | null {
  const x = ligados.get(el)
  if (x) return x
  const s = saidaDeSom()
  if (!s) return null
  try {
    const g = s.ctx.createGain()
    g.gain.value = 0
    s.ctx.createMediaElementSource(el).connect(g).connect(s.mestre)
    ligados.set(el, g)
    el.muted = false      // daqui em diante quem cala é o ganho
    el.volume = 1
    return g
  } catch { return null }
}
/** Leva um ganho ao nível pedido com uma rampa curta (sem estalo). Devolve a hora em que ela acaba.
 *  O relógio do áudio chega à página com um bloco de atraso: uma rampa marcada para "agora" já teria passado, e viraria degrau. */
export function rampa(ctx: BaseAudioContext, g: AudioParam, nivel: number, dura = RAMPA): number {
  const t = ctx.currentTime + Math.min(0.04, ((ctx as AudioContext).baseLatency || 0.01) + 0.006), v = g.value
  g.cancelScheduledValues(0)
  g.setValueAtTime(v, t)
  g.linearRampToValueAtTime(nivel, t + dura)
  return t + dura
}

export interface OpcoesPlayer {
  /** o navegador não abre este arquivo. `soImagem`: o som dele toca, só a imagem não (HEVC). Quem usa troca a lista */
  aoFalhar?: (url: string, soImagem: boolean) => void
}

type Lado = 0 | 1
interface Canal { v: HTMLVideoElement; som: HTMLAudioElement | null; nivel: number; alvo: { url: string; s: number } | null; /** pedaço que o som deste lado toca */ p: PedacoNoFinal | null }

export class PlayerBase {
  private ps: PedacoNoFinal[] = []
  private a: Lado = 0
  private k = 0
  private t = 0
  private quer = false
  /** pedaço em que o <video> de trás já está parado no começo, com a imagem pronta (-1 = ainda não) */
  private pronto = -1
  /** hora em que a imagem ficou segura esperando o próximo pedaço (0 = não está) */
  private segurando = 0
  /** saltou para outro arquivo: o de trás está abrindo e o da frente segura a imagem de antes */
  private saltando = false
  /** a parte que está tocando foi refeita: o pedaço certo entra no lugar assim que ela não estiver mais tocando */
  private refeito: { velho: PedacoNoFinal; novo: PedacoNoFinal } | null = null
  /** a voz do vídeo mais baixa: [de, até, ganho] no tempo do vídeo final */
  private baixas: [number, number, number][] = []
  private temImagem = false
  private raf = 0
  /** hora do último passo e de quanto em quanto tempo eles vêm (s): 60 Hz, 144 Hz ou PC engasgando */
  private antes = 0
  private ritmo = 1 / 60
  private vivo = true
  private calado = false
  private depois: ReturnType<typeof setTimeout> | undefined
  /** quanto o som demora para sair depois do play() (s): medido a cada emenda, muda de PC para PC */
  private demora = 0.05
  /** quanto a imagem está à frente do som (s), na média */
  private desvio = 0
  /** hora de dar o play() no vídeo que acabou de entrar (0 = já foi) */
  private larga = 0
  private readonly canais: [Canal, Canal]
  private readonly falharam = new Set<string>()
  private ouvintes = new Set<Ouvinte>()
  private desligar: (() => void)[] = []
  private estado: EstadoPlayer = { tocando: false, esperando: false, duracao: 0, ativo: 0, erro: null }
  /** para medir: quantos ms cada emenda esperou o próximo pedaço (0 = ele já estava pronto) */
  readonly emendas: number[] = []

  constructor(private readonly videos: [HTMLVideoElement, HTMLVideoElement], private readonly aoMudar: (e: EstadoPlayer) => void, private readonly opcoes: OpcoesPlayer = {}) {
    this.canais = videos.map((v) => ({ v, som: null, nivel: 0, alvo: null, p: null })) as unknown as [Canal, Canal]
    videos.forEach((v, i) => {
      v.preload = 'auto'
      v.playsInline = true
      const ouvir = (nome: string, f: () => void) => {
        v.addEventListener(nome, f)
        this.desligar.push(() => v.removeEventListener(nome, f))
      }
      ouvir('seeked', () => this.chegou(i as Lado))
      ouvir('loadeddata', () => {
        // o Chrome sem HEVC abre o arquivo, toca o som e não tem imagem nenhuma, sem dar erro
        if (!v.videoWidth) this.falhou(v, true)
        else this.chegou(i as Lado)
      })
      ouvir('waiting', () => { if (i === this.a && this.quer) this.mudar({ esperando: true }) })
      ouvir('playing', () => { if (i === this.a) this.mudar({ esperando: false }) })
      ouvir('error', () => this.falhou(v, false))
      this.vigiarQuadros(v, i as Lado)
    })
    // janela minimizada ou coberta: o navegador para de chamar o `passo`, e o som seguiria por dentro do que foi cortado
    const sumiu = () => { if (document.hidden) this.pausar() }
    document.addEventListener('visibilitychange', sumiu)
    this.desligar.push(() => document.removeEventListener('visibilitychange', sumiu))
    this.mostrar()
  }

  // ---------------------------------------------------------------- o que a tela usa
  get tempo() { return this.t }
  get montado() { return this.montadoEm(this.t) }
  get duracao() { return duracaoFinal(this.ps) }
  get pedacos(): readonly PedacoNoFinal[] { return this.ps }
  get tocando() { return this.quer }
  /** pedaço da agulha */
  get atual(): PedacoNoFinal | null { return this.ps[this.k] ?? null }
  /** segundo da origem na agulha */
  get origem() { const p = this.ps[this.k]; return p ? naOrigem(p, this.t) : 0 }
  /** há imagem de verdade na tela agora? (false = pedaço sem arquivo, ou o primeiro ainda abrindo) */
  get imagem() { return this.temImagem }
  get videoAtivo() { return this.videos[this.a] }

  /** Faixas do vídeo final em que a voz dele baixa (narração por cima). */
  abaixarVoz(faixas: [number, number, number][]) { this.baixas = faixas; if (this.ps.length && !this.saltando && !this.segurando) this.nivelar() }

  /** Recebe os relógios a cada quadro que aparece (e a cada salto com o player parado). */
  aoQuadro(f: Ouvinte): () => void {
    this.ouvintes.add(f)
    f(this.t, this.montado)
    return () => { this.ouvintes.delete(f) }
  }

  /** Troca a lista de pedaços (cortou, voltou, acelerou, a base ficou pronta). Fica no mesmo ponto da ORIGEM se ele ainda
   *  existe. `calado`: não conta aos ouvintes (quem chama acerta o relógio em seguida). */
  definir(lista: PedacoBase[], calado = false) {
    const p = this.ps[this.k], t = this.t
    const s = p ? naOrigem(p, t) : 0
    this.refeito = null
    const novos = montarPedacos(lista)
    let j = -1
    // o mesmo ponto pode aparecer mais de uma vez (cópia, replay): fica no mais perto de onde estava
    if (p) novos.forEach((x, i) => {
      const cabe = x.origem === p.origem && (x.parado ? !!p.parado && Math.abs(x.inicio - s) < 0.02 : s >= x.inicio - 1e-3 && s < x.fim)
      if (cabe && (j < 0 || Math.abs(noFinal(x, s) - t) < Math.abs(noFinal(novos[j], s) - t) - 1e-6)) j = i
    })
    this.calado = calado
    const q = novos[j]
    const andando = p && q && q.velocidade === p.velocidade && !p.parado && !q.parado && p.url && q.url && !this.videos[this.a].seeking && !this.segurando && !this.saltando && this.canais[this.a].alvo?.url === p.url && !this.videos[this.a].error
    const mesmo = andando && q.url === p.url && q.desloc === p.desloc && q.som === p.som
    if (andando && !mesmo && this.quer && p.parte && q.parte === p.parte && q.desloc === p.desloc) {
      // parte refeita: a antiga ainda abre, então este pedaço termina nela e o resto da lista já usa a nova
      novos[j] = { ...q, url: p.url, som: p.som }
      this.refeito = { velho: novos[j], novo: q }
    } else if (andando && !mesmo && this.quer) {
      // trocou de arquivo com o player andando: termina este pedacinho no arquivo velho e o novo entra numa emenda comum
      const corte = Math.min(s + FOLGA_TROCA * q.velocidade, p.fim, q.fim)
      const velho = { ...q, url: p.url, desloc: p.desloc, som: p.som, fim: corte, dur: (corte - q.inicio) / q.velocidade }
      if (q.fim - corte < 0.1) novos[j] = { ...velho, fim: q.fim, dur: q.dur }
      else novos.splice(j, 1, velho, { ...q, inicio: corte, montado: q.montado + corte - q.inicio, t0: q.t0 + velho.dur, dur: q.dur - velho.dur })
    }
    this.ps = novos
    this.mudar({ duracao: this.duracao, erro: null })
    if (andando && (mesmo || this.quer)) {
      // o ponto continua valendo: não mexe em quem está tocando (um salto daria um engasgo), só no que vem depois
      this.k = j
      this.t = noFinal(this.ps[j], s)
      this.canais[this.a].p = this.ps[j]
      this.nivelar()
      this.preparar()
      this.avisar()
    } else if (novos.length) {
      this.ir(q ? (q.parado ? q.t0 + Math.min(Math.max(0, t - p.t0), q.dur) : noFinal(q, s)) : t)
    } else { this.pausar(); this.k = 0; this.t = 0; this.temImagem = false; this.avisar() }
    this.calado = false
  }

  /** A parte refeita entra no lugar da antiga. */
  private trocarRefeita() {
    const x = this.refeito, i = x ? this.ps.indexOf(x.velho) : -1
    this.refeito = null
    if (i >= 0) this.ps[i] = x!.novo
    return i >= 0
  }

  ir(tempo: number) {
    this.trocarRefeita()
    const t = Math.min(Math.max(tempo, 0), Math.max(this.duracao - 0.001, 0))
    const alvo = naBase(this.ps, t)
    this.t = t
    this.antes = 0
    if (!alvo) { this.avisar(); return }
    this.k = alvo.k
    this.segurando = 0
    this.saltando = false
    this.desvio = 0
    this.larga = 0
    const p = this.ps[alvo.k], c = this.canais[this.a]
    if (!p.url) {
      this.temImagem = false
      c.v.pause()
      this.levarSom(c, p, alvo.s)
    } else if (!c.alvo || c.alvo.url === p.url) this.levar(this.a, p, alvo.s)
    else {
      // outro arquivo: abre no <video> de trás, para a imagem não piscar
      this.saltando = true
      c.v.pause()
      this.soar(c, 0)
      this.pronto = -1
      this.levar(this.outro, p, alvo.s)
    }
    if (!this.saltando) {
      this.nivelar()
      clearTimeout(this.depois)
      if (this.quer) this.preparar()
      else {      // arrastando a agulha: só prepara o próximo quando ela parar
        this.pronto = -1
        this.depois = setTimeout(() => { if (this.vivo && !this.saltando) this.preparar() }, 140)
      }
    }
    this.avisar()
    if (!this.quer) return
    if (t >= this.duracao - 0.05) this.pausar()      // pediu o fim: fica nele, parado
    else if (!this.saltando) this.andar(this.a)
  }

  /** Chamar a partir de um clique ou tecla: é o gesto que libera o som no navegador. */
  tocar() {
    if (!this.ps.length || this.quer) return
    this.quer = true
    this.ligarSom()
    if (this.t >= this.duracao - 0.05) this.ir(0)
    else {
      this.nivelar()
      this.andar(this.a)
      if (this.pronto !== this.k + 1 && !this.saltando) { clearTimeout(this.depois); this.preparar() }
    }
    this.mudar({ tocando: true })
    cancelAnimationFrame(this.raf)
    this.antes = 0
    this.raf = requestAnimationFrame(this.passo)
  }

  pausar() {
    this.quer = false
    this.segurando = 0
    cancelAnimationFrame(this.raf)
    this.canais.forEach((c) => {
      c.v.pause()
      if (c.som && !c.som.paused) { this.soar(c, 0); setTimeout(() => { if (!this.quer) c.som?.pause() }, 60) }
    })
    this.mudar({ tocando: false, esperando: false })
    if (this.vivo && this.trocarRefeita()) this.ir(this.t)
  }

  volume(v: number) {
    volumeGeral = Math.min(Math.max(v, 0), 1)
    if (saida) rampa(saida.ctx, saida.mestre.gain, volumeGeral, 0.03)
    this.canais.forEach((c) => this.soar(c, c.nivel))
  }

  destruir() {
    this.refeito = null
    this.pausar()
    this.vivo = false
    clearTimeout(this.depois)
    this.desligar.forEach((f) => f())
    this.ouvintes.clear()
    this.canais.forEach((c) => { for (const el of [c.v, c.som]) if (el) { el.removeAttribute('src'); el.load() } })
    saida?.ctx.suspend().catch(() => undefined)
  }

  // ---------------------------------------------------------------- por dentro
  private get outro() { return (1 - this.a) as Lado }
  private montadoEm(t: number) {
    const p = this.ps[this.k]
    return p ? p.montado + Math.min(Math.max(t - p.t0, 0), p.dur) * p.velocidade : 0
  }

  private mudar(e: Partial<EstadoPlayer>) {
    const novo = { ...this.estado, ...e }
    if ((Object.keys(novo) as (keyof EstadoPlayer)[]).every((c) => novo[c] === this.estado[c])) return
    this.estado = novo
    this.aoMudar(novo)
  }

  private avisar() { if (this.calado) return; const m = this.montado; this.ouvintes.forEach((f) => f(this.t, m)) }

  private mostrar() {
    // os dois ficam desenhados (um atrás do outro): escondido com display/visibility, o navegador não prepara a imagem
    this.videos.forEach((v, i) => { v.style.zIndex = i === this.a ? '1' : '0' })
    this.mudar({ ativo: this.a })
  }

  private falhou(v: HTMLVideoElement, soImagem: boolean) {
    const url = v.getAttribute('src')
    if (!url || this.falharam.has(url + soImagem)) return
    this.falharam.add(url + soImagem)
    if (this.opcoes.aoFalhar) { this.opcoes.aoFalhar(url, soImagem); return }
    this.pausar()
    this.mudar({ erro: 'Não consegui abrir a prévia deste vídeo.' })
  }

  // ---------------------------------------------------------------- som
  private ligarSom() {
    for (const c of this.canais) { ligarNoSom(c.v); if (c.som) ligarNoSom(c.som) }
    this.canais[this.a].nivel = -1      // o ganho acabou de nascer calado: `nivelar` põe o volume
    this.soar(this.canais[this.outro], 0)
    saida?.ctx.resume().catch(() => undefined)
  }

  private soar(c: Canal, nivel: number) {
    c.nivel = nivel
    const doVideo = c.p?.som ? 0 : nivel
    for (const [el, n] of [[c.v, doVideo], [c.som, nivel - doVideo]] as [HTMLMediaElement | null, number][]) {
      if (!el) continue
      const g = ligados.get(el)
      if (g && saida) rampa(saida.ctx, g.gain, n)
      else { el.muted = n <= 0; el.volume = Math.min(1, n * volumeGeral) }
    }
  }

  private nivelEm(p: PedacoNoFinal, s: number) {
    if (p.mudo || p.parado || p.velocidade > VEL_COM_SOM) return 0
    let n = 1
    for (const g of p.ganhos) if (s >= g[0] && s < g[1]) n *= g[2]
    const t = this.baixas.length ? noFinal(p, s) : 0
    for (const g of this.baixas) if (t >= g[0] && t < g[1]) n *= g[2]
    return n
  }
  /** o volume pedido para este ponto; só mexe quando muda */
  private nivelar(s = this.origem) {
    const c = this.canais[this.a], p = this.ps[this.k]
    if (!p) return
    if (c.p !== p) { c.p = p; c.nivel = -1 }
    const n = this.nivelEm(p, s)
    if (n !== c.nivel) this.soar(c, n)
  }

  /** Deixa o som companheiro no ponto (parado). Sem arquivo de som próprio, o companheiro só se cala. */
  private levarSom(c: Canal, p: PedacoNoFinal, s: number) {
    if (c.p !== p) { c.p = p; c.nivel = -1 }
    if (!p.som || p.parado || p.velocidade > VEL_COM_SOM) { c.som?.pause(); return }
    if (!c.som) {
      c.som = new Audio()
      c.som.preload = 'auto'
      if (this.quer) ligarNoSom(c.som)
      else c.som.muted = true
    }
    const a = c.som
    if (!this.quer) a.pause()
    if (a.getAttribute('src') !== p.som) { a.src = p.som; a.load() }
    a.defaultPlaybackRate = p.velocidade
    a.playbackRate = p.velocidade
    if (Math.abs(a.currentTime - s) > 0.02) a.currentTime = Math.max(0, s)
  }

  /** Som e imagem juntos. Quem corre atrás é a imagem, 3% mais depressa ou devagar, que ninguém vê (mudar a velocidade do som
   *  dá um clique); se estão longe, o som salta. */
  private juntarSom(c: Canal, p: PedacoNoFinal, s: number) {
    const a = c.som
    if (!a || !p.som || p.parado || p.velocidade > VEL_COM_SOM || a.readyState < 1) return
    if (a.paused) { if (s < a.duration - 0.05) a.play().catch(() => undefined); return }
    if (a.seeking) return
    const d = (s - a.currentTime) / p.velocidade
    if (Math.abs(d) > 0.35) { a.currentTime = Math.max(0, s + 0.03 * p.velocidade); return }
    if (!p.url) return
    // o relógio do som anda aos soquinhos: vale a média de uns 20 passos
    this.desvio += 0.08 * (d - this.desvio)
    const v = c.v, m = Math.abs(this.desvio)
    const querTaxa = m > 0.025 ? p.velocidade * (this.desvio > 0 ? 0.97 : 1.03) : m < 0.008 ? p.velocidade : v.playbackRate
    if (querTaxa !== v.playbackRate) v.playbackRate = querTaxa
  }

  // ---------------------------------------------------------------- imagem
  /** Leva um <video> ao segundo `s` da origem (abre o arquivo se for outro). */
  private levar(i: Lado, p: PedacoNoFinal, s: number, comSom = true) {
    const c = this.canais[i], v = c.v
    // 1 ms para dentro do quadro: no limite exato, alguns arquivos mostram o quadro de antes
    const alvo = Math.max(0, s - p.desloc) + 0.001
    c.alvo = { url: p.url, s: alvo }
    if (v.getAttribute('src') !== p.url) { this.falharam.clear(); v.src = p.url; v.load() }
    v.defaultPlaybackRate = p.velocidade
    v.playbackRate = p.velocidade
    if (p.parado) v.pause()
    if (comSom) this.levarSom(c, p, i === this.a ? s : Math.max(0, s - ADIANTA * p.velocidade))
    if (Math.abs(v.currentTime - alvo) > 0.004 || v.seeking) v.currentTime = alvo
    else this.chegou(i)
  }

  /** Deixa o <video> de trás parado no primeiro quadro do próximo pedaço. */
  private preparar() {
    this.pronto = -1
    const prox = this.ps[this.k + 1], c = this.canais[this.outro]
    c.v.pause()
    c.som?.pause()
    this.soar(c, 0)
    if (!prox) return
    const segue = somSegue(this.ps[this.k], prox)
    if (segue) c.p = prox
    if (prox.url) this.levar(this.outro, prox, prox.inicio, !segue)
    else { if (!segue) this.levarSom(c, prox, Math.max(0, prox.inicio - ADIANTA * prox.velocidade)); this.pronto = this.k + 1 }
  }

  /** O <video> está no ponto pedido e já tem a imagem (o aviso de um salto antigo não vale). */
  private chegou(i: Lado) {
    const c = this.canais[i], v = c.v
    if (v.seeking || v.readyState < 2 || !c.alvo || v.getAttribute('src') !== c.alvo.url) return
    // andando (o da frente) o tempo já passou do alvo; o arquivo também pode acabar antes do que o projeto diz
    if (v.paused && Math.abs(v.currentTime - c.alvo.s) > 0.05 && !(c.alvo.s > v.duration - 0.05)) return
    if (i !== this.a) {
      if (!this.saltando) { if (this.k + 1 < this.ps.length) this.pronto = this.k + 1; return }
      this.saltando = false
      this.a = i
      this.antes = 0
      this.temImagem = true
      this.mostrar()
      this.nivelar()
      if (this.quer) this.andar(i)
      this.preparar()
      this.avisar()
      return
    }
    if (!this.ps[this.k]?.url) return
    const nova = !this.temImagem
    this.temImagem = true
    if (nova || !this.quer) this.avisar()
  }

  private andar(i: Lado) {
    const c = this.canais[i], p = this.ps[this.k]
    if (!p || p.parado || !p.url) { c.v.pause(); return }
    if (c.v.currentTime >= c.v.duration - 0.01) return      // no fim do arquivo, play() recomeçaria do zero
    c.v.play().catch((e: unknown) => {
      if (this.vivo && this.quer && e instanceof DOMException && e.name === 'NotAllowedError') this.pausar()
    })
  }

  /** Relógio fino: o tempo do quadro que acabou de aparecer (e não o do áudio, que pode estar uns ms à frente). */
  private vigiarQuadros(v: HTMLVideoElement, i: Lado) {
    const quadro = (_agora: number, m: VideoFrameCallbackMetadata) => {
      if (!this.vivo) return
      const p = this.ps[this.k]
      if (this.quer && i === this.a && p?.url && !p.parado && !v.seeking && !this.saltando) {
        this.t = noFinal(p, m.mediaTime + p.desloc)
        this.avisar()
      }
      v.requestVideoFrameCallback(quadro)
    }
    v.requestVideoFrameCallback(quadro)
  }

  private passo = (agora: number) => {
    if (!this.quer) return
    this.raf = requestAnimationFrame(this.passo)
    const dt = this.antes ? (agora - this.antes) / 1000 : 0
    if (dt) this.ritmo += 0.2 * (Math.min(Math.max(dt, 0.004), 0.06) - this.ritmo)
    this.antes = agora
    const c = this.canais[this.a], v = c.v, p = this.ps[this.k]
    if (!p || this.saltando) return
    if (this.larga && agora >= this.larga) { this.larga = 0; this.andar(this.a) }
    let falta: number
    if (!p.url || p.parado) {
      if (!this.segurando) { this.t = Math.min(this.t + Math.min(dt, 0.25), p.t0 + p.dur); this.avisar() }
      falta = p.t0 + p.dur - this.t + this.ritmo      // aqui não há quadro a caminho da tela: troca no ponto exato
      if (!p.url) this.juntarSom(c, p, this.origem)
      this.nivelar()
    } else {
      if (v.seeking) return
      const s = v.currentTime + p.desloc
      falta = (p.fim - s) / p.velocidade
      if (v.ended) falta = 0
      if (!this.segurando) { this.juntarSom(c, p, s); this.nivelar(s) }
    }
    const prox = this.ps[this.k + 1], co = this.canais[this.outro]
    if (falta < ADIANTA + this.demora && this.pronto === this.k + 1 && prox?.som && !somSegue(p, prox) && co.som?.paused && !prox.parado && prox.velocidade <= VEL_COM_SOM && co.som.readyState > 1) co.som.play().catch(() => undefined)
    // de uma parte da base para a outra não há nada cortado entre as duas: o tempo é o de mostrar o último quadro de uma e o
    // primeiro da outra
    const emendada = !!prox && !!p.url && !!prox.url && this.pronto === this.k + 1 && somSegue(p, prox)
    // a troca só aparece na tela uma a duas atualizações depois: pede um pouco antes, para não mostrar o que foi cortado
    // (já segurando, não refaz a conta: com o vídeo parado a página acelera, a folga encolhe e ele esperaria para sempre)
    if (!this.segurando && falta > this.ritmo * (emendada ? 1.9 : 1.5)) return
    if (!prox) {
      this.pausar()
      this.t = this.duracao
      this.avisar()
    } else if (this.pronto === this.k + 1) {
      this.trocar()
    } else if (!this.segurando) {      // o próximo ainda não abriu: segura a última imagem do pedaço
      this.segurando = agora
      this.soar(c, 0)
      v.pause()
      c.som?.pause()
    } else if (agora - this.segurando > 400) this.mudar({ esperando: true })
  }

  private trocar() {
    const velho = this.canais[this.a]
    this.emendas.push(this.segurando ? Math.round(performance.now() - this.segurando) : 0)
    if (this.emendas.length > 500) this.emendas.shift()
    this.segurando = 0
    const antes = this.ps[this.k]
    this.a = this.outro
    this.k += 1
    const p = this.ps[this.k], novo = this.canais[this.a], segue = somSegue(antes, p)
    if (segue) {      // o <audio> passa para o lado que entra e continua tocando, sem rampa
      [novo.som, velho.som] = [velho.som, novo.som]
      novo.p = p
      novo.nivel = velho.nivel
    } else this.desvio = 0
    this.trocarRefeita()
    this.t = p.t0
    const a = novo.som
    if (a && !segue && !a.paused && p.som && !p.parado && a.currentTime > p.inicio - ADIANTA * p.velocidade + 0.001) {
      this.demora = Math.min(Math.max(this.demora + 0.5 * (p.inicio - a.currentTime) / p.velocidade, 0), 0.2)
    }
    // o play() mostra o segundo quadro quase na hora: entre partes, o primeiro ganha o tempo dele na tela antes
    if (segue && antes.url && p.url) this.larga = performance.now() + 12
    else { this.larga = 0; this.andar(this.a) }
    this.temImagem = !!p.url
    if (p.url) this.mostrar()
    this.soar(velho, 0)
    this.nivelar(p.inicio)
    this.mudar({ esperando: false })
    this.avisar()
    // o de trás só salta para o pedaço seguinte depois que o som dele acabou de baixar
    setTimeout(() => { if (this.vivo && this.canais[this.outro] === velho && this.pronto !== this.k + 1 && !this.saltando) this.preparar() }, 60)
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
