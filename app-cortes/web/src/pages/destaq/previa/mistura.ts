// Memes com som, efeitos sonoros e música por cima da fala, tocados na hora certa do vídeo FINAL. Nada é marcado com muita
// antecedência: se a imagem engasgar numa emenda, o som que vem depois espera junto.
import type { Item, MusicaProj } from '../../../api/tiposDestaq'
import { ligarNoSom, rampa, saidaDeSom } from '../../../lib/playerBase'

export interface SomMarcado { id: string; url: string; de: number; ate: number; comeco: number; ganho: number }
export interface MusicaMarcada extends SomMarcado { /** ganho enquanto alguém fala */ ganhoFala: number; /** gravação comprida da voz: não repete, e vai junto da imagem */ voz?: boolean }

const FRENTE = 0.25
/** s: gravação da voz mais comprida que isto toca pelo arquivo */
export const LONGA = 20
const MAX_GUARDADOS = 24
/** ms até tentar outra vez um som que não abriu (o app piscou, ou o arquivo ainda não estava pronto) */
export const DE_NOVO = 2500
const emDb = (db: number) => 10 ** (db / 20)
export const ganhoDe = (db: number) => (db <= -60 ? 0 : emDb(Math.min(db, 12)))

/** Sons curtos já abertos, dos mais usados. Um meme de 2 s ocupa menos de 1 MB. */
const guardados = new Map<string, Promise<AudioBuffer | null>>()
function abrir(url: string): Promise<AudioBuffer | null> {
  const ja = guardados.get(url)
  if (ja) { guardados.delete(url); guardados.set(url, ja); return ja }
  const s = saidaDeSom()
  const p = s ? fetch(url).then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(String(r.status))))).then((b) => s.ctx.decodeAudioData(b)).catch(() => null) : Promise.resolve(null)
  guardados.set(url, p)
  void p.then((b) => { if (!b) guardados.delete(url) })      // falhou: a próxima vez busca de novo
  if (guardados.size > MAX_GUARDADOS) guardados.delete(guardados.keys().next().value as string)
  return p
}

export class Mistura {
  private sons: SomMarcado[] = []
  private musicas: MusicaMarcada[] = []
  private falas: [number, number][] = []
  private vivos = new Map<string, { no: AudioBufferSourceNode; g: GainNode }>()
  private abertos = new Map<string, AudioBuffer | null>()
  private tocadores = new Map<string, HTMLAudioElement>()
  private niveis = new Map<string, number>()
  private tocando = false
  private t = 0

  definir(sons: SomMarcado[], musicas: MusicaMarcada[], falas: [number, number][]) {
    // mudou de lugar ou de volume com o player andando: recomeça só o que mudou
    for (const [id, x] of this.vivos) {
      const a = this.sons.find((s) => s.id === id), b = sons.find((s) => s.id === id)
      if (!b || JSON.stringify(a) !== JSON.stringify(b)) { this.calar(x); this.vivos.delete(id) }
    }
    this.sons = sons
    this.musicas = musicas
    this.falas = falas
    for (const [id, a] of this.tocadores) if (!musicas.some((m) => m.id === id && m.url === a.getAttribute('src'))) { a.pause(); a.removeAttribute('src'); a.load(); this.tocadores.delete(id) }
  }

  /** A cada quadro. Voltou, pulou ou parou: o que estava tocando para. */
  quadro(t: number, tocando: boolean) {
    const pulou = Math.abs(t - this.t) > 0.35 || t < this.t - 0.06
    if ((pulou || !tocando) && this.tocando) this.parar()
    this.t = t
    if (!tocando) {
      // já deixa aberto o que toca nos próximos segundos: aperta tocar e sai na hora
      for (const s of this.sons) if (s.ate > t && s.de < t + 6) this.carregar(s.url)
      return
    }
    this.tocando = true
    const saida = saidaDeSom()
    if (!saida) return
    const agora = saida.ctx.currentTime
    for (const s of this.sons) {
      if (s.de > t + 6) break
      if (s.ate <= t + 0.02) continue
      this.carregar(s.url)
      if (s.de > t + FRENTE || this.vivos.has(s.id)) continue
      const b = this.abertos.get(s.url)
      if (!b) continue
      const atras = Math.max(0, t - s.de), quando = agora + Math.max(0, s.de - t)
      const resta = Math.min(b.duration - s.comeco - atras, s.ate - s.de - atras)
      if (resta < 0.02) continue
      const no = saida.ctx.createBufferSource(), g = saida.ctx.createGain(), ganho = s.ganho
      no.buffer = b
      no.connect(g).connect(saida.mestre)
      g.gain.setValueAtTime(atras > 0 ? 0 : ganho, quando)
      if (atras > 0) g.gain.linearRampToValueAtTime(ganho, quando + 0.01)
      g.gain.setValueAtTime(ganho, quando + Math.max(0.01, resta - 0.03))
      g.gain.linearRampToValueAtTime(0, quando + resta)
      no.start(quando, s.comeco + atras, resta)
      this.vivos.set(s.id, { no, g })
    }
    for (const m of this.musicas) this.tocarMusica(m, t, saida.ctx)
  }

  parar() {
    this.tocando = false
    for (const x of this.vivos.values()) this.calar(x)
    this.vivos.clear()
    for (const a of this.tocadores.values()) a.pause()
  }
  fechar() {
    this.parar()
    for (const a of this.tocadores.values()) { a.removeAttribute('src'); a.load() }
    this.tocadores.clear()
  }

  private carregar(url: string) {
    if (this.abertos.has(url)) return
    this.abertos.set(url, null)
    void abrir(url).then((b) => { if (b) this.abertos.set(url, b); else setTimeout(() => this.abertos.delete(url), DE_NOVO) })
  }
  private calar({ no, g }: { no: AudioBufferSourceNode; g: GainNode }) {
    const fim = rampa(saidaDeSom()!.ctx, g.gain, 0)
    try { no.stop(fim + 0.005) } catch { /* já tinha acabado */ }
  }
  private falando(t: number) {
    let a = 0, b = this.falas.length - 1
    while (a <= b) { const m = (a + b) >> 1; if (this.falas[m][1] <= t) a = m + 1; else b = m - 1 }
    const f = this.falas[a]
    return !!f && t >= f[0]
  }
  /** Música é longa: toca pelo arquivo (abrir inteira ocuparia 80 MB). */
  private tocarMusica(m: MusicaMarcada, t: number, ctx: AudioContext) {
    let a = this.tocadores.get(m.id)
    if (t < m.de - 1.5 || t >= m.ate) { if (a && !a.paused) a.pause(); return }
    if (!a) {
      a = new Audio()
      a.preload = 'auto'
      a.src = m.url
      this.tocadores.set(m.id, a)
    }
    const g = ligarNoSom(a)
    if (!g || a.readyState < 1) return
    const s = m.comeco + (t - m.de), volta = m.voz ? s : Number.isFinite(a.duration) && a.duration > 1 ? ((s % a.duration) + a.duration) % a.duration : s
    if (t < m.de) { if (Math.abs(a.currentTime - m.comeco) > 0.05 && !a.seeking) a.currentTime = m.comeco; return }
    if (m.voz && s >= a.duration - 0.05) { if (!a.paused) a.pause(); return }
    if (a.paused) { a.currentTime = volta; g.gain.cancelScheduledValues(0); g.gain.setValueAtTime(0, ctx.currentTime); this.niveis.delete(m.id); a.play().catch(() => undefined) }
    else if (Math.abs(a.currentTime - volta) > (m.voz ? 0.12 : 0.3) && !a.seeking && a.duration - volta > 0.5) a.currentTime = volta
    const pontas = m.voz ? 1 : Math.min(1, (t - m.de) / 0.3 + 0.05, (m.ate - t) / 0.5)
    const nivel = (this.falando(t + 0.12) ? m.ganhoFala : m.ganho) * Math.max(0, pontas)
    if (Math.abs(nivel - (this.niveis.get(m.id) ?? -1)) < 0.002) return
    this.niveis.set(m.id, nivel)
    g.gain.setTargetAtTime(nivel, ctx.currentTime, m.voz ? 0.005 : 0.09)
  }
}

/** Nível da música nas pausas da fala: o servidor diz (`ganho_previa`); sem ele, dB abaixo da voz e 8 a mais nas pausas
 *  (musica_yt.VOLUMES e efeitos.preparar_musica). Com alguém falando, 8 dB a menos. */
export function ganhosDaMusica(x: Pick<MusicaProj, 'volume' | 'ajuste' | 'ganho_previa'>): { ganho: number; ganhoFala: number } {
  const db = x.ganho_previa ?? 8 - { baixo: 22, medio: 18, alto: 14 }[x.volume] + (x.ajuste ? 20 * Math.log10(1 + Math.min(Math.max(x.ajuste, -50), 100) / 100) : 0)
  return { ganho: ganhoDe(db), ganhoFala: ganhoDe(db - 8) }
}
/** Quanto a voz do vídeo baixa enquanto a narração toca: a faixa dela no vídeo final e o ganho. */
export function baixasDaVoz(sons: { i: Item; de: number; ate: number }[]): [number, number, number][] {
  return sons.filter((x) => x.i.papel === 'narracao' && (x.i.abaixar_original_db ?? 0) < 0).map((x) => [x.de, x.ate, ganhoDe(x.i.abaixar_original_db!)])
}

/** Frases em segundos do vídeo final, com as pausas curtas juntas (a música não "respira" entre as palavras). */
export function juntarFalas(fs: [number, number][]): [number, number][] {
  const out: [number, number][] = []
  for (const [a, b] of [...fs].sort((x, y) => x[0] - y[0])) {
    const u = out[out.length - 1]
    if (u && a - u[1] < 0.6) u[1] = Math.max(u[1], b)
    else out.push([a, b])
  }
  return out
}
