// Copiar e colar pelo teclado (Ctrl+C, Ctrl+V e Ctrl+D). O que foi copiado fica só nesta tela.
import type { Op, Projeto } from '../../../api/tiposDestaq'
import { janelaFinal, paraOrigem } from '../../../lib/destaq/edl.ts'
import type { Editor } from '../editor'
import { ehNarracao, mmssd } from '../nomes'
import { opsDeCopiar } from './BarraLinha'
import { porEEscolher } from '../paineis/comum'

type Guardado = { projeto: string } & ({ tipo: 'item' | 'musica'; id: string } | { tipo: 'trecho'; video: string; inicio: number; fim: number })
let guardado: Guardado | null = null
const r3 = (v: number) => Math.round(v * 1000) / 1000

/** Por que isto não se copia; '' = copia. */
function impede(p: Projeto, s: Editor['selecao']): string {
  if (!s) return 'Escolha algo na linha do tempo para copiar.'
  const x = s.tipo === 'item' ? p.itens.find((i) => i.id === s.id) : s.tipo === 'musica' ? p.musicas.find((m) => m.id === s.id) : null
  if (s.tipo === 'trecho') return p.trechos.some((t) => t.id === s.id) ? '' : 'Este pedaço não está mais no vídeo.'
  if (!x) return 'Isto não dá para copiar.'
  if (x.inteiro) return 'Isto já vale no vídeo todo: não há o que copiar.'
  return 'papel' in x && ehNarracao(x) ? 'A narração não se copia: ponha o arquivo de novo em Colocar, Narração.' : ''
}
export function copiar(ed: Editor): { ok: boolean; texto: string } {
  const { selecao: s, projeto: p } = ed, nao = impede(p, s)
  if (nao || !s) return { ok: false, texto: nao }
  const t = s.tipo === 'trecho' ? p.trechos.find((x) => x.id === s.id)! : null
  guardado = { projeto: ed.id, ...(t ? { tipo: 'trecho', video: t.video, inicio: t.inicio, fim: t.fim } : { tipo: s.tipo as 'item' | 'musica', id: s.id }) }
  return { ok: true, texto: 'Copiado. Ctrl+V põe onde o vídeo está.' }
}
export function colar(ed: Editor): { ok: boolean; texto: string } {
  const g = guardado?.projeto === ed.id ? guardado : null, { projeto: p, edl, relogio } = ed
  if (!g) return { ok: false, texto: 'Nada copiado ainda. Escolha algo e use Ctrl+C.' }
  relogio.pausar()
  const t = Math.min(relogio.t, edl.total_final), onde = mmssd(t), o = paraOrigem(edl, t)
  if (!o) return { ok: false, texto: 'Não há vídeo neste ponto.' }
  if (g.tipo === 'trecho') {
    const k = p.trechos.findIndex((x) => x.id === o.trecho), alvo = p.trechos[k], antes = new Set(p.trechos.map((x) => x.id))
    // no meio de um pedaço, divide ali; perto de uma emenda, entra nela
    const meio = alvo && o.s - alvo.inicio >= 0.1 && alvo.fim - o.s >= 0.1, tmp = `tmp-t9-${Date.now().toString(36)}`
    const antes_de = !alvo || t >= edl.total_final - 0.05 ? null : meio ? tmp : o.s - alvo.inicio < 0.1 ? alvo.id : p.trechos[k + 1]?.id ?? null
    ed.mandar([...(meio ? [{ op: 'trecho.dividir', trecho: alvo.id, em: r3(o.s), tmp } as Op] : []), { op: 'trecho.copiar', video: g.video, inicio: g.inicio, fim: g.fim, antes_de }])
    const novo = ed.controle.ler().projeto?.trechos.find((x) => !antes.has(x.id) && x.id !== tmp && x.copia)
    if (!novo) return { ok: false, texto: '' }
    ed.escolher({ tipo: 'trecho', id: novo.id })
    return { ok: true, texto: `O pedaço entrou em ${onde}.` }
  }
  if (g.tipo === 'item') {
    if (!p.itens.some((i) => i.id === g.id)) return { ok: false, texto: 'O que você copiou já saiu do vídeo.' }
    return porEEscolher(ed, { op: 'item.copiar', id: g.id, video: o.video, inicio: r3(o.s) }) ? { ok: true, texto: `A cópia entrou em ${onde}.` } : { ok: false, texto: '' }
  }
  if (!p.musicas.some((m) => m.id === g.id)) return { ok: false, texto: 'A música que você copiou já saiu do vídeo.' }
  return por(ed, { tipo: 'musica', id: g.id }, t)
}
/** Ctrl+D: logo depois do escolhido. */
export function duplicar(ed: Editor): { ok: boolean; texto: string } {
  const { selecao: s, projeto: p, edl } = ed, nao = impede(p, s)
  if (nao || !s) return { ok: false, texto: nao }
  const x = s.tipo === 'item' ? p.itens.find((i) => i.id === s.id) : s.tipo === 'musica' ? p.musicas.find((m) => m.id === s.id) : null, j = x && janelaFinal(edl, x)
  if (x && !j) return { ok: false, texto: 'Este ponto foi cortado: isto não aparece no vídeo.' }
  return por(ed, s as Alvo, j ? j[1] : ed.relogio.t)
}
type Alvo = { tipo: 'item' | 'musica' | 'trecho'; id: string }
function por(ed: Editor, s: Alvo, t: number): { ok: boolean; texto: string } {
  const { projeto: p, edl } = ed, de = (id: string) => (s.tipo === 'item' ? p.itens : p.musicas).find((x) => x.id === id)
  const [op] = opsDeCopiar({ projeto: p, selecao: s, relogio: { ...ed.relogio, t } }, edl, () => { const x = de(s.id); return x ? janelaFinal(edl, x) : null })
  if (!op) return { ok: false, texto: 'Não há espaço para a cópia sem tocar junto com a outra. Pare o vídeo onde a música não toca.' }
  if (!porEEscolher(ed, op)) return { ok: false, texto: '' }
  const n = ed.controle.ler().projeto, novo = s.tipo === 'item' ? n?.itens[n.itens.length - 1] : s.tipo === 'musica' ? n?.musicas[n.musicas.length - 1] : null, j = novo && janelaFinal(edl, novo)
  return { ok: true, texto: s.tipo === 'trecho' ? 'O pedaço agora toca duas vezes.' : j ? `A cópia entrou em ${mmssd(j[0])}.` : 'Copiado.' }
}
