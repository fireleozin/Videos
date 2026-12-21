// As contas do tempo do Destaq Cut, iguais às de cortes_app/destaq/tempo.py. As duas são conferidas pelos mesmos casos
// (tests/dados/destaq/tempo.json; ver testes/destaq/tempo.mjs).
//   origem   {video, s}: como tudo é guardado
//   montado  o vídeo já cortado, antes de velocidade e replay: é o relógio do .ass
//   final    o do vídeo pronto: agulha, régua e música
import type { Fala, Item, Palavra, Passada, PecaMontagem, Projeto, Tempo } from '../../api/tiposDestaq.ts'

/** Arredonda com o meio para o par, como o round() do Python (0,5 → 0; 1,5 → 2; 2,5 → 2). */
export function meioPar(x: number): number {
  const b = Math.floor(x), d = x - b
  return d < 0.5 ? b : d > 0.5 ? b + 1 : b % 2 === 0 ? b : b + 1
}
export const naGrade = (v: number, fps: number) => meioPar(v * fps) / fps

/** Sobra depois da fala e antes da próxima, dentro da pausa (s): a pausa não gruda na palavra. */
export const FOLGA_DEPOIS = 0.15
export const FOLGA_ANTES = 0.2
const MENOR_PEDACO = 0.04

/** O ouvido do app às vezes estica a palavra por cima do silêncio: limita ao plausível (igual a pausas._fim_real). */
const fimReal = (p: Palavra) => Math.min(p[1], p[0] + Math.max(0.5, 0.09 * p[2].length))

/** Vãos sem fala de pelo menos `minimo` s entre duas palavras, já com as folgas. */
export function pausasDaFala(palavras: Palavra[], minimo: number): { inicio: number; fim: number }[] {
  const out: { inicio: number; fim: number }[] = []
  for (let i = 0; i + 1 < palavras.length; i++) {
    const a = fimReal(palavras[i]), b = palavras[i + 1][0]
    if (b - a < minimo) continue
    const inicio = a + FOLGA_DEPOIS, fim = b - FOLGA_ANTES
    if (fim - inicio > MENOR_PEDACO) out.push({ inicio, fim })
  }
  return out
}

type Faixa = [number, number]
function subtrair(fs: Faixa[], s0: number, s1: number): Faixa[] {
  const out: Faixa[] = []
  for (const [x, y] of fs) {
    for (const [a, b] of [[x, Math.min(y, s0)], [Math.max(x, s1), y]] as Faixa[]) if (b - a > MENOR_PEDACO) out.push([a, b])
  }
  return out
}

export interface OpcoesEdl { fala?: Fala | null; fps?: number; tempo?: Tempo | null }

export interface Edl extends Tempo { /** pausas do projeto, com o jeito que vale em cada uma */ pausas: PausaEdl[] }
export interface PausaEdl { video: string; inicio: number; fim: number; jeito: 'manter' | 'acelerar' | 'cortar' }

const sobrepoe = (a0: number, a1: number, b0: number, b1: number) => Math.min(a1, b1) - Math.max(a0, b0)

function pausasDoProjeto(p: Projeto, fala: Fala | null | undefined): PausaEdl[] {
  const out: PausaEdl[] = []
  for (const v of p.videos) {
    const f = fala?.[v.id]
    if (!f) continue
    const lista = f.frases.length ? pausasDaFala(f.frases.flatMap((x) => x.palavras), p.pausas.minimo_s) : f.pausas
    for (const x of lista) {
      const ex = p.pausas.excecoes.find((e) => e.video === v.id && sobrepoe(e.inicio, e.fim, x.inicio, x.fim) > (x.fim - x.inicio) / 2)
      out.push({ video: v.id, ...x, jeito: ex?.jeito ?? p.pausas.jeito })
    }
  }
  return out
}

export function montarEdl(p: Projeto, o: OpcoesEdl = {}): Edl {
  const pausas = pausasDoProjeto(p, o.fala)
  if (o.tempo) return { ...o.tempo, pausas }
  const fps = o.fps ?? 30
  const q = (v: number) => naGrade(v, fps)
  const montagem: PecaMontagem[] = []
  let em = 0
  const congelar = p.itens.filter((i) => i.ligado && i.tipo === 'congelar' && i.acrescenta)
  for (const t of p.trechos) {
    let fs: Faixa[] = [[q(t.inicio), q(t.fim)]]
    for (const r of p.riscos) if (r.ligado && r.video === t.video) fs = subtrair(fs, q(r.inicio), q(r.fim))
    for (const x of pausas) if (x.jeito === 'cortar' && x.video === t.video) fs = subtrair(fs, q(x.inicio), q(x.fim))
    const paradas = congelar.filter((c) => c.video === t.video && (!c.trecho || c.trecho === t.id)).sort((a, b) => a.inicio - b.inicio)
    for (const [a, b] of fs) {
      if (b - a <= 0) continue
      let x = a
      for (const c of paradas) {
        const s = q(c.inicio)
        if (s < x || s >= b) continue
        if (s > x) { montagem.push({ trecho: t.id, video: t.video, ini: x, fim: s, em }); em = q(em + s - x) }
        const parado = q(c.fim - c.inicio)
        montagem.push({ trecho: t.id, video: t.video, ini: s, fim: s, em, parado })
        em = q(em + parado)
        x = s
      }
      montagem.push({ trecho: t.id, video: t.video, ini: x, fim: b, em })
      em = q(em + b - x)
    }
  }
  const total = em
  const so = { fps, montagem, passadas: [], total_montado: total, total_final: total } as Tempo

  // o que muda a velocidade: primeiro o que a pessoa pôs; a pausa acelerada só entra onde não há nada
  const vels: [number, number, number][] = [], replays: [number, number, number][] = []
  for (const i of p.itens) {
    if (!i.ligado || (i.tipo !== 'velocidade' && i.tipo !== 'replay')) continue
    const j = janelaMontada(so, i)
    if (!j) continue
    if (i.tipo === 'velocidade') vels.push([q(j[0]), q(j[1]), Math.min(Math.max(i.velocidade ?? 0.5, 0.25), 16)])
    else if (j[1] - j[0] >= 0.3) replays.push([q(j[0]), q(j[1]), Math.min(Math.max(i.velocidade ?? 0.7, 0.25), 1)])
  }
  for (const x of pausas) {
    if (x.jeito !== 'acelerar') continue
    for (const m of montagem) {
      if (m.video !== x.video || m.parado) continue
      const a = Math.max(m.ini, q(x.inicio)), b = Math.min(m.fim, q(x.fim))
      if (b - a >= 0.1) vels.push([q(m.em + a - m.ini), q(m.em + b - m.ini), p.pausas.velocidade])
    }
  }
  const faixas: [number, number, number][] = []
  for (const [t0, t1, v] of [...vels].sort((a, b) => a[0] - b[0] || a[1] - b[1])) {
    const ult = faixas[faixas.length - 1]
    const x = ult && t0 < ult[1] ? ult[1] : t0
    if (t1 - x >= 0.1 - 1e-9 && Math.abs(v - 1) > 0.02) faixas.push([x, t1, v])
  }
  const pontos = [...new Set([0, total, ...faixas.flatMap((f) => [f[0], f[1]]), ...replays.map((r) => r[1])])]
    .filter((c) => c >= 0 && c <= total).sort((a, b) => a - b)
  const passadas: Passada[] = []
  let fim = 0
  const por = (de: number, ate: number, vel: number) => {
    const dur = q((ate - de) / vel)
    passadas.push({ de, ate, vel, em: fim })
    fim = q(fim + dur)
  }
  for (let k = 0; k + 1 < pontos.length; k++) {
    const x = pontos[k], y = pontos[k + 1]
    if (y - x < 0.02) continue
    por(x, y, faixas.find((f) => f[0] <= x + 1e-6 && y <= f[1] + 1e-6)?.[2] ?? 1)
    for (const [r0, r1, rs] of replays) if (Math.abs(r1 - y) < 0.011) por(r0, r1, rs)
  }
  return { ...so, passadas, total_final: fim, pausas }
}

// ------------------------------------------------------------------ de um relógio para o outro
const TOL = 1e-6
/** Segundo da origem → montado. null = foi cortado. Com `trecho`, só naquela cópia do pedaço. */
export function paraMontado(e: Tempo, video: string, s: number, trecho?: string | null): number | null {
  for (const m of e.montagem) {
    if (m.video !== video || m.parado || (trecho && m.trecho !== trecho)) continue
    if (s >= m.ini - TOL && s < m.fim - TOL) return m.em + Math.max(0, s - m.ini)
  }
  // o último instante de um pedaço que não continua
  for (const m of e.montagem) {
    if (m.video === video && !m.parado && (!trecho || m.trecho === trecho) && Math.abs(s - m.fim) <= TOL) return m.em + m.fim - m.ini
  }
  return null
}
/** Montado → final (a primeira vez que o instante aparece). */
export function montadoParaFinal(e: Tempo, montado: number): number {
  let alto = 0
  for (const p of e.passadas) {
    if (p.de >= alto - TOL && montado >= p.de - TOL && montado < p.ate - TOL) return p.em + Math.max(0, montado - p.de) / p.vel
    if (p.ate > alto) alto = p.ate
  }
  return e.total_final
}
/** Final → montado. */
export function finalParaMontado(e: Tempo, final: number): number {
  const k = acharPassada(e, final)
  if (k < 0) return 0
  const p = e.passadas[k]
  return Math.min(p.de + Math.max(0, final - p.em) * p.vel, p.ate)
}
function acharPassada(e: Tempo, final: number): number {
  let a = 0, b = e.passadas.length - 1, r = -1
  while (a <= b) { const m = (a + b) >> 1; if (e.passadas[m].em <= final + TOL) { r = m; a = m + 1 } else b = m - 1 }
  return r
}
export function montadoParaOrigem(e: Tempo, montado: number): { video: string; s: number; trecho: string } | null {
  let a = 0, b = e.montagem.length - 1, r = -1
  while (a <= b) { const m = (a + b) >> 1; if (e.montagem[m].em <= montado + TOL) { r = m; a = m + 1 } else b = m - 1 }
  if (r < 0) return null
  const m = e.montagem[r]
  return { video: m.video, s: m.parado ? m.ini : Math.min(m.ini + Math.max(0, montado - m.em), m.fim), trecho: m.trecho }
}
export const paraOrigem = (e: Tempo, final: number) => (e.montagem.length ? montadoParaOrigem(e, finalParaMontado(e, final)) : null)
/** Origem → final. null = foi cortado. */
export function paraFinal(e: Tempo, video: string, s: number, trecho?: string | null): number | null {
  const m = paraMontado(e, video, s, trecho)
  return m === null ? null : montadoParaFinal(e, m)
}

/** O pedaço que ficou mais perto de um instante cortado: serve para a agulha não se perder ao clicar numa coisa cortada. */
export function finalMaisPerto(e: Tempo, video: string, s: number): number {
  const x = paraFinal(e, video, s)
  if (x !== null) return x
  let melhor = 0, dist = Infinity
  for (const m of e.montagem) {
    if (m.video !== video || m.parado) continue
    const d = s < m.ini ? m.ini - s : s - m.fim
    if (d < dist) { dist = d; melhor = montadoParaFinal(e, s < m.ini ? m.em : m.em + m.fim - m.ini - 0.001) }
  }
  return melhor
}

/** Começo e fim de algo da origem no montado. null = nada dele aparece. */
export function janelaMontada(e: Tempo, x: { video: string; inicio: number; fim: number; trecho?: string | null }): Faixa | null {
  let a: number | null = null, b = 0
  for (const m of e.montagem) {
    if (m.video !== x.video || m.parado || (x.trecho && m.trecho !== x.trecho)) continue
    const i = Math.max(m.ini, x.inicio), f = Math.min(m.fim, x.fim)
    if (f - i <= 0.001) { if (a !== null && !x.trecho) break; continue }
    const de = m.em + i - m.ini
    // cópia do mesmo pedaço mais à frente: o item fica na primeira
    if (a !== null && de > b + 0.6) break
    if (a === null) a = de
    b = m.em + f - m.ini
  }
  return a === null || b - a < 0.02 ? null : [a, b]
}
/** Começo e fim de algo da origem no vídeo final. */
export function janelaFinal(e: Tempo, x: { video: string; inicio: number; fim: number; trecho?: string | null }): Faixa | null {
  const j = janelaMontada(e, x)
  if (!j) return null
  const a = montadoParaFinal(e, j[0])
  return [a, Math.max(a + 0.02, montadoParaFinal(e, j[1] - 0.001))]
}
export const janelaDoItem = (e: Tempo, i: Item) => janelaFinal(e, i)

/** O vídeo final em pedaços seguidos de um arquivo só: o que o player toca. */
export interface PedacoFinal { video: string; trecho: string; ini: number; fim: number; vel: number; montado: number; em: number; dur: number; parado: boolean }
export function pedacosFinais(e: Tempo): PedacoFinal[] {
  const out: PedacoFinal[] = []
  for (const p of e.passadas) {
    for (const m of e.montagem) {
      const dm = m.parado ?? m.fim - m.ini
      const a = Math.max(p.de, m.em), b = Math.min(p.ate, m.em + dm)
      if (b - a <= 0.001) continue
      out.push({
        video: m.video, trecho: m.trecho, ini: m.parado ? m.ini : m.ini + a - m.em, fim: m.parado ? m.ini : m.ini + b - m.em,
        vel: p.vel, montado: a, em: p.em + (a - p.de) / p.vel, dur: (b - a) / p.vel, parado: !!m.parado,
      })
    }
  }
  return out
}

/** O que foi tirado de cada vídeo (para mostrar "Cortado: 12 s [Devolver]"), com o ponto do vídeo final onde a emenda ficou. */
export interface Cortado { video: string; inicio: number; fim: number; final: number }
export function cortados(p: Projeto, e: Tempo): Cortado[] {
  const out: Cortado[] = []
  for (const v of p.videos) {
    let livre: Faixa[] = [[0, v.dur]]
    for (const t of p.trechos) if (t.video === v.id) livre = subtrair(livre, t.inicio, t.fim)
    for (const [a, b] of livre) if (b - a >= 0.1) out.push({ video: v.id, inicio: a, fim: b, final: finalMaisPerto(e, v.id, (a + b) / 2) })
  }
  return out.sort((a, b) => a.final - b.final)
}
