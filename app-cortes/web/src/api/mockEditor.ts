// Modo de demonstração do editor do corte (1.6.0): respostas de exemplo das rotas novas e um corte já editado.
import { ErroApi } from './client'
import type { EfeitoPronto, VistaGoPro } from './tiposEditor'
import type { Corte, Lote } from './types'
import './tiposEditor'

type Achar = (id: string) => Lote

const FRASES = ('aí ela entrou no carro e falou assim moço eu te conheço de algum lugar e eu falei não senhora '
  + 'primeira vez que eu te vejo ela disse que eu era o ex dela que tinha sumido com o cachorro dela kkkk mano eu não '
  + 'sabia nem o que responder fiquei quieto e ela continuou contando a história toda até chegar no destino').split(' ')

function rng(seed: number) {
  let a = seed >>> 0
  return () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296 }
}

const EFEITOS: EfeitoPronto[] = [
  { id: 'freesound_585257', nome: 'Swoosh curtinho', tipo: 'som', modo: 'som', duracao: 0.45, baixado: true, etiquetas: ['whoosh'], origem: 'pronto' },
  { id: 'freesound_611113', nome: 'Ding de sino', tipo: 'som', modo: 'som', duracao: 2.5, baixado: true, etiquetas: ['ding'], origem: 'pronto' },
  { id: 'freesound_850097', nome: 'Pop', tipo: 'som', modo: 'som', duracao: 0.09, baixado: true, etiquetas: ['pop'], origem: 'pronto' },
  { id: 'mixkit_v_4111', nome: 'Glitch de tela com chiado', tipo: 'transicao', modo: 'screen_rapido', duracao: 11.3, baixado: true, etiquetas: ['glitch'], origem: 'pronto' },
  { id: 'mixkit_v_1159', nome: 'Brilho de luz (light leak)', tipo: 'overlay', modo: 'screen', duracao: 8, baixado: false, etiquetas: ['luz'], origem: 'pronto' },
  { id: 'contador_rs', nome: 'R$ subindo', tipo: 'animacao', modo: 'alfa', duracao: 2.4, baixado: true, etiquetas: [], origem: 'animacao' },
  { id: 'seta', nome: 'Seta', tipo: 'animacao', modo: 'alfa', duracao: 2, baixado: true, etiquetas: [], origem: 'animacao' },
  { id: 'circulo', nome: 'Círculo de destaque', tipo: 'animacao', modo: 'alfa', duracao: 2, baixado: true, etiquetas: [], origem: 'animacao' },
]

const vistas: Record<string, Record<string, VistaGoPro>> = {}
const origemVistas: Record<string, { de: 'ultima_vez'; camera?: string }> = {}
const procuras: Record<string, number> = {}
const placasIA = { instalado: null as 'n' | 's' | null, ligado: true, inicio: 0, variante: 's' as 'n' | 's' }
function estadoPlacasIA() {
  const baixando = placasIA.inicio > 0 && Date.now() - placasIA.inicio < 3000
  if (placasIA.inicio && !baixando) { placasIA.instalado = placasIA.variante; placasIA.inicio = 0 }
  return {
    instalado: placasIA.instalado, ligado: placasIA.ligado && !!placasIA.instalado, licenca: 'AGPL-3.0', padrao: 's' as const,
    aviso: 'Licença AGPL-3.0: uso próprio sem problema; se o app for vendido/distribuído, isso exige abrir o código. Baixar mesmo assim?',
    variantes: [{ id: 'n' as const, nome: 'Rápido (10 MB)', mb: 10.5 }, { id: 's' as const, nome: 'Caprichado (38 MB)', mb: 37.8 }],
    ms_por_quadro: placasIA.instalado ? 61 : null, segundos_por_minuto: placasIA.instalado ? 22 : null,
    baixando, progresso: baixando ? Math.min((Date.now() - placasIA.inicio) / 3000, 1) : 0, erro: null,
  }
}
let enfeitado = false

/** O corte das 21h do lote de exemplo já vem com efeitos, um desfoque e uma placa achada para conferir. */
function enfeitar(achar: Achar) {
  if (enfeitado) return
  enfeitado = true
  try {
    const l = achar('2026-12-13_101500_corridas_sexta')
    if (l.plano?.modo !== 'cortes') return
    const c = l.plano.cortes.find((x) => x.id === 'C1')
    if (!c) return
    c.edicoes = [
      { id: 'e1', tipo: 'zoom', video: 'V1', inicio: 80.2, fim: 81.0, intensidade: 'forte' },
      { id: 'e2', tipo: 'velocidade', video: 'V1', inicio: 95.0, fim: 99.0, velocidade: 1.5 },
      { id: 'e3', tipo: 'replay', video: 'V1', inicio: 110.0, fim: 112.0, velocidade: 0.7 },
      { id: 'e4', tipo: 'congelar', video: 'V1', inicio: 116.5, fim: 117.5 },
      { id: 'e5', tipo: 'transicao', video: 'V1', inicio: 124.2, fim: 124.2, trecho: 1, estilo: 'flash' },
      { id: 'e6', tipo: 'pronto', video: 'V1', inicio: 142.0, fim: 142.6, efeito: 'freesound_585257', nome: 'Swoosh curtinho', origem: 'pronto' },
    ]
    c.desfoques = [{ id: 'd1', video: 'V1', x: 0.44, y: 0.612, w: 0.122, h: 0.078, motivo: 'placa' }]
    c.trechos_originais = c.trechos.map((t) => ({ ...t }))
    c.trechos[0] = { ...c.trechos[0], inicio: 73.4 }
    c.efeitos_usados = { ...(c.efeitos_usados ?? {}), popups: [[18.4, 'R$ 23,40']], edicoes: [] } as Corte['efeitos_usados']
  } catch {
    /* lote de exemplo sem esse corte: segue sem enfeite */
  }
}

export async function responderMockEditor(metodo: string, rota: string, params: URLSearchParams, corpo: unknown,
  achar: Achar): Promise<unknown> {
  enfeitar(achar)
  let r: RegExpMatchArray | null
  if ((r = rota.match(/^\/api\/lotes\/([^/]+)\/onda\/([^/]+)$/))) {
    achar(r[1])
    const ini = Number(params.get('ini') ?? 0)
    const fim = Number(params.get('fim') ?? 30)
    const n = Number(params.get('barras') ?? 320)
    const alea = rng(Math.round(ini * 10) + 7)
    const barras = Array.from({ length: n }, (_, i) => {
      const t = ini + ((fim - ini) * i) / n
      const fala = Math.sin(t * 1.7) + Math.sin(t * 0.43) > -0.6
      return +(fala ? 0.35 + alea() * 0.6 : 0.04 + alea() * 0.12).toFixed(3)
    })
    const palavras: [number, number, string][] = []
    let t = Math.ceil(ini * 2) / 2
    let k = Math.floor(ini)
    while (t < fim) {
      const fala = Math.sin(t * 1.7) + Math.sin(t * 0.43) > -0.6
      if (fala) { palavras.push([+t.toFixed(2), +(t + 0.3).toFixed(2), FRASES[k % FRASES.length]]); k++ }
      t += 0.38
    }
    return { ini, fim, duracao_video: 1843.2, barras, palavras }
  }
  if (rota === '/api/placas_ia') {
    if (metodo === 'PUT') placasIA.ligado = !!(corpo as { ligado?: boolean }).ligado
    if (metodo === 'DELETE') placasIA.instalado = null
    return estadoPlacasIA()
  }
  if (rota === '/api/placas_ia/baixar') {
    placasIA.variante = (corpo as { variante?: 'n' | 's' }).variante ?? 's'
    placasIA.inicio = Date.now()
    return estadoPlacasIA()
  }
  if (rota === '/api/editor/efeitos') return { efeitos: structuredClone(EFEITOS), baixados: EFEITOS.filter((e) => e.baixado).length }
  if ((r = rota.match(/^\/api\/lotes\/([^/]+)\/vistas$/))) {
    const l = achar(r[1])
    // demonstração: o lote da GoPro já começa com as vistas da última vez
    const novo = !(l.id in vistas)
    const v = (vistas[l.id] ??= {})
    const h = l.videos.filter((x) => !x.vertical)
    if (novo && h.length) {
      v.estrada = { video: h[0].id, tempo: 20, x: 0.34, y: 0, w: 0.32, h: 1 }
      if (h[1]) v.interior = { video: h[1].id, tempo: 15, x: 0.3, y: 0, w: 0.32, h: 1 }
      origemVistas[l.id] = { de: 'ultima_vez', camera: 'GoPro HERO8' }
    }
    if (metodo === 'PUT') {
      delete origemVistas[l.id]
      for (const [nome, x] of Object.entries(corpo as Record<string, VistaGoPro | null>)) {
        if (x === null) delete v[nome]
        else v[nome] = x
      }
    }
    return { vistas: structuredClone(v), videos_horizontais: h.map((x) => x.id), origem: origemVistas[l.id] ?? null }
  }
  if ((r = rota.match(/^\/api\/lotes\/([^/]+)\/placas\/([^/]+)$/))) {
    const l = achar(r[1])
    const c = l.plano?.modo === 'cortes' ? l.plano.cortes.find((x) => x.id === decodeURIComponent(r![2])) : undefined
    if (!c) throw new ErroApi(404, 'Corte não encontrado.')
    const chave = `${l.id}/${c.id}`
    if (metodo === 'POST' && procuras[chave] === undefined) procuras[chave] = Date.now()
    const desde = procuras[chave]
    const segundos_lidos = c.trechos.reduce((s, t) => s + t.fim - t.inicio, 0)
    if (desde === undefined) return { estado: null, progresso: 0, placas: [], segundos_lidos: 0, detector: null, erro: null }
    const prog = Math.min((Date.now() - desde) / 1500, 1)
    if (prog < 1) return { estado: 'procurando', progresso: prog, placas: [], segundos_lidos, detector: null, erro: null }
    delete procuras[chave]
    const t0 = c.trechos[0]
    return { estado: 'pronto', progresso: 1, detector: 'cv', erro: null, segundos_lidos, placas: [
      { video: t0.video, inicio: t0.inicio + 1, fim: t0.inicio + 6, t: t0.inicio + 3, x: 0.45, y: 0.622, w: 0.104, h: 0.064, nota: 0.82, n: 5 },
      { video: t0.video, inicio: t0.inicio + 20, fim: t0.inicio + 22, t: t0.inicio + 21, x: 0.4, y: 0.87, w: 0.2, h: 0.09, nota: 0.51, n: 2 },
    ] }
  }
  if ((r = rota.match(/^\/api\/lotes\/([^/]+)\/meus_trechos$/))) {
    const l = achar(r[1])
    if (l.plano?.modo !== 'cortes') throw new ErroApi(400, '“Meus trechos” é para lotes de cortes.')
    const d = corpo as { trechos: { video: string; inicio: number; fim: number }[]; titulo_gancho?: string; tirar_pausas?: boolean }
    if (!d.trechos?.length) throw new ErroApi(400, 'Marque pelo menos um trecho.')
    if (new Set(d.trechos.map((t) => t.video)).size > 5) throw new ErroApi(400, 'Um corte junta no máximo 5 vídeos.')
    const cortes = l.plano.cortes
    const maior = Math.max(0, ...cortes.map((c) => Number(/^C(\d+)$/.exec(c.id)?.[1] ?? 0)))
    const id = `C${maior + 1}`
    const usados = new Set(cortes.filter((c) => c.aprovado).map((c) => c.horario))
    const horario = ['09:00', '12:00', '15:00', '18:00', '21:00'].find((h) => !usados.has(h)) ?? ''
    const dur = d.trechos.reduce((s, t) => s + t.fim - t.inicio, 0)
    const est = +(dur * (d.tirar_pausas === false ? 1 : 0.9)).toFixed(1)
    const avisos = [
      ...(est < 14 ? [`Ficou com ${Math.round(est)} s depois de tirar as pausas: abaixo de 14 s, curto demais para as redes. Marque mais um pedaço.`] : []),
      ...(!horario ? ['Todos os horários do dia já têm corte: escolha um horário para este (ou troque com outro).'] : []),
    ]
    cortes.push({
      id, aprovado: true, reserva: false, titulo_gancho: d.titulo_gancho?.trim() || 'Novelinha: o passageiro misterioso', ganchos_alternativos: [],
      descricao: '', motivo: 'Corte feito à mão em “Meus trechos”.', forca: 70, nota_gancho: 70, nota_arco: 70, nota_emocao: 70,
      nota_autonomia: 70, longo: est >= 66, horario, modo: 'auto', desfocar: false, tirar_pausas: d.tirar_pausas !== false,
      formato: 'vertical', trechos: d.trechos.map((t) => ({ ...t })), duracao: +dur.toFixed(1), duracao_estimada: est,
      etiquetas: ['Feito à mão'], critica: null, previa_url: null, previa_estado: null, manual: true, avisos,
    })
    return { id, duracao_estimada: est, avisos, horario }
  }
  return undefined
}
