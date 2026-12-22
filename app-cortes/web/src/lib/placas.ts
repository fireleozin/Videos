// Placas de carro: o que o motor vai fazer de verdade neste lote e neste corte.
// Mesma ordem do Python: o corte (`placas_auto`, editor_render.placas_ligadas) vence a escolha do lote
// (`opcoes.desfocar_placas`, pipeline.cfg_do_lote), que vence a do canal (canal_opcoes). 1.7.4: a revisão mostrava só a do
// canal e errava nos dois sentidos quando o Estúdio tinha mudado o lote.

export interface PadraoPlacas {
  /** o que vale para os cortes que não escolheram (undefined = a opção do canal ainda não carregou) */
  ligado?: boolean
  /** opção do canal (undefined = ainda não carregou ou falhou) */
  canal?: boolean
  /** quem decidiu: "lote" só quando a escolha do Estúdio não é a mesma do canal */
  de: 'lote' | 'canal'
}
type CorteComPlacas = { placas_auto?: boolean | null }

export function padraoPlacas(opcoesLote?: { desfocar_placas?: unknown } | null, canal?: boolean | null): PadraoPlacas {
  const c = typeof canal === 'boolean' ? canal : undefined
  const lote = opcoesLote?.desfocar_placas
  if (typeof lote !== 'boolean') return { ligado: c, canal: c, de: 'canal' }
  return { ligado: lote, canal: c, de: c === lote ? 'canal' : 'lote' }
}

/** As placas deste corte saem desfocadas? (undefined = ainda não dá para saber) */
export const placasDoCorte = (c: CorteComPlacas, p?: PadraoPlacas): boolean | undefined =>
  typeof c.placas_auto === 'boolean' ? c.placas_auto : p?.ligado

/** Texto do interruptor no editor: diz se vale e quem decidiu (o corte, o lote ou o canal). */
export function textoPlacas(c: CorteComPlacas, p?: PadraoPlacas): string {
  const v = placasDoCorte(c, p)
  if (v === undefined) return 'Vale a opção deste canal (Configurações › Canal › Privacidade).'
  const onde = typeof c.placas_auto === 'boolean' && c.placas_auto !== p?.ligado ? 'neste corte' : p?.de === 'lote' ? 'neste lote' : 'neste canal'
  return v ? `Ligado ${onde}: as placas saem desfocadas desde o primeiro quadro.` : `Desligado ${onde}: as placas saem legíveis.`
}

/** Selo curto do cartão: só quando este corte sai diferente do lote, ou o lote do canal (senão seria repetir em todos). */
export function resumoPlacas(c: CorteComPlacas, p?: PadraoPlacas): string {
  if (c.placas_auto) return 'placas desfocadas'
  const v = placasDoCorte(c, p)
  if (v === undefined || p?.ligado === undefined || (v === p.ligado && (p.de === 'canal' || p.canal === undefined))) return ''
  return v ? 'placas desfocadas' : 'placas sem desfoque'
}

/** 1.7.4: fora do canal de motorista quem acha a placa é o detector simples, que perde as pequenas e de longe. */
export const PLACAS_PODE_ESCAPAR = 'Desfoca desde o primeiro quadro em que o app acha a placa. Placa pequena, de longe ou de lado pode escapar: assista antes de postar.'
/** Edição completa com as placas desligadas: o que fazer (não há chave na revisão do vídeo longo). */
export const LONGO_LIGAR_PLACAS = 'Para mudar, faça o lote de novo no Estúdio.'
/** Edição completa: não há editor de desfoque e a prévia só cobre o começo. */
export const LONGO_SEM_DESFOQUE_A_MAO = 'Na Edição completa ainda não dá para desfocar à mão, e a prévia mostra só o 1º minuto: assista ao vídeo pronto inteiro antes de postar.'
