// Destaq Cut no modo de exemplo (npm run dev:mock ou ?mock=1): o projeto vive na memória e o chat reconhece umas 25 frases,
// o bastante para ver todos os tipos de resposta. Cenários na URL (ficam lembrados na aba):
//   ?cenario=destaq-vazio | destaq-preparando | destaq-longo | destaq-erro | destaq-recusada | destaq-sem-ia | destaq-sumiu
//           | destaq-limpo | destaq-horizontal | destaq-muitos
//   ?guardar=1      o projeto fica no navegador (recarregar e abrir duas janelas veem o mesmo)
//   ?midia=/pasta/  vídeos de verdade: /pasta/V1.mp4, /pasta/V2.mp4… (testes de navegador)
// Nos testes: window.__destaq.offline = true finge o app fechado; .atraso = ms por pedido.
import { ErroApi, MSG_SEM_CONEXAO } from './client'
import { miniatura } from './mock'
import { aplicar } from '../lib/destaq/ops.ts'
import { montarEdl, paraFinal, paraOrigem, pausasDaFala } from '../lib/destaq/edl.ts'
import { assDeExemplo } from './destaqMockAss'
import type {
  AbrirProjeto, EstadoJanela, EstadoProjeto, EstadoRender, Fala, FraseFala, Item, NovoProjeto, Op, OpcaoAcervo, OpcaoChat, Palavra, Pedido, PedidoIA, Preparo,
  Projeto, QuemFez, RespostaChat, RespostaOps, RespostaPedido, ResumoProjeto, TiraMiniaturas, VideoProj,
} from './tiposDestaq'

// ------------------------------------------------------------------ cenário
const url = new URLSearchParams(typeof window === 'undefined' ? '' : window.location.search)
function lembrado(chave: string): string {
  try {
    const v = url.get(chave)
    if (v !== null) sessionStorage.setItem(`destaq-${chave}`, v)
    return sessionStorage.getItem(`destaq-${chave}`) ?? ''
  } catch { return url.get(chave) ?? '' }
}
const CENARIO = lembrado('cenario').startsWith('destaq-') ? lembrado('cenario').slice(7) : ''
const GUARDAR = lembrado('guardar') === '1'
const MIDIA = lembrado('midia')
// ?base=1: a base é outro arquivo, sem som (/pasta/V1-base.mp4), com a voz à parte (/pasta/V1.m4a), como no app
const BASE = lembrado('base') === '1'
const urlBase = (v: string) => (MIDIA ? `${MIDIA}${v}${BASE ? '-base' : ''}.mp4` : null)
const teste: { offline: boolean; atraso: number | null; semJanela?: boolean; falharGerar?: boolean } = { offline: false, atraso: null }
if (typeof window !== 'undefined') (window as unknown as { __destaq: typeof teste }).__destaq = teste

// ------------------------------------------------------------------ dados inventados
const FRASES = [
  'bora começar mais um dia', 'hoje a meta é bater trezentos conto', 'peguei a primeira corrida agora cedo', 'o cara do posto não tinha troco',
  'mano olha esse trânsito', 'deu mais de duzentos reais já', 'caraca quase que ele bate', 'vou parar pra tomar um café', 'a moça esqueceu o celular no banco',
  'aí eu voltei lá e devolvi', 'cento e cinquenta só nessa manhã', 'bora que o dia tá rendendo', 'tá chovendo demais aqui', 'agora é voltar pra casa',
  'fechei com trezentos no bolso', 'amanhã tem mais',
]
function rng(s: number) { return () => { s = (s * 1664525 + 1013904223) % 4294967296; return s / 4294967296 } }
function falaDe(dur: number, semente: number, pausa = 1.1): FraseFala[] {
  const r = rng(semente), out: FraseFala[] = []
  let t = 0.6 + r()
  for (let k = semente % FRASES.length; ; k++) {
    const palavras: Palavra[] = []
    for (const w of FRASES[k % FRASES.length].split(' ')) {
      const d = 0.13 + w.length * 0.038 + r() * 0.05
      if (t + d > dur - 0.5) return out
      palavras.push([Math.round(t * 1000) / 1000, Math.round((t + d) * 1000) / 1000, w, 0.9])
      t += d + 0.03
    }
    out.push({ ini: palavras[0][0], fim: palavras[palavras.length - 1][1], palavras })
    t += k % 4 === 3 ? pausa + r() * 1.6 : 0.25 + r() * 0.3
  }
}
const video = (id: string, nome: string, dur: number, w: number, h: number, gravado_em: string, sumiu = false): VideoProj => ({ id, nome, dur, fps: 30, w, h, tem_audio: true, gravado_em, sumiu })

interface Guardado { projeto: Projeto; fala: Fala; criado: number; render: EstadoRender | null; janela: EstadoJanela | null; refazer: { n: number; depois: Projeto }[]; fotos: Record<number, Projeto>; uids: Record<string, number>; excluido?: boolean; consertado?: boolean }

function novoProjeto(id: string, nome: string, videos: VideoProj[], formato: Projeto['formato'] = 'vertical'): Projeto {
  return {
    versao: 1, rev: 1, id, nome, canal: '', formato, prox: { i: 1, t: videos.length + 1, r: 1, m: 1, d: 1, v: 1, c: 1, g: 1, n: 1, p: 1 }, videos,
    trechos: videos.map((v, k) => ({ id: `t${k + 1}`, video: v.id, inicio: 0, fim: v.dur })), itens: [], riscos: [],
    pausas: { jeito: 'manter', velocidade: 3, minimo_s: 0.7, excecoes: [] }, volumes: [], musicas: [], legenda: { trocas: [], esconder: [] },
    desfoques: [], placas_ignoradas: [], enquadramento: {}, regras: [], pedidos: [], pendencias: [], rev_gerada: null,
  }
}
const registro = (projeto: Projeto, fala: Fala): Guardado => ({ projeto, fala, criado: Date.now(), render: null, janela: null, refazer: [], fotos: {}, uids: {} })
const falaPronta = (videos: VideoProj[], semFala: string[] = [], pausa?: number): Fala => Object.fromEntries(videos.map((v, k) => {
  if (semFala.includes(v.id)) return [v.id, { estado: 'sem_fala' as const, ate_s: v.dur, frases: [], pausas: [] }]
  const frases = falaDe(v.dur, k * 5 + 1, pausa)
  return [v.id, { estado: 'ok' as const, ate_s: v.dur, frases, pausas: pausasDaFala(frases.flatMap((f) => f.palavras), 0.7) }]
}))

function criarExemplo(): Guardado {
  const h = CENARIO === 'horizontal'
  const [w, a] = h ? [3840, 2160] : [1080, 1920]
  const videos = [
    video('V1', 'GH010584.MP4', 82, w, a, '2026-12-20T08:03:11'),
    video('V2', '20261220_1012.mp4', 64, w, a, '2026-12-20T10:12:40', CENARIO === 'sumiu'),
    video('V3', '20261220_1830.mp4', 38, w, a, '2026-12-20T18:30:02'),
  ]
  const g = registro(novoProjeto('exemplo', 'Corre de sexta', videos, h ? 'horizontal' : 'vertical'), falaPronta(videos, ['V3']))
  if (CENARIO === 'limpo' || CENARIO === 'preparando') return g
  const achar = (v: string, w2: string, n = 1) => ocorrencias(g, w2).filter((o) => o.video === v)[n - 1]
  const t = achar('V1', 'trezentos conto')
  mudar(g, [{ op: 'texto.inserir', video: 'V1', inicio: t.inicio, fim: t.inicio + 2.5, texto: 'R$ 300 NO BOLSO', estilo: 'dinheiro' }], 'chat', 'quando eu falar trezentos conto bota R$ 300 NO BOLSO', 'Coloquei "R$ 300 NO BOLSO" quando você fala "trezentos conto".')
  mudar(g, [{ op: 'regra.definir', chave: 'legenda.dinheiro', valor: { cor: '#3EE58A', prefixo: true }, frase: 'grana verde com R$' }], 'chat', 'deixa a grana verde com R$', 'Os valores ficam em verde, com R$.')
  const c = achar('V1', 'caraca')
  mudar(g, [{ op: 'efeito.inserir', tipo: 'zoom', video: 'V1', inicio: c.inicio, fim: c.inicio + 1.7, intensidade: 'media' }], 'chat', 'dá um zoom quando eu falar caraca', 'Zoom quando você fala "caraca".')
  mudar(g, [{ op: 'midia.inserir', video: 'V1', inicio: c.fim + 0.2, fim: c.fim + 2.2, origem: 'meme', ref: 'risada1', midia: 'som', nome: 'Risada' }], 'chat', 'bota uma risada depois', 'Risada logo depois do "caraca".')
  mudar(g, [{ op: 'trecho.cortar', video: 'V1', inicio: 60, fim: 72 }], 'mao', '', 'Cortei 12 s em 1:00.')
  return g
}
function criarLongo(): Guardado {
  const videos = Array.from({ length: 6 }, (_, k) => video(`V${k + 1}`, `GH01058${k}.MP4`, 300, 3840, 2160, `2026-12-20T0${k + 8}:00:00`))
  const g = registro(novoProjeto('exemplo', 'Dia inteiro na rua', videos), falaPronta(videos, [], 0.4))
  const r = rng(11), ops: Op[] = []
  for (let k = 0; k < 200; k++) {
    const v = `V${(k % 6) + 1}`, ini = 2 + (Math.floor(k / 6) * 294) / 34 + r() * 3
    if (k % 3 === 0) ops.push({ op: 'texto.inserir', video: v, inicio: ini, fim: ini + 2.4, texto: ['R$ 300', '22h', 'META BATIDA'][k % 9 / 3 | 0] })
    else if (k % 3 === 1) ops.push({ op: 'efeito.inserir', tipo: ['zoom', 'tremor', 'velocidade'][Math.floor(k / 3) % 3], video: v, inicio: ini, fim: ini + 1.6, velocidade: 2 })
    else ops.push({ op: 'midia.inserir', video: v, inicio: ini, fim: ini + 2, origem: 'meme', ref: 'risada1', midia: 'som', nome: 'Risada' })
  }
  mudar(g, ops, 'mao', '', '200 itens de exemplo')
  return g
}

// ------------------------------------------------------------------ guarda
let lotes: Map<string, Guardado> | null = null
const CHAVE = 'destaq-mock'
function todos(): Map<string, Guardado> {
  if (GUARDAR) {
    try { const t = localStorage.getItem(CHAVE); if (t) return new Map(JSON.parse(t) as [string, Guardado][]) } catch { /* recomeça */ }
  }
  if (!lotes) lotes = CENARIO === 'vazio' ? new Map() : new Map([['exemplo', CENARIO === 'longo' ? criarLongo() : criarExemplo()]])
  if (CENARIO === 'muitos' && lotes.size === 1) for (let k = 1; k < 16; k++) {
    const v = [video('V1', `GH01${600 + k}.MP4`, 40 + k * 37, k % 3 ? 1080 : 3840, k % 3 ? 1920 : 2160, '2026-12-18T10:00:00')]
    const g = registro(novoProjeto(`p${k}`, ['Domingo na estrada', 'Café da manhã de R$ 12', 'Chuva forte na volta', 'Primeira semana de estágio'][k % 4] + ` ${k}`, v, k % 3 ? 'vertical' : 'horizontal'), falaPronta(v))
    g.criado = Date.now() - k * 86400000
    if (k === 15) g.render = { estado: 'gerando', progresso: 0.4, eta_s: 60 }
    if (k === 14) g.render = { estado: 'pronto', progresso: 1 }
    if (k === 13) g.render = { estado: 'erro', mensagem: 'O disco encheu.' }
    lotes.set(`p${k}`, g)
  }
  return lotes
}
function gravar(m: Map<string, Guardado>) { lotes = m; if (GUARDAR) try { localStorage.setItem(CHAVE, JSON.stringify([...m])) } catch { /* cheio */ } }

// ------------------------------------------------------------------ mudar, desfazer, refazer
function semHistorico(p: Projeto): Projeto { return { ...structuredClone(p), pedidos: [], pendencias: [] } }
/** O projeto como a tela recebe: sem o miolo dos pedidos e sem as anotações internas (igual a ops.publico, do servidor). */
const pedidoPublico = ({ ops: _o, inversas: _i, ...x }: Pedido): Pedido => x
const publico = ({ prox: _p, tmps: _t, ...p }: Projeto): Projeto => ({ ...p, pedidos: p.pedidos.map(pedidoPublico) })
/** Por dentro fica o projeto completo; para a tela só vai o que o servidor mandaria. */
function paraTela(r: unknown): unknown {
  const x = r as Partial<RespostaOps> | null
  if (!x || typeof x !== 'object' || !x.projeto) return r
  return { ...x, projeto: publico(x.projeto), ...(x.pedido ? { pedido: pedidoPublico(x.pedido) } : {}) }
}
function mudar(g: Guardado, ops: Op[], por: QuemFez, frase: string, resumo: string, grupo: string | null = null): RespostaOps {
  const antes = g.projeto
  const n = antes.prox?.n ?? 1
  const r = aplicar(antes, ops, por, { pedido: n })
  const p = r.projeto, { recusadas, avisos } = r
  if (recusadas.length === ops.length) return { rev: antes.rev, projeto: antes, pedido: null, recusadas, avisos }
  p.rev = antes.rev + 1
  const ult = p.pedidos[p.pedidos.length - 1]
  g.refazer = []
  if (grupo && ult && ult.estado === 'aplicado' && ult.grupo === grupo) {
    const pedido = { ...ult, resumo, alvos: [...new Set([...ult.alvos, ...r.alvos])] }
    p.pedidos = [...p.pedidos.slice(0, -1), pedido]
    g.projeto = p
    return { rev: p.rev, projeto: p, pedido, recusadas, avisos }
  }
  g.fotos[n] = semHistorico(antes)
  p.prox = { ...p.prox, n: n + 1 }
  const pedido = { n, uid: '', quando: new Date().toISOString().slice(0, 19), por, frase, resumo, estado: 'aplicado' as const, ligado: true, alvos: r.alvos, ops, inversas: [], grupo }
  p.pedidos = [...p.pedidos, pedido]
  g.projeto = p
  return { rev: p.rev, projeto: p, pedido, recusadas, avisos }
}
function desfazer(g: Guardado, n: number | null): RespostaOps {
  const p = g.projeto
  const alvo = n === null ? [...p.pedidos].reverse().find((x) => x.estado === 'aplicado') : p.pedidos.find((x) => x.n === n && x.estado === 'aplicado')
  if (!alvo) return { rev: p.rev, projeto: p, pedido: null, recusadas: [] }
  const ultimo = [...p.pedidos].reverse().find((x) => x.estado === 'aplicado') === alvo
  let novo: Projeto
  g.refazer.push({ n: alvo.n, depois: semHistorico(p) })
  if (ultimo && g.fotos[alvo.n]) novo = { ...structuredClone(g.fotos[alvo.n]), prox: p.prox, tmps: p.tmps }
  else {        // no meio da lista: tira só o que este pedido pôs
    novo = structuredClone(p)
    novo.itens = novo.itens.filter((i) => !alvo.alvos.includes(i.id))
    novo.riscos = novo.riscos.filter((i) => !alvo.alvos.includes(i.id))
    novo.musicas = novo.musicas.filter((i) => !alvo.alvos.includes(i.id))
    novo.regras = novo.regras.filter((i) => !alvo.alvos.includes(i.id))
    for (const op of alvo.ops ?? []) if (op.op === 'trecho.cortar') novo = aplicar(novo, [{ ...op, op: 'trecho.devolver' }], 'mao').projeto
  }
  novo.pedidos = p.pedidos.map((x) => (x.n === alvo.n ? { ...x, estado: 'desfeito', ligado: false } : x))
  novo.pendencias = p.pendencias
  novo.rev = p.rev + 1
  g.projeto = novo
  return { rev: novo.rev, projeto: novo, pedido: novo.pedidos.find((x) => x.n === alvo.n)!, recusadas: [] }
}
function refazer(g: Guardado, n: number | null): RespostaOps {
  const p = g.projeto
  const k = n === null ? g.refazer.length - 1 : g.refazer.findIndex((x) => x.n === n)
  if (k < 0) return { rev: p.rev, projeto: p, pedido: null, recusadas: [] }
  const [r] = g.refazer.splice(k, 1)
  const alvo = p.pedidos.find((x) => x.n === r.n)!
  // no fim da pilha volta tudo; no meio, refaz só as mudanças dele
  const novo: Projeto = k === g.refazer.length && n === null ? { ...structuredClone(r.depois), prox: p.prox, tmps: p.tmps } : aplicar(p, alvo.ops ?? [], alvo.por, { pedido: alvo.n }).projeto
  novo.pedidos = p.pedidos.map((x) => (x.n === alvo.n ? { ...x, estado: 'aplicado', ligado: true } : x))
  novo.pendencias = p.pendencias
  novo.rev = p.rev + 1
  g.projeto = novo
  return { rev: novo.rev, projeto: novo, pedido: novo.pedidos.find((x) => x.n === alvo.n)!, recusadas: [] }
}
const NOME: Record<string, string> = {
  zoom: 'Zoom', tremor: 'Tremor', congelar: 'Congelar', velocidade: 'Velocidade', replay: 'Replay', transicao: 'Transição', raiva: 'Raiva', continua: 'To be continued',
}
function resumoDe(g: Guardado, ops: Op[]): string {
  const op = ops[0], p = g.projeto
  const i = p.itens.find((x) => x.id === op.id)
  const nome = (x?: Partial<Item>) => (x?.tipo === 'texto' ? `Texto "${x.texto}"` : x?.tipo === 'midia' ? x.nome ?? 'Meme' : NOME[x?.tipo ?? ''] ?? 'Item')
  const onde = (v: unknown, s: unknown) => { const t = paraFinal(montarEdl(p, { fala: g.fala }), String(v), Number(s)); return t === null ? '' : ` em ${mm(t)}` }
  switch (op.op) {
    case 'texto.inserir': return `Texto "${op.texto}"${onde(op.video, op.inicio)}`
    case 'efeito.inserir': return `${NOME[String(op.tipo)]}${onde(op.video, op.inicio)}`
    case 'midia.inserir': return `${op.nome ?? 'Meme'}${onde(op.video, op.inicio)}`
    case 'item.mover': return `${nome(i)} movido${onde(op.video ?? i?.video, op.inicio)}`
    case 'item.ligar': return `${nome(i)} ${op.ligado ? 'ligado' : 'desligado'}`
    case 'item.apagar': return ops.length > 1 ? `${ops.length} itens apagados` : `${nome(i)} apagado`
    case 'item.copiar': return `${nome(i)} copiado`
    case 'trecho.cortar': return `Cortei ${seg(Number(op.fim) - Number(op.inicio))}${onde(op.video, op.inicio)}`
    case 'trecho.devolver': return `Devolvi ${seg(Number(op.fim) - Number(op.inicio))}`
    case 'trecho.dividir': return 'Vídeo dividido'
    case 'trecho.aparar': return 'Ponta do vídeo ajustada'
    case 'trecho.mover': return 'Pedaço do vídeo mudou de lugar'
    case 'fala.riscar': return `Risquei "${op.texto}"`
    case 'fala.devolver': return 'A palavra voltou'
    case 'pausas.definir': return op.jeito === 'cortar' ? 'Pausas cortadas' : op.jeito === 'acelerar' ? `Pausas aceleradas (${op.velocidade ?? p.pausas.velocidade}x)` : 'Pausas como foram gravadas'
    case 'musica.inserir': return `Música "${op.nome}"`
    case 'legenda.trocar': return `"${op.de}" virou "${op.para}" na legenda`
    case 'regra.definir': return 'Mudei o jeito da legenda'
    case 'projeto.renomear': return 'Nome do projeto trocado'
    default: return i ? `${nome(i)} mudou` : 'Projeto mudou'
  }
}
const mm = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`
const seg = (s: number) => `${Math.round(s)} s`

// ------------------------------------------------------------------ chat de exemplo
const norm = (t: string) => t.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^\p{L}\p{N}:$ ]/gu, ' ').replace(/\s+/g, ' ').trim()
function ocorrencias(g: Guardado, alvo: string) {
  const ws = norm(alvo).split(' ')
  const out: { video: string; inicio: number; fim: number; antes: string; achado: string; depois: string }[] = []
  for (const v of g.projeto.videos) {
    const ps = (g.fala[v.id]?.frases ?? []).flatMap((f) => f.palavras)
    for (let k = 0; k + ws.length <= ps.length; k++) {
      if (!ws.every((w, j) => norm(ps[k + j][2]) === w)) continue
      const f = k + ws.length - 1
      const t = (a: number, b: number) => ps.slice(Math.max(0, a), Math.max(0, b)).map((x) => x[2]).join(' ')
      out.push({ video: v.id, inicio: ps[k][0], fim: ps[f][1], antes: t(k - 3, k), achado: t(k, f + 1), depois: t(f + 1, f + 4) })
    }
  }
  return out
}
const tempoDito = (t: string) => { const m = /(\d+):(\d\d)/.exec(t); return m ? Number(m[1]) * 60 + Number(m[2]) : Number(t) }
type Agulha = { video: string; s: number } | null
const EXEMPLOS = [{ id: 'exemplo:escreve META BATIDA aqui', rotulo: 'escreve META BATIDA aqui' }, { id: 'exemplo:dá um zoom aqui', rotulo: 'dá um zoom aqui' }, { id: 'exemplo:bota uma risada aqui', rotulo: 'bota uma risada aqui' }]

function interpretar(g: Guardado, frase: string, ag: Agulha, selecionado: string | null): RespostaChat {
  const f = norm(frase), p = g.projeto
  const a = ag ?? { video: p.trechos[0].video, s: p.trechos[0].inicio }
  const e = montarEdl(p, { fala: g.fala })
  const final = (v: string, s: number) => paraFinal(e, v, s) ?? 0
  const feito = (ops: Op[], resumo: string, extra: Partial<RespostaChat> = {}): RespostaChat => ({ tipo: 'aplicado', resumo, ops, ir_para: ag, ...extra })
  let m: RegExpExecArray | null
  if (/^(desfaz|n era isso|nao era isso|volta)/.test(f)) return { tipo: 'controle', resumo: 'Desfazer o último pedido?', botoes: [{ id: 'desfazer', rotulo: 'Desfazer' }] }
  if (/^(gera|exporta|faz o video)/.test(f)) return { tipo: 'controle', resumo: 'Tudo pronto para gerar o vídeo.', botoes: [{ id: 'gerar', rotulo: 'Gerar vídeo' }] }
  if (/tudo que nao presta|suger/.test(f)) return { tipo: 'controle', resumo: 'Posso pôr ideias na lista. Cada uma tem Desfazer.', botoes: [{ id: 'sugerir', rotulo: 'Sugerir pra mim' }] }
  if (/o ?que (vc|voce) faz|ajuda/.test(f)) return { tipo: 'info', resumo: 'Eu ponho texto, zoom, meme, som e música, corto pedaços e mudo a legenda. É só dizer quando: "aqui", "em 1:20" ou "quando eu falar bora".' }
  if (/o ?que eu (ja )?pedi/.test(f)) return { tipo: 'info', resumo: `Você já fez ${p.pedidos.length} pedidos. A lista está em Pedidos.` }
  if (/placa|palavrao|endereco|voz do/.test(f) && /(tira|sem|mostra|poe a voz)/.test(f)) return { tipo: 'protegido', resumo: 'A placa fica borrada. Se isso não é placa, toque nela.', botoes: [{ id: 'nao_e_placa', rotulo: 'Não é placa' }] }
  if (/(tira|troca) o fundo|em ingles|divide em \d+ partes/.test(f)) return { tipo: 'nao_da', resumo: 'Isso ainda não dá. O que dá: texto, zoom, meme, música e cortar.', botoes: EXEMPLOS.slice(0, 2) }
  if (/^(quando|qnd) (eu|voce) falar$/.test(f)) return { tipo: 'completar', resumo: '', pergunta: 'Quando você falar o quê?', guardado: frase }
  if ((m = /(?:corta|tira) (?:de |do )?(\d+:\d\d) (?:a|ate|ao) (\d+:\d\d)/.exec(f))) {
    const [t0, t1] = [tempoDito(m[1]), tempoDito(m[2])]
    const x = paraOrigem(e, t0), y = paraOrigem(e, t1)
    if (!x || !y || x.video !== y.video || t1 <= t0) return { tipo: 'nao_achei', resumo: 'Esse pedaço passa de um vídeo para o outro. Peça um de cada vez.' }
    const ops: Op[] = [{ op: 'trecho.cortar', video: x.video, inicio: x.s, fim: y.s }]
    return t1 - t0 > 20 ? { tipo: 'confirmar', resumo: `Entendi assim: cortar de ${m[1]} a ${m[2]} (${seg(t1 - t0)}).`, ops } : feito(ops, `Cortei de ${m[1]} a ${m[2]} (${seg(t1 - t0)}).`)
  }
  if (/pausa/.test(f)) {
    const n = e.pausas.length
    if (/acelera/.test(f)) return feito([{ op: 'pausas.definir', jeito: 'acelerar', velocidade: 3 }], `${n} pausas aceleradas.`)
    return { tipo: 'escolher', resumo: '', pergunta: `Achei ${n} pausas. O que faço com elas?`, opcoes: [
      { id: 'o1', rotulo: 'Acelerar 3x', ops: [{ op: 'pausas.definir', jeito: 'acelerar', velocidade: 3 }] }, { id: 'o2', rotulo: 'Cortar', ops: [{ op: 'pausas.definir', jeito: 'cortar' }] }] }
  }
  if (/(grana|dinheiro|valor).*(verde|r\$)/.test(f)) {
    return feito([{ op: 'regra.definir', chave: 'legenda.dinheiro', valor: { cor: '#3EE58A', prefixo: true }, frase }], `${ocorrencias(g, 'trezentos').length + ocorrencias(g, 'duzentos').length} valores em verde, com R$.`,
      /sempre/.test(f) ? { regra: { chave: 'legenda.dinheiro', pergunta_cortes: true } } : {})
  }
  if (/legenda/.test(f)) {
    const tam = Number(p.regras.find((r) => r.chave === 'legenda.tamanho')?.valor ?? 100)
    if (/maior/.test(f)) return feito([{ op: 'regra.definir', chave: 'legenda.tamanho', valor: Math.min(200, tam + 20), frase }], 'Legenda maior.')
    if (/menor/.test(f)) return feito([{ op: 'regra.definir', chave: 'legenda.tamanho', valor: Math.max(40, tam - 20), frase }], 'Legenda menor.')
    if (/amarel/.test(f)) return feito([{ op: 'regra.definir', chave: 'legenda.cor', valor: '#FFD84D', frase }], 'Legenda amarela. O dinheiro continua verde.')
    if (/cima/.test(f)) return feito([{ op: 'regra.definir', chave: 'legenda.altura', valor: 58, frase }], 'Legenda mais para cima.')
    if (/tira|esconde/.test(f)) return { tipo: 'confirmar', resumo: 'Tirar a legenda só desta frase?', ops: [{ op: 'legenda.esconder', video: a.video, inicio: a.s, fim: a.s + 3, ligado: true }] }
  }
  if (/raiva da ia|sem internet/.test(f)) throw new ErroApi(500, 'O app teve um problema interno. Tente de novo.')
  // o que pôr
  const partes = f.split(/ e (?=treme|congela|zoom|da um zoom|bota|poe|coloca)/)
  if (partes.length > 1 && !/^(quando|qnd)/.test(f)) return { tipo: 'varios', resumo: '', partes: partes.map((x) => interpretar(g, x, ag, selecionado)) }
  const oque = (v: string, s: number, txt: string): { op: Op; nome: string } | null => {
    const t = norm(txt)
    const efeito = /raiva/.test(t) ? 'raiva' : /continued/.test(t) ? 'continua' : /zoom/.test(t) ? 'zoom' : /trem/.test(t) ? 'tremor' : /congela/.test(t) ? 'congelar' : /replay|repete/.test(t) ? 'replay' : /lenta|acelera/.test(t) ? 'velocidade' : null
    if (efeito) return { op: { op: 'efeito.inserir', tipo: efeito, video: v, inicio: s, ...(efeito === 'velocidade' ? { velocidade: /lenta/.test(t) ? 0.5 : 4 } : {}) }, nome: NOME[efeito] }
    const e1 = /(?:escreve|coloca|bota|poe|titulo)\s+(.+?)(?:\s+(?:aqui|agora|no comeco))?$/i.exec(txt.normalize('NFC'))
    const texto = e1?.[1]?.trim()
    return texto && !/risada|meme|som |musica/.test(t) ? { op: { op: 'texto.inserir', video: v, inicio: s, texto, ...(/r\$|\d/.test(t) ? { estilo: 'dinheiro' } : {}) }, nome: `"${texto}"` } : null
  }
  if ((m = /^(?:quando|qnd|na hora que) (?:eu |ele |voce )?(?:falar|falo|fala|disser|digo)(?: de)? (.+?) (coloca|bota|poe|escreve|da um|treme|congela)(.*)$/.exec(f))) {
    const dito = m[1]
    const resto = frase.slice(Math.max(0, frase.toLowerCase().search(/\b(coloca|bota|põe|poe|escreve|dá um|da um|treme|congela)\b/)))
    const os = ocorrencias(g, dito)
    if (!os.length) {
      const ouvindo = Object.values(preparoDe(g)).some((v) => v.fala.estado === 'fazendo')
      return ouvindo ? { tipo: 'esperando', resumo: 'Anotei. Ainda estou ouvindo o vídeo; coloco assim que achar.', guardado: frase } : { tipo: 'nao_achei', resumo: `Não achei "${dito}" na fala. Pare no ponto certo e diga "aqui".` }
    }
    const monta = (o: (typeof os)[number]) => oque(o.video, o.inicio, resto)
    const primeiro = monta(os[0])
    if (primeiro) {
      if (os.length === 1) return feito([primeiro.op], `Coloquei ${primeiro.nome} em ${mm(final(os[0].video, os[0].inicio))}.`, { ir_para: { video: os[0].video, s: os[0].inicio } })
      const opcoes: OpcaoChat[] = os.map((o, k) => ({ id: `o${k + 1}`, ...o, final: final(o.video, o.inicio), ops: [monta(o)!.op] }))
      return { tipo: 'escolher', resumo: '', pergunta: `Você fala "${dito}" ${os.length} vezes. Em qual?`, opcoes, todas: true }
    }
  }
  if (/risada|meme/.test(f)) {
    return { tipo: 'escolher', resumo: '', pergunta: 'Qual destas?', opcoes: ACERVO.filter((x) => x.ref.startsWith('risada')).map((x, k) => ({ id: `o${k + 1}`, rotulo: x.nome, url: x.url, midia: x.midia, ops: [{ op: 'midia.inserir', video: a.video, inicio: a.s, fim: a.s + (x.dur ?? 2), origem: x.origem, ref: x.ref, midia: x.midia, nome: x.nome }] })) }
  }
  if (/som de|barulho/.test(f)) {
    return { tipo: 'baixar', resumo: 'Ainda não há som de moeda neste PC.', opcoes: [{ id: 'o1', rotulo: 'Moeda caindo' }], ops: [{ op: 'midia.inserir', video: a.video, inicio: a.s, fim: a.s + 1.2, origem: 'pronto', ref: 'moeda', midia: 'som', nome: 'Moeda caindo', estado: 'esperando' }] }
  }
  const sel = p.itens.find((i) => i.id === selecionado) ?? p.itens[p.itens.length - 1]
  if (/^(mais|maior|menor|outra cor)/.test(f) && sel) {
    if (sel.tipo === 'texto') return feito([/outra cor/.test(f) ? { op: 'texto.mudar', id: sel.id, cor: '#FFD84D' } : { op: 'texto.mudar', id: sel.id, tamanho: Math.max(40, Math.min(250, (sel.tamanho ?? 100) + (/menor/.test(f) ? -20 : 20))) }], 'Mudei o último texto.')
    return feito([{ op: 'item.mover', id: sel.id, video: sel.video, inicio: sel.inicio, fim: sel.fim + 0.5 }], 'Meio segundo a mais.')
  }
  if (/^corta (isso|essa parte|aqui)/.test(f)) {
    const fr = g.fala[a.video]?.frases.find((x) => a.s <= x.fim) ?? { ini: a.s, fim: a.s + 3 }
    return { tipo: 'confirmar', resumo: `Entendi assim: cortar de ${mm(final(a.video, fr.ini))} a ${mm(final(a.video, fr.fim))} (${seg(fr.fim - fr.ini)}).`, ops: [{ op: 'trecho.cortar', video: a.video, inicio: fr.ini, fim: fr.fim }] }
  }
  const aqui = oque(a.video, a.s, frase)
  if (aqui) return feito([aqui.op], `Coloquei ${aqui.nome} em ${mm(final(a.video, a.s))}.`)
  return { tipo: 'nao_sei', resumo: CENARIO === 'sem-ia' ? 'Não entendi. Tente dizer o que pôr e quando.' : 'Não entendi sozinho. Quer que a IA leia?', botoes: [...(CENARIO === 'sem-ia' ? [] : [{ id: 'ia', rotulo: 'Pedir à IA' }]), ...EXEMPLOS] }
}
function aplicarResposta(g: Guardado, r: RespostaChat, frase: string, por: QuemFez = 'chat'): { resposta: RespostaChat; pendencia: string | null } {
  if (r.tipo === 'varios') {
    const partes = (r.partes ?? []).map((x) => {
      const y = aplicarResposta(g, x, frase, por)
      return { ...y.resposta, ...(y.pendencia ? { pendencia: y.pendencia } : {}) }
    })
    return { resposta: { ...r, partes }, pendencia: null }
  }
  if (r.tipo === 'aplicado' && r.ops?.length) {
    const s = mudar(g, r.ops, por, frase, r.resumo)
    return { resposta: s.pedido ? { ...r, pedido: s.pedido.n } : { tipo: 'nao_da', resumo: s.recusadas[0].motivo }, pendencia: null }
  }
  if (['confirmar', 'escolher', 'completar', 'esperando', 'baixar'].includes(r.tipo)) {
    const p = structuredClone(g.projeto)
    const n = p.prox?.n ?? 1, k = p.prox?.p ?? 1
    p.prox = { ...p.prox, n: n + 1, p: k + 1 }; p.rev++
    p.pedidos.push({ n, quando: new Date().toISOString().slice(0, 19), por, frase, resumo: r.resumo || r.pergunta || '', estado: r.tipo === 'esperando' ? 'esperando' : 'pendente', ligado: true, alvos: [] })
    p.pendencias.push({ id: `p${k}`, n, resposta: r })
    g.projeto = p
    return { resposta: r, pendencia: `p${k}` }
  }
  return { resposta: r, pendencia: null }
}
function responderCartao(g: Guardado, id: string, opcao: string, texto: string): RespostaPedido {
  const pend = g.projeto.pendencias.find((x) => x.id === id)
  if (!pend) throw new ErroApi(404, 'Esse pedido já foi respondido.')
  const { resposta: r, n } = pend
  const frase = g.projeto.pedidos.find((x) => x.n === n)?.frase ?? ''
  g.projeto = { ...structuredClone(g.projeto), pendencias: g.projeto.pendencias.filter((x) => x.id !== id), pedidos: g.projeto.pedidos.filter((x) => x.n !== n), rev: g.projeto.rev + 1 }
  const fim = (x: { resposta: RespostaChat; pendencia: string | null }): RespostaPedido => ({ rev: g.projeto.rev, projeto: g.projeto, ...x })
  if (opcao === 'nao') return fim({ resposta: { tipo: 'info', resumo: 'Certo, não mexi em nada. Diga de outro jeito.' }, pendencia: null })
  if (r.tipo === 'completar') return fim(aplicarResposta(g, interpretar(g, `${frase} ${texto || opcao}`, null, null), `${frase} ${texto || opcao}`))
  const ops = opcao === 'todas' ? (r.opcoes ?? []).flatMap((o) => o.ops ?? []) : r.opcoes?.find((o) => o.id === opcao)?.ops ?? r.ops ?? []
  const o1 = r.opcoes?.find((o) => o.id === opcao)
  const resumo = opcao === 'todas' ? `Coloquei em ${ops.length} lugares.` : r.tipo === 'baixar' ? 'Baixando. Entra no vídeo assim que chegar.' : r.tipo === 'confirmar' ? r.resumo.replace('Entendi assim: cortar', 'Cortei') : `Pronto${o1?.final !== undefined ? `, em ${mm(o1.final)}` : o1?.rotulo ? `: ${o1.rotulo}` : ''}.`
  const s = aplicarResposta(g, { tipo: 'aplicado', resumo, ops, ir_para: o1?.video ? { video: o1.video, s: o1.inicio ?? 0 } : null }, frase)
  if (r.tipo === 'baixar') setTimeout(() => {
    const p = structuredClone(g.projeto)
    p.itens.forEach((i) => { if (i.estado === 'esperando') i.estado = 'pronto' })
    p.rev++; g.projeto = p
  }, 3000)
  return fim(s)
}

// ------------------------------------------------------------------ acervo de mentira
function bipe(freq: number, dur: number, volume = 0.25): string {
  const taxa = 8000, n = Math.floor(taxa * dur), b = new Uint8Array(44 + n), v = new DataView(b.buffer)
  const t = (o: number, s: string) => [...s].forEach((c, k) => { b[o + k] = c.charCodeAt(0) })
  t(0, 'RIFF'); v.setUint32(4, 36 + n, true); t(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true)
  v.setUint32(24, taxa, true); v.setUint32(28, taxa, true); v.setUint16(32, 1, true); v.setUint16(34, 8, true); t(36, 'data'); v.setUint32(40, n, true)
  for (let k = 0; k < n; k++) b[44 + k] = 128 + 127 * volume * Math.sin((2 * Math.PI * freq * k) / taxa) * (1 - k / n) * (0.6 + 0.4 * Math.sin(k / 400))
  let s = ''
  for (const x of b) s += String.fromCharCode(x)
  return `data:audio/wav;base64,${btoa(s)}`
}
const cara = (c: string, boca: string) => `data:image/svg+xml;charset=utf-8,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><circle cx="50" cy="50" r="46" fill="${c}"/><circle cx="34" cy="40" r="6"/><circle cx="66" cy="40" r="6"/><path d="${boca}" fill="none" stroke="#111" stroke-width="6" stroke-linecap="round"/></svg>`)}`
const ACERVO: OpcaoAcervo[] = [
  { origem: 'meme', ref: 'risada1', nome: 'Risada', midia: 'som', dur: 1.6, url: bipe(520, 1.6), ganho_db: -3 },
  { origem: 'meme', ref: 'risada2', nome: 'Risada de plateia', midia: 'som', dur: 2, url: bipe(380, 2), ganho_db: -4 },
  { origem: 'meme', ref: 'risada3', nome: 'Rindo alto', midia: 'imagem', dur: 1.5, url: cara('#ffd23f', 'M28 58 Q50 88 72 58'), ganho_db: 0 },
  { origem: 'meme', ref: 'susto1', nome: 'Susto', midia: 'imagem', dur: 1.5, url: cara('#8ec5ff', 'M42 68 Q50 58 58 68'), ganho_db: 0 },
  { origem: 'som', ref: 'pop', nome: 'Pop', midia: 'som', dur: 0.1, url: bipe(900, 0.1), ganho_db: -4 },
  { origem: 'som', ref: 'ding', nome: 'Ding', midia: 'som', dur: 1.1, url: bipe(1320, 1.1), ganho_db: -6 },
  { origem: 'som', ref: 'whoosh', nome: 'Vento passando', midia: 'som', dur: 0.45, url: bipe(200, 0.45), ganho_db: -6 },
  { origem: 'emoji', ref: 'fogo', nome: 'Fogo', midia: 'imagem', dur: 1.5, url: cara('#ff8f3f', 'M30 62 H70') },
  { origem: 'emoji', ref: 'palmas', nome: 'Palmas', midia: 'imagem', dur: 1.5, url: cara('#ffe08a', 'M30 58 Q50 78 70 58') },
]
const PARA_BAIXAR: OpcaoAcervo[] = [{ origem: 'pronto', ref: 'moeda', nome: 'Moeda caindo', midia: 'som', dur: 1.2 }, { origem: 'meme', ref: 'grito', nome: 'Grito', midia: 'som', dur: 1.4 }]

// ------------------------------------------------------------------ preparo
function tiraDe(v: VideoProj, k: number): TiraMiniaturas {
  const passo_s = 2, h = 54, w = Math.round((h * v.w) / v.h / 2) * 2, n = Math.max(1, Math.ceil(v.dur / passo_s))
  const tons = ['#24435c', '#5c4424', '#2d5a49'], r = rng(k * 9 + 2)
  const quadros = Array.from({ length: n }, (_, i) => `<g transform="translate(${i * w})"><rect width="${w}" height="${h}" fill="${tons[k % 3]}"/><rect y="${(26 + r() * 6).toFixed(0)}" width="${w}" height="30" fill="#1b1d21"/><circle cx="${(r() * w).toFixed(0)}" cy="${(8 + r() * 12).toFixed(0)}" r="4" fill="#e8c37a"/><rect x="${w - 1}" width="1" height="${h}" fill="#0008"/></g>`).join('')
  return { url: `data:image/svg+xml;charset=utf-8,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="${n * w}" height="${h}">${quadros}</svg>`)}`, passo_s, w, h, n }
}
const tiras = new Map<string, TiraMiniaturas>()
function preparoDe(g: Guardado): Preparo {
  const passou = (Date.now() - g.criado) / 1000
  return Object.fromEntries(g.projeto.videos.map((v, k) => {
    const chave = `${g.projeto.id}:${v.id}`
    if (!tiras.has(chave)) tiras.set(chave, tiraDe(v, k))
    const base = { arquivo: v.sumiu ? 'sumiu' as const : 'ok' as const, onda: 'ok' as const, original: { url: MIDIA ? `${MIDIA}${v.id}.mp4` : null }, ...(BASE && MIDIA ? { som: { url: `${MIDIA}${v.id}.m4a` } } : {}), tira: tiras.get(chave) }
    if (CENARIO === 'erro' && k === 0 && !g.consertado) return [v.id, { ...base, fala: { estado: 'ok' as const }, placas: { estado: 'ok' as const }, base: { estado: 'erro' as const, url: null, erro: 'Não consegui preparar a prévia deste vídeo.' } }]
    if (CENARIO === 'preparando' || g.projeto.id !== 'exemplo') {
      const f = Math.min(1, Math.max(0, passou - k * 10) / 14)      // um vídeo depois do outro
      const fala = Math.min(1, f * 1.6)
      const estado = (x: number) => (x >= 1 ? 'ok' as const : x <= 0 ? 'fila' as const : 'fazendo' as const)
      return [v.id, { ...base, fala: { estado: g.fala[v.id]?.estado === 'sem_fala' && fala >= 1 ? 'sem_fala' as const : estado(fala), ate_s: v.dur * fala }, placas: { estado: estado(f), ate_s: v.dur * f }, base: { estado: estado(f), url: f >= 1 ? urlBase(v.id) : null, ate_s: v.dur * f } }]
    }
    const semFala = g.fala[v.id]?.estado === 'sem_fala'
    return [v.id, { ...base, fala: { estado: semFala ? 'sem_fala' as const : 'ok' as const }, placas: { estado: 'ok' as const }, base: { estado: 'ok' as const, url: urlBase(v.id) } }]
  }))
}
/** Enquanto "ouve", só existe a fala até onde já ouviu. */
function falaAteAgora(g: Guardado): Fala {
  const pr = preparoDe(g)
  return Object.fromEntries(Object.entries(g.fala).map(([v, f]) => {
    const e = pr[v]?.fala
    if (!e || e.estado === 'ok' || e.estado === 'sem_fala') return [v, f]
    const ate = e.ate_s ?? 0
    return [v, { estado: 'ouvindo' as const, ate_s: ate, frases: f.frases.filter((x) => x.fim <= ate), pausas: f.pausas.filter((x) => x.fim <= ate) }]
  }))
}
function andarTrabalhos(g: Guardado) {
  if (g.render?.estado === 'gerando') {
    const pr = Math.min(1, (g.render.progresso ?? 0) + 0.08)
    if (teste.falharGerar && pr > 0.3) g.render = { ...g.render, estado: 'erro', mensagem: 'O disco encheu no meio. Libere espaço e tente de novo.' }
    else if (pr >= 1) { g.render = { ...g.render, estado: 'pronto', progresso: 1, eta_s: 0 }; g.projeto = { ...g.projeto, rev_gerada: g.render.rev ?? g.projeto.rev } }
    else g.render = { ...g.render, progresso: pr, eta_s: Math.round((1 - pr) * 90) }
  }
  if (g.janela?.estado === 'fazendo') {
    const pr = (g.janela.progresso ?? 0) + 0.34
    g.janela = pr >= 1 ? { ...g.janela, estado: 'pronta', progresso: 1, url: MIDIA ? `${MIDIA}janela.mp4` : null } : { ...g.janela, progresso: pr }
  }
}

// ------------------------------------------------------------------ rotas
const pedidosIA = new Map<string, { g: string; frase: string; agulha: Agulha; desde: number; cancelado?: boolean; feito?: RespostaPedido }>()
export async function responderDestaq(metodo: string, caminho: string, corpo?: unknown): Promise<unknown> {
  await new Promise((r) => setTimeout(r, teste.atraso ?? 60 + Math.random() * 90))
  if (teste.offline) throw new ErroApi(0, MSG_SEM_CONEXAO)
  const mapa = todos()
  const r = await tratar(mapa, metodo, caminho, corpo as Record<string, never>)
  gravar(mapa)
  return structuredClone(paraTela(r))
}
async function tratar(mapa: Map<string, Guardado>, metodo: string, caminho: string, corpo: Record<string, never>): Promise<unknown> {
  const [rota, qs] = caminho.split('?')
  const q = new URLSearchParams(qs ?? '')
  if (rota === '/api/destaq' && metodo === 'GET') {
    const projetos: ResumoProjeto[] = [...mapa.values()].filter((g) => !g.excluido).map((g, k) => ({
      id: g.projeto.id, nome: g.projeto.nome, quando: g.projeto.pedidos[g.projeto.pedidos.length - 1]?.quando ?? new Date(g.criado).toISOString(), dur: montarEdl(g.projeto, { fala: g.fala }).total_final,
      miniatura: miniatura(k + 2, g.projeto.formato === 'vertical'), progresso: g.render?.progresso, estado: g.render?.estado === 'gerando' ? 'gerando' : g.render?.estado === 'pronto' ? 'pronto' : g.render?.estado === 'erro' ? 'erro' : Object.values(preparoDe(g)).some((v) => v.base.estado === 'fazendo') ? 'preparando' : 'editando', pronto: g.render?.estado === 'pronto',
    }))
    return { projetos: projetos.reverse() }
  }
  if (rota === '/api/destaq' && metodo === 'POST') {
    const n = corpo as unknown as NovoProjeto
    const nomes = [...n.arquivos, ...n.links]
    if (!nomes.length) throw new ErroApi(400, 'Escolha pelo menos um vídeo.')
    const id = `novo-${mapa.size + 1}-${Date.now().toString(36)}`
    const videos = nomes.map((x, k) => video(`V${k + 1}`, x.split(/[\\/]/).pop() || `Vídeo ${k + 1}`, 60 + k * 20, 1080, 1920, `2026-12-20T1${k % 10}:00:00`))
    const g = registro(novoProjeto(id, n.nome || 'Projeto novo', videos, n.formato), falaPronta(videos))
    g.projeto.canal = n.canal
    mapa.set(id, g)
    return { id }
  }
  if (rota === '/api/escolher_videos') {
    if (teste.semJanela) throw new ErroApi(404, 'Não encontrado.')
    const nomes: [string, number, string][] = [['20261220_1830.mp4', 38, '2026-12-20T18:30:02'], ['20261220_0803.mp4', 82, '2026-12-20T08:03:11'], ['GH010584.MP4', 64, '2026-12-20T10:12:40']]
    return { arquivos: nomes.slice(0, (corpo as { um?: boolean })?.um ? 1 : 3).map(([nome, dur, gravado_em], k) => ({ caminho: `D:\\Videos\\celular\\${nome}`, nome, tamanho: 9e8 - k * 2.1e8, gravado_em, dur, vertical: k < 2, miniatura_url: miniatura(k + 4, k < 2) })) }
  }
  if (rota === '/api/destaq/acervo') {
    const t = norm(q.get('q') ?? ''), midia = q.get('midia')
    const serve = (x: OpcaoAcervo) => (!midia || (midia === 'som' ? x.midia === 'som' : x.midia !== 'som')) && (!t || norm(x.nome).includes(t) || x.ref.includes(t))
    return { q: q.get('q') ?? '', opcoes: ACERVO.filter(serve), para_baixar: PARA_BAIXAR.filter(serve), reserva: t ? ACERVO.filter((x) => x.origem === 'emoji').slice(0, 2) : [], enviar: true }
  }
  let r = /^\/api\/destaq\/ia\/([^/]+)$/.exec(rota)
  if (r) {
    const x = pedidosIA.get(r[1])
    if (!x) throw new ErroApi(404, 'Esse pedido à IA não existe mais.')
    if (metodo === 'DELETE') { x.cancelado = true; return { ok: true } }
    if (x.cancelado) return { id: r[1], estado: 'cancelado' } satisfies PedidoIA
    if (Date.now() - x.desde < 2500) return { id: r[1], estado: 'fazendo' } satisfies PedidoIA
    const g = mapa.get(x.g)!, a = x.agulha ?? { video: g.projeto.trechos[0].video, s: 1 }
    x.feito ??= { rev: 0, projeto: g.projeto, ...aplicarResposta(g, { tipo: 'confirmar', resumo: 'Entendi assim: um zoom e o texto "OLHA ISSO" neste ponto.', ops: [{ op: 'efeito.inserir', tipo: 'zoom', video: a.video, inicio: a.s }, { op: 'texto.inserir', video: a.video, inicio: a.s, texto: 'OLHA ISSO' }] }, x.frase, 'ia') }
    return { id: r[1], estado: 'pronto', resposta: x.feito.resposta, pendencia: x.feito.pendencia } satisfies PedidoIA
  }
  r = /^\/api\/destaq\/([^/]+)(?:\/(.*))?$/.exec(rota)
  if (!r) throw new ErroApi(404, 'Não encontrado.')
  const g = mapa.get(decodeURIComponent(r[1])), sub = r[2] ?? ''
  if (!g || (g.excluido && sub !== 'restaurar')) throw new ErroApi(404, 'Este projeto não existe mais.')
  const ok = (x: RespostaOps) => x
  if (!sub && metodo === 'GET') {
    return { projeto: g.projeto, preparo: preparoDe(g), protecoes: [{ id: 'placa', ligada: true }, { id: 'bipe', ligada: true }], ia: { pode: CENARIO !== 'sem-ia', modelo: 'IA paga' }, previa_original: true } satisfies AbrirProjeto
  }
  if (!sub && metodo === 'DELETE') { g.excluido = true; return { ok: true } }
  if (sub === 'restaurar') { g.excluido = false; return { ok: true } }
  if (sub === 'estado') {
    andarTrabalhos(g)
    return { rev: g.projeto.rev, projeto: Number(q.get('rev')) === g.projeto.rev ? null : g.projeto, preparo: preparoDe(g), render: g.render, janela: g.janela } satisfies EstadoProjeto
  }
  if (sub === 'ops') {
    const c = corpo as unknown as { uid: string; rev_base: number; por: QuemFez; grupo: string | null; ops: Op[] }
    if (g.uids[c.uid] !== undefined) return { rev: g.projeto.rev, projeto: g.projeto, pedido: g.projeto.pedidos.find((x) => x.n === g.uids[c.uid]) ?? null, recusadas: [], avisos: [] }
    const recusar = CENARIO === 'recusada' && c.ops[0]?.op === 'item.mover'
    if (recusar) return { rev: g.projeto.rev, projeto: g.projeto, pedido: null, recusadas: [{ i: 0, motivo: 'O texto já tinha sido apagado.' }] }
    const s = mudar(g, c.ops, c.por, '', resumoDe(g, c.ops), c.grupo)
    if (s.pedido) g.uids[c.uid] = s.pedido.n
    return ok(s)
  }
  if (sub === 'desfazer') return ok(desfazer(g, (corpo as { n?: number | null })?.n ?? null))
  if (sub === 'refazer') return ok(refazer(g, (corpo as { n?: number | null })?.n ?? null))
  if (sub === 'chat') {
    const c = corpo as unknown as { frase: string; agulha: Agulha; selecionado: string | null }
    const pend = [...g.projeto.pendencias].reverse().find((x) => x.resposta.tipo === 'completar')
    if (pend) return responderCartao(g, pend.id, 'texto', c.frase)
    const x = aplicarResposta(g, interpretar(g, c.frase, c.agulha, c.selecionado), c.frase)
    return { rev: g.projeto.rev, projeto: g.projeto, ...x } satisfies RespostaPedido
  }
  if (sub.startsWith('chat/')) {
    const c = corpo as unknown as { opcao: string; texto: string }
    return responderCartao(g, decodeURIComponent(sub.slice(5)), c.opcao, c.texto)
  }
  if (sub === 'sugerir') {
    const os = [...ocorrencias(g, 'caraca'), ...ocorrencias(g, 'trezentos')].slice(0, 5)
    let ult: RespostaOps = { rev: g.projeto.rev, projeto: g.projeto, pedido: null, recusadas: [] }
    const alvos: string[] = []
    os.forEach((o, k) => {
      ult = mudar(g, [k % 2 ? { op: 'texto.inserir', video: o.video, inicio: o.inicio, texto: 'OLHA ISSO' } : { op: 'efeito.inserir', tipo: 'zoom', video: o.video, inicio: o.inicio, intensidade: 'suave' }], 'sugestao', '', k % 2 ? `Texto "OLHA ISSO" em ${mm(o.inicio)}` : `Zoom suave em ${mm(o.inicio)}`)
      alvos.push(...(ult.pedido?.alvos ?? []))
      const motivo = k % 2 ? 'falou de um jeito forte' : 'falou mais alto'
      g.projeto = { ...g.projeto, itens: g.projeto.itens.map((i) => (ult.pedido?.alvos.includes(i.id) ? { ...i, motivo } : i)) }
    })
    return { ...ult, projeto: g.projeto, pedido: ult.pedido ? { ...ult.pedido, alvos, resumo: `Coloquei ${alvos.length} ideias na lista, cada uma com Desfazer. As de cortar esperam você confirmar.` } : null } satisfies RespostaOps
  }
  if (sub === 'legenda.ass') return assDeExemplo(g.projeto, falaAteAgora(g))
  if (sub === 'fala') return falaAteAgora(g)
  if (sub === 'janela') {
    if (metodo === 'DELETE') { g.janela = null; return { ok: true } }
    const c = corpo as unknown as { em: number; dur: number }
    g.janela = { geracao: (g.janela?.geracao ?? 0) + 1, estado: 'fazendo', progresso: 0, de: Math.max(0, c.em - 2), ate: Math.max(0, c.em - 2) + c.dur }
    return { geracao: g.janela.geracao }
  }
  if (sub === 'preparar') { g.consertado = true; return { ok: true } }
  if (sub === 'gerar' && (corpo as { a_noite?: boolean })?.a_noite) { g.render = { estado: 'fila', progresso: 0, rev: g.projeto.rev, mensagem: 'Vai gerar hoje à 01:00.' }; return { ok: true } }
  if (sub === 'gerar') { g.render = { estado: 'gerando', progresso: 0, eta_s: 90, rev: g.projeto.rev }; return { ok: true } }
  if (sub === 'ia/estimar') return { usd: 0.0006, usd_max: 0.0012, texto: 'menos de 1 centavo', modelo: 'IA paga', envio: 'O seu pedido e as frases perto deste ponto do vídeo. Nenhuma imagem e nenhum som.' }
  if (sub === 'ia') {
    const c = corpo as unknown as { frase: string; agulha: Agulha }
    const id = `ia${pedidosIA.size + 1}`
    pedidosIA.set(id, { g: g.projeto.id, frase: c.frase, agulha: c.agulha, desde: Date.now() })
    return { pedido: id }
  }
  if (sub === 'religar') {
    const c = corpo as unknown as { video: string }
    g.projeto = { ...g.projeto, rev: g.projeto.rev + 1, videos: g.projeto.videos.map((v) => (v.id === c.video ? { ...v, sumiu: false } : v)) }
    return { ok: true }
  }
  throw new ErroApi(404, 'Não encontrado.')
}
