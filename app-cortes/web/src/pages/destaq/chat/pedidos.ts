// Contas da lista "O que eu pedi" e dos cartões do chat: onde o pedido está no vídeo, como ele se chama, o que ele ligou.
import type { Item, MusicaProj, Pedido, Projeto, Risco } from '../../../api/tiposDestaq'
import { finalMaisPerto, janelaFinal } from '../../../lib/destaq/edl.ts'
import type { Edl } from '../../../lib/destaq/edl.ts'
import { nomeItem } from '../nomes'

export type Alvo = Item | MusicaProj | Risco
export const GRUPO_LIGAR = 'ligar-', GRUPO_CORTES = 'nos-cortes-'
export interface Linha { p: Pedido; vezes: number }

/** Mudanças seguidas, à mão, na mesma coisa viram uma linha só. Ligar, desligar e "vale nos cortes?"
 *  não viram linha: a chave e o bloco de regras já mostram. */
export function linhasDePedidos(projeto: Projeto): Linha[] {
  const out: Linha[] = []
  const vistos = new Set<string>()
  for (const p of projeto.pedidos) {
    if (p.estado === 'pendente' || p.estado === 'esperando') continue
    // o servidor manda o `grupo`, não as mudanças
    if (p.por === 'mao' && (p.grupo?.startsWith(GRUPO_CORTES) || (p.grupo?.startsWith(GRUPO_LIGAR) && p.alvos.every((a) => vistos.has(a))))) continue
    const ult = out[out.length - 1]
    const chave = (x: Pedido) => `${x.estado}|${x.alvos.join()}|${x.ops?.map((o) => o.op).join() ?? ''}`
    if (ult && p.por === 'mao' && ult.p.por === 'mao' && p.alvos.length && chave(ult.p) === chave(p)) out[out.length - 1] = { p, vezes: ult.vezes + 1 }
    else out.push({ p, vezes: 1 })
    p.alvos.forEach((a) => vistos.add(a))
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
  if (!p.ops?.length && !alvosDo(p, projeto).length) return p.resumo.replace(/\.$/, '') || p.frase || 'Mudança'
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
  const op = p.ops?.find((o) => typeof o.video === 'string' && typeof o.inicio === 'number')
  return op ? { video: String(op.video), s: Number(op.inicio), final: finalMaisPerto(edl, String(op.video), Number(op.inicio)), fora: false } : null
}
