// Pedidos do Destaq Cut ao app (seção 9 do contrato). No modo de exemplo quem responde é o destaqMock, que guarda o projeto
// na memória.
import { ErroApi, MOCK, api, MSG_SEM_CONEXAO, enviarArquivo, pedirAoApp } from './client'
import type {
  AbrirProjeto, ArquivoEscolhido, BuscaAcervo, CelularAberto, CorpoGerar, EstadoCelular, EstadoProjeto, EstimativaIA, Fala, NovoProjeto, OpcaoAcervo, Op, OrigemMidia, PedidoIA, PrevisaoGerar, ProjetoApagado, QuemFez, ResumoProjeto, RespostaOps, RespostaPedido, TipoMidia,
} from './tiposDestaq'

import type { Pronto } from './types'

const chamar = <T,>(m: string, c: string, corpo?: unknown): Promise<T> =>
  MOCK ? import('./destaqMock').then((x) => x.responderDestaq(m, c, corpo) as Promise<T>) : pedirAoApp<T>(m, c, corpo)

const p = (id: string) => `/api/destaq/${encodeURIComponent(id)}`
const e = encodeURIComponent

export interface CorpoOps { uid: string; rev_base: number; por: QuemFez; grupo: string | null; ops: Op[] }
/** `postado_quando`: dia em que a pessoa marcou como postado (opcional: sem ele, a tela só diz que já foi) */
export type VideoPronto = Pick<Pronto, 'item_id' | 'url' | 'miniatura_url' | 'postado_em'> & { postado?: boolean; postado_quando?: string }
export interface CorpoChat { uid: string; frase: string; agulha: { video: string; s: number } | null; selecionado: string | null }
export type PerguntaIA = Omit<CorpoChat, 'uid'>
/** 428: a pessoa ainda não viu o custo desta frase. A tela mostra o cartão do custo com `estimativa` e pede de novo. */
export class FaltaVerCusto extends ErroApi {
  constructor(mensagem: string, readonly estimativa: EstimativaIA) { super(428, mensagem) }
}
async function pedirIA(id: string, corpo: CorpoChat): Promise<{ pedido: string }> {
  const rota = `${p(id)}/ia`
  if (MOCK) return chamar('POST', rota, corpo)
  let r: Response
  try { r = await fetch(rota, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) }) } catch { throw new ErroApi(0, MSG_SEM_CONEXAO) }
  const j = await r.json().catch(() => null)
  // a conexão caiu no meio da resposta: o pedido pode ter entrado, então vale como "não sei", e não como resposta vazia
  if (r.ok && typeof j?.pedido !== 'string') throw new ErroApi(0, MSG_SEM_CONEXAO)
  if (r.ok) return j
  const d = j?.detail, e = [j?.estimativa, d?.estimativa, d, j].find((x) => typeof x?.usd === 'number') as EstimativaIA | undefined
  const frase = [d, d?.mensagem, j?.mensagem].find((x) => typeof x === 'string') as string | undefined
  if (r.status === 428 && e) throw new FaltaVerCusto(frase ?? 'Veja o custo antes de pedir à IA.', e)
  throw new ErroApi(r.status, frase ?? 'A IA não respondeu. Tente de novo.')
}

export const apiDestaq = {
  /** `apagados` = quantos estão na lixeira */
  listar: () => chamar<{ projetos: ResumoProjeto[]; apagados?: number }>('GET', '/api/destaq'),
  apagados: () => chamar<{ projetos: ProjetoApagado[] }>('GET', '/api/destaq?lixeira=1'),
  criar: (n: NovoProjeto) => chamar<{ id: string }>('POST', '/api/destaq', n),
  abrir: (id: string) => chamar<AbrirProjeto>('GET', p(id)),
  /** `em` = onde a pessoa está: o preparo começa por ali */
  /** `marca` = a do último `tempo` recebido: se a conta mudou sem o `rev` subir (a fala cresceu), vem `tempo` com `projeto` null */
  estado: (id: string, rev: number, em?: { video: string; s: number } | null, marca?: string | null) =>
    chamar<EstadoProjeto>('GET', `${p(id)}/estado?rev=${rev}${em ? `&em=${e(em.video)}:${Math.round(em.s * 10) / 10}` : ''}${marca ? `&tempo=${e(marca)}` : ''}`),
  ops: (id: string, corpo: CorpoOps) => chamar<RespostaOps>('POST', `${p(id)}/ops`, corpo),
  // o `uid` marca o pedido: se a resposta se perdeu e ele vai de novo, o app devolve o que já fez, sem fazer outra vez
  desfazer: (id: string, n: number | null = null, uid?: string) => chamar<RespostaOps>('POST', `${p(id)}/desfazer`, { n, uid }),
  refazer: (id: string, n: number | null = null, uid?: string) => chamar<RespostaOps>('POST', `${p(id)}/refazer`, { n, uid }),
  chat: (id: string, corpo: CorpoChat) => chamar<RespostaPedido>('POST', `${p(id)}/chat`, corpo),
  /** responde um cartão: "o1", "todas", "aplicar", "nao" ou "aqui:<vídeo>:<segundo>"; `texto` completa o que faltava */
  responder: (id: string, pendencia: string, opcao: string, texto = '', uid?: string) =>
    chamar<RespostaPedido>('POST', `${p(id)}/chat/${e(pendencia)}`, { opcao, texto, uid }),
  sugerir: (id: string, uid?: string) => chamar<RespostaOps>('POST', `${p(id)}/sugerir`, { uid }),
  fala: (id: string) => chamar<Fala>('GET', `${p(id)}/fala`),
  legenda: async (id: string, rev: number): Promise<string> => {
    const rota = `${p(id)}/legenda.ass?rev=${rev}`
    if (MOCK) return (await import('./destaqMock')).responderDestaq('GET', rota) as Promise<string>
    let r: Response
    try { r = await fetch(rota) } catch { throw new ErroApi(0, MSG_SEM_CONEXAO) }
    if (!r.ok) throw new ErroApi(r.status, 'Não consegui preparar a legenda da prévia.')
    return r.text()
  },
  janela: (id: string, em: number, dur = 10) => chamar<{ geracao: number }>('POST', `${p(id)}/janela`, { em, dur }),
  cancelarJanela: (id: string) => chamar<unknown>('DELETE', `${p(id)}/janela`),
  gerar: (id: string, a_noite = false, qualidade: string | null = null, seguro = false) =>
    chamar<{ ok: boolean }>('POST', `${p(id)}/gerar`, { qualidade, a_noite, seguro } satisfies CorpoGerar),
  /** quanto leva e o que vai ficar de fora, antes de gerar */
  previsaoDeGerar: (id: string) => chamar<PrevisaoGerar>('GET', `${p(id)}/gerar`),
  /** "sempre": a regra deixa de valer nos projetos novos deste canal (neste projeto, use regra.apagar).
   *  `soCortes`: sai só dos cortes automáticos */
  tirarSempre: (chave: string, canal: string, soCortes = false) => chamar<unknown>('DELETE', `/api/destaq/regras/${e(chave)}?canal=${e(canal)}${soCortes ? '&so_cortes=1' : ''}`),
  /** para a geração em andamento ou tira da fila */
  pararDeGerar: (id: string) => chamar<{ ok: boolean }>('DELETE', `${p(id)}/gerar`),
  /** o vídeo que já foi gerado, para assistir sem sair do editor */
  pronto: async (id: string): Promise<VideoPronto | null> => {
    if (MOCK) return chamar<VideoPronto | null>('GET', `${p(id)}/pronto`)
    const x = (await api.lote(id)).prontos
    return x.find((y) => y.item_id === 'E1') ?? x[0] ?? null
  },
  acervo: (q: string, midia?: TipoMidia | '') => chamar<BuscaAcervo>('GET', `/api/destaq/acervo?q=${e(q)}&midia=${midia ?? ''}`),
  urlAcervo: (origem: OrigemMidia, ref: string) => `/api/destaq/acervo/${e(origem)}/${e(ref)}/arquivo`,
  iaEstimar: (id: string, corpo: PerguntaIA) => chamar<EstimativaIA>('POST', `${p(id)}/ia/estimar`, corpo),
  /** lança FaltaVerCusto quando o custo desta frase ainda não foi mostrado */
  iaPedir: pedirIA,
  iaVer: (pedido: string) => chamar<PedidoIA>('GET', `/api/destaq/ia/${e(pedido)}`),
  iaCancelar: (pedido: string) => chamar<unknown>('DELETE', `/api/destaq/ia/${e(pedido)}`),
  religar: (id: string, video: string, caminho: string) => chamar<{ ok: boolean }>('POST', `${p(id)}/religar`, { video, caminho }),
  /** abre a janela do Windows; `um` = só um arquivo (procurar o vídeo que mudou de lugar); "midia" = também imagem e som.
   *  404 = app sem essa janela */
  escolherVideos: (um = false, tipo: 'video' | 'midia' = 'video') => chamar<{ arquivos: ArquivoEscolhido[] }>('POST', '/api/escolher_videos', { um, tipo }),
  /** mais vídeos no projeto, no fim ou antes de um pedaço */
  acrescentarVideos: (id: string, corpo: { arquivos: string[]; links: string[]; antes_de?: string | null }) => chamar<RespostaOps>('POST', `${p(id)}/videos`, { antes_de: null, ...corpo }),
  /** imagem, som ou vídeo da pessoa: o app copia para o projeto e devolve pronto para `midia.inserir` (origem "arquivo") */
  arquivo: (id: string, corpo: { caminho: string }) => chamar<OpcaoAcervo>('POST', `${p(id)}/arquivo`, corpo),
  /** ao apertar o microfone: carrega o modelo de fala enquanto a pessoa ainda fala */
  aquecerDitado: () => chamar<{ ok: boolean }>('POST', '/api/destaq/ditado/aquecer'),
  /** o que a pessoa falou no microfone do chat, em texto */
  ditado: (som: Blob): Promise<{ texto: string; aviso: string | null }> => {
    if (MOCK) return chamar('POST', '/api/destaq/ditado')
    const tipo = /ogg/.test(som.type) ? 'ogg' : /mp4/.test(som.type) ? 'm4a' : 'webm'
    return enviarArquivo('/api/destaq/ditado', new File([som], `pedido.${tipo}`, { type: som.type || 'audio/webm' })).promessa as Promise<{ texto: string; aviso: string | null }>
  },
  /** receber vídeos do celular pelo QR; fechar não apaga o que já chegou inteiro */
  celular: {
    abrir: () => chamar<CelularAberto>('POST', '/api/destaq/celular'),
    ver: (id: string) => chamar<EstadoCelular>('GET', `/api/destaq/celular/${e(id)}`),
    fechar: (id: string) => chamar<unknown>('DELETE', `/api/destaq/celular/${e(id)}`),
  },
  prepararDeNovo: (id: string, video: string) => chamar<{ ok: boolean }>('POST', `${p(id)}/preparar`, { video }),
  apagar: (id: string) => chamar<{ ok: boolean }>('DELETE', p(id)),
  restaurar: (id: string) => chamar<{ ok: boolean }>('POST', `${p(id)}/restaurar`),
}
