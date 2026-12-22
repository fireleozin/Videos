// As mudanças do projeto aplicadas na tela, na hora, enquanto o servidor não responde (e no modo de exemplo, onde ele não
// existe). É o porte de cortes_app/destaq/ops.py, que continua sendo a verdade: a resposta do servidor substitui o que saiu
// daqui. Mudou lá, muda aqui; as duas passam pelos mesmos casos (tests/dados/destaq/ops.json, em testes/destaq/tempo.mjs).
// Só o desfazer não está aqui: a tela pede ao servidor.
//
// O projeto que entra nunca é alterado e nada é clonado inteiro: o que não mudou continua sendo o MESMO objeto e a MESMA
// lista (os useMemo da tela contam com isso). Por isso, antes de escrever num objeto que já existia, sempre `mexer()`.
import type { Op, Projeto, QuemFez, RegraPausas } from '../../api/tiposDestaq.ts'
import { meioPar, rn } from './edl.ts'

export interface OpcoesAplicar {
  /** ids provisórios ("tmp-…") até a resposta chegar; sem isto, ids de verdade a partir de `prox` */
  provisorio?: boolean
  /** faz os ids provisórios saírem iguais quando a mesma mudança é refeita sobre outra base */
  semente?: string
  pedido?: number | null
}
export interface ResultadoAplicar {
  projeto: Projeto; recusadas: { i: number; motivo: string }[]; avisos: { i: number; texto: string }[]; alvos: string[]
}

type X = Record<string, any>
class Recusa extends Error {}
const recusar = (m: string): never => { throw new Recusa(m) }

const MIN_PEDACO = 0.1, MAX_ITENS = 400, MAX_LISTA = 400, PERTO = 0.002, MENOR_NARRACAO = 0.2, MAX_DADO = 15, MENOR_ENQUADRE = 0.5
interface DefEfeito { nome: string; dur: number; min: number; max: number; campos: string[] }
const EFEITOS: Record<string, DefEfeito> = {
  zoom: { nome: 'Zoom', dur: 1.7, min: 0.3, max: 4, campos: ['intensidade', 'fica', 'x_pct', 'y_pct'] },
  tremor: { nome: 'Tremor', dur: 0.6, min: 0.2, max: 3, campos: ['intensidade'] },
  congelar: { nome: 'Imagem parada', dur: 1, min: 0.3, max: 5, campos: ['zoom_lento', 'acrescenta'] },
  velocidade: { nome: 'Velocidade', dur: 3, min: 0.4, max: 7200, campos: ['velocidade', 'rampa'] },
  replay: { nome: 'Replay', dur: 2, min: 0.5, max: 6, campos: ['velocidade', 'vezes'] },
  transicao: { nome: 'Transição', dur: 0.5, min: 0.1, max: 0.5, campos: ['estilo', 'trecho'] },
  raiva: { nome: 'Raiva', dur: 1.5, min: 0.4, max: 4, campos: ['intensidade'] },
  continua: { nome: 'Continua...', dur: 3, min: 1.5, max: 8, campos: ['texto'] },
}
export const PADRAO_PAUSAS: RegraPausas = { jeito: 'manter', velocidade: 3, minimo_s: 0.7, excecoes: [] }
export const DUR_PADRAO: Record<string, number> = { texto: 2.5, midia: 2, ...Object.fromEntries(Object.entries(EFEITOS).map(([k, e]) => [k, e.dur])) }

// ------------------------------------------------------------------ tabela
interface Spec { t: string; min?: number; max?: number; valores?: string[]; linhas?: number; lista?: string; nulo?: boolean }
const numero = (min: number, max: number): Spec => ({ t: 'num', min, max })
const opcao = (...valores: string[]): Spec => ({ t: 'opcao', valores })
const txt = (max: number, linhas = 1): Spec => ({ t: 'texto', max, linhas })
const idDe = (lista: string, nulo = false): Spec => ({ t: 'id', lista, nulo })
const BOOL: Spec = { t: 'bool' }, SEG: Spec = { t: 'seg' }, VIDEO: Spec = { t: 'video' }, POS: Spec = { t: 'pos' }, REF: Spec = { t: 'ref' }, TMP: Spec = { t: 'tmp' }
const JEITO = opcao('manter', 'acelerar', 'cortar'), COPIA: Spec = { t: 'int', min: 0, max: 9999 }, NO_TRECHO = idDe('trechos'), ANTES_DE = idDe('trechos', true)
const TEMPO = { video: VIDEO, inicio: SEG, fim: SEG }
const LIGACAO = { ancora: { t: 'ancora' }, trecho: NO_TRECHO, copia: COPIA, grupo: { t: 'chave' }, motivo: txt(120), tmp: TMP }
const TEXTO = {
  texto: txt(160, 4), estilo: opcao('contorno', 'dinheiro', 'tarja'), pos: POS, tamanho: numero(40, 250), cor: { t: 'cor', nulo: true },
  animacao: opcao('pop', 'aparecer', 'nenhuma'), inteiro: BOOL,
}
const EFEITO: Record<string, Spec> = {
  intensidade: opcao('suave', 'leve', 'media', 'forte'), fica: BOOL, zoom_lento: BOOL, acrescenta: BOOL, velocidade: numero(0.25, 16), vezes: { t: 'int', min: 1, max: 4 }, rampa: BOOL,
  estilo: opcao('flash', 'preto', 'zoom', 'desfoque', 'glitch'), texto: txt(40, 2),
  x_pct: numero(0, 100), y_pct: numero(0, 100),        // zoom mirado: % do quadro do projeto
}
const MIDIA = {
  origem: opcao('meme', 'som', 'pronto', 'animacao', 'emoji', 'arquivo'), ref: REF, midia: opcao('video', 'imagem', 'som'), nome: txt(80), pos: POS,
  volume_db: numero(-60, 12), mudo: BOOL, comeco: SEG, borda: BOOL, inteiro: BOOL, params: { t: 'params' }, estado: opcao('pronto', 'esperando', 'erro'),
  papel: opcao('narracao'), linha: { t: 'seg', nulo: true }, dur: SEG, abaixar_original_db: numero(-60, 0),
}
const MUSICA = {
  faixa: REF, nome: txt(120), ...TEMPO, video_fim: VIDEO, comeco: SEG, volume: opcao('baixo', 'medio', 'alto'), ajuste: numero(-50, 100), inteiro: BOOL, ligado: BOOL,
}
const AREA = { x: numero(0, 1), y: numero(0, 1), w: numero(0, 1), h: numero(0, 1) }
const DOIS = ['video', 'inicio', 'fim']
const OPS: Record<string, [campos: Record<string, Spec>, exige: string[]]> = {
  'texto.inserir': [{ ...TEMPO, ...TEXTO, ...LIGACAO }, ['texto']],
  'texto.mudar': [{ id: idDe('itens'), ...TEMPO, ...TEXTO }, ['id']],
  'efeito.inserir': [{ tipo: opcao(...Object.keys(EFEITOS)), ...TEMPO, ...EFEITO, ...LIGACAO }, ['tipo']],
  'efeito.mudar': [{ id: idDe('itens'), ...TEMPO, ...EFEITO }, ['id']],
  'midia.inserir': [{ ...TEMPO, ...MIDIA, ...LIGACAO }, ['origem', 'ref', 'midia']],
  'midia.mudar': [{ id: idDe('itens'), ...TEMPO, ...MIDIA, dur: numero(0, 7200) }, ['id']],        // dur: só na narração
  'item.mover': [{ id: idDe('itens'), ...TEMPO, copia: COPIA, trecho: NO_TRECHO, linha: SEG }, ['id']],
  'item.ligar': [{ id: idDe('itens|musicas|riscos'), ligado: BOOL }, ['id', 'ligado']],
  'item.apagar': [{ id: idDe('itens') }, ['id']],
  'item.copiar': [{ id: idDe('itens'), video: VIDEO, inicio: SEG, copia: COPIA, trecho: NO_TRECHO, tmp: TMP }, ['id', 'video', 'inicio']],
  'video.inserir': [{ video: VIDEO, antes_de: ANTES_DE }, ['video']],        // só o servidor (e o exemplo) manda
  'trecho.cortar': [{ ...TEMPO, trecho: NO_TRECHO, copia: COPIA }, DOIS],
  'trecho.devolver': [{ ...TEMPO, copia: COPIA }, DOIS],
  'trecho.dividir': [{ trecho: NO_TRECHO, em: SEG, tmp: TMP }, ['trecho', 'em']],
  'trecho.aparar': [{ trecho: NO_TRECHO, inicio: SEG, fim: SEG }, ['trecho']],
  'trecho.mover': [{ trecho: NO_TRECHO, antes_de: ANTES_DE }, ['trecho']],
  'trecho.copiar': [{ trecho: NO_TRECHO, ...TEMPO, antes_de: ANTES_DE, tmp: TMP }, []],
  'fala.riscar': [{ ...TEMPO, texto: txt(600) }, DOIS],
  'fala.devolver': [{ id: idDe('riscos'), ...TEMPO }, []],
  'pausas.definir': [{ jeito: JEITO, velocidade: numero(1.5, 8), minimo_s: numero(0.4, 10) }, ['jeito']],
  'pausa.mudar': [{ ...TEMPO, jeito: JEITO }, [...DOIS, 'jeito']],
  'volume.definir': [{ ...TEMPO, ganho_db: numero(-60, 12) }, [...DOIS, 'ganho_db']],
  'musica.inserir': [{ ...MUSICA, tmp: TMP }, ['faixa']],
  'musica.mudar': [{ id: idDe('musicas'), ...MUSICA }, ['id']],
  'musica.apagar': [{ id: idDe('musicas') }, ['id']],
  'legenda.trocar': [{ ...TEMPO, de: txt(60), para: txt(60), todas: BOOL }, ['para']],
  'legenda.esconder': [{ ...TEMPO, ligado: BOOL }, DOIS],
  'regra.definir': [{ chave: { t: 'regra' }, valor: { t: 'valor_regra', nulo: true }, frase: txt(200), nos_cortes: BOOL }, ['chave', 'valor']],
  'regra.apagar': [{ chave: { t: 'regra' } }, ['chave']],
  'desfoque.inserir': [{ ...TEMPO, ...AREA, tmp: TMP, s: SEG, segue: BOOL, motivo: opcao('rosto', 'placa', 'tela', 'documento', 'outro') }, ['video', 'x', 'y', 'w', 'h']],
  'desfoque.mudar': [{ id: idDe('desfoques'), inicio: SEG, fim: SEG, ...AREA, s: SEG, segue: BOOL, motivo: opcao('rosto', 'placa', 'tela', 'documento', 'outro') }, ['id']],
  'desfoque.apagar': [{ id: idDe('desfoques') }, ['id']],
  'placa.ignorar': [{ ...TEMPO, ...AREA }, [...DOIS, 'x', 'y', 'w', 'h']],
  'placa.voltar': [{ id: idDe('placas_ignoradas') }, ['id']],
  'dado.ignorar': [{ ...TEMPO }, DOIS],
  'dado.voltar': [{ id: idDe('dados_ignorados') }, ['id']],
  'enquadramento.definir': [{ ...TEMPO, modo: opcao('auto', 'rosto', 'duplo', 'cinema', 'livre'), x_pct: numero(0, 100), y_pct: numero(0, 100), escala: numero(1, 4) }, ['video', 'modo']],
  'formato.definir': [{ formato: opcao('vertical', 'horizontal') }, ['formato']],
  'projeto.renomear': [{ nome: txt(80) }, ['nome']],
}
const REGRAS: Record<string, Spec> = {
  'legenda.ligada': BOOL, 'legenda.tamanho': numero(40, 200), 'legenda.altura': numero(5, 95), 'legenda.cor': { t: 'cor' }, 'legenda.cor_destaque': { t: 'cor' },
  'legenda.estilo': opcao('padrao', 'caixa', 'karaoke', 'pulo', 'enfase', 'explosao', 'uma_palavra', 'minimalista', 'revelar', 'marca_texto', 'empilhado', 'neon', 'editorial', 'conversa', 'branca'), 'legenda.caixa_alta': BOOL, 'legenda.fundo': BOOL, 'legenda.palavras_por_vez': { t: 'int', min: 1, max: 6 },
  'legenda.dinheiro': { t: 'dinheiro' }, 'legenda.hora': opcao('algarismo', 'extenso'), 'legenda.numeros': opcao('algarismo', 'extenso'),
}
const FALTOU: Record<string, string> = {
  texto: 'Faltou o texto.', video: 'Faltou dizer em que vídeo.', inicio: 'Faltou dizer em que momento.', fim: 'Faltou dizer até onde.', id: 'Faltou dizer qual item.',
  trecho: 'Faltou dizer qual pedaço.', nome: 'Escreva um nome.', faixa: 'Faltou escolher a música.', para: 'Escreva como deve ficar.', valor: 'Faltou dizer como deve ficar.',
}
/** operações que aceitam `tmp` e a letra do id que nasce */
const CRIAM: Record<string, string> = {
  'texto.inserir': 'i', 'efeito.inserir': 'i', 'midia.inserir': 'i', 'item.copiar': 'i', 'trecho.dividir': 't', 'trecho.copiar': 't', 'musica.inserir': 'm', 'desfoque.inserir': 'd',
}
/** Dá o id provisório às mudanças que criam alguma coisa: a tela mostra com ele e o servidor o aceita no lugar do id. */
export function comTmp(ops: Op[], semente: string): Op[] {
  return ops.map((op, k) => (CRIAM[op.op] && typeof op.tmp !== 'string' ? { ...op, tmp: `tmp-${CRIAM[op.op]}${k + 1}-${semente}` } : op))
}

// ------------------------------------------------------------------ campos
const r3 = (v: number) => rn(v, 3)
const num = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)
const tem = (o: object, k: string) => Object.prototype.hasOwnProperty.call(o, k)
const nada = (v: unknown): v is null | undefined => v === null || v === undefined
const objeto = (v: unknown): v is X => typeof v === 'object' && v !== null && !Array.isArray(v)
const prender = (v: number, lo: number, hi: number) => Math.min(Math.max(v, lo), hi)
const letras = (s: string, n: number) => [...s].slice(0, n).join('')

function limparTexto(v: unknown, linhas = 4): string {
  let s = String(v).normalize('NFC').replace(/\r\n?/g, '\n')
  s = s.replace(/\\[Nn]/g, '\n').replace(/\\/g, '/').replace(/\{/g, '(').replace(/\}/g, ')').replace(/\t/g, ' ')
  s = s.replace(/[\p{Cc}\p{Cf}\p{Cs}\p{Co}\p{Cn}]/gu, (c) => (c === '\n' || c === '\u200d' ? c : ''))
  let partes = s.split('\n').map((p) => p.replace(/\s+/g, ' ').trim()).filter(Boolean)
  if (partes.length > linhas) partes = [...partes.slice(0, linhas - 1), partes.slice(linhas - 1).join(' ')]
  return partes.join('\n')
}
function campoPos(v: unknown): X {
  const p = typeof v === 'string' ? { modo: v } as X : v
  if (!objeto(p)) return recusar('Não entendi a posição.')
  const x = num(p.x_pct), y = num(p.y_pct), larg = num(p.larg_pct)
  const modo = p.modo || (x !== null && y !== null ? 'livre' : 'auto')
  if (!['alta', 'media', 'baixa', 'livre', 'auto'].includes(modo)) recusar('Não conheço essa posição.')
  const out: X = { modo }
  if (modo === 'livre' && (x === null || y === null)) recusar('Faltou dizer o lugar na tela.')
  if (x !== null && y !== null && (modo === 'livre' || modo === 'auto')) Object.assign(out, { x_pct: rn(prender(x, 0, 100), 2), y_pct: rn(prender(y, 0, 100), 2) })
  if (larg !== null) out.larg_pct = rn(prender(larg, 3, 200), 2)
  return out
}
function campoAncora(v: unknown): X {
  if (!objeto(v) || !['fala', 'tempo', 'agulha', 'inicio', 'fim', 'item', 'selecao', 'origem'].includes(v.em)) return recusar('Não entendi em que momento.')
  const out: X = { em: v.em }
  if (v.em === 'fala') {
    out.texto = letras(limparTexto(v.texto || '', 1), 120)
    if (!out.texto) recusar('Faltou dizer qual fala.')
    out.ocorrencia = v.ocorrencia === 'todas' ? 'todas' : Math.max(1, Math.trunc(num(v.ocorrencia) || 1))
  }
  for (const k of ['t', 's']) { const n = num(v[k]); if (n !== null) out[k] = r3(Math.max(0, n)) }
  for (const k of ['id', 'video', 'borda']) if (typeof v[k] === 'string' && /^[\p{L}\p{N}_-]{1,40}$/u.test(v[k])) out[k] = v[k]
  return out
}
function campoDinheiro(v: unknown, n: Obra): X {
  const out: X = {}
  if (objeto(v)) {
    if (!nada(v.cor)) out.cor = campo({ t: 'cor' }, v.cor, n)
    if (!nada(v.prefixo)) out.prefixo = campo(BOOL, v.prefixo, n)
  }
  return Object.keys(out).length ? out : recusar('Não entendi como o dinheiro deve aparecer.')
}
/** Valor conferido e arrumado de um campo, ou Recusa. */
function campo(s: Spec, v: unknown, n: Obra, nome = ''): unknown {
  if (nada(v)) return null
  switch (s.t) {
    case 'video': return typeof v === 'string' && acha(n.p.videos, v) ? v : recusar('Esse vídeo não está no projeto.')
    case 'seg': case 'num': case 'int': {
      const f = num(v)
      if (f === null) return recusar(s.t === 'seg' ? 'Não entendi o tempo.' : 'Faltou um número nesse pedido.')
      const x = prender(f, s.min ?? (s.t === 'seg' ? 0 : -Infinity), s.max ?? Infinity)
      return s.t === 'int' ? meioPar(x) : rn(x, nome === 'x' || nome === 'y' || nome === 'w' || nome === 'h' ? 4 : 3)
    }
    case 'bool': return typeof v === 'boolean' ? v : recusar('Não entendi se é para ligar ou desligar.')
    case 'cor': {
      const h = typeof v === 'string' ? /^#?([0-9a-f]{6}|[0-9a-f]{3})$/i.exec(v.trim())?.[1] : null
      if (!h) return recusar('Não conheço essa cor.')
      return `#${h.length === 6 ? h : [...h].map((c) => c + c).join('')}`.toUpperCase()
    }
    case 'texto': {
      if (typeof v !== 'string' && typeof v !== 'number') return recusar('Não entendi o texto.')
      const t = limparTexto(v, s.linhas)
      return [...t].length > s.max! ? recusar(`Esse texto passou do limite de ${s.max} letras.`) : t
    }
    case 'opcao': return s.valores!.includes(v as string) ? v : recusar(`Não conheço essa opção: ${letras(limparTexto(v, 1), 30)}.`)
    case 'pos': return campoPos(v)
    case 'ancora': return campoAncora(v)
    case 'id': {
      const id = typeof v === 'string' ? n.tmps[v] ?? v : ''
      if (id && onde(n, id, s.lista!)) return id
      return recusar(s.lista === 'trechos' ? 'Esse pedaço não está mais no vídeo.' : s.lista === 'itens' ? 'Esse item já foi apagado.' : 'Isso já foi apagado.')
    }
    case 'tmp': return typeof v === 'string' && /^tmp-[\p{L}\p{N}_-]{1,40}$/u.test(v) ? v : recusar('Pedido estragado.')
    case 'chave': return typeof v === 'string' && /^[\p{L}\p{N}_.-]{1,60}$/u.test(v) ? v : recusar('Não conheço essa opção.')
    case 'ref':
      return typeof v === 'string' && v && [...v].length <= 200 && v === v.trim() && !v.startsWith('/') && !v.split('/').some((x) => x === '' || x === '.' || x === '..') && !/[\\:*?"<>|\x00-\x1f]/.test(v)
        ? v : recusar('Não achei esse arquivo.')
    case 'params': {
      if (!objeto(v)) return recusar('Pedido estragado.')
      const out: X = {}
      for (const [k, x] of Object.entries(v).slice(0, 12)) {
        if (!/^[\p{L}\p{N}_]{1,30}$/u.test(k)) continue
        if (typeof x === 'boolean' || x === null) out[k] = x
        else if (num(x) !== null) out[k] = rn(x, 4)
        else if (typeof x === 'string') out[k] = letras(limparTexto(x, 1), 80)
      }
      return out
    }
    case 'regra': return typeof v === 'string' && tem(REGRAS, v) ? v : recusar('Essa regra não existe no app.')
    case 'dinheiro': return campoDinheiro(v, n)
    default: return v                      // valor_regra: conferido em regra.definir, que sabe a chave
  }
}

// ------------------------------------------------------------------ o projeto sendo mexido
interface Obra {
  /** cópia rasa do projeto: listas próprias, objetos ainda compartilhados com o de antes */
  p: X
  /** objetos que já são desta obra: pode escrever neles */
  meus: WeakSet<object>
  /** id provisório → id */
  tmps: Record<string, string>
  novoId: (letra: string, tmp?: string) => string
  por: QuemFez; pedido: number | null
}
const LISTAS: [nome: string, letra: string][] = [
  ['itens', 'i'], ['riscos', 'r'], ['volumes', 'v'], ['musicas', 'm'], ['desfoques', 'd'], ['placas_ignoradas', 'p'], ['dados_ignorados', 'b'], ['regras', 'g'],
  ['legenda.trocas', 'c'], ['legenda.esconder', 's'], ['pausas.excecoes', 'e'],
]
const COM_TRECHOS: [string, string][] = [['trechos', 't'], ...LISTAS]
function lista(p: X, nome: string): X[] {
  let x: X | undefined = p
  for (const k of nome.split('.')) x = x?.[k]
  return (x as X[] | undefined) ?? []
}
/** Os pedaços de enquadramento de um vídeo também são uma lista com id (letra "q"). */
const partesDe = (video: string) => `enquadramento.${video}.partes`
const partesDosVideos = (...ps: X[]) => [...new Set(ps.flatMap((p) => Object.keys(p.enquadramento ?? {})))].map(partesDe)
const acha = (l: X[], id: unknown): X | undefined => l.find((o) => o.id === id)
function onde(n: Obra, id: string, listas: string): X | undefined {
  for (const nome of listas.split('|')) { const o = acha(lista(n.p, nome), id); if (o) return o }
}
/** O objeto pronto para escrever: na primeira vez, uma cópia rasa toma o lugar dele na lista. */
function mexer(n: Obra, l: X[], o: X): X {
  if (n.meus.has(o)) return o
  const c = { ...o }
  l[l.indexOf(o)] = c
  n.meus.add(c)
  return c
}
function criar(n: Obra, l: X[], o: X, k = l.length): X {
  l.splice(k, 0, o)
  n.meus.add(o)
  return o
}
const tira = (l: X[], o: X) => { l.splice(l.indexOf(o), 1) }
const pega = (x: X, ...ks: string[]): X => Object.fromEntries(ks.map((k) => [k, x[k]]))
const semCampos = (x: X, ...ks: string[]): X => Object.fromEntries(Object.entries(x).filter(([k]) => !ks.includes(k)))
const padroes = (x: X, d: X) => { for (const k in d) if (!(k in x)) x[k] = d[k] }

const nCopia = (o: X): number => o.copia || 0
const familia = (T: X[], vid: string, copia: number) => T.filter((t) => t.video === vid && nCopia(t) === copia)
const copiasDe = (T: X[], vid: string) => [...new Set(T.filter((t) => t.video === vid).map(nCopia))].sort((a, b) => a - b)
const comum = (x: X, t: X) => Math.min(x.fim, t.fim) - Math.max(x.inicio, t.inicio)
const durDe = (n: Obra, vid: string): number => num(acha(n.p.videos, vid)?.dur) ?? 0
function relogio(v: number): string {
  const s = Math.max(0, meioPar(v)), dd = (x: number) => String(x).padStart(2, '0')
  return s >= 3600 ? `${Math.floor(s / 3600)}:${dd(Math.floor((s % 3600) / 60))}:${dd(s % 60)}` : `${Math.floor(s / 60)}:${dd(s % 60)}`
}
function trechoDoItem(T: X[], it: X): X | null {
  let melhor: X | null = null, tam = 0
  for (const t of T) {
    if (t.video !== it.video || nCopia(t) !== nCopia(it)) continue
    if (t.inicio - PERTO <= it.inicio && it.inicio < t.fim - PERTO) return t
    const x = comum(it, t)
    if (x > Math.max(tam, PERTO)) { melhor = t; tam = x }
  }
  return melhor
}
/** Preenche o `trecho` dos itens nos vídeos com pedaço repetido, para o item não aparecer duas vezes. */
function apontar(n: Obra) {
  const T: X[] = n.p.trechos, itens: X[] = n.p.itens
  const repetidos = new Set(T.filter(nCopia).map((t) => t.video))
  for (const it of [...itens]) {
    if (it.tipo === 'transicao') continue
    if (!it.inteiro && (repetidos.has(it.video) || nCopia(it))) {
      const id = trechoDoItem(T, it)?.id ?? '-'
      if (it.trecho !== id) mexer(n, itens, it).trecho = id
    } else if ('trecho' in it) delete mexer(n, itens, it).trecho
  }
}
function somaUniao(faixas: [number, number][]): number {
  let total = 0, fim = -Infinity
  for (const [a0, b] of [...faixas].sort((x, y) => x[0] - y[0] || x[1] - y[1])) {
    const a = Math.max(a0, fim)
    if (b > a) { total = total + b - a; fim = b }
  }
  return total
}

// ------------------------------------------------------------------ conferência
/** A cópia do pedaço indicado (manda mais), o número que veio, ou o original (0). */
function alvoCopia(x: X, n: Obra): number {
  const c: number = x.copia || 0
  delete x.copia
  if (x.trecho && x.tipo !== 'transicao') {
    const t = acha(n.p.trechos, x.trecho)
    delete x.trecho
    if (t) return nCopia(t)
  }
  return c
}
/** Início e fim: duração padrão quando falta o fim, limites do efeito e do vídeo. Passou do máximo: fica nele e avisa. */
function faixa(x: X, n: Obra, lo: number, hi: number, padrao: number, nome = '') {
  const d = durDe(n, x.video)
  if (d && x.inicio > d + 0.5) recusar(`Esse vídeo só vai até ${relogio(d)}.`)
  if (d) x.inicio = r3(Math.min(x.inicio, Math.max(0, d - lo)))
  let fim = nada(x.fim) || x.fim <= x.inicio ? x.inicio + padrao : x.fim
  if (nome && fim - x.inicio > hi + 0.01) x._aviso = `${nome} vai até ${String(hi).replace('.', ',')} segundos.`
  fim = x.inicio + Math.min(Math.max(fim - x.inicio, lo), hi)
  x.fim = r3(d ? Math.min(fim, d) : fim)
}
/** A cópia certa daquele momento (se só a cópia tem, é nela). */
function noVideo(x: X, n: Obra, copia: number): number {
  const T: X[] = n.p.trechos
  for (const c of [copia, ...copiasDe(T, x.video).filter((k) => k !== copia)]) if (familia(T, x.video, c).some((t) => comum(x, t) > PERTO)) return c
  return recusar('Esse momento foi cortado do vídeo.')
}
/** "O vídeo todo": guarda o primeiro pedaço como lugar. */
function ehInteiro(x: X, n: Obra): boolean {
  if (!x.inteiro) { delete x.inteiro; return false }
  const t = n.p.trechos[0] ?? recusar('O projeto está sem vídeo.')
  Object.assign(x, pega(t, 'video', 'inicio', 'fim'))
  return true
}
function tempoDeItem(x: X, n: Obra, lo: number, hi: number, padrao: number, nome = '') {
  let c = alvoCopia(x, n)
  if (ehInteiro(x, n)) return
  if (nada(x.video) || nada(x.inicio)) recusar('Faltou dizer em que momento.')
  faixa(x, n, lo, hi, padrao, nome)
  c = noVideo(x, n, c)
  if (c) x.copia = c
}
const cabeItem = (n: Obra) => { if (n.p.itens.length >= MAX_ITENS) recusar(`Este projeto já tem ${MAX_ITENS} itens. Apague algum antes de pôr outro.`) }
const cabe = (n: Obra, nome: string) => { if (lista(n.p, nome).length >= MAX_LISTA) recusar('Este projeto já tem mudanças demais desse tipo. Desfaça alguma antes.') }

function limitesDoItem(it: X): [number, number, string] {
  if (it.faixa !== 'efeito') return [it.faixa === 'texto' ? 0.3 : 0.1, 7200, '']
  const e = EFEITOS[it.tipo]
  return [e.min, it.tipo === 'zoom' ? 7200 : e.max, e.nome]
}
/** Zoom esticado além do máximo passa a segurar. */
function zoomLongo(x: X, it: X) {
  if (it.tipo === 'zoom' && !('fica' in x ? x.fica : it.fica) && x.fim - x.inicio > EFEITOS.zoom.max + 0.01) x.fica = true
}
function naoInteiro(it: X, x: X) {
  if (it.inteiro && x.inteiro !== false) recusar('Isso aparece no vídeo inteiro. Desligue “vídeo inteiro” para escolher o momento.')
}
function mudarTempo(x: X, n: Obra, it: X) {
  if (it.inteiro && x.inteiro === false) {             // deixou de ser do vídeo inteiro
    padroes(x, { inicio: it.inicio })
    padroes(x, { fim: x.inicio + (it.faixa === 'texto' ? 2.5 : 2) })
  }
  if (!DOIS.some((k) => k in x)) return
  naoInteiro(it, x)
  const y: X = { video: x.video ?? it.video, inicio: x.inicio ?? it.inicio, fim: x.fim ?? it.fim }
  if ('inicio' in x && !('fim' in x)) y.fim = y.inicio + (it.fim - it.inicio)
  if (y.fim <= y.inicio) recusar('O fim ficou antes do começo.')
  const [lo, hi, nome] = limitesDoItem(it)
  faixa(y, n, lo, hi, it.fim - it.inicio, nome)
  const c = noVideo(y, n, nCopia(it))
  if (c !== nCopia(it)) y.copia = c
  Object.assign(x, y)
  zoomLongo(x, it)
}
function itemDoTipo(x: X, n: Obra, f: string, nome: string): X {
  const it = acha(n.p.itens, x.id)!
  if (it.faixa !== f) recusar(`Esse item não é ${nome}.`)
  if (Object.keys(x).length <= 2) recusar('Faltou dizer o que mudar.')
  return it
}
/** Pedaço que começa na emenda mais próxima daquele momento. */
function emenda(T: X[], vid: string, s: number): X | null {
  let melhor: X | null = null, dist = 1.5
  for (let k = 0; k + 1 < T.length; k++) {
    const a = T[k], b = T[k + 1]
    for (const [v, x] of [[a.video, a.fim], [b.video, b.inicio]]) if (v === vid && Math.abs(x - s) <= dist) { melhor = b; dist = Math.abs(x - s) }
  }
  return melhor
}
/** Pedaços que o corte pega: o indicado; senão os do original; senão os da primeira cópia que tiver aquilo. */
function alvosDoCorte(x: X, T: X[]): X[] {
  const so = (ts: X[]) => ts.filter((t) => comum(x, t) > PERTO)
  if (x.trecho) return so([acha(T, x.trecho)!])
  if (x.copia) return so(familia(T, x.video, x.copia))
  for (const c of copiasDe(T, x.video)) { const l = so(familia(T, x.video, c)); if (l.length) return l }
  return []
}
function conferirFaixa(x: X, n: Obra) {
  if (x.fim - x.inicio <= PERTO) recusar('O fim ficou antes do começo.')
  const d = durDe(n, x.video)
  if (!d) return
  if (x.inicio >= d) recusar(`Esse vídeo só vai até ${relogio(d)}.`)
  x.fim = r3(Math.min(x.fim, d))
}
const intervaloEm = (nome: string) => (x: X, n: Obra) => { cabe(n, nome); conferirFaixa(x, n) }
const mudarItem = (f: string, nome: string) => (x: X, n: Obra) => {
  const it = itemDoTipo(x, n, f, nome)
  if (f === 'texto' && 'texto' in x && !x.texto) recusar('Faltou o texto.')
  if (!nada(it.linha)) {                    // narração: `linha`, `comeco` e `dur` (aparar); não tem lugar numa cena
    for (const k of [...DOIS, 'inteiro']) delete x[k]
    if (nada(x.linha)) delete x.linha
    if ('dur' in x) { x.dur = r3(Math.max(0.2, x.dur)); x.fim = r3(it.inicio + x.dur) }
    if (Object.keys(x).length <= 2) recusar('Faltou dizer o que mudar.')
    return
  }
  delete x.linha
  delete x.dur
  if (x.inteiro) ehInteiro(x, n)
  else mudarTempo(x, n, it)
}
function conferirMusica(x: X, n: Obra) {
  if (x.op === 'musica.mudar' && Object.keys(x).length <= 2) recusar('Faltou dizer o que mudar.')
  if (x.op === 'musica.inserir') {
    cabe(n, 'musicas')
    padroes(x, { nome: '', comeco: 0, volume: 'medio', ajuste: 0 })
    if (nada(x.video) || nada(x.inicio)) x.inteiro = true
  }
  const LUGAR = [...DOIS, 'video_fim']
  if (x.inteiro) { for (const k of LUGAR) delete x[k]; return }
  const velho = acha(n.p.musicas, x.id)
  if (x.inteiro === false && !('video' in x) && !('inicio' in x)) {
    if (!velho || velho.inteiro) recusar('Faltou dizer onde a música começa.')
    delete x.inteiro
    if (Object.keys(x).length <= 2) recusar('Essa música já não toca no vídeo inteiro.')
  }
  if (!LUGAR.some((k) => k in x)) return
  const y: X = Object.fromEntries(LUGAR.map((k) => [k, x[k] ?? velho?.[k] ?? null]))
  // mudou de lugar: a duração fica
  if ('inicio' in x && !('fim' in x) && !('video_fim' in x) && velho && !nada(velho.fim) && !velho.video_fim) y.fim = x.inicio + velho.fim - velho.inicio
  if (y.video === null || y.inicio === null) recusar('Faltou dizer onde a música começa.')
  y.video_fim = y.video_fim || y.video
  const d0 = durDe(n, y.video), d1 = durDe(n, y.video_fim)
  if (d0 && y.inicio >= d0) recusar(`Esse vídeo só vai até ${relogio(d0)}.`)
  y.fim = y.fim === null ? d1 : Math.min(y.fim, d1 || y.fim)
  if (y.video === y.video_fim) {
    if (y.fim - y.inicio < 0.5) recusar('O fim da música ficou antes do começo.')
    delete y.video_fim
    delete x.video_fim
    if (velho?.video_fim) y.video_fim = null           // terminava em outro vídeo: agora termina neste
  }
  Object.assign(x, y, { inteiro: false })
}
function conferirArea(x: X, n: Obra) {
  cabe(n, x.op === 'desfoque.inserir' ? 'desfoques' : 'placas_ignoradas')
  x.w = rn(Math.min(x.w, 1 - x.x), 4)
  x.h = rn(Math.min(x.h, 1 - x.y), 4)
  if (x.w <= 0.004 || x.h <= 0.004) recusar('A área ficou pequena demais.')
  if (x.op === 'desfoque.inserir') conferirSegue(x, n)
  if (nada(x.inicio)) x.inicio = 0
  if (nada(x.fim)) x.fim = r3(durDe(n, x.video))
  conferirFaixa(x, n)
  if (x.op === 'desfoque.inserir') padroes(x, { motivo: 'outro' })
}
/** Borrão que anda com o alvo: começa parado em volta do instante marcado, e o app estica para os dois lados. */
function conferirSegue(x: X, n: Obra) {
  if (!x.segue) { delete x.segue; delete x.s; return }
  const d = durDe(n, x.video)
  if (nada(x.s)) x.s = x.inicio || 0
  if (d && x.s >= d) recusar(`Esse vídeo só vai até ${relogio(d)}.`)
  padroes(x, { inicio: x.s })
  if (nada(x.fim)) x.fim = r3(Math.min(x.s + 3, d || x.s + 3))
}
const LADOS = ['x', 'y', 'w', 'h']
function conferirDesfoqueMudar(x: X, n: Obra) {
  if (Object.keys(x).length <= 2) recusar('Faltou dizer o que mudar.')
  const d = acha(n.p.desfoques, x.id)!, y: X = { ...d, ...x }
  if ('s' in x && x.segue !== false) y.segue = x.segue = true        // marcou o alvo de novo
  if (LADOS.some((k) => k in x)) {
    y.w = rn(Math.min(y.w, 1 - y.x), 4)
    y.h = rn(Math.min(y.h, 1 - y.y), 4)
    if (y.w <= 0.004 || y.h <= 0.004) recusar('A área ficou pequena demais.')
    Object.assign(x, pega(y, ...LADOS))
  }
  if ('inicio' in x || 'fim' in x) {
    conferirFaixa(y, n)
    Object.assign(x, { inicio: y.inicio, fim: y.fim })
  }
  if (!y.segue) return
  const total = durDe(n, d.video)
  if (nada(y.s)) x.s = y.s = y.inicio
  if (total && y.s >= total) recusar(`Esse vídeo só vai até ${relogio(total)}.`)
}

const CONFERIR: Record<string, (x: X, n: Obra) => void> = {
  'texto.inserir'(x, n) {
    cabeItem(n)
    tempoDeItem(x, n, 0.3, 7200, 2.5)
    padroes(x, { estilo: 'contorno', pos: { modo: 'alta' }, tamanho: 100, cor: null, animacao: 'pop' })
  },
  'texto.mudar': mudarItem('texto', 'um texto'),
  'midia.mudar': mudarItem('midia', 'um meme, som ou imagem'),
  'efeito.inserir'(x, n) {
    cabeItem(n)
    const tipo: string = x.tipo, e = EFEITOS[tipo], T: X[] = n.p.trechos
    for (const k of Object.keys(x)) if (k in EFEITO && !e.campos.includes(k)) delete x[k]
    if (tipo === 'transicao') {
      padroes(x, { estilo: 'flash' })
      delete x.copia
      if (x.trecho) { if (T[0].id === x.trecho) recusar('A transição fica entre dois pedaços, e esse é o primeiro.'); return }
      if (nada(x.video) || nada(x.inicio)) recusar('Faltou dizer entre quais pedaços.')
      const t = emenda(T, x.video, x.inicio)
      if (t) x.trecho = t.id
      else x.dividir = (T.find((q) => q.video === x.video && q.inicio + 0.3 <= x.inicio && x.inicio <= q.fim - 0.3) ?? recusar('Não achei uma emenda perto daí.')).id
      return
    }
    if ('x_pct' in x || 'y_pct' in x) padroes(x, { x_pct: 50, y_pct: 40 })        // sem mira, cresce em volta de 50, 40
    if (tipo === 'velocidade' || tipo === 'replay') {
      padroes(x, { velocidade: tipo === 'velocidade' ? 0.5 : 0.7 })
      if (tipo === 'replay') x.velocidade = prender(x.velocidade, 0.5, 1)
      else if (Math.abs(x.velocidade - 1) < 0.03) recusar('Essa já é a velocidade normal.')
    }
    if (e.campos.includes('intensidade')) {
      padroes(x, { intensidade: 'media' })
      if (tipo !== 'zoom' && x.intensidade === 'suave') x.intensidade = 'leve'
    }
    if (tipo === 'zoom' && x.fica && nada(x.fim) && x.video && !nada(x.inicio)) {       // "dá zoom e fica": até o fim do pedaço
      const t = T.find((q) => q.video === x.video && q.inicio <= x.inicio && x.inicio < q.fim)
      if (t) x.fim = t.fim
    }
    const [lo, hi, nome] = limitesDoItem({ faixa: 'efeito', tipo })
    tempoDeItem(x, n, lo, hi, e.dur, nome)
    zoomLongo(x, x)
  },
  'efeito.mudar'(x, n) {
    const it = itemDoTipo(x, n, 'efeito', 'um efeito'), e = EFEITOS[it.tipo]
    for (const k of Object.keys(x)) if (k in EFEITO && !e.campos.includes(k)) delete x[k]
    if (it.tipo === 'transicao') for (const k of DOIS) delete x[k]
    if (Object.keys(x).length <= 2) recusar(`Isso não muda em ${e.nome.toLowerCase()}.`)
    if (it.tipo === 'velocidade' && Math.abs((x.velocidade ?? 0) - 1) < 0.03) recusar('Essa já é a velocidade normal. Para tirar o efeito, apague o item.')
    if (it.tipo === 'replay' && 'velocidade' in x) x.velocidade = prender(x.velocidade, 0.5, 1)
    mudarTempo(x, n, it)
    const inicio = x.inicio ?? it.inicio
    if (it.tipo === 'zoom' && x.fica === false && (x.fim ?? it.fim) - inicio > e.max) Object.assign(x, { inicio, fim: r3(inicio + e.max) })
  },
  'midia.inserir'(x, n) {
    cabeItem(n)
    if (!nada(x.linha)) {                   // narração: presa à posição no vídeo montado
      if (x.midia !== 'som') recusar('Só som pode ficar solto da cena.')
      x.dur = r3(Math.max(MENOR_NARRACAO, (x.fim || 0) - (x.inicio || 0)))
      const t = n.p.trechos[0] ?? recusar('O projeto está sem vídeo.')
      Object.assign(x, { video: t.video, inicio: t.inicio, fim: r3(t.inicio + x.dur) })
      delete x.trecho
      delete x.copia
    } else {
      delete x.linha
      delete x.dur
      tempoDeItem(x, n, 0.1, 7200, 2)
    }
    padroes(x, { nome: '', comeco: 0, volume_db: 0, mudo: false, estado: 'pronto' })
    if (x.midia === 'som') delete x.pos
    else padroes(x, { pos: { modo: 'auto' } })
  },
  'item.mover'(x, n) {
    const it = acha(n.p.itens, x.id)!
    if (it.tipo === 'transicao') recusar('A transição fica na emenda. Apague esta e ponha na outra.')
    if (!nada(it.linha)) {
      if (nada(x.linha)) recusar('Faltou dizer para onde.')
      for (const k of [...DOIS, 'copia', 'trecho']) delete x[k]
      return
    }
    delete x.linha
    naoInteiro(it, x)
    const c = 'copia' in x || 'trecho' in x ? alvoCopia(x, n) : nCopia(it)
    if (nada(x.inicio) && nada(x.fim)) recusar('Faltou dizer para onde.')
    padroes(x, { video: it.video, inicio: it.inicio })
    if (nada(x.fim)) x.fim = x.inicio + (it.fim - it.inicio)
    if (x.fim <= x.inicio) recusar('O fim ficou antes do começo.')
    const [lo, hi, nome] = limitesDoItem(it)
    faixa(x, n, lo, hi, it.fim - it.inicio, nome)
    zoomLongo(x, it)
    x.copia = noVideo(x, n, c)
  },
  'item.copiar'(x, n) {
    cabeItem(n)
    const it = acha(n.p.itens, x.id)!
    if (it.tipo === 'transicao' || !nada(it.linha)) recusar('Esse item não dá para copiar assim.')
    naoInteiro(it, x)
    const c = alvoCopia(x, n), [lo, hi] = limitesDoItem(it)
    x.fim = x.inicio + (it.fim - it.inicio)
    faixa(x, n, lo, hi, it.fim - it.inicio)
    x.copia = noVideo(x, n, c)
  },
  'trecho.cortar'(x, n) {
    conferirFaixa(x, n)
    const T: X[] = n.p.trechos
    if (x.trecho && acha(T, x.trecho)!.video !== x.video) recusar('Esse pedaço é de outro vídeo.')
    const alvos = alvosDoCorte(x, T)
    if (!alvos.length) recusar('Essa parte já está fora do vídeo.')
    if (T.reduce((s, t) => s + (t.fim - t.inicio), 0) - alvos.reduce((s, t) => s + comum(x, t), 0) < MIN_PEDACO) recusar('Isso apagaria o vídeo inteiro.')
  },
  'trecho.devolver'(x, n) {
    conferirFaixa(x, n)
    if (!faltas(n.p.trechos, x.video, x.copia || 0, x.inicio, x.fim).length) recusar('Essa parte já está no vídeo.')
  },
  'video.inserir'(x, n) {
    if (durDe(n, x.video) < MIN_PEDACO) recusar('Esse vídeo ainda não está pronto para entrar.')
    if (familia(n.p.trechos, x.video, 0).length) recusar('Esse vídeo já está na linha do tempo.')
    padroes(x, { antes_de: null })
  },
  'trecho.dividir'(x, n) {
    const t = acha(n.p.trechos, x.trecho)!
    if (!(t.inicio + MIN_PEDACO <= x.em && x.em <= t.fim - MIN_PEDACO)) recusar('Muito perto da beirada para dividir aqui.')
  },
  'trecho.aparar'(x, n) {
    const t = acha(n.p.trechos, x.trecho)!
    if (!('inicio' in x) && !('fim' in x)) recusar('Faltou dizer até onde.')
    // estica só até o pedaço vizinho da mesma gravação: a mesma cena não toca duas vezes sem a pessoa copiar
    const fam = familia(n.p.trechos, t.video, nCopia(t)).filter((u) => u !== t)
    const lo = Math.max(0, ...fam.filter((u) => u.fim <= t.inicio + PERTO).map((u) => u.fim))
    const hi = Math.min(Infinity, ...fam.filter((u) => u.inicio >= t.fim - PERTO).map((u) => u.inicio))
    let a: number = x.inicio ?? t.inicio, b = Math.min(x.fim ?? t.fim, durDe(n, t.video) || Infinity)
    if (a < lo - PERTO || b > hi + PERTO) x._aviso = 'O pedaço vai só até onde começa o vizinho, para a mesma cena não tocar duas vezes.'
    a = Math.max(a, lo)
    b = Math.min(b, hi)
    if (b - a < MIN_PEDACO) recusar('O pedaço ficaria curto demais.')
    if (Math.abs(a - t.inicio) < PERTO && Math.abs(b - t.fim) < PERTO) recusar('O pedaço já está assim.')
    x.inicio = r3(a)
    x.fim = r3(b)
  },
  'trecho.mover'(x, n) {
    const T: X[] = n.p.trechos, k = T.findIndex((t) => t.id === x.trecho)
    padroes(x, { antes_de: null })
    if (x.antes_de === x.trecho || x.antes_de === (T[k + 1]?.id ?? null)) recusar('O pedaço já está nesse lugar.')
  },
  'trecho.copiar'(x, n) {
    if (x.trecho) Object.assign(x, pega(acha(n.p.trechos, x.trecho)!, ...DOIS))
    else if (DOIS.some((k) => nada(x[k]))) recusar('Faltou dizer qual parte repetir.')
    conferirFaixa(x, n)
    if (!alvosDoCorte(x, n.p.trechos).length) recusar('Essa parte está fora do vídeo.')
    padroes(x, { antes_de: null })
    if (n.p.trechos.length >= 2000) recusar('Este projeto já tem pedaços demais.')
  },
  'fala.riscar'(x, n) {
    cabe(n, 'riscos')
    conferirFaixa(x, n)
    padroes(x, { texto: '' })
    const feitos = (n.p.riscos as X[]).filter((r) => r.video === x.video && r.ligado !== false && comum(r, x) > 0)
    if (x.fim - x.inicio - somaUniao(feitos.map((r) => [Math.max(r.inicio, x.inicio), Math.min(r.fim, x.fim)])) < 0.01) recusar('Isso já está riscado.')
  },
  'fala.devolver'(x, n) {
    if (x.id) return
    if (DOIS.some((k) => nada(x[k]))) recusar('Faltou dizer qual fala.')
    conferirFaixa(x, n)
    if (!(n.p.riscos as X[]).some((r) => r.video === x.video && comum(r, x) > PERTO)) recusar('Essa fala não está riscada.')
  },
  'pausa.mudar': intervaloEm('pausas.excecoes'),
  'volume.definir': intervaloEm('volumes'),
  'musica.inserir': conferirMusica,
  'musica.mudar': conferirMusica,
  'legenda.trocar'(x, n) {
    cabe(n, 'legenda.trocas')
    if (x.todas) {
      if (!x.de) recusar('Faltou dizer qual palavra trocar.')
      for (const k of DOIS) delete x[k]
      return
    }
    x.todas = false
    if (DOIS.some((k) => nada(x[k]))) recusar('Faltou dizer qual fala.')
    padroes(x, { de: '' })
    conferirFaixa(x, n)
  },
  'legenda.esconder'(x, n) { intervaloEm('legenda.esconder')(x, n); padroes(x, { ligado: true }) },
  'regra.definir'(x, n) { x.valor = campo(REGRAS[x.chave], x.valor, n) },
  'regra.apagar'(x, n) { if (!(n.p.regras as X[]).some((r) => r.chave === x.chave)) recusar('Essa regra não está ligada.') },
  'desfoque.inserir': conferirArea,
  'desfoque.mudar': conferirDesfoqueMudar,
  'placa.ignorar': conferirArea,
  'dado.ignorar'(x, n) {
    intervaloEm('dados_ignorados')(x, n)
    if (x.fim - x.inicio > MAX_DADO) recusar('Escolha só o pedaço da fala que não é dado pessoal.')
  },
  'enquadramento.definir'(x, n) {
    if (x.modo === 'livre') padroes(x, { x_pct: 50, y_pct: 50, escala: 1 })
    else for (const k of ['x_pct', 'y_pct', 'escala']) delete x[k]
    if (x.modo !== 'livre' && nada(x.inicio) && nada(x.fim)) return
    x.inicio = x.inicio || 0
    if (nada(x.fim)) x.fim = r3(durDe(n, x.video))
    conferirFaixa(x, n)
    if (x.fim - x.inicio < MENOR_ENQUADRE - PERTO) recusar('Escolha um pedaço de pelo menos meio segundo.')
    cabe(n, partesDe(x.video))
  },
  'formato.definir'(x, n) { if (n.p.formato === x.formato) recusar(`O vídeo já está ${x.formato === 'vertical' ? 'em pé.' : 'deitado.'}`) },
}
/** Operação arrumada, ou Recusa. Não altera nada. */
function validar(op: X, n: Obra): X {
  const spec = objeto(op) && typeof op.op === 'string' && tem(OPS, op.op) ? OPS[op.op] : recusar('O app não faz essa mudança.')
  const x: X = { op: op.op }
  for (const c in spec[0]) {
    const v = op[c]
    if (v !== undefined && (v !== null || spec[0][c].nulo)) x[c] = campo(spec[0][c], v, n, c)
  }
  for (const c of spec[1]) if (nada(x[c]) || x[c] === '') recusar(FALTOU[c] ?? 'Faltou uma informação nesse pedido.')
  CONFERIR[x.op]?.(x, n)
  return x
}

// ------------------------------------------------------------------ pedaços
/** O que falta de [a, b] nos pedaços do vídeo. */
function faltas(T: X[], vid: string, copia: number, a: number, b: number): [number, number][] {
  const out: [number, number][] = []
  let pos = a
  for (const t of familia(T, vid, copia).sort((x, y) => x.inicio - y.inicio || x.fim - y.fim)) {
    if (t.fim <= pos + PERTO) continue
    if (t.inicio >= b - PERTO) break
    if (t.inicio > pos + PERTO) out.push([r3(pos), r3(t.inicio)])
    pos = Math.max(pos, t.fim)
  }
  if (b > pos + PERTO) out.push([r3(pos), r3(b)])
  return out
}
/** Tira [a, b] de um pedaço (sobra menor que MIN_PEDACO sai junto). */
function tirarFaixa(n: Obra, t: X, a: number, b: number) {
  const T: X[] = n.p.trechos
  let x = Math.max(a, t.inicio), y = Math.min(b, t.fim)
  if (y - x <= PERTO) return
  if (x - t.inicio < MIN_PEDACO) x = t.inicio
  if (t.fim - y < MIN_PEDACO) y = t.fim
  x = r3(x)
  y = r3(y)
  if (x <= t.inicio && y >= t.fim) tira(T, t)
  else if (x <= t.inicio) mexer(n, T, t).inicio = y
  else if (y >= t.fim) mexer(n, T, t).fim = x
  else {
    criar(n, T, { ...semCampos(t, 'dividido'), id: n.novoId('t'), inicio: y }, T.indexOf(t) + 1)
    mexer(n, T, t).fim = x
  }
}
/** Mesma gravação seguida, sem divisão feita pela pessoa. */
const continua = (e: X | undefined, d: X | undefined) =>
  !!e && !!d && e.video === d.video && nCopia(e) === nCopia(d) && Math.abs(e.fim - d.inicio) <= PERTO && !d.dividido
/** Devolve [a, b] ao vídeo, só o que falta, no lugar de onde saiu. */
function porFaixa(n: Obra, vid: string, copia: number, a: number, b: number) {
  const T: X[] = n.p.trechos
  for (const [p, q] of faltas(T, vid, copia, a, b)) {
    const fam = familia(T, vid, copia)
    const e = fam.find((t) => Math.abs(t.fim - p) <= PERTO), d = fam.find((t) => Math.abs(t.inicio - q) <= PERTO)
    let id: string
    if (e) { mexer(n, T, e).fim = q; id = e.id }
    else if (d) { mexer(n, T, d).inicio = p; id = d.id }
    else if (q - p >= MIN_PEDACO) {
      const novo: X = { id: n.novoId('t'), video: vid, inicio: p, fim: q, ...(copia ? { copia } : {}) }
      criar(n, T, novo, lugarNoTempo(n, novo))
      id = novo.id
    } else continue
    // os dois lados de um corte voltam a ser um pedaço só
    const k = T.findIndex((t) => t.id === id)
    if (continua(T[k], T[k + 1])) { mexer(n, T, T[k]).fim = T[k + 1].fim; T.splice(k + 1, 1) }
    if (continua(T[k - 1], T[k])) { mexer(n, T, T[k - 1]).fim = T[k].fim; T.splice(k, 1) }
  }
}
/** Onde entra um pedaço que volta: na ordem do tempo do próprio vídeo; sem nenhum dele, na ordem dos vídeos. */
function lugarNoTempo(n: Obra, novo: X): number {
  const T: X[] = n.p.trechos, fam = familia(T, novo.video, nCopia(novo))
  const antes = fam.filter((t) => t.fim <= novo.inicio + PERTO), depois = fam.filter((t) => t.inicio >= novo.fim - PERTO)
  // entre dois pedaços seguidos de outro vídeo não é lugar
  const separa = (k: number) => k > 0 && k < T.length && T[k].video === T[k - 1].video && T[k].video !== novo.video && T[k - 1].fim <= T[k].inicio + PERTO
  if (antes.length) {
    let k = T.indexOf(antes.reduce((m, t) => (t.fim > m.fim ? t : m))) + 1
    while (k < T.length && (antes.includes(T[k]) || separa(k))) k++
    return k
  }
  if (depois.length) {
    let k = T.indexOf(depois.reduce((m, t) => (t.inicio < m.inicio ? t : m)))
    while (k && (depois.includes(T[k - 1]) || separa(k))) k--
    return k
  }
  const ordem = (n.p.videos as X[]).map((v) => v.id), i = ordem.indexOf(novo.video)
  const k = i < 0 ? -1 : T.findIndex((t) => ordem.indexOf(t.video) > i)
  return k < 0 ? T.length : k
}
function dividir(n: Obra, t: X, em: number, tmp?: string): X {
  const T: X[] = n.p.trechos
  const d = criar(n, T, { ...t, id: n.novoId('t', tmp), inicio: r3(em), dividido: true }, T.indexOf(t) + 1)
  mexer(n, T, t).fim = r3(em)
  return d
}

// ------------------------------------------------------------------ aplicar
function porItem(n: Obra, x: X, f: string, tipo: string) {
  criar(n, n.p.itens, { id: n.novoId('i', x.tmp), faixa: f, tipo, ...semCampos(x, 'op', 'tmp', 'dividir', 'tipo'), ligado: true, por: n.por, pedido: n.pedido })
}
function mudarCampos(o: X, x: X) {
  Object.assign(o, semCampos(x, 'op', 'id', 'tmp', 'trecho'))
  if (o.copia === 0) delete o.copia
  if (o.inteiro === false) delete o.inteiro
}
function mudarOItem(x: X, n: Obra) {
  const it = mexer(n, n.p.itens, acha(n.p.itens, x.id)!)
  mudarCampos(it, x)
  if ('video' in x || 'inicio' in x) delete it.ancora        // mexeu no lugar à mão: não segue mais a fala
}
const apagarDe = (nome: string) => (x: X, n: Obra) => { const l = lista(n.p, nome); tira(l, acha(l, x.id)!) }
/** Abre espaço numa lista de intervalos: tira [a, b] dos que já existem ali (o pedido novo vale por cima). */
function abrir(n: Obra, nome: string, letra: string, x: X, menor = 0.05, filtro: (o: X) => boolean = () => true) {
  const l = lista(n.p, nome), a: number = x.inicio, b: number = x.fim
  for (const o of [...l]) {
    if (o.video !== x.video || !filtro(o) || o.fim <= a + PERTO || o.inicio >= b - PERTO) continue
    const esq = a - o.inicio >= menor, dir = o.fim - b >= menor
    if (esq && dir) criar(n, l, { ...o, id: n.novoId(letra), inicio: r3(b), parte_de: o.id, ...(o.parte_de ? { avos: [...(o.avos ?? []), o.parte_de] } : {}) }, l.indexOf(o) + 1)
    if (esq) mexer(n, l, o).fim = r3(a)
    else if (dir) mexer(n, l, o).inicio = r3(b)
    else tira(l, o)
  }
}
const APLICAR: Record<string, (x: X, n: Obra) => void> = {
  'texto.inserir': (x, n) => porItem(n, x, 'texto', 'texto'),
  'midia.inserir': (x, n) => porItem(n, x, 'midia', 'midia'),
  'efeito.inserir'(x, n) {
    if (x.tipo === 'transicao') {
      const T: X[] = n.p.trechos
      const t = x.dividir ? dividir(n, acha(T, x.dividir)!, x.inicio) : acha(T, x.trecho)!
      Object.assign(x, { trecho: t.id, video: t.video, inicio: t.inicio, fim: r3(Math.min(t.inicio + EFEITOS.transicao.dur, t.fim)) })
      n.p.itens = (n.p.itens as X[]).filter((i) => !(i.tipo === 'transicao' && i.trecho === t.id))
    } else if (x.tipo === 'velocidade' || x.tipo === 'replay') {
      abrir(n, 'itens', 'i', x, EFEITOS[x.tipo].min, (i) => (i.tipo === 'velocidade' || i.tipo === 'replay') && nCopia(i) === nCopia(x))
    }
    porItem(n, x, 'efeito', x.tipo)
  },
  'texto.mudar': mudarOItem, 'efeito.mudar': mudarOItem, 'midia.mudar': mudarOItem, 'item.mover': mudarOItem,
  'item.ligar'(x, n) {
    for (const nome of ['itens', 'musicas', 'riscos']) { const l = lista(n.p, nome), o = acha(l, x.id); if (o) { mexer(n, l, o).ligado = x.ligado; return } }
  },
  'item.apagar': apagarDe('itens'),
  'item.copiar'(x, n) {
    criar(n, n.p.itens, {
      ...semCampos(acha(n.p.itens, x.id)!, 'ancora', 'copia', 'parte_de', 'avos', 'trecho', 'motivo', 'grupo'), id: n.novoId('i', x.tmp), ...pega(x, ...DOIS),
      ligado: true, por: n.por, pedido: n.pedido, ...(x.copia ? { copia: x.copia } : {}),
    })
  },
  'video.inserir'(x, n) {
    const T: X[] = n.p.trechos, k = x.antes_de ? T.findIndex((t) => t.id === x.antes_de) : T.length
    criar(n, T, { id: n.novoId('t'), video: x.video, inicio: 0, fim: r3(durDe(n, x.video)) }, k)
  },
  'trecho.cortar'(x, n) { for (const t of alvosDoCorte(x, n.p.trechos)) tirarFaixa(n, t, x.inicio, x.fim) },
  'trecho.devolver': (x, n) => porFaixa(n, x.video, x.copia || 0, x.inicio, x.fim),
  'trecho.dividir'(x, n) { dividir(n, acha(n.p.trechos, x.trecho)!, x.em, x.tmp) },
  'trecho.aparar'(x, n) { Object.assign(mexer(n, n.p.trechos, acha(n.p.trechos, x.trecho)!), pega(x, 'inicio', 'fim')) },
  'trecho.mover'(x, n) {
    const T: X[] = n.p.trechos, t = acha(T, x.trecho)!
    tira(T, t)
    T.splice(x.antes_de ? T.findIndex((y) => y.id === x.antes_de) : T.length, 0, t)
  },
  'trecho.copiar'(x, n) {
    const T: X[] = n.p.trechos, copia = Math.max(n.p.prox?.copia || 1, 1 + Math.max(...T.map(nCopia)))
    if (n.p.prox) n.p.prox = { ...n.p.prox, copia: copia + 1 }      // nunca se repete
    const novos = alvosDoCorte(x, T).map((t): X => ({ ...semCampos(t, 'dividido'), inicio: Math.max(x.inicio, t.inicio), fim: Math.min(x.fim, t.fim), copia })).filter((t) => t.fim - t.inicio >= MIN_PEDACO)
    let k = x.antes_de ? T.findIndex((t) => t.id === x.antes_de) : T.length
    // o id provisório fica com o último, como no servidor
    novos.forEach((t, i) => criar(n, T, { ...t, id: n.novoId('t', i === novos.length - 1 ? x.tmp : undefined), inicio: r3(t.inicio), fim: r3(t.fim) }, k++))
  },
  'fala.riscar'(x, n) {
    const l: X[] = n.p.riscos
    const igual = l.find((r) => r.video === x.video && Math.abs(r.inicio - x.inicio) < 0.01 && Math.abs(r.fim - x.fim) < 0.01)
    if (igual) mexer(n, l, igual).ligado = true        // estava desligado: liga de novo
    else criar(n, l, { id: n.novoId('r'), ...pega(x, ...DOIS, 'texto'), ligado: true })
  },
  'fala.devolver'(x, n) { if (x.id) apagarDe('riscos')(x, n); else abrir(n, 'riscos', 'r', x, 0.03) },
  'pausas.definir': (x, n) => mudarCampos(n.p.pausas, x),
  'pausa.mudar'(x, n) {
    abrir(n, 'pausas.excecoes', 'e', x)
    if (x.jeito !== n.p.pausas.jeito) criar(n, n.p.pausas.excecoes, { id: n.novoId('e'), ...pega(x, ...DOIS, 'jeito') })
  },
  'volume.definir'(x, n) {
    abrir(n, 'volumes', 'v', x)
    if (Math.abs(x.ganho_db) >= 0.1) criar(n, n.p.volumes, { id: n.novoId('v'), ...pega(x, ...DOIS, 'ganho_db') })
  },
  'musica.inserir'(x, n) {
    const m = criar(n, n.p.musicas, { id: n.novoId('m', x.tmp), ...semCampos(x, 'op', 'tmp'), ligado: true })
    if (!m.inteiro) delete m.inteiro
  },
  'musica.mudar'(x, n) {
    const m = mexer(n, n.p.musicas, acha(n.p.musicas, x.id)!)
    mudarCampos(m, x)
    if (x.inteiro) for (const k of [...DOIS, 'video_fim']) delete m[k]
    else if (nada(m.video_fim) || m.video_fim === m.video) delete m.video_fim
  },
  'musica.apagar': apagarDe('musicas'),
  'legenda.trocar'(x, n) {
    const l: X[] = n.p.legenda.trocas
    if (x.todas) {
      n.p.legenda.trocas = l.filter((t) => !(t.todas && String(t.de).toLowerCase() === x.de.toLowerCase()))
      criar(n, n.p.legenda.trocas, { id: n.novoId('c'), ...pega(x, 'de', 'para'), todas: true })
      return
    }
    const fora = l.filter((t) => !t.todas && t.video === x.video && comum(t, x) > PERTO)
    // correção da correção: `de` continua sendo o que a fala transcreveu
    if (fora.length === 1 && Math.abs(fora[0].inicio - x.inicio) < 0.01 && Math.abs(fora[0].fim - x.fim) < 0.01) x.de = fora[0].de || x.de
    const id = n.novoId('c')
    n.p.legenda.trocas = l.filter((t) => !fora.includes(t))
    criar(n, n.p.legenda.trocas, { id, ...pega(x, ...DOIS, 'de', 'para'), todas: false })
  },
  'legenda.esconder'(x, n) {
    abrir(n, 'legenda.esconder', 's', x)
    if (x.ligado) criar(n, n.p.legenda.esconder, { id: n.novoId('s'), ...pega(x, ...DOIS) })
  },
  'regra.definir'(x, n) {
    const l: X[] = n.p.regras, ja = l.find((r) => r.chave === x.chave)
    const r = ja ? mexer(n, l, ja) : criar(n, l, { id: n.novoId('g'), chave: x.chave, nos_cortes: null })
    r.valor = objeto(x.valor) && objeto(r.valor) ? { ...r.valor, ...x.valor } : x.valor      // "deixa azul" não desliga o R$ pedido antes
    for (const k of ['frase', 'nos_cortes']) if (k in x) r[k] = x[k]
  },
  'regra.apagar'(x, n) { n.p.regras = (n.p.regras as X[]).filter((r) => r.chave !== x.chave) },
  'desfoque.inserir'(x, n) { criar(n, n.p.desfoques, { id: n.novoId('d', x.tmp), ...pega(x, ...DOIS, 'x', 'y', 'w', 'h', 'motivo', 's', 'segue'), ...(x.segue ? { estado: 'seguindo' } : {}) }) },
  'desfoque.mudar'(x, n) {
    const antes = acha(n.p.desfoques, x.id)!, d = mexer(n, n.p.desfoques, antes), velho = { ...antes }
    Object.assign(d, semCampos(x, 'op', 'id'))
    // `quadros` (só na tela) mostra o lugar de antes: sai quando a área é outra
    const outra = [...LADOS, 's', 'segue'].some((k) => d[k] !== velho[k])
    if (!d.segue) for (const k of ['segue', 's', 'trilha', 'estado', 'paradas']) delete d[k]
    else if (outra) { delete d.trilha; d.estado = 'seguindo' }
    else if (d.inicio < velho.inicio - PERTO || d.fim > velho.fim + PERTO) d.estado = 'seguindo'        // esticou: falta o caminho do pedaço novo
    if (outra) { delete d.quadros; delete d.paradas }
  },
  'desfoque.apagar': apagarDe('desfoques'),
  'placa.voltar': apagarDe('placas_ignoradas'),
  'dado.voltar': apagarDe('dados_ignorados'),
  'placa.ignorar'(x, n) { criar(n, n.p.placas_ignoradas, { id: n.novoId('p'), ...pega(x, ...DOIS, 'x', 'y', 'w', 'h') }) },
  'dado.ignorar'(x, n) { criar(n, n.p.dados_ignorados, { id: n.novoId('b'), ...pega(x, ...DOIS) }) },
  'enquadramento.definir'(x, n) {
    const E = n.p.enquadramento
    if (!('inicio' in x)) { E[x.video] = { modo: x.modo }; return }        // o vídeo todo: os pedaços de antes saem
    E[x.video] = { ...E[x.video], partes: [...lista(n.p, partesDe(x.video))] }
    abrir(n, partesDe(x.video), 'q', x, MENOR_ENQUADRE)
    criar(n, E[x.video].partes, { id: n.novoId('q'), ...pega(x, ...DOIS, 'modo', 'x_pct', 'y_pct', 'escala') })
  },
  'formato.definir'(x, n) { n.p.formato = x.formato },
  'projeto.renomear'(x, n) { n.p.nome = x.nome },
}

let seqTmp = 0
const SESSAO = Math.random().toString(36).slice(2, 8)
function comecar(antes: Projeto, por: QuemFez, o: OpcoesAplicar): Obra {
  const a = antes as unknown as X
  const p: X = {
    ...a, legenda: { ...a.legenda, trocas: [...lista(a, 'legenda.trocas')], esconder: [...lista(a, 'legenda.esconder')] },
    pausas: { ...PADRAO_PAUSAS, ...a.pausas, excecoes: [...lista(a, 'pausas.excecoes')] }, enquadramento: { ...a.enquadramento },
  }
  for (const [nome] of COM_TRECHOS) if (!nome.includes('.')) p[nome] = [...lista(a, nome)]
  const tmps: Record<string, string> = { ...a.tmps }
  let k = 0
  if (!o.provisorio) p.prox = { ...a.prox }
  const provisorio = (letra: string, tmp?: string) =>
    (tmp && !COM_TRECHOS.some(([nome]) => acha(lista(p, nome), tmp)) ? tmp : `tmp-${letra}${o.semente ? `x${++k}` : ++seqTmp}-${o.semente ?? SESSAO}`)
  /** sobe sempre: id apagado não volta a ser usado por outra coisa */
  const deVerdade = (letra: string) => {
    let maior = (p.prox[letra] || 1) - 1
    const nome = COM_TRECHOS.find((l) => l[1] === letra)?.[0]        // "q" fica em várias listas: vale só o `prox`
    for (const x of nome ? lista(p, nome) : []) {
      const v = String(x.id).startsWith(letra) ? Number(String(x.id).slice(1)) : NaN
      if (v > maior) maior = v
    }
    p.prox[letra] = maior + 2
    return `${letra}${maior + 1}`
  }
  return {
    p, meus: new WeakSet(), tmps, por, pedido: o.pedido ?? null,
    novoId(letra, tmp) {
      const id = o.provisorio ? provisorio(letra, tmp) : deVerdade(letra)
      if (tmp) tmps[tmp] = id
      return id
    },
  }
}

const mesmaLista = (a: X[], b: X[]) => a.length === b.length && a.every((x, k) => x === b[k])
function igual(a: unknown, b: unknown, fora = ''): boolean {
  if (a === b) return true
  if (typeof a !== 'object' || typeof b !== 'object' || !a || !b || Array.isArray(a) !== Array.isArray(b)) return false
  const x = a as X, y = b as X, ks = Object.keys(x).filter((k) => k !== fora)
  return ks.length === Object.keys(y).filter((k) => k !== fora).length && ks.every((k) => k in y && igual(x[k], y[k]))
}
/** Devolve ao projeto novo as listas que não mudaram e diz o que mudou: ids novos, apagados e mexidos. */
function fechar(a: X, p: X): string[] {
  const alvos = new Set<string>(), trechos: string[] = []
  for (const [v, e] of Object.entries(p.enquadramento as X)) {
    const { partes, ...resto } = e
    if (!partes?.length) { if (!Object.keys(resto).length) delete p.enquadramento[v]; else if ('partes' in e) p.enquadramento[v] = resto }
  }
  for (const nome of [...COM_TRECHOS.map((l) => l[0]), ...partesDosVideos(a, p)]) {
    const [pai, filho, neto] = nome.split('.'), x = lista(a, nome), y = lista(p, nome)
    if (mesmaLista(x, y)) {
      if (neto) continue
      if (filho ? a[pai]?.[filho] : a[pai]) { if (filho) p[pai][filho] = x; else p[pai] = x }
      continue
    }
    const antes = new Map(x.map((o) => [o.id, o])), depois = new Map(y.map((o) => [o.id, o]))
    const mudou = (o: X) => { const d = depois.get(o.id); return !!d && !igual(o, d, nome === 'itens' && o.tipo !== 'transicao' ? 'trecho' : '') }
    if (nome === 'trechos') { for (const o of y) if (!igual(antes.get(o.id), o)) trechos.push(o.id); continue }
    for (const o of y) if (!antes.has(o.id)) alvos.add(o.id)
    for (const o of x) if (!depois.has(o.id)) alvos.add(o.id)
    for (const o of x) if (mudou(o)) alvos.add(o.id)
  }
  for (const k of ['legenda', 'pausas', 'enquadramento']) if (igual(a[k], p[k])) p[k] = a[k]
  trechos.forEach((id) => alvos.add(id))
  return [...alvos]
}

/** Aplica uma lista de mudanças. Uma recusada não atrapalha as outras. */
export function aplicar(antes: Projeto, ops: Op[], por: QuemFez, o: OpcoesAplicar = {}): ResultadoAplicar {
  const n = comecar(antes, por, o)
  const recusadas: ResultadoAplicar['recusadas'] = [], avisos: ResultadoAplicar['avisos'] = []
  ops.forEach((op, i) => {
    // apontada na imagem: só o servidor sabe onde isso fica no vídeo original. Aqui não muda nada nem recusa
    if ((op.op === 'placa.ignorar' && objeto(op.ponto_no_quadro)) || ((op.op === 'desfoque.inserir' || op.op === 'desfoque.mudar') && objeto(op.area_no_quadro))) return
    let x: X
    try { x = validar(op, n) } catch (e) {
      if (!(e instanceof Recusa)) throw e
      recusadas.push({ i, motivo: e.message })
      return
    }
    if (x._aviso) avisos.push({ i, texto: x._aviso })
    delete x._aviso
    APLICAR[x.op](x, n)
  })
  apontar(n)
  if (!o.provisorio) n.p.tmps = Object.fromEntries(Object.entries(n.tmps).slice(-100))
  const alvos = fechar(antes as unknown as X, n.p)
  return { projeto: n.p as unknown as Projeto, recusadas, avisos, alvos }
}

/** Mudanças da tela por cima do que o servidor confirmou. */
export const aplicarNaTela = (p: Projeto, ops: Op[], por: QuemFez = 'mao') => aplicar(p, ops, por, { provisorio: true })

// ------------------------------------------------------------------ ids provisórios → ids de verdade
/** Compara o que nasceu na tela com o que nasceu no servidor pela mesma mudança: tmp-i3 → i12. As contas são as mesmas nos
 *  dois lados, então a ordem nas listas também é. `alvos` (do pedido) deixa de fora o que outra janela criou no meio. */
export function casarIds(antes: Projeto, naTela: Projeto, doServidor: Projeto, alvos?: string[]): Record<string, string> {
  const out: Record<string, string> = {}
  for (const nome of [...COM_TRECHOS.map((l) => l[0]), ...partesDosVideos(naTela as unknown as X)]) {
    const ids = (p: Projeto) => lista(p as unknown as X, nome).map((x) => x.id as string)
    const tinha = new Set(ids(antes))
    const daTela = ids(naTela).filter((x) => x?.startsWith('tmp-') && !tinha.has(x))
    if (!daTela.length) continue
    const novos = ids(doServidor).filter((x) => x && !tinha.has(x) && (!alvos || alvos.includes(x)))
    if (daTela.length === novos.length) daTela.forEach((x, k) => { out[x] = novos[k] })
  }
  return out
}
export function trocarIds(ops: Op[], mapa: Record<string, string>): Op[] {
  if (!Object.keys(mapa).length) return ops
  return ops.map((op) => Object.fromEntries(Object.entries(op).map(([k, v]) => [k, k !== 'tmp' && typeof v === 'string' && tem(mapa, v) ? mapa[v] : v])) as Op)
}
