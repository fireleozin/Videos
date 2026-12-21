// A fala como texto: junta o que foi ouvido com o que a pessoa já mexeu (riscou, corrigiu, escondeu, cortou). Sem React.
import type { Fala, FalaVideo, Projeto } from '../../../api/tiposDestaq'
import { cortados } from '../../../lib/destaq/edl.ts'
import type { Edl, PausaEdl } from '../../../lib/destaq/edl.ts'

/** `k` é a posição da palavra na fala do projeto inteiro. */
export interface PalavraTela {
  k: number; video: string; ini: number; fim: number; dito: string; texto: string
  risco: string | null; escondida: boolean; muda: boolean; trocada: boolean; cortada: boolean
  /** entrou numa correção de várias palavras: o texto novo está na primeira */
  engolida: boolean
  /** pausa logo depois dela */
  pausa: PausaEdl | null
}
export type LinhaFala =
  | { tipo: 'video'; id: string; video: string; nome: string; n: number; estado: FalaVideo['estado'] | 'vazio' }
  | { tipo: 'frase'; id: string; video: string; inicio: number; fim: number; de: number; ate: number; sinal: string }
  | { tipo: 'cortado'; id: string; video: string; inicio: number; fim: number; texto: string }
export interface ModeloFala { palavras: PalavraTela[]; linhas: LinhaFala[]; /** [primeira, última + 1] de cada vídeo */ faixas: Record<string, [number, number]> }

export const limpar = (t: string) => t.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^\p{L}\p{N}]/gu, '')
const dentro = (a: number, b: number, x: { inicio: number; fim: number }) => Math.min(b, x.fim) - Math.max(a, x.inicio) > (b - a) / 2

export function ordemDosVideos(p: Projeto) {
  const usados = [...new Set(p.trechos.map((t) => t.video))]
  return [...usados, ...p.videos.map((v) => v.id).filter((v) => !usados.includes(v))].flatMap((id) => p.videos.find((v) => v.id === id) ?? [])
}

export function montarFala(p: Projeto, fala: Fala, edl: Edl): ModeloFala {
  const palavras: PalavraTela[] = [], linhas: LinhaFala[] = [], faixas: ModeloFala['faixas'] = {}
  const cortes = cortados(p, edl)
  const todas = p.legenda.trocas.filter((t) => t.todas).map((t) => ({ de: t.de.split(/\s+/).map(limpar).filter(Boolean), para: t.para })).filter((t) => t.de.length)
  ordemDosVideos(p).forEach((v, n) => {
    const f = fala[v.id]
    linhas.push({ tipo: 'video', id: `v:${v.id}`, video: v.id, nome: v.nome, n: n + 1, estado: f?.estado ?? 'vazio' })
    const doVideo = cortes.filter((c) => c.video === v.id).sort((a, b) => a.inicio - b.inicio)
    const riscos = p.riscos.filter((r) => r.ligado && r.video === v.id)
    const mudos = p.volumes.filter((x) => x.video === v.id && x.ganho_db <= -59)
    const escondidos = p.legenda.esconder.filter((x) => x.video === v.id)
    const trocas = p.legenda.trocas.filter((t) => !t.todas && t.video === v.id)
    const base = palavras.length
    for (const fr of f?.frases ?? []) for (const [ini, fim, dito] of fr.palavras) {
      const meio = (ini + fim) / 2
      palavras.push({
        k: palavras.length, video: v.id, ini, fim, dito, texto: dito, trocada: false, engolida: false, pausa: null,
        risco: riscos.find((r) => dentro(ini, fim, r))?.id ?? null, escondida: escondidos.some((x) => dentro(ini, fim, x)),
        muda: mudos.some((x) => dentro(ini, fim, x)), cortada: doVideo.some((c) => meio >= c.inicio && meio < c.fim),
      })
    }
    faixas[v.id] = [base, palavras.length]
    const daqui = palavras.slice(base)
    const trocar = (i: number, quantas: number, para: string) => {
      for (let j = 0; j < quantas; j++) { const w = daqui[i + j]; w.trocada = true; w.engolida = j > 0; w.texto = j ? '' : para }
    }
    if (todas.length) {
      const limpas = daqui.map((w) => limpar(w.dito))
      for (const t of todas) for (let i = 0; i + t.de.length <= daqui.length; i++) if (t.de.every((d, j) => limpas[i + j] === d)) trocar(i, t.de.length, t.para)
    }
    for (const t of trocas) {
      const i = daqui.findIndex((w) => dentro(w.ini, w.fim, { inicio: t.inicio!, fim: t.fim! }))
      if (i < 0) continue
      let q = 1
      while (i + q < daqui.length && dentro(daqui[i + q].ini, daqui[i + q].fim, { inicio: t.inicio!, fim: t.fim! })) q++
      trocar(i, q, t.para)
    }
    let j = 0
    for (const x of edl.pausas) {
      if (x.video !== v.id) continue
      while (j + 1 < daqui.length && daqui[j + 1].ini <= x.inicio) j++
      if (daqui[j] && daqui[j].ini <= x.inicio) daqui[j].pausa = x
    }
    // frases e pedaços cortados, na ordem do vídeo; a frase cortada pela metade vira duas linhas
    let c = 0, i = 0
    const corte = (k: number) => {
      const x = doVideo[k]
      linhas.push({ tipo: 'cortado', id: `c:${v.id}:${x.inicio}`, video: v.id, inicio: x.inicio, fim: x.fim, texto: daqui.filter((w) => w.cortada && (w.ini + w.fim) / 2 >= x.inicio && (w.ini + w.fim) / 2 < x.fim).map((w) => w.dito).join(' ') })
    }
    const ate = (s: number) => { while (c < doVideo.length && doVideo[c].inicio <= s) corte(c++) }
    for (const fr of f?.frases ?? []) {
      const fimFrase = i + fr.palavras.length
      while (i < fimFrase) {
        ate((daqui[i].ini + daqui[i].fim) / 2)
        if (daqui[i].cortada) { i++; continue }
        const de = i
        while (i < fimFrase && !daqui[i].cortada) i++
        const ws = daqui.slice(de, i)
        linhas.push({
          tipo: 'frase', id: `f:${v.id}:${ws[0].ini}`, video: v.id, inicio: ws[0].ini, fim: ws[ws.length - 1].fim, de: base + de, ate: base + i - 1,
          sinal: ws.map((w) => `${w.texto}${w.risco ? '-' : ''}${w.escondida ? '~' : ''}${w.muda ? '=' : ''}${w.trocada ? '*' : ''}${w.pausa ? `${w.pausa.jeito}${w.pausa.fim - w.pausa.inicio}` : ''}`).join('|'),
        })
      }
    }
    ate(Infinity)
  })
  return { palavras, linhas, faixas }
}

/** Palavra que está sendo dita em `s` (ou a última que já foi), na fala do vídeo. −1 = antes da primeira. */
export function palavraEm(m: ModeloFala, video: string, s: number): number {
  const f = m.faixas[video]
  if (!f) return -1
  let a = f[0], b = f[1] - 1, r = -1
  while (a <= b) { const x = (a + b) >> 1; if (m.palavras[x].ini <= s + 0.02) { r = x; a = x + 1 } else b = x - 1 }
  return r
}

/** Onde a busca aparece no que ficou no vídeo: pares [primeira, última] palavra. A última pode estar pela metade. */
export function buscarNaFala(m: ModeloFala, busca: string): [number, number][] {
  const q = busca.split(/\s+/).map(limpar).filter(Boolean)
  if (!q.length) return []
  const out: [number, number][] = []
  const ps = m.palavras
  for (let i = 0; i + q.length <= ps.length; i++) {
    if (ps[i].cortada) continue
    const bate = q.every((x, j) => {
      const w = ps[i + j]
      if (w.video !== ps[i].video || w.cortada) return false
      return [w.dito, w.texto].some((t) => { const l = limpar(t); return j === q.length - 1 ? l.startsWith(x) : l === x })
    })
    if (bate) out.push([i, i + q.length - 1])
  }
  return out
}

/** Pausas que ainda estão no vídeo e quanto cada jeito economiza (s). */
export function contaPausas(p: Projeto, edl: Edl) {
  const vivas = edl.pausas.filter((x) => { const m = (x.inicio + x.fim) / 2; return p.trechos.some((t) => t.video === x.video && m >= t.inicio && m < t.fim) })
  const soma = vivas.reduce((s, x) => s + x.fim - x.inicio, 0)
  const ganho = vivas.reduce((s, x) => s + (x.jeito === 'cortar' ? x.fim - x.inicio : x.jeito === 'acelerar' ? (x.fim - x.inicio) * (1 - 1 / p.pausas.velocidade) : 0), 0)
  return { n: vivas.length, soma, ganho, proprias: vivas.filter((x) => x.jeito !== p.pausas.jeito).length }
}

// ------------------------------------------------------------------ palavras escolhidas (fora do React: só a frase tocada redesenha)
export interface EstadoEscolha { a: number; b: number; foco: number; arrastando: boolean }
export function criarEscolha() {
  let e: EstadoEscolha = { a: -1, b: -1, foco: -1, arrastando: false }
  let achados: [number, number][] = []
  const ouvintes = new Set<() => void>()
  const avisar = () => ouvintes.forEach((f) => f())
  return {
    ler: () => e,
    por(m: Partial<EstadoEscolha>) { const n = { ...e, ...m }; if (n.a !== e.a || n.b !== e.b || n.foco !== e.foco || n.arrastando !== e.arrastando) { e = n; avisar() } },
    porAchados(l: [number, number][]) { achados = l; avisar() },
    assinar: (f: () => void) => { ouvintes.add(f); return () => { ouvintes.delete(f) } },
    /** o que interessa às palavras de..ate, em texto: quem lê só redesenha quando isto muda */
    trecho(de: number, ate: number): string {
      const a = Math.max(Math.min(e.a, e.b), de), b = Math.min(Math.max(e.a, e.b), ate)
      const marcas = achados.filter((x) => x[1] >= de && x[0] <= ate).map((x) => x.join('-')).join(',')
      return `${e.a >= 0 && a <= b ? `${a}:${b}` : ''}/${marcas}`
    },
  }
}
export type Escolha = ReturnType<typeof criarEscolha>
