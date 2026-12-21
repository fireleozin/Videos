/** 1.7.3: Desafio do canal na tela (prévia ao vivo e modo ?mock=1). Mesmas regras do motor: cortes_app/desafio.py. */
import type { Desafio, DesafioUI, EstadoDesafio, TipoCanal, TipoDesafio } from '../api/types'
import { diaISO } from './formato'

export const LIMITE_SELO = 40

export function textoPadrao(tipo: TipoDesafio, lado: 'antes' | 'depois' = 'antes'): string {
  if (tipo === 'meta') return lado === 'depois' ? 'DIA {n} · {feito}/{alvo_curto} {unidade}' : 'DIA {n} · META {alvo_curto}: {unidade} {feito}'
  return { dias: 'DIA {n}', episodio: 'EP {n}', texto: '' }[tipo]
}
// 1.7.3: inclui os textos antigos (migrados do selo_serie / meta de 13/12), para trocar unidade/tipo também trocar o texto
export const TEXTOS_PADRAO = new Set(['DIA {n}', 'EP {n}', '', textoPadrao('meta'), textoPadrao('meta', 'depois'),
  'DIA {n} · META {total_curto}: R$ {acumulado}', 'DIA {n} · META {alvo_curto}: R$ {feito}'])

export const PADRAO: Desafio = {
  versao: 1, ligado: false, tipo: 'dias', nome: '', texto: 'DIA {n}', vale_para: 'os_dois', comeco: '', total_dias: 0,
  n: 1, avancar: 'por_lote', alvo: 0, inicial: 0, unidade: 'R$', unidade_lado: 'antes', casas: 0, registro: 'somar',
  sentido: 'subir', prazo: '', pergunta: 'Quanto avançou hoje?', pedir_na_revisao: false, ouvir_no_video: false,
  feito: 0, dias: {}, dias_em: {}, ciclos_anteriores: [],
}

const dataOk = (s?: string) => !!s && /^\d{4}-\d{2}-\d{2}$/.test(s)
function paraData(s: string): Date { const [a, m, d] = s.split('-').map(Number); return new Date(a, m - 1, d) }
const difDias = (a: string, b: string) => Math.round((paraData(a).getTime() - paraData(b).getTime()) / 86400000)
function somaDias(s: string, n: number): string { const d = paraData(s); d.setDate(d.getDate() + n); return diaISO(d) }

export function fmtNum(v: number, casas = 0): string {
  if (!Number.isFinite(v)) return ''
  const c = Math.max(0, Math.min(2, casas))
  let t = Math.abs(v).toLocaleString('pt-BR', { minimumFractionDigits: c, maximumFractionDigits: c })
  if (c) t = t.replace(/,?0+$/, '')
  return (v < 0 && /[1-9]/.test(t) ? '-' : '') + t
}
export function fmtCurto(v: number): string {
  if (v >= 1e6) return `${(v / 1e6).toFixed(1).replace(/\.0$/, '').replace('.', ',')}M`
  if (v >= 1000) return `${(v / 1000).toFixed(1).replace(/\.0$/, '').replace('.', ',')}K`
  return fmtNum(v)
}

const ABREV: [RegExp, string][] = [[/(?<![\wÀ-ÿ])SEGUIDORES(?![\wÀ-ÿ])/gi, 'SEG.'], [/(?<![\wÀ-ÿ])SEGUIDOR(?![\wÀ-ÿ])/gi, 'SEG.'],
  [/(?<![\wÀ-ÿ])INSCRITOS(?![\wÀ-ÿ])/gi, 'INSC.'], [/(?<![\wÀ-ÿ])QUIL[ÔO]METROS(?![\wÀ-ÿ])/gi, 'KM'], [/(?<![\wÀ-ÿ])EPIS[ÓO]DIO(?![\wÀ-ÿ])/gi, 'EP'],
  [/(?<![\wÀ-ÿ])VISUALIZAÇÕES(?![\wÀ-ÿ])/gi, 'VIEWS']]
/** Cabe na pílula: encurta unidades longas e corta na última palavra inteira (nunca no meio). */
export function caber(texto: string, limite = LIMITE_SELO): string {
  let t = texto.split(/\s+/).filter(Boolean).join(' ')
  if (t.length <= limite) return t
  for (const [re, curto] of ABREV) t = t.replace(re, curto)
  if (t.length <= limite) return t
  const i = t.slice(0, limite + 1).lastIndexOf(' ')
  t = i > 0 ? t.slice(0, i) : t.slice(0, limite)
  return t.replace(/[\s·:/|,;\-–—]+$/, '').trim()
}

export function fim(d: Desafio): string {
  if (dataOk(d.prazo)) return d.prazo
  if (d.tipo === 'dias' && dataOk(d.comeco) && d.total_dias > 0) return somaDias(d.comeco, d.total_dias - 1)
  return ''
}

function valorNoDia(d: Desafio, dia: string): number {
  const dias = d.dias ?? {}
  const ks = Object.keys(dias)
  if (d.registro === 'valor_atual') {
    const antes = ks.filter((k) => k <= dia).sort()
    if (antes.length) return dias[antes[antes.length - 1]]
    return ks.length ? d.inicial : d.feito
  }
  const total = ks.reduce((s, k) => s + dias[k], 0)
  return Math.round((d.feito - total + ks.filter((k) => k <= dia).reduce((s, k) => s + dias[k], 0)) * 100) / 100
}

export function estado(d: Desafio, data: string = diaISO()): EstadoDesafio {
  const f = fim(d)
  const terminou = !!f && data > f
  const ate = terminou ? f : data
  const n = (d.tipo === 'dias' || d.tipo === 'meta') && dataOk(d.comeco) ? Math.max(1, difDias(ate, d.comeco) + 1) : d.n || 1
  const atual = valorNoDia(d, ate)
  let faixa: number, rel: number, falta: number
  if (d.registro === 'valor_atual') {
    if (d.sentido === 'descer') { faixa = d.inicial - d.alvo; rel = d.inicial - atual; falta = atual - d.alvo }
    else { faixa = d.alvo - d.inicial; rel = atual - d.inicial; falta = d.alvo - atual }
  } else { faixa = d.alvo; rel = atual; falta = d.alvo - atual }
  const pct = faixa > 0 ? Math.max(0, Math.min(rel / faixa * 100, 999)) : null
  return { data, n, atual, falta: Math.max(falta, 0), pct, batida: faixa > 0 && rel >= faixa, fim: f, terminou,
    dias_restantes: f && !terminou ? difDias(f, data) : null, valor_do_dia: d.dias?.[data] }
}

export function valores(d: Desafio, data?: string, n?: number): Record<string, string> {
  const e = estado(d, data)
  const nn = n ?? e.n
  const c = d.casas
  return {
    n: fmtNum(nn), dia_n: fmtNum(nn), de: d.total_dias ? fmtNum(d.total_dias) : '', feito: fmtNum(e.atual, c), acumulado: fmtNum(e.atual, c),
    alvo: fmtNum(d.alvo, c), total: fmtNum(d.alvo, c), valor_total: fmtNum(d.alvo, c), alvo_curto: fmtCurto(d.alvo), total_curto: fmtCurto(d.alvo),
    falta: fmtNum(e.falta, c), pct: e.pct == null ? '' : `${Math.round(e.pct)}%`, unidade: (d.unidade || '').toUpperCase(),
  }
}

/** Texto antes de caber (para o aviso de tamanho) e como sai no vídeo. */
export function textoCru(d: Desafio, data?: string): string {
  const v = valores(d, data, d.tipo === 'episodio' ? d.n : undefined)
  return (d.texto || '').replace(/\{(\w+)\}/g, (m, k: string) => v[k] ?? m).replace(/\{[^}]*\}/g, ' ').split(/\s+/).filter(Boolean).join(' ')
}
export const textoDoSelo = (d: Desafio, data?: string) => caber(textoCru(d, data)).toUpperCase()

/** Número com a unidade, como a pessoa lê: "R$ 8.400", "92,5 kg", "4.200 seguidores". */
export function comUnidade(d: Pick<Desafio, 'unidade' | 'unidade_lado' | 'casas'>, v: number): string {
  const n = fmtNum(v, d.casas)
  if (!d.unidade) return n
  return d.unidade_lado === 'depois' ? `${n} ${d.unidade}` : `${d.unidade} ${n}`
}

// ------------------------------------------------------------ marcadores na tela: [Dia] ⇄ {n}
type Marca = { nome: string; chave: string; tipos: TipoDesafio[]; ajuda: string }
export const MARCAS: Marca[] = [
  { nome: 'Dia', chave: 'n', tipos: ['dias', 'meta'], ajuda: 'o número do dia, contado desde o começo' },
  { nome: 'Episódio', chave: 'n', tipos: ['episodio'], ajuda: 'o número do episódio' },
  { nome: 'De', chave: 'de', tipos: ['dias'], ajuda: 'o total de dias do desafio (DIA 12/100)' },
  { nome: 'Feito', chave: 'feito', tipos: ['meta'], ajuda: 'quanto já foi feito (ou o valor atual)' },
  { nome: 'Meta', chave: 'alvo_curto', tipos: ['meta'], ajuda: 'a meta, curta (30K)' },
  { nome: 'Falta', chave: 'falta', tipos: ['meta'], ajuda: 'quanto falta para a meta' },
  { nome: '%', chave: 'pct', tipos: ['meta'], ajuda: 'quanto da meta já foi feito' },
  { nome: 'Unidade', chave: 'unidade', tipos: ['meta'], ajuda: 'a unidade (R$, kg, seguidores…)' },
]
const NOME_DA_CHAVE: Record<string, string> = { de: 'De', feito: 'Feito', acumulado: 'Feito', alvo_curto: 'Meta', total_curto: 'Meta', falta: 'Falta', pct: '%', unidade: 'Unidade' }
export function paraTela(texto: string, tipo: TipoDesafio): string {
  return texto.replace(/\{(\w+)\}/g, (m, k: string) => {
    if (k === 'n' || k === 'dia_n') return tipo === 'episodio' ? '[Episódio]' : '[Dia]'
    return NOME_DA_CHAVE[k] ? `[${NOME_DA_CHAVE[k]}]` : m
  })
}
export function doCampo(texto: string): string {
  const m: Record<string, string> = { dia: '{n}', 'episódio': '{n}', episodio: '{n}', de: '{de}', feito: '{feito}', 'já feito': '{feito}', faturado: '{feito}',
    meta: '{alvo_curto}', falta: '{falta}', '%': '{pct}', unidade: '{unidade}' }
  return texto.replace(/\[([^\]]{1,12})\]/g, (x, k: string) => m[k.toLowerCase()] ?? x)
}

// ------------------------------------------------------------ modelos prontos (1.7.4: neutros para todos; o canal de
// motorista, o do Danilo, continua com a meta em R$ como sugerida)
export type Modelo = { id: string; titulo: string; exemplo: string; aplicar: (d: Desafio, hoje: string) => Desafio }
const fimDoAno = (hoje: string) => `${hoje.slice(0, 4)}-12-31`
const MOD: Record<string, Modelo> = {
  dinheiro: { id: 'dinheiro', titulo: 'Meta de dinheiro', exemplo: 'DIA 12 · META 30K: R$ 8.400', aplicar: (d, h) => ({ ...d, ligado: true, tipo: 'meta', nome: 'Meta do ano', unidade: 'R$', unidade_lado: 'antes', casas: 0, registro: 'somar', sentido: 'subir', alvo: d.tipo === 'meta' && d.unidade === 'R$' && d.alvo ? d.alvo : 30000, comeco: d.comeco || h, prazo: '', texto: textoPadrao('meta', 'antes'), pedir_na_revisao: true }) },
  dias: { id: 'dias', titulo: '100 dias de…', exemplo: 'DIA 12/100', aplicar: (d, h) => ({ ...d, ligado: true, tipo: 'dias', nome: d.nome && d.tipo === 'dias' ? d.nome : '100 dias', comeco: d.comeco || h, total_dias: 100, prazo: '', texto: 'DIA {n}/{de}' }) },
  episodio: { id: 'episodio', titulo: 'Episódio', exemplo: 'EP 5', aplicar: (d) => ({ ...d, ligado: true, tipo: 'episodio', nome: 'Episódios', n: d.tipo === 'episodio' ? d.n : 1, avancar: 'por_lote', texto: 'EP {n}' }) },
  seguidores: { id: 'seguidores', titulo: 'Meta de seguidores', exemplo: 'DIA 12 · 4.200/10K SEGUIDORES', aplicar: (d, h) => ({ ...d, ligado: true, tipo: 'meta', nome: 'Meta de seguidores', unidade: 'seguidores', unidade_lado: 'depois', casas: 0, registro: 'valor_atual', sentido: 'subir', alvo: 10000, inicial: d.tipo === 'meta' && d.registro === 'valor_atual' ? d.inicial : 0, comeco: d.comeco || h, prazo: fimDoAno(h), texto: textoPadrao('meta', 'depois'), pedir_na_revisao: false }) },
}
/** 1.7.4: meta com número, sem assunto (a pessoa escolhe a unidade depois: R$, kg, seguidores…). */
const META_LIVRE: Modelo = { id: 'meta', titulo: 'Meta com número', exemplo: 'DIA 12 · 40/100 LIVROS', aplicar: (d, h) => ({ ...d, ligado: true, tipo: 'meta', nome: d.tipo === 'meta' && d.nome ? d.nome : 'Minha meta', unidade: d.tipo === 'meta' ? d.unidade : 'livros', unidade_lado: d.tipo === 'meta' ? d.unidade_lado : 'depois', casas: d.tipo === 'meta' ? d.casas : 0, registro: d.tipo === 'meta' ? d.registro : 'somar', sentido: 'subir', alvo: d.tipo === 'meta' && d.alvo ? d.alvo : 100, comeco: d.comeco || h, prazo: '', texto: textoPadrao('meta', d.tipo === 'meta' ? d.unidade_lado : 'depois'), pedir_na_revisao: true }) }
/** 1.7.4: texto fixo (sai igual em todos os vídeos). */
const TEXTO_FIXO: Modelo = { id: 'texto', titulo: 'Texto fixo', exemplo: 'TEMPORADA 2', aplicar: (d) => ({ ...d, ligado: true, tipo: 'texto', nome: d.tipo === 'texto' && d.nome ? d.nome : 'Selo', texto: d.tipo === 'texto' && d.texto ? d.texto : 'TEMPORADA 2' }) }
/** 4 modelos, o primeiro é o sugerido. 1.7.4 (decisão da dona): não dependem de um tipo escolhido na tela; neutros
 *  para todos (dias, episódio, meta com número, texto fixo). Só o canal interno de motorista (o do Danilo) continua
 *  sugerindo a meta em R$. */
export function modelosDo(tipo?: TipoCanal | string): Modelo[] {
  if (tipo === 'motorista') return [MOD.dinheiro, MOD.dias, MOD.episodio, MOD.seguidores]
  return [MOD.dias, MOD.episodio, META_LIVRE, TEXTO_FIXO]
}

/** Como o servidor devolve (modo ?mock=1). */
export function paraUi(d: Desafio, hoje = diaISO()): DesafioUI {
  const e = estado(d, hoje)
  const cru = textoCru(d, hoje)
  let sug: DesafioUI['sugestao_novo_ciclo'] = null
  if (e.terminou) {
    const comeco = somaDias(e.fim, 1)
    const prazo = d.prazo.endsWith('-12-31') ? `${comeco.slice(0, 4)}-12-31` : d.prazo && d.comeco ? somaDias(comeco, difDias(d.prazo, d.comeco)) : ''
    sug = { comeco, prazo, alvo: d.alvo, inicial: d.registro === 'valor_atual' ? e.atual : 0, nome: d.nome }
  }
  return { ...d, estado: e, selo_hoje: caber(cru), selo_tamanho: cru.length, selo_cortado: cru.length > LIMITE_SELO, sugestao_novo_ciclo: sug }
}

/** "Começar novo ciclo" (modo ?mock=1; no app quem faz é o servidor). */
export function novoCiclo(d: Desafio, p: { comeco?: string; prazo?: string; alvo?: number; nome?: string }, hoje = diaISO()): Desafio {
  const ui = paraUi(d, hoje)
  const f = ui.estado.terminou ? ui.estado.fim : somaDias(hoje, -1)
  const e = estado(d, f)
  const comeco = p.comeco || somaDias(f, 1)
  const resto = Object.fromEntries(Object.entries(d.dias).filter(([k]) => k >= comeco))
  return { ...d, comeco, prazo: p.prazo ?? ui.sugestao_novo_ciclo?.prazo ?? '', alvo: p.alvo ?? d.alvo, nome: p.nome || d.nome, dias: resto,
    feito: d.registro === 'valor_atual' ? e.atual : Object.values(resto).reduce((s, v) => s + v, 0), inicial: d.registro === 'valor_atual' ? e.atual : d.inicial,
    ciclos_anteriores: [...d.ciclos_anteriores, { nome: d.nome, tipo: d.tipo, comeco: d.comeco, fim: f, alvo: d.alvo, inicial: d.inicial, feito: e.atual,
      unidade: d.unidade, unidade_lado: d.unidade_lado, registro: d.registro, sentido: d.sentido, casas: d.casas, dias_total: e.n,
      selo_final: caber(textoCru(d, f)), batida: e.batida, fechado_em: Date.now() / 1000 }] }
}

export const dataCurta = (s: string) => (dataOk(s) ? `${s.slice(8, 10)}/${s.slice(5, 7)}/${s.slice(0, 4)}` : '')
