// O que o app fez sozinho num corte (1.4.0) e como desfazer cada coisa, sem depender do motor.
import type { Corte, ItemOcultar } from '../../api/types'
import { plural } from '../../lib/formato'

/** Padrões do lote (Estilo dos vídeos › memes): valem quando o corte não escolheu. */
export interface PadroesAuto { memes: boolean; comentarios: boolean }

export const memeLigado = (c: Corte, p: PadroesAuto) => c.memes_auto ?? p.memes
export const comentarioLigado = (c: Corte, p: PadroesAuto) => c.comentarios_auto ?? p.comentarios
export const aberturaLigada = (c: Corte) => !!c.abrir_com && !!(c.abrir_com_ligado ?? c.cold_open)

const igualLiberado = (x: ItemOcultar, l: { video: string; inicio: number; acao: string }) =>
  x.video === l.video && x.acao === l.acao && Math.abs(x.inicio - l.inicio) < 0.6

/** O que o vídeo esconde agora (sem o que a pessoa já liberou). */
export function ocultosVisiveis(c: Corte): ItemOcultar[] {
  const lib = c.ocultar_liberado ?? []
  return (c.ocultar ?? []).filter((x) => !lib.some((l) => igualLiberado(x, l)))
}

export function liberar(c: Corte, x: ItemOcultar) {
  c.ocultar_liberado = [...(c.ocultar_liberado ?? []), { video: x.video, inicio: x.inicio, acao: x.acao, texto: x.texto }]
}

/** Campos que um "Desfazer" restaura. */
export const CAMPOS_AUTO = ['trechos', 'podas', 'ocultar_liberado', 'memes_auto', 'comentarios_auto', 'abrir_com_ligado', 'cold_open', 'selos_ligado'] as const
export function foto(c: Corte): Partial<Corte> {
  const f: Partial<Corte> = {}
  for (const k of CAMPOS_AUTO) (f as Record<string, unknown>)[k] = structuredClone(c[k])
  return f
}
export function restaurar(c: Corte, f: Partial<Corte>) {
  for (const k of CAMPOS_AUTO) {
    const v = (f as Record<string, unknown>)[k]
    if (v === undefined) delete (c as Partial<Corte>)[k]
    else (c as unknown as Record<string, unknown>)[k] = structuredClone(v)
  }
}

const TOL = 0.35
/** Devolve a parte tirada nº i (junta os dois trechos em volta, ou estica a ponta). false se não achou onde. */
export function devolverPoda(c: Corte, i: number): boolean {
  const p = c.podas?.[i]
  if (!p) return false
  const ts = c.trechos
  const k = ts.findIndex((t, j) => t.video === p.video && Math.abs(t.fim - p.inicio) <= TOL
    && ts[j + 1]?.video === p.video && Math.abs(ts[j + 1].inicio - p.fim) <= TOL)
  if (k >= 0) {
    ts[k].fim = ts[k + 1].fim
    ts.splice(k + 1, 1)
  } else {
    const depois = ts.find((t) => t.video === p.video && Math.abs(t.inicio - p.fim) <= TOL)
    const antes = ts.find((t) => t.video === p.video && Math.abs(t.fim - p.inicio) <= TOL)
    if (depois) depois.inicio = p.inicio
    else if (antes) antes.fim = p.fim
    else return false
  }
  c.podas = c.podas!.filter((_, j) => j !== i)
  return true
}

export function devolverTodas(c: Corte) {
  const n = c.podas?.length ?? 0
  let ok = true
  for (let i = n - 1; i >= 0; i--) ok = devolverPoda(c, i) && ok
  if (!ok && c.trechos_antes_da_poda?.length) c.trechos = structuredClone(c.trechos_antes_da_poda)
  c.podas = []
}

export const MOTIVO_OCULTO: Record<string, { nome: string; artigo: string }> = {
  'endereço': { nome: 'endereço', artigo: 'o endereço' }, endereco: { nome: 'endereço', artigo: 'o endereço' },
  telefone: { nome: 'telefone', artigo: 'o telefone' }, cpf: { nome: 'CPF', artigo: 'o CPF' },
  placa: { nome: 'placa do carro', artigo: 'a placa' }, cep: { nome: 'CEP', artigo: 'o CEP' },
  nome: { nome: 'nome de outra pessoa', artigo: 'o nome' },
  baixa_confianca: { nome: 'o app não entendeu bem', artigo: 'a palavra' },
  gps: { nome: 'voz do GPS', artigo: 'a voz do GPS' }, oracao: { nome: 'oração', artigo: 'a oração' },
  cortesia: { nome: 'cumprimento', artigo: 'o cumprimento' },
}
export const motivoOculto = (m: string) => MOTIVO_OCULTO[m] ?? { nome: m, artigo: 'isto' }

/** Frases curtas da linha "o que o app fez" ("Tirou 2 repetições", "1 bipe", "Meme “Fahh”"…). */
export function resumoAutomacao(c: Corte, p: PadroesAuto): string[] {
  const out: string[] = []
  const podas = c.podas ?? []
  const repet = podas.filter((x) => x.motivo === 'retake').length
  const muletas = podas.length - repet
  if (repet) out.push(`Tirou ${plural(repet, 'repetição', 'repetições')}`)
  if (muletas) out.push(`Tirou ${plural(muletas, 'enrolação', 'enrolações')}`)
  const oc = ocultosVisiveis(c)
  const bipes = oc.filter((x) => x.acao === 'bipar').length
  const palavras = oc.length - bipes
  if (bipes) out.push(plural(bipes, 'bipe', 'bipes'))
  if (palavras) out.push(plural(palavras, 'palavra escondida', 'palavras escondidas'))
  if (aberturaLigada(c)) out.push('Abertura forte')
  if (memeLigado(c, p)) out.push(c.efeitos_usados?.meme?.[1] ? `Meme “${c.efeitos_usados.meme[1]}”` : 'Meme automático')
  if (comentarioLigado(c, p)) out.push('Comentário na tela')
  if (c.selos?.length && c.selos_ligado) out.push('Selos de horário')
  return out
}

/** O corte tem algo para mostrar no painel "O que o app fez". */
export const temPainelAuto = (c: Corte, versao2: boolean) =>
  versao2 || !!(c.podas?.length || c.ocultar?.length || c.abrir_com || c.selos?.length)
