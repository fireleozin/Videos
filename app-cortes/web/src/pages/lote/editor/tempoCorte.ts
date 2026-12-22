// Tempo "do corte" (os trechos em sequência, antes de tirar as pausas) <-> tempo do vídeo de origem.
// A linha do tempo do editor mostra o corte assim; os efeitos são guardados no tempo de origem.
import type { Corte, Trecho } from '../../../api/types'
import type { EdicaoEfeito, TipoEfeito } from '../../../api/tiposEditor'
import { cor } from '../../../lib/tema'
import { resumoPlacas } from '../../../lib/placas'
import type { PadraoPlacas } from '../../../lib/placas'

export interface Bloco { k: number; video: string; inicio: number; fim: number; t0: number; dur: number }

export function blocos(trechos: Trecho[]): Bloco[] {
  let acc = 0
  return trechos.map((t, k) => {
    const dur = Math.max(0, t.fim - t.inicio)
    const b = { k, video: t.video, inicio: t.inicio, fim: t.fim, t0: acc, dur }
    acc += dur
    return b
  })
}

export const totalDe = (bs: Bloco[]) => bs.reduce((s, b) => s + b.dur, 0)

/** Tempo do corte -> {vídeo, segundo no vídeo, trecho}. */
export function paraOrigem(bs: Bloco[], tc: number): { video: string; s: number; k: number } | null {
  if (!bs.length) return null
  const b = bs.find((x) => tc < x.t0 + x.dur) ?? bs[bs.length - 1]
  return { video: b.video, s: b.inicio + Math.min(Math.max(tc - b.t0, 0), b.dur), k: b.k }
}

/** Segundo no vídeo de origem -> tempo do corte (o primeiro trecho que contém o instante), ou null. */
export function paraCorte(bs: Bloco[], video: string, s: number): number | null {
  const b = bs.find((x) => x.video === video && s >= x.inicio - 0.05 && s <= x.fim + 0.05)
  return b ? b.t0 + Math.min(Math.max(s - b.inicio, 0), b.dur) : null
}

export const NOME_EFEITO: Record<TipoEfeito, string> = {
  velocidade: 'Velocidade', replay: 'Replay', congelar: 'Congelar', zoom: 'Zoom de impacto', tremor: 'Tremor',
  transicao: 'Transição', pronto: 'Efeito pronto',
}
export const DICA_EFEITO: Record<TipoEfeito, string> = {
  velocidade: 'Câmera lenta (0,5×) ou acelerado (até 2×) num pedaço. A legenda acompanha.',
  replay: 'Repete o momento logo depois, mais devagar, com um clarão para marcar a repetição.',
  congelar: 'A imagem para por um instante (o som continua). Bom para a cara de espanto.',
  zoom: 'Aproxima rápido no rosto e volta. Para o momento da reação.',
  tremor: 'Sacode a imagem por meio segundo. Para susto, freada, buzina.',
  transicao: 'Efeito na troca de um trecho para o outro (no lugar do corte seco).',
  pronto: 'Som, brilho, glitch ou animação da biblioteca de efeitos prontos.',
}
export const DUR_PADRAO: Record<TipoEfeito, number> = {
  velocidade: 3, replay: 2, congelar: 1, zoom: 0.8, tremor: 0.6, transicao: 0, pronto: 1.5,
}
export const DUR_FAIXA: Record<Exclude<TipoEfeito, 'transicao'>, [number, number]> = {
  velocidade: [0.4, 30], replay: [0.5, 6], congelar: [0.3, 3], zoom: [0.3, 4], tremor: [0.2, 3], pronto: [0.3, 8],
}
/** cor de cada tipo na linha do tempo (camada de efeitos) */
export const COR_EFEITO: Record<TipoEfeito, string> = {
  velocidade: cor('ef-velocidade'), replay: cor('ef-replay'), congelar: cor('ef-congelar'), zoom: cor('ef-zoom'), tremor: cor('ef-tremor'),
  transicao: cor('tl-marca'), pronto: cor('ef-pronto'),
}

export function novoId(lista: { id: string }[] | undefined, prefixo = 'e'): string {
  const usados = new Set((lista ?? []).map((x) => x.id))
  let n = (lista?.length ?? 0) + 1
  while (usados.has(`${prefixo}${n}`)) n++
  return `${prefixo}${n}`
}

/** A camada nova no ponto `tc` do corte (a duração cabe no trecho; o replay repete o que acabou de passar). */
export function novaEdicao(c: Corte, tipo: TipoEfeito, tc: number, extra: Partial<EdicaoEfeito> = {}): EdicaoEfeito | null {
  const bs = blocos(c.trechos)
  const o = paraOrigem(bs, tc)
  if (!o) return null
  const b = bs[o.k]
  const id = novoId(c.edicoes)
  if (tipo === 'transicao') {
    const k = Math.max(1, Math.min(bs.length - 1, o.k + (tc - b.t0 > b.dur / 2 ? 1 : 0)))
    if (bs.length < 2) return null
    return { id, tipo, video: bs[k].video, inicio: bs[k].inicio, fim: bs[k].inicio, trecho: k, estilo: 'flash', ...extra }
  }
  const dur = extra.fim !== undefined && extra.inicio !== undefined ? extra.fim - extra.inicio : DUR_PADRAO[tipo]
  let ini = tipo === 'replay' ? o.s - dur : o.s
  ini = Math.max(b.inicio, Math.min(ini, b.fim - Math.min(dur, b.dur)))
  const fim = Math.min(b.fim, ini + dur)
  const base: EdicaoEfeito = { id, tipo, video: o.video, inicio: +ini.toFixed(2), fim: +fim.toFixed(2) }
  if (tipo === 'velocidade') base.velocidade = 0.5
  if (tipo === 'replay') base.velocidade = 0.7
  if (tipo === 'zoom' || tipo === 'tremor') base.intensidade = 'media'
  return { ...base, ...extra, id, tipo, video: base.video, inicio: base.inicio, fim: base.fim }
}

/** Trechos originais do corte (como saíram da análise ou antes do primeiro ajuste). */
export const trechosOriginais = (c: Corte): Trecho[] | null =>
  (c.sugestao_original?.trechos?.length ? c.sugestao_original.trechos : null) ?? c.trechos_originais ?? null

export const mesmosTrechos = (a: Trecho[], b: Trecho[]) => a.length === b.length
  && a.every((t, i) => t.video === b[i].video && Math.abs(t.inicio - b[i].inicio) < 0.05 && Math.abs(t.fim - b[i].fim) < 0.05)

/** Resumo do que o editor tem neste corte ("3 efeitos · 1 área borrada"), para o cartão. */
/** Quantos efeitos o corte tem: os da linha do tempo e os prontos (som, overlay, animação…), contados juntos. */
export function contarEfeitos(c: Corte): number {
  return (c.edicoes ?? []).filter((e) => e.ligado !== false).length + (c.extras ?? []).length
}

export function resumoEditor(c: Corte, placas?: PadraoPlacas): string {
  const ef = contarEfeitos(c)
  const bo = (c.desfoques ?? []).filter((d) => d.ligado !== false).length
  const partes = []
  if (ef) partes.push(`${ef} ${ef === 1 ? 'efeito' : 'efeitos'}`)
  if (bo) partes.push(`${bo} ${bo === 1 ? 'área desfocada' : 'áreas desfocadas'}`)
  const pl = resumoPlacas(c, placas)
  if (pl) partes.push(pl)
  return partes.join(' · ')
}
