// Contas da lista "O que eu pedi" e dos cartões do chat: onde o pedido está no vídeo, como ele se chama, o que ele ligou.
import type { Item, MusicaProj, Op, Pedido, Projeto, Risco } from '../../../api/tiposDestaq'
import { finalMaisPerto, janelaFinal } from '../../../lib/destaq/edl.ts'
import type { Edl } from '../../../lib/destaq/edl.ts'
import { mmssCurto, nomeItem, plural } from '../nomes'

export type Alvo = Item | MusicaProj | Risco
export const GRUPO_LIGAR = 'ligar-', GRUPO_CORTES = 'nos-cortes-'
export interface Linha { p: Pedido; vezes: number }

/** Mudanças seguidas, à mão, na mesma coisa viram uma linha só. Ligar, desligar e "vale nos cortes?"
 *  não viram linha: a chave e o bloco de regras já mostram. */
export function linhasDePedidos(projeto: Projeto): Linha[] {
  const out: Linha[] = []
  for (const p of projeto.pedidos) {
    if (p.estado === 'pendente' || p.estado === 'esperando') continue
    if (p.oculto || (p.por === 'mao' && p.grupo?.startsWith(GRUPO_CORTES))) continue
    const ult = out[out.length - 1]
    const chave = (x: Pedido) => `${x.estado}|${x.alvos.join()}`
    if (ult && p.por === 'mao' && ult.p.por === 'mao' && p.alvos.length && chave(ult.p) === chave(p)) out[out.length - 1] = { p, vezes: ult.vezes + 1 }
    else out.push({ p, vezes: 1 })
  }
  return out.reverse()
}
export const contarPedidos = (p: Projeto) => p.pendencias.length + linhasDePedidos(p).filter((x) => x.p.estado === 'aplicado').length

export const itensDo = (p: Pedido, projeto: Projeto): Item[] => projeto.itens.filter((i) => p.alvos.includes(i.id))
export const alvosDo = (p: Pedido, projeto: Projeto): Alvo[] => [...projeto.itens, ...projeto.musicas, ...projeto.riscos].filter((i) => p.alvos.includes(i.id))

export const nomeCompleto = (i: Item) => (i.tipo === 'texto' ? `Texto "${nomeItem(i)}"` : nomeItem(i))
export function tituloDo(p: Pedido, projeto: Projeto): string {
  const seus = itensDo(p, projeto).filter((i) => i.pedido === p.n)
  if (p.estado === 'aplicado' && seus.length === 1 && p.alvos.length === 1) return nomeCompleto(seus[0])
  if (!p.ponto && !alvosDo(p, projeto).length) return p.resumo.replace(/\.$/, '') || p.frase || 'Mudança'
  // a hora escrita no resumo envelhece quando algo anda; a de verdade fica ao lado
  return p.resumo.replace(/\.$/, '').replace(/ em \d+:\d\d(:\d\d)?(,\d)?$/, '') || p.frase || 'Mudança'
}

export interface Ponto { video: string; s: number; final: number; fora: boolean }
export function pontoDo(p: Pedido, projeto: Projeto, edl: Edl): Ponto | null {
  // o que vai do começo ao fim do vídeo não tem um ponto
  const pontos = alvosDo(p, projeto).filter((x) => !(x as { inteiro?: boolean }).inteiro).map((x): Ponto => {
    const { video = projeto.trechos[0]?.video ?? '', inicio = projeto.trechos[0]?.inicio ?? 0 } = x, j = janelaFinal(edl, x)
    return { video, s: inicio, final: j?.[0] ?? finalMaisPerto(edl, video, inicio), fora: !j }
  })
  if (pontos.length) return pontos.sort((x, y) => x.final - y.final)[0]
  return p.ponto ? { ...p.ponto, final: finalMaisPerto(edl, p.ponto.video, p.ponto.s), fora: false } : null
}

const VALE_TUDO = /^(regra|pausas|formato|enquadramento)\./
const HORA = /\d:\d\d/
/** O que entrou no vídeo e quando, só o que a frase do app não disse ("Pronto." e "Coloquei em 4 lugares." não dizem). */
export function oQueEntrou(p: Pedido, projeto: Projeto, edl: Edl, dito: string, ops: Op[] = []): string[] {
  const f = dito.toLowerCase(), disse = (nome: string) => f.includes(nome.toLowerCase())
  const grupos = new Map<string, { nome: string; horas: string[]; tudo: boolean }>()
  for (const x of alvosDo(p, projeto)) {
    // coisa sem tipo, sem nome ou sem texto (projeto antigo ou estragado) não pode derrubar a conversa
    const [curto, nome] = 'tipo' in x ? [nomeItem(x), nomeCompleto(x)] : 'faixa' in x ? [x.nome || 'Música', x.nome ? `Música "${x.nome}"` : 'Música'] : 'texto' in x && x.texto ? [x.texto, `Tirei "${x.texto}"`] : ['Item', 'Item']
    const g = grupos.get(nome) ?? { nome: curto, horas: [], tudo: false }
    const j = (x as Item).inteiro || !x.video ? null : janelaFinal(edl, x)
    if (j) g.horas.push(mmssCurto(j[0])); else if ((x as Item).inteiro) g.tudo = true
    grupos.set(nome, g)
  }
  if (grupos.size) {
    const gs = [...grupos.entries()], semHora = gs.every(([, g]) => !g.horas.length && !g.tudo)
    if (gs.every(([, g]) => disse(g.nome)) && (HORA.test(dito) || semHora) && gs.every(([, g]) => g.horas.length < 2)) return []
    const linhas = gs.slice(0, 3).map(([nome, { horas, tudo }]) => `${nome}${horas.length ? ` em ${[...new Set(horas)].slice(0, 4).join(', ')}${new Set(horas).size > 4 ? ` e mais ${new Set(horas).size - 4}` : ''}` : tudo ? ', no vídeo todo' : ''}`)
    return gs.length > 3 ? [...linhas, `e mais ${plural(gs.length - 3, 'coisa', 'coisas')}`] : linhas
  }
  if (p.ponto) return HORA.test(dito) ? [] : [`Em ${mmssCurto(finalMaisPerto(edl, p.ponto.video, p.ponto.s))}`]
  return ops.length && ops.every((o) => VALE_TUDO.test(o.op)) && !/todo|toda|inteir/.test(f) ? ['Vale no vídeo todo'] : []
}
