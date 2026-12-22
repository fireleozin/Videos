// Destaq Cut no modo de exemplo (npm run dev:mock ou ?mock=1): o projeto vive na memória e o chat reconhece umas 25 frases,
// o bastante para ver todos os tipos de resposta. Cenários na URL (ficam lembrados na aba):
//   ?cenario=destaq-vazio | destaq-preparando | destaq-longo | destaq-erro | destaq-recusada | destaq-sem-ia | destaq-sumiu
//           | destaq-limpo | destaq-horizontal | destaq-muitos
//           | destaq-ocupado (a 1ª mudança encontra o app ocupado duas vezes)
//           | destaq-disco (507 em toda mudança até __destaq.discoCheio = false) | destaq-apagados (dois na lixeira)
//           | destaq-fala-erro (o app não conseguiu ouvir o V1 até "ouvir de novo") | destaq-borrao (seguindo, depois perdeu)
//           | destaq-borrao-paradas (três borrões e os quatro motivos de parada) | destaq-celular-som (um .m4a vem junto)
//   ?guardar=1      o projeto fica no navegador (recarregar e abrir duas janelas veem o mesmo)
//   ?midia=/pasta/  vídeos de verdade: /pasta/V1.mp4, /pasta/V2.mp4… (testes de navegador). A base vem como no app, só em
//                   partes de 60 s, sem som: /pasta/V1-base-0.mp4 (0 a 60 s), V1-base-1.mp4…; a voz é /pasta/V1.m4a
//   ?base=inteira   a base num arquivo só, sem som: /pasta/V1-base.mp4 (e a voz em V1.m4a)      ?base=video   a base é o próprio V1.mp4
// Nos testes: window.__destaq.offline = true finge o app fechado; .atraso = ms por pedido.
import { ErroApi, MSG_SEM_CONEXAO } from './client'
import { miniatura } from './mock'
import { DUR_PADRAO, aplicar } from '../lib/destaq/ops.ts'
import { montarEdl, paraFinal, paraOrigem, pausasDaFala } from '../lib/destaq/edl.ts'
import { FaltaVerCusto } from './destaq'
import type { VideoPronto } from './destaq'
import { assDeExemplo } from './destaqMockAss'
import type {
  AbrirProjeto, ArquivoCelular, BotaoChat, CelularAberto, EstadoCelular, EstadoJanela, EstimativaIA, EstadoProjeto, EstadoRender, Fala, FraseFala, Item, NovoProjeto, Op, OpcaoAcervo, OpcaoChat, Palavra, Pedido, PedidoGuardado, PedidoIA, Preparo, PreparoVideo, PrevisaoGerar, ProjetoApagado, QuadroDesfoque,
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
const BASE = ({ '1': 'inteira', inteira: 'inteira', video: 'video' } as const)[lembrado('base')] ?? 'partes'
const PARTE = 60
/** A base pronta até `ate` segundos (`fim` = o vídeo inteiro). `versoes`: parte refeita troca de endereço. */
function baseAte(v: VideoProj, ate: number, versoes: Record<string, number> = {}): Pick<PreparoVideo['base'], 'partes' | 'url'> {
  if (!MIDIA || BASE !== 'partes') return { partes: [], url: MIDIA && ate >= v.dur ? `${MIDIA}${v.id}${BASE === 'inteira' ? '-base' : ''}.mp4` : null }
  const partes = Array.from({ length: Math.ceil(v.dur / PARTE) }, (_, k) => {
    const n = versoes[`${v.id}:${k}`]
    return { de: k * PARTE, ate: Math.min(v.dur, (k + 1) * PARTE), url: `${MIDIA}${v.id}-base-${k}.mp4${n ? `?v=${n}` : ''}` }
  })
  return { partes: partes.filter((x) => x.ate <= ate + 1e-6), url: null }
}
const teste: { offline: boolean; atraso: number | null; semJanela?: boolean; falharGerar?: boolean; falharBaixar?: boolean
  /** os próximos n pedidos respondem 503 */
  ocupado?: number
  /** 507 em toda mudança enquanto for true */
  discoCheio?: boolean
  /** o próximo borrão que anda perde o alvo */
  perderAlvo?: boolean
  /** por que o próximo borrão que anda para, sem perder o alvo; o celular manda também um som */
  parada?: 'saiu' | 'troca' | 'limite'; somDoCelular?: boolean
  /** o último `em` que veio no /estado, e se a última geração foi no modo seguro */
  em?: string | null; seguro?: boolean
  previsao?: PrevisaoGerar
  /** só para os testes: a próxima resposta do chat e o que o microfone ouviu */
  resposta?: RespostaChat; ditado?: { texto: string; aviso: string | null }
  /** o que o próximo "Não era isso" oferece no mesmo cartão; quantas vezes o microfone foi aquecido; ms que o ditado leva */
  alternativas?: OpcaoChat[]; aquecido?: number; demoraDitado?: number
  /** o app fecha enquanto a IA lê o próximo pedido: ele foi cobrado, e a resposta se perdeu */
  fecharNaIA?: boolean } = { offline: false, atraso: null, discoCheio: CENARIO === 'disco' }
if (typeof window !== 'undefined') (window as unknown as { __destaq: typeof teste }).__destaq = teste

// ------------------------------------------------------------------ dados inventados
const FRASES = [
  'bora começar mais um dia', 'hoje a meta é bater trezentos conto', 'peguei a primeira entrega agora cedo', 'o cara do posto não tinha troco',
  'mano olha esse movimento', 'deu mais de duzentos reais já', 'caraca quase que ele bate', 'vou parar pra tomar um café', 'a moça esqueceu o celular no banco',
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

interface Guardado { projeto: Projeto; fala: Fala; criado: number; render: EstadoRender | null; janela: EstadoJanela | null; refazer: { n: number; depois: Projeto }[]; fotos: Record<number, Projeto>; uids: Record<string, number>; feitos?: Record<string, { pedido?: number | null; resposta?: RespostaChat; pendencia?: string | null }>; excluido?: boolean; excluidoEm?: number; consertado?: boolean; /** quando pediram para ouvir de novo o V1 */ ouvirDeNovo?: number; /** ordem do preparo */ ordem?: string[]; /** quando acaba o que o app termina sozinho */ terminaEm?: number; /** borrão → desde quando segue, e o caminho achado */ seguindo?: Record<string, number>; trilhas?: Record<string, QuadroDesfoque[]>; seguro?: boolean; /** o que se ouviu das narrações, e desde quando */ gravacoes?: Record<string, { desde: number; frases: FraseFala[]; dur: number }>; chegou?: Record<string, number>; versoes?: Record<string, number> }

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
  return [v.id, { estado: 'ok' as const, ate_s: v.dur, frases, pausas: pausasDaFala(frases.flatMap((f) => f.palavras), 0.7, v.dur) }]
}))

function criarExemplo(): Guardado {
  const h = CENARIO === 'horizontal'
  const [w, a] = h ? [3840, 2160] : [1080, 1920]
  const videos = [
    video('V1', 'GH010584.MP4', 82, w, a, '2026-12-20T08:03:11'),
    video('V2', '20261220_1012.mp4', 64, w, a, '2026-12-20T10:12:40', CENARIO === 'sumiu'),
    video('V3', '20261220_1830.mp4', 38, w, a, '2026-12-20T18:30:02'),
  ]
  const g = registro(novoProjeto('exemplo', 'Vídeo de sexta', videos, h ? 'horizontal' : 'vertical'), falaPronta(videos, ['V3']))
  if (CENARIO === 'borrao') mudar(g, [{ op: 'desfoque.inserir', video: 'V1', s: 4, x: 0.35, y: 0.55, w: 0.3, h: 0.12, segue: true, motivo: 'placa' }], 'mao', '', 'Borrei uma parte da imagem')
  if (CENARIO === 'borrao-paradas') {
    const caixa = { op: 'desfoque.inserir' as const, w: 0.3, h: 0.12, segue: true }
    mudar(g, [{ ...caixa, video: 'V1', s: 4, x: 0.35, y: 0.55, motivo: 'placa' }, { ...caixa, video: 'V1', s: 20, x: 0.5, y: 0.25, motivo: 'rosto' }, { ...caixa, video: 'V2', s: 10, x: 0.2, y: 0.6, motivo: 'placa' }], 'mao', '', 'Borrei três partes da imagem')
    // o caminho já foi procurado: os quatro motivos, e duas paradas no mesmo borrão
    const achado: Partial<Projeto['desfoques'][number]>[] = [
      { inicio: 2, fim: 14, estado: 'pronto', paradas: [{ s: 8, motivo: 'saiu' }, { s: 14, motivo: 'troca' }] },
      { inicio: 18, fim: 26, estado: 'perdeu', paradas: [{ s: 26, motivo: 'perdeu' }] }, { inicio: 0, fim: 40, estado: 'pronto', paradas: [{ s: 40, motivo: 'limite' }] },
    ]
    g.projeto = { ...g.projeto, desfoques: g.projeto.desfoques.map((d, k) => ({ ...d, ...achado[k] })) }
  }
  if (['limpo', 'preparando', 'fala-erro', 'borrao', 'borrao-paradas', 'celular-som'].includes(CENARIO)) return g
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
  const g = registro(novoProjeto('exemplo', 'Dia inteiro de gravação', videos), falaPronta(videos, [], 0.4))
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
  if (CENARIO === 'apagados' && lotes.size === 1) for (const [k, nome, dias] of [[1, 'Passeio de madrugada', 2], [2, 'Teste da GoPro', 29]] as const) {
    const v = [video('V1', `GH01070${k}.MP4`, 70, 1080, 1920, '2026-12-01T10:00:00')]
    lotes.set(`a${k}`, { ...registro(novoProjeto(`a${k}`, nome, v), falaPronta(v)), excluido: true, excluidoEm: Date.now() - dias * 86400000 })
  }
  return lotes
}
function gravar(m: Map<string, Guardado>) { lotes = m; if (GUARDAR) try { localStorage.setItem(CHAVE, JSON.stringify([...m])) } catch { /* cheio */ } }

// ------------------------------------------------------------------ mudar, desfazer, refazer
function semHistorico(p: Projeto): Projeto { return { ...structuredClone(p), pedidos: [], pendencias: [] } }
/** O projeto como a tela recebe: sem o miolo dos pedidos e sem as anotações internas (igual a ops.publico, do servidor). */
const pedidoPublico = ({ ops: _o, inversas: _i, vez: _v, ...x }: Pedido): Pedido => x
function pontoDe(x: Pedido, p: Projeto): Pedido['ponto'] {
  const acha = (id: unknown) => p.itens.find((i) => i.id === id) ?? p.trechos.find((t) => t.id === id)
  for (const o of x.ops ?? []) {
    const it = acha(o.id), t = acha(o.trecho), video = o.video ?? it?.video ?? t?.video, s = o.inicio ?? o.s ?? o.em ?? it?.inicio ?? t?.inicio
    if (typeof video === 'string' && typeof s === 'number') return { video, s }
  }
  const nasceu = x.alvos.map(acha).find(Boolean)
  return nasceu ? { video: nasceu.video, s: nasceu.inicio } : null
}
/** Um efeito pronto de tela cheia, com fundo preto que some (fumaça): o servidor diz como misturar. */
const comModo = (i: Item): Item => (i.tipo === 'midia' && i.midia !== 'som' && i.origem && i.ref ? { ...i, ...(i.ref === 'fumaca' ? { modo: 'screen', tela_cheia: true } : { modo: i.origem === 'emoji' ? 'alfa' : 'cartao', tela_cheia: false }) } : i)
const publico = ({ prox: _p, tmps: _t, ...p }: Projeto): Projeto => ({
  ...p, fps: (p.videos.find((v) => v.id === p.trechos[0]?.video)?.fps ?? 30) >= 50 ? 60 : 30, itens: p.itens.map(comModo),
  pedidos: p.pedidos.map((x) => ({ ...pedidoPublico(x), ponto: pontoDe(x, p), oculto: x.por === 'mao' && !!x.ops?.length && x.ops.every((o) => o.op === 'item.ligar') })),
})
/** Um corte que não muda nada ao ser desfeito ou refeito: outro passa por cima. */
const avisoDoCorte = (x: Pedido, antes: Projeto, novo: Projeto, texto: string) =>
  (x.ops?.some((o) => o.op === 'trecho.cortar') && JSON.stringify(antes.trechos) === JSON.stringify(novo.trechos) ? [{ i: 0, texto }] : [])
/** Os arquivos que faltam chegam em 3 s (ou não chegam: __destaq.falharBaixar). */
function baixar(g: Guardado) {
  if (!g.projeto.itens.some((i) => i.estado === 'esperando')) return
  setTimeout(() => {
    const estado = teste.falharBaixar ? 'erro' as const : 'pronto' as const
    g.projeto = { ...g.projeto, rev: g.projeto.rev + 1, itens: g.projeto.itens.map((i) => (i.estado === 'esperando' ? { ...i, estado } : i)) }
  }, 3000)
}
/** O que o app termina sozinho pouco depois da resposta: a emenda no ponto quieto e o lugar do meme em "auto". */
const VOLTA_S = 1
const semLugar = (i: Item) => i.tipo === 'midia' && i.midia !== 'som' && (i.pos?.modo ?? 'auto') === 'auto' && i.pos?.x_pct === undefined
const SEGUIR_S = 2.5
/** O caminho é de um borrão E do alvo marcado nele: outra área, outro caminho (vale também ao desfazer). */
const doAlvo = (d: Projeto['desfoques'][number]) => [d.id, d.x, d.y, d.w, d.h, d.s].join(':')
const faltaPouco = (p: Projeto) => p.riscos.some((r) => !r.emenda) || p.itens.some(semLugar)
/** Quanto falta para o app terminar algo sozinho. Vem nas respostas e no /estado até acabar. */
function terminarDepois(g: Guardado): { voltar_em_s?: number } {
  const agora = Date.now(), prazos: number[] = []
  if (faltaPouco(g.projeto)) prazos.push(g.terminaEm ??= agora + VOLTA_S * 1000)
  for (const d of g.projeto.desfoques) if (d.estado === 'seguindo') prazos.push(((g.seguindo ??= {})[doAlvo(d)] ??= agora) + SEGUIR_S * 1000)
  return prazos.length ? { voltar_em_s: Math.round(Math.max(0, Math.min(...prazos) - agora) / 10) / 100 + 0.2 } : {}
}
/** Põe no projeto o que já deu tempo de terminar (roda no começo de cada pedido). */
function terminar(g: Guardado) {
  const agora = Date.now(), p = g.projeto, pe = p.formato === 'vertical'
  if (g.terminaEm && agora >= g.terminaEm) {
    delete g.terminaEm
    if (faltaPouco(p)) g.projeto = {
      ...p, rev: p.rev + 1, riscos: p.riscos.map((r) => (r.emenda ? r : { ...r, emenda: [Math.max(0, r.inicio - 0.02), r.fim + 0.02] })),
      itens: p.itens.map((i) => (semLugar(i) ? { ...i, pos: { modo: 'auto', x_pct: pe ? 64 : 80, y_pct: pe ? 42 : 34, larg_pct: i.pos?.larg_pct ?? (i.origem === 'emoji' ? (pe ? 26 : 14) : pe ? 40 : 26) } } : i)),
    }
  }
  for (const d of g.projeto.desfoques) {
    if (d.estado !== 'seguindo' || agora < (g.seguindo?.[doAlvo(d)] ?? agora) + SEGUIR_S * 1000) continue
    const perdeu = teste.perderAlvo ?? (CENARIO === 'borrao' && d.id === 'd1' && d.s === 4), para = perdeu ? 'perdeu' as const : teste.parada, s = d.s ?? d.inicio, dur = g.projeto.videos.find((v) => v.id === d.video)?.dur ?? d.fim
    const jaTinha = g.trilhas?.[doAlvo(d)]        // só esticou: o tempo é o que a pessoa pôs
    const inicio = jaTinha ? d.inicio : Math.max(0, Math.min(d.inicio, s - 2)), fim = jaTinha ? d.fim : Math.min(dur, para ? s + 2 : Math.max(d.fim, s + 6))
    teste.perderAlvo = teste.parada = undefined
    // o alvo de mentira anda devagar para a direita, sempre dentro do quadro
    const n = Math.max(1, Math.ceil((fim - inicio) / 0.25))
    ;(g.trilhas ??= {})[doAlvo(d)] = Array.from({ length: n + 1 }, (_, k): QuadroDesfoque => { const t = Math.min(fim, inicio + k * 0.25); return [t, Math.min(1 - d.w, Math.max(0, d.x + (t - s) * 0.02)), d.y, d.w, d.h] })
    delete g.seguindo?.[doAlvo(d)]
    g.projeto = { ...g.projeto, rev: g.projeto.rev + 1, desfoques: g.projeto.desfoques.map((x) => (x.id === d.id ? { ...x, inicio, fim, estado: perdeu ? 'perdeu' : 'pronto', paradas: para ? [{ s: fim, motivo: para }] : [] } : x)) }
  }
}
/** O caminho do borrão no quadro do projeto. Aqui a filmagem e o projeto têm o mesmo formato: as frações são as mesmas. */
function quadrosDe(g: Guardado | undefined, d: Projeto['desfoques'][number]): QuadroDesfoque[] {
  const t = g?.trilhas?.[doAlvo(d)]?.filter((q) => q[0] >= d.inicio - 0.01 && q[0] <= d.fim + 0.01)
  return t?.length ? t : [[d.inicio, d.x, d.y, d.w, d.h], [d.fim, d.x, d.y, d.w, d.h]]
}
/** A conta do tempo, com a marca que diz quando ela mudou. */
function tempoDe(g: Guardado | undefined, p: Projeto) {
  const { pausas: _q, ...tempo } = montarEdl(publico(p), { fala: g ? falaAteAgora(g) : null }), x = JSON.stringify(tempo)
  let h = 0
  for (let k = 0; k < x.length; k++) h = (h * 31 + x.charCodeAt(k)) | 0
  return { ...tempo, marca: (h >>> 0).toString(36) }
}
/** Por dentro fica o projeto completo; para a tela só vai o que o servidor mandaria. */
function paraTela(r: unknown, mapa: Map<string, Guardado>): unknown {
  const x = r as Partial<RespostaOps> | null
  if (!x || typeof x !== 'object' || !x.projeto) return r
  const g = mapa.get(x.projeto.id), tempo = tempoDe(g, x.projeto)
  return { ...x, tempo, projeto: { ...publico(x.projeto), desfoques: x.projeto.desfoques.map((d) => ({ ...d, quadros: quadrosDe(g, d) })), refazer: (mapa.get(x.projeto.id)?.refazer ?? []).map((y) => y.n) }, ...(x.pedido ? { pedido: pedidoPublico(x.pedido) } : {}) }
}
function mudar(g: Guardado, ops: Op[], por: QuemFez, frase: string, resumo: string, grupo: string | null = null): RespostaOps {
  const antes = g.projeto
  const n = antes.prox?.n ?? 1
  const r = aplicar(antes, ops, por, { pedido: n })
  const p = r.projeto, { recusadas, avisos } = r
  if (recusadas.length === ops.length) return { rev: antes.rev, projeto: antes, pedido: null, recusadas, avisos }
  p.rev = antes.rev + 1
  const ult = p.pedidos[p.pedidos.length - 1]
  // passos seguidos do mesmo gesto são um pedido só, com todas as mudanças dentro (depois de um Desfazer, começa outro)
  const junta = !!grupo && ult?.estado === 'aplicado' && ult.grupo === grupo && ult.por === por && !g.refazer.length
  g.refazer = []
  if (junta) {
    const pedido = { ...ult, resumo, ops: [...(ult.ops ?? []), ...ops], alvos: [...new Set([...ult.alvos, ...r.alvos])] }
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
/** O que entrou por último no vídeo, mesmo que tenha sido pedido antes de outros. */
const ultimoAplicado = (p: Projeto) => p.pedidos.filter((x) => x.estado === 'aplicado').sort((a, b) => (b.vez ?? b.n) - (a.vez ?? a.n))[0] as Pedido | undefined
function desfazer(g: Guardado, n: number | null): RespostaOps {
  const p = g.projeto
  const alvo = n === null ? ultimoAplicado(p) : p.pedidos.find((x) => x.n === n && x.estado === 'aplicado')
  if (!alvo) return { rev: p.rev, projeto: p, pedido: null, recusadas: [] }
  const ultimo = ultimoAplicado(p) === alvo
  let novo: Projeto
  g.refazer.push({ n: alvo.n, depois: semHistorico(p) })
  if (ultimo && g.fotos[alvo.n]) novo = { ...structuredClone(g.fotos[alvo.n]), prox: p.prox, tmps: p.tmps }
  else {        // no meio da lista: tira só o que este pedido pôs
    novo = structuredClone(p)
    novo.itens = novo.itens.filter((i) => !alvo.alvos.includes(i.id))
    novo.riscos = novo.riscos.filter((i) => !alvo.alvos.includes(i.id))
    novo.musicas = novo.musicas.filter((i) => !alvo.alvos.includes(i.id))
    novo.regras = novo.regras.filter((i) => !alvo.alvos.includes(i.id))
    if (alvo.ops?.some((o) => o.op === 'video.inserir')) novo.trechos = novo.trechos.filter((t) => !alvo.alvos.includes(t.id))
    // borrão mudado volta a ser o de antes; o que tinha saído volta; o que nasceu sai
    const foto = g.fotos[alvo.n], comoEra = <T extends { id: string }>(agora: T[] = [], antes: T[] = []): T[] => {
      const velho = (id: string) => (alvo.alvos.includes(id) ? structuredClone(antes.find((x) => x.id === id)) : undefined)
      return [...agora.flatMap((x) => (alvo.alvos.includes(x.id) ? velho(x.id) ?? [] : x)), ...antes.flatMap((x) => (agora.some((y) => y.id === x.id) ? [] : velho(x.id) ?? []))]
    }
    novo.desfoques = comoEra(novo.desfoques, foto?.desfoques)
    novo.placas_ignoradas = comoEra(novo.placas_ignoradas, foto?.placas_ignoradas)
    novo.dados_ignorados = comoEra(novo.dados_ignorados, foto?.dados_ignorados)
    for (const [v, x] of Object.entries(novo.enquadramento)) {
      const { partes, ...resto } = x, ficam = partes?.filter((i) => !alvo.alvos.includes(i.id)) ?? []
      if (ficam.length) novo.enquadramento[v] = { ...resto, partes: ficam }
      else if (resto.modo) novo.enquadramento[v] = resto
      else delete novo.enquadramento[v]
    }
    // "mais vídeos": saem os vídeos e tudo o que estava neles
    const fora = new Set(alvo.alvos.filter((id) => novo.videos.some((v) => v.id === id)))
    if (fora.size) {
      g.fotos = {}        // as fotos de depois têm os vídeos que estão saindo
      const fica = (x: { video?: string }) => !fora.has(x.video ?? '')
      novo = { ...novo, videos: novo.videos.filter((v) => !fora.has(v.id)), trechos: novo.trechos.filter(fica), itens: novo.itens.filter(fica), riscos: novo.riscos.filter(fica), volumes: novo.volumes.filter(fica), desfoques: novo.desfoques.filter(fica),
        musicas: novo.musicas.filter((x) => fica(x) && !fora.has(x.video_fim ?? '')) }
    }
    for (const op of alvo.ops ?? []) if (op.op === 'trecho.cortar') novo = aplicar(novo, [{ ...op, op: 'trecho.devolver' }], 'mao').projeto
  }
  novo.pedidos = p.pedidos.map((x) => (x.n === alvo.n ? { ...x, estado: 'desfeito', ligado: false } : x))
  novo.pendencias = p.pendencias
  novo.rev = p.rev + 1
  g.projeto = novo
  return { rev: novo.rev, projeto: novo, pedido: novo.pedidos.find((x) => x.n === alvo.n)!, recusadas: [], avisos: avisoDoCorte(alvo, p, novo, 'Essa parte continua fora: outro corte passa por cima dela.') }
}
function refazer(g: Guardado, n: number | null): RespostaOps {
  const p = g.projeto
  const k = n === null ? g.refazer.length - 1 : g.refazer.findIndex((x) => x.n === n)
  // depois de outra mudança o Refazer do topo não tem o que fazer, mas o da linha continua valendo (como no núcleo)
  const [r] = k < 0 ? [{ n, depois: p }] : g.refazer.splice(k, 1)
  const alvo = p.pedidos.find((x) => x.n === r.n && x.estado === 'desfeito')
  if (!alvo || (k < 0 && !alvo.ops?.length)) return { rev: p.rev, projeto: p, pedido: null, recusadas: [] }
  // no fim da pilha volta tudo; no meio, refaz só as mudanças dele
  const s = k >= 0 && k === g.refazer.length && n === null ? null : aplicar(p, alvo.ops ?? [], alvo.por, { pedido: alvo.n })
  // o que ele tinha posto volta com o mesmo id (como no núcleo): as mudanças que a tela ainda guarda apontam para ele
  const velhos = alvo.alvos.filter((id) => !s?.alvos.includes(id)), novos = s?.alvos.filter((id) => !alvo.alvos.includes(id)) ?? []
  const volta = velhos.length === novos.length ? new Map(novos.map((id, x) => [id, velhos[x]])) : null
  if (s && volta?.size) { s.alvos = s.alvos.map((id) => volta.get(id) ?? id); s.projeto = JSON.parse(JSON.stringify(s.projeto), (_, v) => (typeof v === 'string' ? volta.get(v) ?? v : v)) }
  const novo: Projeto = s?.projeto ?? { ...structuredClone(r.depois), prox: p.prox, tmps: p.tmps }
  if (k < 0) g.fotos = {}        // as fotos de depois não têm este pedido: desfazer passa a tirar só o que cada um pôs
  const voltam = r.depois.videos.filter((v) => alvo.alvos.includes(v.id) && !novo.videos.some((x) => x.id === v.id))
  if (voltam.length) { novo.videos = [...novo.videos, ...voltam]; novo.trechos = [...novo.trechos, ...r.depois.trechos.filter((t) => voltam.some((v) => v.id === t.video))] }
  novo.pedidos = p.pedidos.map((x) => (x.n === alvo.n ? { ...x, estado: 'aplicado', ligado: true, ...(s?.alvos.length ? { alvos: s.alvos } : {}) } : x))
  novo.pendencias = p.pendencias
  novo.rev = p.rev + 1
  g.projeto = novo
  return { rev: novo.rev, projeto: novo, pedido: novo.pedidos.find((x) => x.n === alvo.n)!, recusadas: [], avisos: avisoDoCorte(alvo, p, novo, 'Essa parte já estava fora por causa de outro corte.') }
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
    case 'fala.riscar': return `Tirei "${op.texto}"`
    case 'fala.devolver': return 'A palavra voltou'
    case 'pausas.definir': return op.jeito === 'cortar' ? 'Pausas cortadas' : op.jeito === 'acelerar' ? `Pausas aceleradas (${op.velocidade ?? p.pausas.velocidade}x)` : 'Pausas como foram gravadas'
    case 'musica.inserir': return `Música "${op.nome}"`
    case 'legenda.trocar': return `"${op.de}" virou "${op.para}" na legenda`
    case 'regra.definir': return 'Mudei o jeito da legenda'
    case 'projeto.renomear': return 'Nome do projeto trocado'
    case 'desfoque.inserir': return `Borrei uma parte${onde(op.video, op.inicio)}`
    case 'placa.ignorar': return 'Marquei que não é placa'
    case 'dado.ignorar': return 'Marquei que não é dado pessoal'
    case 'desfoque.inserir': return 'Borrei uma parte da imagem'
    case 'desfoque.mudar': return 'Mudei um borrão'
    case 'desfoque.apagar': return 'Tirei um borrão'
    case 'placa.voltar': return ops.length > 1 ? `Voltei a borrar ${ops.length} placas` : 'Voltei a borrar uma placa'
    case 'dado.voltar': return ops.length > 1 ? `Voltei a esconder ${ops.length} dados pessoais` : 'Voltei a esconder um dado pessoal'
    case 'enquadramento.definir': return op.modo === 'livre' ? `Moveu a imagem${onde(op.video, op.inicio ?? 0)}` : 'Mudou o enquadramento'
    case 'video.inserir': return ops.length > 1 ? `Trouxe ${ops.length} vídeos` : `Trouxe o vídeo "${p.videos.find((v) => v.id === op.video)?.nome}"`
    default: return i ? `${nome(i)} mudou` : 'Projeto mudou'
  }
}
const mm = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`
const seg = (s: number) => `${Math.round(s)} s`

// ------------------------------------------------------------------ chat de exemplo
const norm = (t: string) => t.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^\p{L}\p{N}:$ ]/gu, ' ').replace(/\s+/g, ' ').trim()
function ocorrencias(g: Guardado, alvo: string) {
  const ws = norm(alvo).split(' '), ouvida = falaAteAgora(g)
  const out: { video: string; inicio: number; fim: number; antes: string; achado: string; depois: string }[] = []
  for (const v of g.projeto.videos) {
    const ps = (ouvida[v.id]?.frases ?? []).flatMap((f) => f.palavras)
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

const ROTULOS: Record<string, string> = {
  musica: 'Escolher uma música', enviar: 'Escolher do computador', texto: 'Escrever aqui', zoom: 'Zoom aqui', pausas: 'Ver as pausas', palavra: 'Tocar na palavra', riscar: 'Riscar na fala',
  voz_alta: 'Aumentar a voz', adicionar_video: 'Adicionar vídeo', duplicar: 'Duplicar', limpar_pedidos: 'Desfazer todos os pedidos', apagar_projeto: 'Apagar o projeto', nao_e_dado: 'Não é dado pessoal', narracao: 'Pôr narração', mover_imagem: 'Mover a imagem',
}
/** Frases que o app resolve abrindo o lugar certo da tela. */
const BOTOES: [quando: RegExp, tipo: RespostaChat['tipo'], resumo: string, ids: string[]][] = [
  [/^(bota|poe|coloca) (uma |a )?musica/, 'nao_da', 'Escolha a música na sua lista.', ['musica']],
  [/(minha|uma) (foto|logo|imagem)|do meu pc/, 'nao_da', 'Escolha o arquivo no computador.', ['enviar']],
  [/(aumenta|sobe) (a )?(minha )?voz/, 'controle', 'Posso aumentar o som da fala no vídeo todo.', ['voz_alta']],
  [/tira a palavra|risca/, 'nao_da', 'Toque na palavra para tirar do vídeo.', ['riscar', 'palavra']],
  [/(outro|mais um) video/, 'controle', 'Escolha o vídeo que vai entrar.', ['adicionar_video']],
  [/^duplica/, 'controle', 'Duplico o que está escolhido na linha do tempo.', ['duplicar']],
  [/^(limpa|desfaz) tudo/, 'controle', 'Isso desfaz todos os pedidos.', ['limpar_pedidos']],
  [/apaga (o|este|esse) projeto/, 'controle', 'O projeto vai para a lixeira por 30 dias.', ['apagar_projeto']],
  [/^(quero |posso |da pra )?((gravar|fazer|por) )?(uma |a |minha )?(narracao|narrar|narra)\b/, 'controle', 'Grave a sua voz e traga o arquivo para cá.', ['narracao']],
  [/(move|mexe|arruma|aumenta) (n?a )?imagem|enquadra/, 'controle', 'Arraste a imagem até ficar do jeito que você quer.', ['mover_imagem']],
  [/cpf|telefone|dado pessoal/, 'protegido', 'Dado pessoal fica escondido.', ['nao_e_dado']],
  [/deixa (mais )?(legal|animado|daora)/, 'nao_da', 'Diga o que pôr. Por exemplo:', ['texto', 'zoom', 'pausas']],
]
const BOTAO_IA: BotaoChat[] = CENARIO === 'sem-ia' ? [] : [{ id: 'ia', rotulo: 'Pedir à IA' }]
/** Caminhos prontos, com o que foi escrito, no ponto em que a pessoa estava. */
function caminhos(g: Guardado, frase: string, ag: Agulha): OpcaoChat[] {
  const p = g.projeto, a = ag ?? { video: p.trechos[0].video, s: p.trechos[0].inicio }, t = p.trechos.find((x) => x.video === a.video && a.s >= x.inicio - 0.01 && a.s <= x.fim + 0.01)
  const em = (dur: number) => ({ video: a.video, inicio: t ? Math.max(t.inicio, Math.min(a.s, t.fim - dur)) : a.s }), texto = frase.trim().slice(0, 40)
  return [
    { id: 'o1', rotulo: `Escrever "${texto}" aqui`, ops: [{ op: 'texto.inserir', ...em(DUR_PADRAO.texto), texto }] },
    { id: 'o2', rotulo: 'Zoom aqui', ops: [{ op: 'efeito.inserir', tipo: 'zoom', ...em(DUR_PADRAO.zoom) }] },
    { id: 'o3', rotulo: 'Acelerar as pausas', ops: [{ op: 'pausas.definir', jeito: 'acelerar', velocidade: 3 }] },
  ]
}
/** "Responder de novo" manda a mesma frase: volta a mesma pergunta */
const deixadas = new Map<string, RespostaChat>()
function interpretar(g: Guardado, frase: string, ag: Agulha, selecionado: string | null): RespostaChat {
  if (teste.resposta) { const r = teste.resposta; teste.resposta = undefined; return r }
  const largada = deixadas.get(frase)
  if (largada) { deixadas.delete(frase); return largada }
  const f = norm(frase), p = g.projeto
  const a = ag ?? { video: p.trechos[0].video, s: p.trechos[0].inicio }
  const e = montarEdl(p, { fala: g.fala })
  /** "aqui" no fim do pedaço: recua o começo para o que entra caber inteiro (texto de 0,3 s não se vê) */
  const cabe = (dur: number) => { const t = p.trechos.find((x) => x.video === a.video && a.s >= x.inicio - 0.01 && a.s <= x.fim + 0.01); return { video: a.video, s: t ? Math.max(t.inicio, Math.min(a.s, t.fim - dur)) : a.s } }
  const final = (v: string, s: number) => paraFinal(e, v, s) ?? 0
  const guardado: PedidoGuardado = { frase, agulha: ag, selecionado, ultimo: p.itens[p.itens.length - 1]?.id ?? null }
  const feito = (ops: Op[], resumo: string, extra: Partial<RespostaChat> = {}): RespostaChat => ({ tipo: 'aplicado', resumo, ops, ...(ops.some((o) => o.video || o.id) ? {} : { ir_para: ag }), ...extra })
  let m: RegExpExecArray | null
  if ((m = /^desfaz (?:os |as )?(?:ultimos |ultimas )?(\d+)/.exec(f))) {
    const quantos = Math.min(Number(m[1]), p.pedidos.filter((x) => x.estado === 'aplicado').length), botoes = [{ id: 'desfazer', rotulo: `Desfazer os ${quantos}`, quantos }]
    if (!quantos) return { tipo: 'info', resumo: 'Não há nada para desfazer.' }
    return quantos > 3 ? { tipo: 'confirmar', resumo: `Isso desfaz ${quantos} pedidos. Posso desfazer?`, botoes } : { tipo: 'controle', resumo: `Desfazer os últimos ${quantos} pedidos?`, botoes }
  }
  if (/^((desfaz|volta|cancela)( isso| essa| esse| ai| atras)?|ctrl z)$/.test(f)) {        // só pode ser isso: o app já desfaz (contrato 1.1, seção 7)
    const alvo = ultimoAplicado(p)
    return alvo ? { tipo: 'controle', resumo: '', botoes: [{ id: 'desfazer', n: alvo.n, agora: true }] } : { tipo: 'info', resumo: 'Não há nada para desfazer.' }
  }
  if ((m = /^desfaz (?:o |a |as |os )(.+)$/.exec(f))) {        // "desfaz o zoom": o mais novo que fala disso
    const dito = m[1], alvo = p.pedidos.filter((x) => x.estado === 'aplicado' && norm(x.resumo).includes(dito)).pop()
    return alvo ? { tipo: 'controle', resumo: '', botoes: [{ id: 'desfazer', n: alvo.n, agora: true }] } : { tipo: 'info', resumo: `Não achei "${dito}" no que você pediu. A lista está em Pedidos.` }
  }
  if ((m = /^(refaz|ctrl y)( isso)?$/.exec(f))) {
    const r = g.refazer[g.refazer.length - 1]
    return r ? { tipo: 'controle', resumo: '', botoes: [{ id: 'refazer', n: r.n, agora: true }] } : { tipo: 'info', resumo: 'Não há nada para refazer.' }
  }
  if (/^(n|nao) (era|gostei)/.test(f)) return { tipo: 'controle', resumo: 'Quer desfazer o último pedido?', botoes: [{ id: 'desfazer', rotulo: 'Desfazer' }] }
  if (/^(refaz|faz de novo)/.test(f)) return { tipo: 'controle', resumo: 'Refazer o que foi desfeito?', botoes: [{ id: 'refazer', rotulo: 'Refazer' }] }
  if (/(mesmo|igual).*(estilo|jeito)?.*ultimo video/.test(f)) return { tipo: 'nao_da', resumo: 'Isso se escolhe ao criar: Novo projeto › Começar igual ao último.' }
  if (/^(publica|posta)/.test(f)) return { tipo: 'controle', resumo: g.render?.estado === 'pronto' ? 'O vídeo está pronto para publicar.' : 'Primeiro gere o vídeo; depois dá para publicar.', botoes: g.render?.estado === 'pronto' ? [{ id: 'publicar', rotulo: 'Publicar' }] : [{ id: 'gerar', rotulo: 'Gerar vídeo' }] }
  if (/^(gera|exporta|faz o video)/.test(f)) return { tipo: 'controle', resumo: 'Tudo pronto para gerar o vídeo.', botoes: [{ id: 'gerar', rotulo: 'Gerar vídeo' }] }
  if (/tudo que nao presta|suger/.test(f)) return { tipo: 'controle', resumo: 'Posso pôr ideias na lista. Cada uma tem Desfazer.', botoes: [{ id: 'sugerir', rotulo: 'Sugerir pra mim' }] }
  if (/o ?que (vc|voce) faz|ajuda/.test(f)) return { tipo: 'info', resumo: 'Eu ponho texto, zoom, meme, som e música, corto pedaços e mudo a legenda. É só dizer quando: "aqui", "em 1:20" ou "quando eu falar bora".' }
  if (/o ?que eu (ja )?pedi/.test(f)) return { tipo: 'info', resumo: `Você já fez ${p.pedidos.length} pedidos. A lista está em Pedidos.` }
  const botao = BOTOES.find(([quando]) => quando.test(f))
  if (botao) return { tipo: botao[1], resumo: botao[2], botoes: botao[3].map((id) => ({ id, rotulo: ROTULOS[id] })) }
  if (/placa|palavrao|endereco|voz do/.test(f) && /(tira|sem|mostra|poe a voz)/.test(f)) return { tipo: 'protegido', resumo: 'A placa fica borrada. Se isso não é placa, toque nela.', botoes: [{ id: 'nao_e_placa', rotulo: 'Não é placa' }] }
  if (/^(borra|desfoca|embaca)\b/.test(f)) {
    // o exemplo não vê a imagem: borra o meio do quadro, por 3 s a partir de onde o vídeo está
    const motivo = /rosto|cara|passageir|pessoa/.test(f) ? 'rosto' : /placa/.test(f) ? 'placa' : /tela|celular/.test(f) ? 'tela' : 'outro', dur = p.videos.find((v) => v.id === a.video)?.dur ?? a.s + 3
    return feito([{ op: 'desfoque.inserir', video: a.video, inicio: Math.max(0, Math.min(a.s, dur - 0.5)), fim: Math.min(a.s + 3, dur), x: 0.35, y: 0.3, w: 0.3, h: 0.25, motivo }], `Borrei esta parte por 3 s em ${mm(final(a.video, a.s))}.`)
  }
  if (/(tira|troca) o fundo|em ingles|divide em \d+ partes/.test(f)) return { tipo: 'nao_da', resumo: 'Isso ainda não dá. O que dá: texto, zoom, meme, música e cortar.', botoes: EXEMPLOS.slice(0, 2) }
  if (/^(quando|qnd) (eu|voce) falar$/.test(f)) return { tipo: 'completar', resumo: '', pergunta: 'Quando você falar o quê?', guardado }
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
    if (/\bcor\b/.test(f)) return { tipo: 'escolher', resumo: '', pergunta: 'De que cor?', opcoes: ([['Amarelo', '#FFD84D'], ['Verde', '#3EE58A'], ['Azul', '#5EADF7'], ['Branco', '#FFFFFF']] as const).map(([rotulo, cor], k) => ({ id: `o${k + 1}`, rotulo, cor, ops: [{ op: 'regra.definir', chave: 'legenda.cor', valor: cor, frase }] })) }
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
    if (efeito) return { op: { op: 'efeito.inserir', tipo: efeito, video: v, inicio: s, ...(efeito === 'velocidade' ? { velocidade: /lenta/.test(t) ? 0.5 : 4, ...(/rampa|aos poucos/.test(t) ? { rampa: true } : {}) } : {}), ...(efeito === 'replay' && /([2-4]) ?(x|vezes)/.test(t) ? { vezes: Number(/([2-4]) ?(x|vezes)/.exec(t)![1]) } : {}) }, nome: NOME[efeito] }
    const e1 = /(?:escreve|coloca|bota|poe|titulo)\s+(.+?)(?:\s+(?:aqui|agora|no comeco))?$/i.exec(txt.normalize('NFC'))
    const texto = e1?.[1]?.trim()
    return texto && !/risada|meme|som |musica/.test(t) ? { op: { op: 'texto.inserir', video: v, inicio: s, texto, ...(/r\$|\d/.test(t) ? { estilo: 'dinheiro' } : {}) }, nome: `"${texto}"` } : null
  }
  if ((m = /^(?:quando|qnd|na hora que) (?:eu |ele |voce )?(?:falar|falo|fala|disser|digo)(?: de)? (.+?) (coloca|bota|poe|escreve|da um|treme|congela)(.*)$/.exec(f))) {
    const dito = m[1]
    const resto = frase.slice(Math.max(0, frase.toLowerCase().search(/\b(coloca|bota|põe|poe|escreve|dá um|da um|treme|congela)\b/)))
    const os = ocorrencias(g, dito)
    /** até 3 palavras que começam igual ao que foi dito */
    const parecidas = (): OpcaoChat[] => {
      const inicio = dito.split(' ')[0].slice(0, 3), vistas = new Set<string>(), out: OpcaoChat[] = []
      for (const v of p.videos) for (const fr of falaAteAgora(g)[v.id]?.frases ?? []) for (const w of fr.palavras) {
        const n = norm(w[2]), x = n.startsWith(inicio) && !vistas.has(n) && out.length < 3 ? oque(v.id, w[0], resto) : null
        if (x) { vistas.add(n); out.push({ id: `o${out.length + 1}`, rotulo: `Quando fala "${w[2]}"`, video: v.id, inicio: w[0], fim: w[1], final: final(v.id, w[0]), ops: [x.op] }) }
      }
      return out
    }
    if (!os.length) {
      const surdo = p.videos.find((v) => preparoDe(g)[v.id]?.fala.estado === 'erro')
      if (surdo && !ouvindoAinda(g)) return { tipo: 'nao_achei', resumo: `Não consegui ouvir o ${surdo.nome}, então não sei onde você fala isso.`, guardado, botoes: [{ id: 'aqui', rotulo: 'Usar onde o vídeo está parado' }, { id: 'ouvir_de_novo', rotulo: 'Ouvir de novo' }] }
      return ouvindoAinda(g) ? { tipo: 'esperando', resumo: 'Anotei. Ainda estou ouvindo o vídeo; coloco assim que achar.', guardado } : { tipo: 'nao_achei', resumo: `Não achei "${dito}" na fala.`, guardado, opcoes: parecidas(), botoes: [{ id: 'aqui', rotulo: 'Pôr no ponto atual' }] }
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
    return { tipo: 'escolher', resumo: '', pergunta: 'Qual destas?', opcoes: ACERVO.filter((x) => x.ref.startsWith('risada')).map((x, k) => ({ id: `o${k + 1}`, rotulo: x.nome, url: x.url, midia: x.midia, ops: [{ op: 'midia.inserir', video: a.video, inicio: cabe(x.dur ?? 2).s, fim: cabe(x.dur ?? 2).s + (x.dur ?? 2), origem: x.origem, ref: x.ref, midia: x.midia, nome: x.nome }] })) }
  }
  if ((m = /\bcontador\b(?:.*?(\d+))?/.exec(f))) {
    const s = cabe(2.4).s
    return feito([{ op: 'midia.inserir', video: a.video, inicio: s, fim: s + 2.4, origem: 'pronto', ref: 'contador_rs', midia: 'imagem', nome: m[1] ? `Contador até R$ ${m[1]}` : 'Contador' }], `Coloquei o contador${m[1] ? ` até R$ ${m[1]}` : ''} em ${mm(final(a.video, s))}.`)
  }
  if (/som de|barulho/.test(f)) {
    return { tipo: 'baixar', resumo: 'Ainda não há som de moeda neste PC.', opcoes: [{ id: 'o1', rotulo: 'Moeda caindo' }], ops: [{ op: 'midia.inserir', video: a.video, inicio: cabe(1.2).s, fim: cabe(1.2).s + 1.2, origem: 'pronto', ref: 'moeda', midia: 'som', nome: 'Moeda caindo', estado: 'esperando' }] }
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
  const quer = oque(a.video, a.s, frase)
  if (quer) {
    const s = cabe(DUR_PADRAO[quer.op.op === 'texto.inserir' ? 'texto' : String(quer.op.tipo)] ?? 2).s
    const lugar = quer.op.tipo === 'zoom' && /\bn[oa] (minha |meu )?(painel|cara|rosto|volante|celular)\b/.test(f)        // não enxerga a imagem: faz no meio e avisa
    return feito([{ ...quer.op, inicio: s }], `Coloquei ${quer.nome} em ${mm(final(a.video, s))}.${lugar ? ' Ficou no meio da imagem.' : ''}`, { ir_para: { video: a.video, s }, ...(lugar ? { botoes: [{ id: 'mirar', rotulo: 'Escolher o ponto' }] } : {}) })
  }
  return { tipo: 'nao_sei', opcoes: caminhos(g, frase, ag), resumo: CENARIO === 'sem-ia' ? 'Não entendi. Tente dizer o que pôr e quando.' : 'Não entendi sozinho. Quer que a IA leia?', botoes: [...BOTAO_IA, ...EXEMPLOS] }
}
const PERGUNTAS = new Set(['confirmar', 'escolher', 'completar', 'esperando', 'baixar'])
/** Fica como pendência: pergunta, ou "não achei" que ainda dá para pôr na agulha. */
const ficaAberta = (r: RespostaChat) => PERGUNTAS.has(r.tipo) || (r.tipo === 'nao_achei' && !!r.guardado)
/** Todo "aplicado" diz onde mexeu; sem lugar (uma cor da legenda), onde a pessoa estava. */
const irPara = (g: Guardado, r: RespostaChat, x: Pedido | null) => r.ir_para ?? (x && pontoDe(x, g.projeto)) ?? { video: g.projeto.trechos[0].video, s: g.projeto.trechos[0].inicio }
function aplicarResposta(g: Guardado, r: RespostaChat, frase: string, por: QuemFez = 'chat'): { resposta: RespostaChat; pendencia: string | null } {
  if (r.tipo === 'varios') {
    const partes = (r.partes ?? []).map((x) => {
      const y = aplicarResposta(g, x, frase, por)
      return { ...y.resposta, ...(y.pendencia ? { pendencia: y.pendencia } : {}) }
    })
    return { resposta: { ...r, partes }, pendencia: null }
  }
  r = comLugar(r)
  if (r.tipo === 'aplicado' && r.ops?.length) {
    const s = mudar(g, r.ops, por, frase, r.resumo)
    // "sempre": o app de verdade guarda a regra no canal e a manda marcada
    if (r.regra) g.projeto = { ...g.projeto, regras: g.projeto.regras.map((x) => (x.chave === r.regra!.chave ? { ...x, sempre: true } : x)) }
    return { resposta: s.pedido ? { ...r, pedido: s.pedido.n, ir_para: irPara(g, r, s.pedido) } : { tipo: 'nao_da', resumo: s.recusadas[0].motivo }, pendencia: null }
  }
  const ja = r.botoes?.find((b) => b.agora)
  if (ja) {
    const vai = ja.id === 'desfazer', s = (vai ? desfazer : refazer)(g, ja.n ?? null), oque = (s.pedido?.resumo ?? '').replace(/^Coloquei /, '').replace(/ Ficou no meio.*$/, '')
    return { resposta: { tipo: 'aplicado', resumo: `${vai ? 'Desfiz' : 'Refiz'}: ${oque}`, ir_para: irPara(g, r, s.pedido), botoes: [{ ...ja, agora: true }, vai ? { id: 'refazer', rotulo: 'Refazer', n: ja.n } : { id: 'desfazer', rotulo: 'Desfazer', n: ja.n }] }, pendencia: null }
  }
  if (ficaAberta(r)) {
    const p = structuredClone(g.projeto)
    const n = p.prox?.n ?? 1, k = p.prox?.p ?? 1
    p.prox = { ...p.prox, n: n + 1, p: k + 1 }; p.rev++
    p.pedidos.push({ n, quando: new Date().toISOString().slice(0, 19), por, frase, resumo: r.resumo || r.pergunta || '', estado: r.tipo === 'esperando' ? 'esperando' : 'pendente', ligado: false, alvos: [] })
    p.pendencias.push({ id: `p${k}`, n, resposta: r })
    g.projeto = p
    return { resposta: r, pendencia: `p${k}` }
  }
  return { resposta: r, pendencia: null }
}
/** O cartão "Faço assim?" diz de que ponto do vídeo está falando. */
function comLugar(r: RespostaChat): RespostaChat {
  const o = r.tipo === 'confirmar' && r.ir_para === undefined ? r.ops?.find((x) => typeof x.video === 'string' && typeof x.inicio === 'number') : undefined
  return o ? { ...r, ir_para: { video: String(o.video), s: Number(o.inicio) } } : r
}
const ouvindoAinda = (g: Guardado) => Object.values(preparoDe(g)).some((v) => v.fala.estado === 'fazendo' || v.fala.estado === 'fila')
type Pendencia = Projeto['pendencias'][number]
/** A pergunta mudou: mesmo pedido, mesmo cartão. */
function trocarPendencia(g: Guardado, x: Pendencia, resposta: RespostaChat) {
  const estado = resposta.tipo === 'esperando' ? 'esperando' as const : 'pendente' as const
  g.projeto = {
    ...g.projeto, rev: g.projeto.rev + 1, pendencias: g.projeto.pendencias.map((y) => (y.id === x.id ? { ...y, resposta } : y)),
    pedidos: g.projeto.pedidos.map((y) => (y.n === x.n ? { ...y, estado, resumo: resposta.resumo || resposta.pergunta || y.resumo } : y)),
  }
}
/** O pedido que esperava entra no vídeo com o mesmo número. */
function atender(g: Guardado, x: Pendencia, r: RespostaChat): { resposta: RespostaChat; pendencia: string | null } {
  const antes = g.projeto, velho = antes.pedidos.find((y) => y.n === x.n)!
  const s = aplicar(antes, r.ops ?? [], velho.por, { pedido: x.n }), p = s.projeto
  if (s.recusadas.length === (r.ops ?? []).length) {
    tirarPendencia(g, x)
    return { resposta: { tipo: 'nao_da', resumo: s.recusadas[0]?.motivo ?? 'Não consegui fazer isso.' }, pendencia: null }
  }
  g.refazer = []
  g.fotos[x.n] = semHistorico(antes)
  const n = p.prox?.n ?? 1, depois = p.pedidos.some((y) => y.n > x.n)
  if (depois) p.prox = { ...p.prox, n: n + 1 }
  const pedido: Pedido = { ...velho, resumo: r.resumo, estado: 'aplicado', ligado: true, alvos: s.alvos, ops: r.ops, inversas: [], ...(depois ? { vez: n } : {}) }
  g.projeto = { ...p, rev: antes.rev + 1, pendencias: p.pendencias.filter((y) => y.id !== x.id), pedidos: p.pedidos.map((y) => (y.n === x.n ? pedido : y)) }
  if (r.ops?.some((o) => o.estado === 'esperando')) baixar(g)
  return { resposta: { ...r, pedido: x.n, ir_para: irPara(g, r, pedido) }, pendencia: null }
}
/** O que fazer com a resposta que uma pendência ganhou: entrar no vídeo, virar outra pergunta no mesmo cartão ou acabar. */
function resolver(g: Guardado, x: Pendencia, r: RespostaChat, frase: string): { resposta: RespostaChat; pendencia: string | null } {
  if (r.tipo === 'aplicado' && r.ops?.length) return atender(g, x, r)
  r = comLugar(r)
  if (ficaAberta(r)) { trocarPendencia(g, x, r); return { resposta: r, pendencia: x.id } }
  tirarPendencia(g, x)
  return aplicarResposta(g, r, frase)
}
/** Terminou de ouvir: o pedido que esperava a fala entra, vira pergunta ou diz que não achou. */
function resolverEspera(g: Guardado) {
  const esperam = g.projeto.pendencias.filter((x) => x.resposta.tipo === 'esperando')
  if (!esperam.length || ouvindoAinda(g)) return
  for (const x of esperam) {
    const q = x.resposta.guardado, frase = q?.frase ?? '', r = interpretar(g, frase, q?.agulha ?? null, q?.selecionado ?? null)
    if (r.tipo !== 'nao_achei' || r.botoes?.some((b) => b.id === 'ouvir_de_novo')) { resolver(g, x, r, frase); continue }
    const dito = /"([^"]+)"/.exec(r.resumo)?.[1] ?? ''
    trocarPendencia(g, x, { tipo: 'nao_achei', resumo: `Ouvi tudo e não achei "${dito}".`, guardado: q, opcoes: r.opcoes, botoes: [{ id: 'aqui', rotulo: 'Usar onde o vídeo está parado' }] })
  }
}
function tirarPendencia(g: Guardado, { id, n }: { id: string; n: number }) {
  g.projeto = { ...structuredClone(g.projeto), pendencias: g.projeto.pendencias.filter((x) => x.id !== id), pedidos: g.projeto.pedidos.filter((x) => x.n !== n), rev: g.projeto.rev + 1 }
}
function responderCartao(g: Guardado, id: string, opcao: string, texto: string): RespostaPedido {
  const pend = g.projeto.pendencias.find((x) => x.id === id)
  if (!pend) throw new ErroApi(404, 'Esse pedido já foi respondido.')
  const { resposta: r, n } = pend
  const frase = g.projeto.pedidos.find((x) => x.n === n)?.frase ?? ''
  const fim = (x: { resposta: RespostaChat; pendencia: string | null }): RespostaPedido => ({ rev: g.projeto.rev, projeto: g.projeto, ...x })
  if (opcao === 'nao' && r.tipo === 'confirmar' && r.ops?.length) {        // "Não era isso": outras leituras da mesma frase, no mesmo cartão
    const agulha = r.guardado?.agulha ?? r.ir_para ?? null, opcoes = (teste.alternativas ?? caminhos(g, frase, agulha)).slice(0, 3)
    teste.alternativas = undefined
    const outra: RespostaChat = { tipo: 'nao_sei', resumo: opcoes.length ? 'Certo, não mexi em nada. Era uma destas?' : 'Certo, não mexi em nada.', opcoes, guardado: { frase, agulha, selecionado: r.guardado?.selecionado ?? null, ultimo: null }, botoes: BOTAO_IA }
    deixadas.set(frase, r)
    trocarPendencia(g, pend, outra)
    return fim({ resposta: outra, pendencia: pend.id })
  }
  if (opcao === 'nao') {
    tirarPendencia(g, pend)
    if (!deixadas.has(frase)) deixadas.set(frase, r)
    const guardado = r.guardado ?? { frase, agulha: r.ir_para ?? null, selecionado: null, ultimo: null }
    return fim({ resposta: { tipo: 'info', resumo: 'Deixei como estava.', guardado: { ...guardado, frase }, botoes: [{ id: 'responder', rotulo: 'Responder de novo' }] }, pendencia: null })
  }
  const aqui = /^aqui:([^:]+):([\d.]+)$/.exec(opcao)
  if (aqui) {
    const f = `${frase.replace(/^.*?(?=\b(?:coloca|bota|p[õo]e|escreve|d[áa] um|treme|congela)\b)/i, '')} aqui`
    return fim(resolver(g, pend, interpretar(g, f, { video: aqui[1], s: Number(aqui[2]) }, null), f))
  }
  const volta = r.tipo === 'confirmar' && !r.ops?.length ? r.botoes?.find((b) => b.id === 'desfazer') : undefined
  if (volta) {        // confirmar sem mudanças: "aplicar" faz o que o botão diz
    tirarPendencia(g, pend)
    for (let k = 0; k < (volta.quantos ?? 1); k++) desfazer(g, volta.n ?? null)
    return fim({ resposta: { tipo: 'info', resumo: `Desfiz ${volta.quantos ?? 1} pedidos.` }, pendencia: null })
  }
  if (r.tipo === 'completar') return fim(resolver(g, pend, interpretar(g, `${frase} ${texto || opcao}`, r.guardado?.agulha ?? null, r.guardado?.selecionado ?? null), `${frase} ${texto || opcao}`))
  const ops = opcao === 'todas' ? (r.opcoes ?? []).flatMap((o) => o.ops ?? []) : r.opcoes?.find((o) => o.id === opcao)?.ops ?? r.ops ?? []
  const o1 = r.opcoes?.find((o) => o.id === opcao)
  const resumo = opcao === 'todas' ? `Coloquei em ${ops.length} lugares.` : r.tipo === 'baixar' ? 'Baixando. Entra no vídeo assim que chegar.' : r.tipo === 'confirmar' ? r.resumo.replace('Entendi assim: cortar', 'Cortei') : `Pronto${o1?.final !== undefined ? `, em ${mm(o1.final)}` : o1?.rotulo ? `: ${o1.rotulo}` : ''}.`
  return fim(atender(g, pend, { tipo: 'aplicado', resumo, ops, ir_para: o1?.video ? { video: o1.video, s: o1.inicio ?? 0 } : null }))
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
  { origem: 'pronto', ref: 'fumaca', nome: 'Fumaça', midia: 'imagem', dur: 3, url: `data:image/svg+xml;charset=utf-8,${encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 90 160"><defs><radialGradient id="f"><stop stop-color="#999"/><stop offset="1"/></radialGradient></defs><rect width="90" height="160"/><ellipse cx="30" cy="130" rx="60" ry="50" fill="url(#f)"/></svg>')}`, ganho_db: 0 },
  { origem: 'emoji', ref: 'fogo', nome: 'Fogo', midia: 'imagem', dur: 1.5, url: cara('#ff8f3f', 'M30 62 H70') },
  { origem: 'emoji', ref: 'palmas', nome: 'Palmas', midia: 'imagem', dur: 1.5, url: cara('#ffe08a', 'M30 58 Q50 78 70 58') },
]
const PARA_BAIXAR: OpcaoAcervo[] = [{ origem: 'pronto', ref: 'moeda', nome: 'Moeda caindo', midia: 'som', dur: 1.2 }, { origem: 'meme', ref: 'grito', nome: 'Grito', midia: 'som', dur: 1.4 }]

// ------------------------------------------------------------------ preparo
function tiraDe(v: VideoProj, k: number): TiraMiniaturas {
  const passo_s = 2, h = 54, w = Math.round((h * v.w) / v.h / 2) * 2, n = Math.max(1, Math.ceil(v.dur / passo_s))
  const tons = ['#24435c', '#5c4424', '#2d5a49'], r = rng(k * 9 + 2)
  const colunas = n > 64 ? 40 : n, linhas = Math.ceil(n / colunas)        // vídeo comprido: várias linhas, como no app
  const quadros = Array.from({ length: n }, (_, i) => `<g transform="translate(${(i % colunas) * w} ${Math.floor(i / colunas) * h})"><rect width="${w}" height="${h}" fill="${tons[k % 3]}"/><rect y="${(26 + r() * 6).toFixed(0)}" width="${w}" height="30" fill="#1b1d21"/><circle cx="${(r() * w).toFixed(0)}" cy="${(8 + r() * 12).toFixed(0)}" r="4" fill="#e8c37a"/><rect x="${w - 1}" width="1" height="${h}" fill="#0008"/></g>`).join('')
  return { url: `data:image/svg+xml;charset=utf-8,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="${colunas * w}" height="${linhas * h}">${quadros}</svg>`)}`, passo_s, w, h, n, ...(linhas > 1 ? { colunas } : {}) }
}
const tiras = new Map<string, TiraMiniaturas>()
function preparoDe(g: Guardado): Preparo {
  const passou = (Date.now() - g.criado) / 1000
  const vez = (id: string, k: number) => { const x = g.ordem?.indexOf(id) ?? -1; return (x < 0 ? k : x) * 10 }
  // a narração gravada vem com o id do item: só ela diz quando acabou de ser ouvida
  const vozes = Object.entries(falaDasNarracoes(g)).map(([id, f]): [string, PreparoVideo] => [id, { arquivo: 'ok', fala: { estado: f.estado === 'ouvindo' ? 'fazendo' : f.estado, ate_s: f.ate_s }, base: { estado: 'ok', url: null } }])
  return { ...Object.fromEntries(vozes), ...Object.fromEntries(g.projeto.videos.map((v, k) => {
    const chave = `${g.projeto.id}:${v.id}`
    if (!tiras.has(chave)) tiras.set(chave, tiraDe(v, k))
    const base = { arquivo: v.sumiu ? 'sumiu' as const : 'ok' as const, onda: 'ok' as const, original: { url: MIDIA ? `${MIDIA}${v.id}.mp4` : null }, ...(BASE !== 'video' && MIDIA ? { som: { url: `${MIDIA}${v.id}.m4a` } } : {}), tira: tiras.get(chave) }
    if (CENARIO === 'erro' && k === 0 && !g.consertado) return [v.id, { ...base, fala: { estado: 'ok' as const }, placas: { estado: 'ok' as const }, base: { estado: 'erro' as const, url: null, erro: 'Não consegui preparar a prévia deste vídeo.' } }]
    const chegou = g.chegou?.[v.id]        // vídeo posto depois: prepara a partir dali
    if (CENARIO === 'preparando' || g.projeto.id !== 'exemplo' || chegou) {
      const f = Math.min(1, chegou ? (Date.now() - chegou) / 8000 : Math.max(0, passou - vez(v.id, k)) / 14)      // um vídeo depois do outro
      const fala = Math.min(1, f * 1.6)
      const resta = chegou ? 8 - (Date.now() - chegou) / 1000 : vez(v.id, k) + 14 - passou
      const estado = (x: number) => (x >= 1 ? 'ok' as const : x <= 0 ? 'fila' as const : 'fazendo' as const)
      return [v.id, { ...base, ...(f < 1 ? { falta_s: !chegou && passou < 3 ? null : Math.ceil(resta) } : {}), fala: { estado: g.fala[v.id]?.estado === 'sem_fala' && fala >= 1 ? 'sem_fala' as const : estado(fala), ate_s: v.dur * fala }, placas: { estado: estado(f), ate_s: v.dur * f }, base: { estado: estado(f), ...baseAte(v, v.dur * f, g.versoes), ate_s: v.dur * f } }]
    }
    const semFala = g.fala[v.id]?.estado === 'sem_fala', ouviu = CENARIO === 'fala-erro' && k === 0 ? (g.ouvirDeNovo ? Math.min(1, (Date.now() - g.ouvirDeNovo) / 3000) : -1) : 1
    return [v.id, { ...base, fala: ouviu < 0 ? { estado: 'erro' as const } : ouviu < 1 ? { estado: 'fazendo' as const, ate_s: v.dur * ouviu } : { estado: semFala ? 'sem_fala' as const : 'ok' as const }, placas: { estado: 'ok' as const }, base: { estado: 'ok' as const, ...baseAte(v, v.dur, g.versoes) } }]
  })) }
}
/** A narração gravada também é ouvida (1 s aqui): entra com o id do item, em segundos da própria gravação. */
function falaDasNarracoes(g: Guardado): Fala {
  const out: Fala = {}
  for (const i of g.projeto.itens) {
    if (i.papel !== 'narracao') continue
    const dur = (i.comeco ?? 0) + (i.dur ?? i.fim - i.inicio)
    const x = ((g.gravacoes ??= {})[i.id] ??= { desde: Date.now(), frases: falaDe(dur, 3), dur })
    out[i.id] = Date.now() - x.desde < 1000 ? { estado: 'ouvindo', ate_s: 0, frases: [], pausas: [] }
      : { estado: x.frases.length ? 'ok' : 'sem_fala', ate_s: x.dur, frases: x.frases, pausas: pausasDaFala(x.frases.flatMap((f) => f.palavras), 0.7, x.dur) }
  }
  return out
}
/** Enquanto "ouve", só existe a fala até onde já ouviu. */
function falaAteAgora(g: Guardado): Fala {
  const pr = preparoDe(g)
  return Object.fromEntries(Object.entries({ ...g.fala, ...falaDasNarracoes(g) }).map(([v, f]) => {
    const e = pr[v]?.fala
    if (!e || e.estado === 'ok' || e.estado === 'sem_fala') return [v, f]
    if (e.estado === 'erro') return [v, { estado: 'erro' as const, ate_s: 0, frases: [], pausas: [] }]
    const ate = e.ate_s ?? 0
    return [v, { estado: 'ouvindo' as const, ate_s: ate, frases: f.frases.filter((x) => x.fim <= ate), pausas: f.pausas.filter((x) => x.fim <= ate) }]
  }))
}
/** Um número falado no V1 que o app tomou por telefone: é o que "Não é dado pessoal" solta. Os outros vídeos não têm nada. */
function comProtegidas(g: Guardado, fala: Fala): Fala {
  if (g.projeto.id !== 'exemplo' || CENARIO === 'longo') return fala
  const v = fala.V1, f = v?.frases.find((x) => x.palavras.some((p) => p[2] === 'duzentos')), p = f?.palavras.filter((x) => /^(duzentos|reais)$/.test(x[2])) ?? []
  return v ? { ...fala, V1: { ...v, protegidas: p.length ? [{ inicio: p[0][0], fim: p[p.length - 1][1], motivo: 'telefone' }] : [] } } : fala
}
function andarTrabalhos(g: Guardado) {
  if (g.render?.estado === 'gerando') {
    const pr = Math.min(1, (g.render.progresso ?? 0) + 0.08)
    if (teste.falharGerar && !g.seguro && pr > 0.3) g.render = { ...g.render, estado: 'erro', mensagem: 'O disco encheu no meio. Libere espaço e tente de novo.' }
    else if (pr >= 1) { g.render = { ...g.render, estado: 'pronto', progresso: 1, eta_s: 0 }; g.projeto = { ...g.projeto, rev_gerada: g.render.rev ?? g.projeto.rev } }
    else g.render = { ...g.render, progresso: pr, eta_s: Math.round((1 - pr) * 90) }
  }
  if (g.janela?.estado === 'fazendo') {
    const pr = (g.janela.progresso ?? 0) + 0.34
    g.janela = pr >= 1 ? { ...g.janela, estado: 'pronta', progresso: 1, url: MIDIA ? `${MIDIA}janela.mp4` : null } : { ...g.janela, progresso: pr }
  }
}

// ------------------------------------------------------------------ rotas
const pedidosIA = new Map<string, { g: string; frase: string; agulha: Agulha; desde: number; uid?: string; cancelado?: boolean; perdido?: boolean; feito?: Pick<RespostaPedido, 'resposta' | 'pendencia'> }>()
const CUSTO: EstimativaIA = { usd: 0.0006, usd_max: 0.0012, texto: 'menos de 1 centavo', modelo: 'IA paga', envio: 'O seu pedido e as frases perto deste ponto do vídeo. Nenhuma imagem e nenhum som.' }
const custosVistos = new Map<string, number>()
/** ?guardar=1: os pedidos à IA também sobrevivem a recarregar a página, como no app (cada um da lista foi cobrado uma vez) */
const CHAVE_IA = 'destaq-mock-ia'
/** lidos a cada pedido, e não só ao abrir: outra janela do projeto pode ter pedido, ou já recebido, a mesma resposta */
function lerIA() {
  try {
    const t = localStorage.getItem(CHAVE_IA)
    if (!t) return
    const [a, b] = JSON.parse(t) as [[string, never][], [string, number][]]
    pedidosIA.clear(); custosVistos.clear()
    a.forEach(([k, v]) => pedidosIA.set(k, v)); b.forEach(([k, v]) => custosVistos.set(k, v))
  } catch { /* recomeça */ }
}
/** sem lugar no navegador, vale o que está na memória: o guardado de antes não pode voltar por cima */
function gravarIA() { try { localStorage.setItem(CHAVE_IA, JSON.stringify([[...pedidosIA], [...custosVistos]])) } catch { localStorage.removeItem(CHAVE_IA) } }

// recebimento pelo celular: dois vídeos que chegam em uns 6 s
const celulares = new Map<string, { desde: number; fechado: boolean }>()
const DO_CELULAR: [nome: string, tamanho: number, comeca: number, acaba: number][] = [['20261222_0815.mp4', 3.1e8, 1.5, 4], ['20261222_0947.mp4', 5.4e8, 2.5, 6]]
const SOM_DO_CELULAR: (typeof DO_CELULAR)[number] = ['narracao.m4a', 4.2e6, 2, 3]
/** 20261222_0815.mp4 → 2026-12-22T08:15:00 */
const gravadoEm = (nome: string) => nome.replace(/^(\d{4})(\d\d)(\d\d)_(\d\d)(\d\d)\.mp4$/, '$1-$2-$3T$4:$5:00')
function estadoCelular(x: { desde: number; fechado: boolean }): EstadoCelular {
  const s = (Date.now() - x.desde) / 1000
  const arquivos = [...DO_CELULAR, ...(CENARIO === 'celular-som' || teste.somDoCelular ? [SOM_DO_CELULAR] : [])].filter((a) => s >= a[2]).map(([nome, tamanho, a, b]): ArquivoCelular => {
    const f = Math.min(1, (s - a) / (b - a))
    return { nome, tamanho, recebido: Math.round(tamanho * f), caminho: f >= 1 ? `D:\\DestaqApp\\recebidos\\${nome}` : null, erro: null, gravado_em: /\.mp4$/.test(nome) ? gravadoEm(nome) : null }
  })
  if (x.fechado || s > 900) return { estado: 'parado', arquivos: arquivos.filter((a) => a.caminho) }
  return { estado: arquivos.some((a) => !a.caminho) ? 'recebendo' : 'esperando', arquivos, aberto: true, conectado: s >= 1, expira_em: Math.round(900 - s) }
}
/** Parece um QR, mas não abre nada. */
function qrDeMentira(id: string): string {
  const n = 25, r = rng(id.length * 77 + 5), canto = (x: number, y: number) => `<path fill="none" stroke="#000" d="M${x + 0.5} ${y + 0.5}h6v6h-6z"/><rect x="${x + 2}" y="${y + 2}" width="3" height="3"/>`
  const pontos = Array.from({ length: n * n }, (_, k) => [k % n, Math.floor(k / n)]).filter(([x, y]) => r() > 0.52 && !((x < 8 || x > 16) && y < 8) && !(x < 8 && y > 16)).map(([x, y]) => `M${x} ${y}h1v1h-1z`).join('')
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2 -2 ${n + 4} ${n + 4}" shape-rendering="crispEdges"><rect x="-2" y="-2" width="${n + 4}" height="${n + 4}" fill="#fff"/><path d="${pontos}"/>${canto(0, 0)}${canto(18, 0)}${canto(0, 18)}</svg>`)}`
}
export async function responderDestaq(metodo: string, caminho: string, corpo?: unknown): Promise<unknown> {
  await new Promise((r) => setTimeout(r, teste.atraso ?? 60 + Math.random() * 90))
  if (teste.offline) throw new ErroApi(0, MSG_SEM_CONEXAO)
  if (CENARIO === 'ocupado' && teste.ocupado === undefined && metodo === 'POST' && /\/ops$/.test(caminho)) teste.ocupado = 2
  if (teste.ocupado) { teste.ocupado--; throw new ErroApi(503, 'O projeto está ocupado agora. Tente de novo em alguns segundos.') }
  if (teste.discoCheio && metodo === 'POST' && /^\/api\/destaq\/[^/]+\/(ops|chat|desfazer|refazer|sugerir|videos)(\/|$)/.test(caminho)) {
    throw new ErroApi(507, 'Não consegui salvar: o disco está cheio. Libere espaço e tente de novo; o que já estava salvo continua aqui.')
  }
  const fazer = async () => {
    const mapa = todos(), daIA = GUARDAR && /\/ia(\/|$)/.test(caminho)
    if (daIA) lerIA()
    const r = await tratar(mapa, metodo, caminho, corpo as Record<string, never>)
    gravar(mapa)
    if (daIA) gravarIA()
    // o que esta janela gravou chega à outra um instante depois: só então a vez passa, senão ela mudaria o projeto de antes
    if (GUARDAR && metodo !== 'GET') await new Promise((ok) => setTimeout(ok, 30))
    return structuredClone(paraTela(r, mapa))
  }
  // duas janelas com ?guardar=1: ler, mudar e gravar é uma vez de cada, senão uma apaga o que a outra acabou de pôr
  return GUARDAR && navigator.locks ? navigator.locks.request(CHAVE, fazer) : fazer()
}
async function tratar(mapa: Map<string, Guardado>, metodo: string, caminho: string, corpo: Record<string, never>): Promise<unknown> {
  const [rota, qs] = caminho.split('?')
  const q = new URLSearchParams(qs ?? '')
  const lixeira = [...mapa.values()].filter((g) => g.excluido)
  if (rota === '/api/destaq' && metodo === 'GET' && q.get('lixeira')) {
    return { projetos: lixeira.map((g): ProjetoApagado => { const em = g.excluidoEm ?? Date.now(); return { id: g.projeto.id, nome: g.projeto.nome, apagado_em: new Date(em).toISOString().slice(0, 19), dias: 30 - Math.floor((Date.now() - em) / 86400000) } }) }
  }
  if (rota === '/api/destaq' && metodo === 'GET') {
    const projetos: ResumoProjeto[] = [...mapa.values()].filter((g) => !g.excluido).map((g, k) => ({
      id: g.projeto.id, canal: g.projeto.canal, nome: g.projeto.nome, quando: g.projeto.pedidos[g.projeto.pedidos.length - 1]?.quando ?? new Date(g.criado).toISOString(), dur: montarEdl(g.projeto, { fala: g.fala }).total_final,
      miniatura: miniatura(k + 2, g.projeto.formato === 'vertical'), progresso: g.render?.progresso, estado: g.render?.estado === 'gerando' || g.render?.estado === 'fila' ? g.render.estado : g.render?.estado === 'pronto' ? 'pronto' : g.render?.estado === 'erro' ? 'erro' : Object.values(preparoDe(g)).some((v) => v.base.estado === 'fazendo') ? 'preparando' : 'editando', pronto: g.render?.estado === 'pronto',
    }))
    return { projetos: projetos.reverse(), apagados: lixeira.length }
  }
  if (rota === '/api/destaq' && metodo === 'POST') {
    const n = corpo as unknown as NovoProjeto
    const nomes = [...n.arquivos, ...n.links]
    if (!nomes.length) throw new ErroApi(400, 'Escolha pelo menos um vídeo.')
    const id = `novo-${mapa.size + 1}-${Date.now().toString(36)}`
    const videos = nomes.map((x, k) => video(`V${k + 1}`, x.split(/[\\/]/).pop() || `Vídeo ${k + 1}`, 60 + k * 20, 1080, 1920, `2026-12-20T1${k % 10}:00:00`))
    const g = registro(novoProjeto(id, n.nome || 'Projeto novo', videos, n.formato), falaPronta(videos))
    g.projeto.canal = n.canal
    const m = n.como ? mapa.get(n.como)?.projeto : undefined
    if (m) {        // "começar igual ao último": só o que não depende de um momento do vídeo
      const modos = new Set(m.videos.map((v) => m.enquadramento[v.id]?.modo ?? 'auto')), modo = [...modos][0]
      Object.assign(g.projeto, { rev: 0, regras: structuredClone(m.regras), pausas: { ...m.pausas, excecoes: [] }, musicas: structuredClone(m.musicas.filter((x) => x.inteiro)), prox: { ...g.projeto.prox, g: m.prox?.g ?? 1, m: m.prox?.m ?? 1 } })
      if (modos.size === 1 && modo !== 'auto') g.projeto.enquadramento = Object.fromEntries(videos.map((v) => [v.id, { modo }]))
    }
    mapa.set(id, g)
    return { id }
  }
  if (rota === '/api/escolher_videos') {
    if (teste.semJanela) throw new ErroApi(404, 'Não encontrado.')
    const { um, tipo } = (corpo ?? {}) as { um?: boolean; tipo?: string }
    if (tipo === 'midia') return { arquivos: [['logo do canal.png', 2.1e5], ['buzina.mp3', 3.4e5], ['reacao.mp4', 8.2e6]].slice(0, um ? 1 : 3).map(([nome, tamanho]) => ({ caminho: `D:\\Memes\\${nome}`, nome, tamanho })) }
    const nomes: [string, number, string][] = [['20261220_1830.mp4', 38, '2026-12-20T18:30:02'], ['20261220_0803.mp4', 82, '2026-12-20T08:03:11'], ['GH010584.MP4', 64, '2026-12-20T10:12:40']]
    return { arquivos: nomes.slice(0, um ? 1 : 3).map(([nome, dur, gravado_em], k) => ({ caminho: `D:\\Videos\\celular\\${nome}`, nome, tamanho: 9e8 - k * 2.1e8, gravado_em, dur, vertical: k < 2, miniatura_url: miniatura(k + 4, k < 2) })) }
  }
  if (rota === '/api/destaq/acervo') {
    const t = norm(q.get('q') ?? ''), midia = q.get('midia')
    const serve = (x: OpcaoAcervo) => (!midia || (midia === 'som' ? x.midia === 'som' : x.midia !== 'som')) && (!t || norm(x.nome).includes(t) || x.ref.includes(t))
    return { q: q.get('q') ?? '', opcoes: ACERVO.filter(serve), para_baixar: PARA_BAIXAR.filter(serve), reserva: t ? ACERVO.filter((x) => x.origem === 'emoji').slice(0, 2) : [], enviar: true }
  }
  if (rota === '/api/destaq/ditado' && teste.demoraDitado) await new Promise((r) => setTimeout(r, teste.demoraDitado))
  if (rota === '/api/destaq/ditado') return teste.ditado ?? { texto: 'bota uma risada aqui', aviso: null }
  if (rota === '/api/destaq/ditado/aquecer') { teste.aquecido = (teste.aquecido ?? 0) + 1; return { ok: true } }
  if (rota === '/api/destaq/celular') {
    const id = `c${celulares.size + 1}`
    celulares.set(id, { desde: Date.now(), fechado: false })
    return { id, url: `http://192.168.0.12:8123/receber/${id}`, qr: qrDeMentira(id), expira_em: 900 } satisfies CelularAberto
  }
  if (/^\/api\/destaq\/regras\/[^/]+$/.test(rota) && metodo === 'DELETE') {
    const chave = decodeURIComponent(rota.split('/').pop()!), muda = q.get('so_cortes') ? { nos_cortes: false } : { sempre: false, nos_cortes: false }
    for (const g of mapa.values()) if (g.projeto.canal === (q.get('canal') ?? '') && g.projeto.regras.some((x) => x.chave === chave && (x.sempre || x.nos_cortes))) g.projeto = { ...g.projeto, regras: g.projeto.regras.map((x) => (x.chave === chave ? { ...x, ...muda } : x)) }        // sem subir o rev, como no app: a tela refaz o GET
    return { ok: true }
  }
  let r = /^\/api\/destaq\/celular\/([^/]+)$/.exec(rota)
  if (r) {
    const x = celulares.get(r[1])
    if (!x) throw new ErroApi(404, 'Este recebimento já foi fechado.')
    if (metodo === 'DELETE') { x.fechado = true; return { ok: true } }
    return estadoCelular(x)
  }
  r = /^\/api\/destaq\/ia\/([^/]+)$/.exec(rota)
  if (r) {
    const x = pedidosIA.get(r[1])
    if (!x) throw new ErroApi(404, 'Esse pedido à IA não existe mais.')
    if (metodo === 'DELETE') { x.cancelado = true; return { ok: true } }
    if (x.cancelado) return { id: r[1], estado: 'cancelado' } satisfies PedidoIA
    if (x.perdido) return { id: r[1], estado: 'erro', mensagem: 'O app fechou enquanto a IA lia este pedido, e a resposta se perdeu. Ele pode ter sido cobrado. Se ainda quiser, peça de novo.' } satisfies PedidoIA
    if (Date.now() - x.desde < 2500) return { id: r[1], estado: 'fazendo' } satisfies PedidoIA
    const g = mapa.get(x.g)!, a = x.agulha ?? { video: g.projeto.trechos[0].video, s: 1 }
    x.feito ??= aplicarResposta(g, { tipo: 'confirmar', resumo: 'Entendi assim: um zoom e o texto "OLHA ISSO" neste ponto.', linhas: ['Zoom neste ponto', 'Texto "OLHA ISSO" neste ponto'], avisos: ['Não achei a música que você pediu na sua biblioteca.'], ops: [{ op: 'efeito.inserir', tipo: 'zoom', video: a.video, inicio: a.s }, { op: 'texto.inserir', video: a.video, inicio: a.s, texto: 'OLHA ISSO' }] }, x.frase, 'ia')
    return { id: r[1], estado: 'pronto', resposta: x.feito.resposta, pendencia: x.feito.pendencia } satisfies PedidoIA
  }
  r = /^\/api\/destaq\/([^/]+)(?:\/(.*))?$/.exec(rota)
  if (!r) throw new ErroApi(404, 'Não encontrado.')
  const g = mapa.get(decodeURIComponent(r[1])), sub = r[2] ?? ''
  if (!g || (g.excluido && sub !== 'restaurar')) throw new ErroApi(404, 'Este projeto não existe mais.')
  terminar(g)
  const ok = (x: RespostaOps) => x
  if (!sub && metodo === 'GET') {
    return { projeto: g.projeto, preparo: preparoDe(g), protecoes: [{ id: 'placa', ligada: true }, { id: 'bipe', ligada: true }, { id: 'dados', ligada: true }], ia: { pode: CENARIO !== 'sem-ia', modelo: 'IA paga' }, previa_original: true } satisfies AbrirProjeto
  }
  if (!sub && metodo === 'DELETE') { g.excluido = true; g.excluidoEm = Date.now(); return { ok: true } }
  if (sub === 'restaurar') { g.excluido = false; return { ok: true } }
  if (sub === 'estado') {
    andarTrabalhos(g)
    resolverEspera(g)
    const [onde] = (teste.em = q.get('em'))?.split(':') ?? [], ids = g.ordem ?? g.projeto.videos.map((v) => v.id), prox = Math.ceil((Date.now() - g.criado) / 10000)
    if (onde && ids.indexOf(onde) > prox) g.ordem = [...ids.slice(0, prox), onde, ...ids.slice(prox).filter((x) => x !== onde)]        // passa na frente dos que não começaram
    // a fala cresceu sem o projeto mudar: só a conta nova
    const mesmo = Number(q.get('rev')) === g.projeto.rev, conta = mesmo && q.get('tempo') ? tempoDe(g, g.projeto) : null
    return { rev: g.projeto.rev, projeto: mesmo ? null : g.projeto, ...(conta && conta.marca !== q.get('tempo') ? { tempo: conta } : {}), preparo: preparoDe(g), render: g.render, janela: g.janela, ...terminarDepois(g) } satisfies EstadoProjeto
  }
  // pedido repetido (a resposta se perdeu no caminho): devolve o que já foi feito
  const uid = metodo === 'POST' && sub !== 'ops' ? (corpo as { uid?: string })?.uid : undefined
  const feito = uid ? g.feitos?.[uid] : undefined
  if (feito) return { rev: g.projeto.rev, projeto: g.projeto, recusadas: [], ...feito, ...(feito.pedido ? { pedido: g.projeto.pedidos.find((x) => x.n === feito.pedido) ?? null } : {}) }
  const lembrar = <T extends Partial<RespostaOps & RespostaPedido>>(x: T): T => {
    if (uid) (g.feitos ??= {})[uid] = x.resposta ? { resposta: x.resposta, pendencia: x.pendencia } : { pedido: x.pedido?.n ?? null }
    return x
  }
  if (sub === 'ops') {
    const c = corpo as unknown as { uid: string; rev_base: number; por: QuemFez; grupo: string | null; ops: Op[] }
    if (g.uids[c.uid] !== undefined) return { rev: g.projeto.rev, projeto: g.projeto, pedido: g.projeto.pedidos.find((x) => x.n === g.uids[c.uid]) ?? null, recusadas: [], avisos: [] }
    const recusar = CENARIO === 'recusada' && c.ops[0]?.op === 'item.mover'
    if (recusar) return { rev: g.projeto.rev, projeto: g.projeto, pedido: null, recusadas: [{ i: 0, motivo: 'O texto já tinha sido apagado.' }] }
    // desenhado na prévia: aqui o quadro do projeto é o do vídeo, então a área é a mesma
    const ops = c.ops.map((o): Op => { const { area_no_quadro: q, ...x } = o; return (o.op === 'desfoque.inserir' || o.op === 'desfoque.mudar') && q ? { ...x, ...(q as object) } as Op : o })
    const s = mudar(g, ops, c.por, '', resumoDe(g, c.ops), c.grupo)
    if (s.pedido) g.uids[c.uid] = s.pedido.n
    if (c.ops.some((o) => o.estado === 'esperando')) baixar(g)
    // "Não é placa": a parte da base é refeita e muda de endereço
    for (const o of c.ops) if (o.op === 'placa.ignorar' && s.pedido) { const k = `${o.video}:${Math.floor(Number(o.s ?? o.inicio ?? 0) / PARTE)}`; g.versoes = { ...g.versoes, [k]: (g.versoes?.[k] ?? 1) + 1 } }
    return ok({ ...s, ...terminarDepois(g) })
  }
  if (sub === 'desfazer') return lembrar(desfazer(g, (corpo as { n?: number | null })?.n ?? null))
  if (sub === 'refazer') return lembrar(refazer(g, (corpo as { n?: number | null })?.n ?? null))
  if (sub === 'chat') {
    const c = corpo as unknown as { frase: string; agulha: Agulha; selecionado: string | null }
    const pend = [...g.projeto.pendencias].reverse().find((x) => x.resposta.tipo === 'completar')
    if (pend) return lembrar(responderCartao(g, pend.id, 'texto', c.frase))
    const x = aplicarResposta(g, interpretar(g, c.frase, c.agulha, c.selecionado), c.frase)
    return lembrar({ rev: g.projeto.rev, projeto: g.projeto, ...x, ...terminarDepois(g) } satisfies RespostaPedido)
  }
  if (sub.startsWith('chat/')) {
    const c = corpo as unknown as { opcao: string; texto: string }
    return lembrar({ ...responderCartao(g, decodeURIComponent(sub.slice(5)), c.opcao, c.texto), ...terminarDepois(g) })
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
    return lembrar({ ...ult, projeto: g.projeto, pedido: ult.pedido ? { ...ult.pedido, alvos, resumo: `Coloquei ${alvos.length} ideias na lista, cada uma com Desfazer. As de cortar esperam você confirmar.` } : null } satisfies RespostaOps)
  }
  if (sub === 'videos') {
    const c = corpo as unknown as { arquivos?: string[]; links?: string[]; antes_de?: string | null }
    const nomes = [...(c.arquivos ?? []), ...(c.links ?? [])]
    if (!nomes.length) throw new ErroApi(400, 'Escolha pelo menos um vídeo.')
    const p = structuredClone(g.projeto), [w, a] = p.formato === 'vertical' ? [1080, 1920] : [1920, 1080]
    const novos = nomes.map((x, k) => video(`V${p.videos.length + k + 1}`, x.split(/[\\/]/).pop() || 'Vídeo', 45 + k * 15, w, a, '2026-12-21T09:00:00'))
    g.projeto = { ...p, videos: [...p.videos, ...novos] }
    g.fala = { ...g.fala, ...falaPronta(novos) }
    g.chegou = { ...g.chegou, ...Object.fromEntries(novos.map((v) => [v.id, Date.now()])) }
    g.fotos = {}        // as fotos de antes não têm estes vídeos: desfazer passa a tirar só o que cada pedido pôs
    const ops = novos.map((v): Op => ({ op: 'video.inserir', video: v.id, antes_de: p.trechos.some((x) => x.id === c.antes_de) ? c.antes_de : null }))
    return lembrar(mudar(g, ops, 'mao', '', resumoDe(g, ops)))
  }
  if (sub === 'arquivo') {
    const nome = String((corpo as { caminho?: string })?.caminho ?? '').split(/[\\/]/).pop() ?? ''
    const midia = /\.(png|jpe?g|webp|gif)$/i.test(nome) ? 'imagem' as const : /\.(mp3|wav|m4a|aac|ogg)$/i.test(nome) ? 'som' as const : /\.(mp4|mov|webm|mkv)$/i.test(nome) ? 'video' as const : null
    if (!midia) throw new ErroApi(400, 'Esse tipo de arquivo não dá para pôr no vídeo. Use imagem, som ou vídeo.')
    const longo = /narra|voz/i.test(nome) ? 12 : 1.8
    const x: OpcaoAcervo = { origem: 'arquivo', ref: `destaq/arquivos/${nome}`, nome: nome.replace(/\.[^.]+$/, ''), midia, dur: midia === 'imagem' ? 2 : longo, url: midia === 'som' ? bipe(300, longo) : cara('#c9a2ff', 'M30 60 Q50 78 70 60'), ganho_db: 0 }
    if (midia === 'video') x.midia = 'imagem'        // sem um vídeo de verdade no exemplo, mostra uma figura
    if (!ACERVO.some((y) => y.origem === x.origem && y.ref === x.ref)) ACERVO.push(x)
    return x
  }
  if (sub === 'legenda.ass') return assDeExemplo(g.projeto, falaAteAgora(g))
  if (sub === 'fala') return comProtegidas(g, falaAteAgora(g))
  if (sub === 'janela') {
    if (metodo === 'DELETE') { g.janela = null; return { ok: true } }
    const c = corpo as unknown as { em: number; dur: number }
    g.janela = { geracao: (g.janela?.geracao ?? 0) + 1, estado: 'fazendo', progresso: 0, de: Math.max(0, c.em - 2), ate: Math.max(0, c.em - 2) + c.dur }
    return { geracao: g.janela.geracao }
  }
  if (sub === 'pronto') return g.render?.estado === 'pronto' || g.projeto.rev_gerada !== null ? { item_id: 'E1', url: MIDIA ? `${MIDIA}V1.mp4` : '', miniatura_url: miniatura(2, g.projeto.formato === 'vertical') } satisfies VideoPronto : null
  if (sub === 'preparar') { g.consertado = true; if ((corpo as { video?: string })?.video === g.projeto.videos[0].id) g.ouvirDeNovo = Date.now(); return { ok: true } }
  if (sub === 'gerar' && metodo === 'POST') teste.seguro = g.seguro = !!(corpo as { seguro?: boolean })?.seguro
  if (sub === 'gerar' && metodo === 'GET') {
    if (teste.previsao) return teste.previsao
    const n = g.projeto.itens.filter((i) => i.ligado && i.estado === 'esperando').length
    const paradas = g.projeto.desfoques.flatMap((d) => d.paradas ?? []), perdidos = paradas.filter((x) => x.motivo !== 'saiu').length, sairam = paradas.length - perdidos, surdos = g.projeto.videos.filter((v) => preparoDe(g)[v.id]?.fala.estado === 'erro')
    return { previsao_s: Math.round(montarEdl(g.projeto, { fala: g.fala }).total_final * 1.6), aprendido: false, avisos: [...(n ? [n === 1 ? '1 meme ainda está baixando: sai sem ele.' : `${n} memes ainda estão baixando: sai sem eles.`] : []), ...(perdidos ? [`${perdidos === 1 ? 'Um borrão perdeu' : `${perdidos} borrões perderam`} o alvo: marque de novo antes de gerar.`] : []), ...(sairam ? ['O que você borrou saiu da imagem: se voltar, marque de novo.'] : []), ...surdos.map((v) => `Não consegui ouvir o ${v.nome}: ele sai sem legenda.`)] } satisfies PrevisaoGerar
  }
  if (sub === 'gerar' && metodo === 'DELETE') { g.render = null; return { ok: true } }
  if (sub === 'gerar' && (corpo as { a_noite?: boolean })?.a_noite) { g.render = { estado: 'fila', progresso: 0, rev: g.projeto.rev, mensagem: 'Vai gerar hoje à 01:00.' }; return { ok: true } }
  if (sub === 'gerar') { g.render = { estado: 'gerando', progresso: 0, eta_s: 90, rev: g.projeto.rev }; return { ok: true } }
  if (sub === 'ia/estimar') { custosVistos.set(`${g.projeto.id}|${(corpo as { frase?: string }).frase}`, Date.now()); return CUSTO }
  if (sub === 'ia') {
    const c = corpo as unknown as { frase: string; agulha: Agulha }
    const repetido = uid && [...pedidosIA].find(([, x]) => x.uid === uid)
    if (repetido) return { pedido: repetido[0] }
    if (Date.now() - (custosVistos.get(`${g.projeto.id}|${c.frase}`) ?? 0) > 600000) throw new FaltaVerCusto('Veja o custo antes de pedir à IA.', CUSTO)
    const id = `ia${pedidosIA.size + 1}`
    pedidosIA.set(id, { g: g.projeto.id, frase: c.frase, agulha: c.agulha, desde: Date.now(), uid, perdido: teste.fecharNaIA })
    teste.fecharNaIA = false
    return { pedido: id }
  }
  if (sub === 'religar') {
    const c = corpo as unknown as { video: string }
    g.projeto = { ...g.projeto, rev: g.projeto.rev + 1, videos: g.projeto.videos.map((v) => (v.id === c.video ? { ...v, sumiu: false } : v)) }
    return { ok: true }
  }
  throw new ErroApi(404, 'Não encontrado.')
}
