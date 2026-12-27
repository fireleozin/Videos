import type {
  Aparencia, Atividade, Canal, Config, CustoIA, ListaCanais, TemaReferencia, UsoIA, CorteBiblioteca, Download, EdicaoBiblioteca, EstiloPronto, Lote, LoteResumo,
  Atualizacao, ConsultaLink, Evento, LinhaDoTempo, NovoDownload, NovoLote, Plano, PreviaLimpeza, Referencia, ResultadoLimpeza, Regras, Sistema, Transcricao, Upload, VideoPasta,
  BibliotecaMemes, EdicaoMeme, FilaMemes, Meme, NovoMemeLink,
  CidadeClima, Clima, OpcoesAparencia, SeloSerie, Desafio, DesafioUI, TipoCanal, LoteCanal, IdentidadeCanal,
} from './types'

// ------------------------------------------------------------------ modo de demonstração
// Ativado com VITE_MOCK=1 (npm run dev:mock) ou abrindo a página com ?mock=1 (fica lembrado na aba).
function detectarMock(): boolean {
  if (import.meta.env.VITE_MOCK === '1') return true
  try {
    const q = new URLSearchParams(window.location.search).get('mock')
    if (q === '1') sessionStorage.setItem('mock', '1')
    if (q === '0') sessionStorage.removeItem('mock')
    return sessionStorage.getItem('mock') === '1'
  } catch {
    return false
  }
}
export const MOCK = detectarMock()

export class ErroApi extends Error {
  status: number
  constructor(status: number, mensagem: string) {
    super(mensagem)
    this.status = status
  }
}

/** Mensagem de "app fechado": a mesma em todo lugar, para a interface reconhecer (ehErroDeRede). */
export const MSG_SEM_CONEXAO = 'Sem conexão com o app. Confira se a janela do Destaq está aberta.'
/** O pedido nem chegou ao app (app fechado, rede, proxy de desenvolvimento sem o motor). */
export const ehErroDeRede = (e?: unknown) => {
  if (e instanceof ErroApi) return e.status === 0
  return /sem conex[aã]o com o (motor|app)|failed to fetch|networkerror/i.test(typeof e === 'string' ? e : String((e as Error)?.message ?? ''))
}

async function mensagemDeErro(r: Response): Promise<string> {
  try {
    const j = await r.json()
    if (typeof j?.detail === 'string') return j.detail
    if (typeof j?.detail?.mensagem === 'string') return [j.detail.mensagem, ...(j.detail.avisos ?? [])].join(' ')
    if (Array.isArray(j?.detail)) return j.detail.map((d: { msg?: string }) => d.msg).join('; ')
  } catch {
    /* sem corpo JSON */
  }
  if (r.status === 404) return 'Não encontrado.'
  if (r.status >= 500) return 'O app teve um problema interno. Os detalhes ficam no arquivo dados\\app.log, na pasta do app.'
  return `Erro ${r.status}`
}

/** 502/503/504, ou 500 sem corpo (o que o servidor de desenvolvimento devolve quando o motor não responde): é "app fechado". */
async function semMotor(r: Response): Promise<boolean> {
  // 503 com {"detail": "..."} é resposta do próprio app (ex.: previsão do tempo sem internet), não "app fechado"
  if (r.status === 503) {
    try { return typeof (await r.clone().json())?.detail !== 'string' } catch { return true }
  }
  if ([502, 503, 504].includes(r.status)) return true
  if (r.status !== 500) return false
  try { return !(await r.clone().text()).trim() } catch { return false }
}

export async function pedir<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  if (MOCK) {
    const { responderMock } = await import('./mock')
    return responderMock(metodo, caminho, corpo) as Promise<T>
  }
  return pedirAoApp<T>(metodo, caminho, corpo)
}

/** O pedido de verdade ao app (sem o modo de demonstração): usado por módulos com mock próprio (api/diaADia.ts). */
export async function pedirAoApp<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  let r: Response
  try {
    r = await fetch(caminho, {
      method: metodo,
      headers: corpo !== undefined ? { 'Content-Type': 'application/json' } : undefined,
      body: corpo !== undefined ? JSON.stringify(corpo) : undefined,
    })
  } catch {
    throw new ErroApi(0, MSG_SEM_CONEXAO)
  }
  if (!r.ok && (await semMotor(r))) throw new ErroApi(0, MSG_SEM_CONEXAO)
  if (!r.ok) throw new ErroApi(r.status, await mensagemDeErro(r))
  if (r.status === 204 || r.status === 202) {
    const t = await r.text()
    return (t ? JSON.parse(t) : null) as T
  }
  const tipo = r.headers.get('content-type') || ''
  return (tipo.includes('json') ? await r.json() : null) as T
}

const q = (o: Record<string, string | number | undefined>) =>
  Object.entries(o)
    .filter(([, v]) => v !== undefined && v !== '')
    .map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`)
    .join('&')

// ------------------------------------------------------------------ envio de arquivo (com progresso)
export function enviarArquivo(
  rota: string,
  arquivo: File,
  aoProgredir?: (fracao: number) => void,
  /** campos extras do formulário (ex.: nome e etiquetas de um meme) */
  campos?: Record<string, string>,
): { promessa: Promise<unknown>; cancelar: () => void } {
  if (MOCK) {
    let cancelado = false
    const promessa = new Promise((res, rej) => {
      let p = 0
      const passo = () => {
        if (cancelado) return rej(new ErroApi(0, 'Envio cancelado.'))
        p = Math.min(1, p + 0.08 + Math.random() * 0.1)
        aoProgredir?.(p)
        if (p >= 1) {
          import('./mock').then((m) => res(m.respostaUploadMock(rota, arquivo, campos)))
        } else setTimeout(passo, 160)
      }
      setTimeout(passo, 120)
    })
    return { promessa, cancelar: () => (cancelado = true) }
  }
  const xhr = new XMLHttpRequest()
  const promessa = new Promise((res, rej) => {
    xhr.open('POST', rota)
    xhr.upload.onprogress = (e) => e.lengthComputable && aoProgredir?.(e.loaded / e.total)
    xhr.onload = () => {
      let j: { detail?: string } | null = null
      try {
        j = JSON.parse(xhr.responseText)
      } catch {
        /* vazio */
      }
      if (xhr.status >= 200 && xhr.status < 300) res(j)
      else rej(new ErroApi(xhr.status, j?.detail || `Erro ${xhr.status} ao enviar o arquivo.`))
    }
    xhr.onerror = () => rej(new ErroApi(0, 'Sem conexão com o app durante o envio. Confira se a janela do Destaq está aberta.'))
    xhr.onabort = () => rej(new ErroApi(0, 'Envio cancelado.'))
    const fd = new FormData()
    fd.append('arquivo', arquivo)
    for (const [k, v] of Object.entries(campos ?? {})) fd.append(k, v)
    xhr.send(fd)
  })
  return { promessa, cancelar: () => xhr.abort() }
}

// ------------------------------------------------------------------ rotas
/** GET /api/canais/{canal}/opcoes */
export interface OpcoesCanal { bipe_palavrao: boolean; desfocar_placas: boolean; atraso_narracao_s: number; giria_transcricao?: boolean; hora_algarismo?: boolean; ocultar_nomes?: boolean }

export const api = {
  sistema: () => pedir<Sistema>('GET', '/api/sistema'),
  atividade: () => pedir<Atividade>('GET', '/api/atividade'),
  config: () => pedir<Config>('GET', '/api/config'),
  salvarConfig: (c: Partial<Config>) => pedir<Config>('PUT', '/api/config', c),
  regras: (canal?: string) => pedir<Regras>('GET', `/api/regras${canal ? `?canal=${encodeURIComponent(canal)}` : ''}`),
  salvarRegras: (texto: string, canal?: string) => pedir<Regras>('PUT', `/api/regras${canal ? `?canal=${encodeURIComponent(canal)}` : ''}`, { texto }),
  canais: () => pedir<ListaCanais>('GET', '/api/canais'),
  // 1.7.4: a tela não escolhe mais o tipo: canal novo nasce neutro (o servidor ainda aceita `tipo` de telas antigas)
  criarCanal: (nome: string, padrao = false) => pedir<Canal>('POST', '/api/canais', { nome, ...(padrao ? { padrao } : {}) }),
  /** 1.7.2: renomear, trocar o tipo, regras do lote e identidade do canal */
  editarCanal: (canal: string, d: { nome?: string; tipo?: TipoCanal; lote?: Partial<LoteCanal>; identidade?: Partial<IdentidadeCanal> }) =>
    pedir<Canal>('PUT', `/api/canais/${encodeURIComponent(canal)}`, d),
  /** apaga o canal; os lotes dele passam para `destino` (nada de vídeo é apagado) */
  apagarCanal: (canal: string, destino: string) =>
    pedir<ListaCanais & { lotes_movidos: number; destino: string }>('DELETE', `/api/canais/${encodeURIComponent(canal)}?${q({ destino })}`),
  canalPadrao: (canal: string) => pedir<ListaCanais>('PUT', '/api/canais/padrao', { id: canal }),
  /** 1.7.2: boas-vindas na primeira abertura de uma instalação nova */
  boasVindas: () => pedir<{ mostrar: boolean; canal: string }>('GET', '/api/boas-vindas'),
  responderBoasVindas: (d: { nome_canal: string; tipo?: TipoCanal; seu_nome?: string } | { pular: true }) =>
    pedir<unknown>('POST', '/api/boas-vindas', d),
  detalhesCanal: (canal: string) => pedir<Canal & { n_lotes: number; serie_ligada?: boolean; ocupado?: string }>('GET', `/api/canais/${encodeURIComponent(canal)}/detalhes`),

  /** P12 (1.4.1): `canal` = o estilo daquele canal (sem estilo próprio, vem o geral); sem canal = o geral/padrão */
  aparencia: (canal?: string) => pedir<Aparencia>('GET', `/api/aparencia${canal ? `?canal=${encodeURIComponent(canal)}` : ''}`),
  salvarAparencia: (a: Aparencia, canal?: string) => pedir<Aparencia>('PUT', `/api/aparencia${canal ? `?canal=${encodeURIComponent(canal)}` : ''}`, a),
  estiloGeralNoCanal: (canal: string) => pedir<Aparencia>('DELETE', `/api/aparencia?canal=${encodeURIComponent(canal)}`),
  estilos: () => pedir<EstiloPronto[]>('GET', '/api/aparencia/estilos'),
  /** Estilos de legenda e de gancho que o motor conhece agora (a tela monta a escolha a partir daqui). */
  opcoesAparencia: () => pedir<OpcoesAparencia>('GET', '/api/aparencia/opcoes'),
  /** Opções que valem por canal (bipe no palavrão, placas desfocadas, atraso da narração…). */
  opcoesCanal: (canal: string) => pedir<{ opcoes: OpcoesCanal; padroes: OpcoesCanal }>('GET', `/api/canais/${encodeURIComponent(canal)}/opcoes`),
  salvarOpcoesCanal: (canal: string, d: Partial<OpcoesCanal>) => pedir<{ opcoes: OpcoesCanal; padroes: OpcoesCanal }>('PUT', `/api/canais/${encodeURIComponent(canal)}/opcoes`, d),
  /** Série do canal (selo "DIA N · META") e faturamento do dia. */
  desafio: (canal: string) => pedir<DesafioUI>('GET', `/api/canais/${encodeURIComponent(canal)}/desafio`),
  salvarDesafio: (canal: string, d: Partial<Desafio>) => pedir<DesafioUI>('PUT', `/api/canais/${encodeURIComponent(canal)}/desafio`, d),
  novoCicloDesafio: (canal: string, d: { comeco?: string; prazo?: string; alvo?: number; nome?: string; inicial?: number }) =>
    pedir<DesafioUI>('POST', `/api/canais/${encodeURIComponent(canal)}/desafio/novo_ciclo`, d),
  desafios: () => pedir<{ desafios: DesafioUI[] }>('GET', '/api/desafios'),
  editarSeloLote: (id: string, d: { n?: number; texto?: string }) => pedir<{ ok: boolean }>('PUT', `/api/lotes/${encodeURIComponent(id)}/selo_serie`, d),
  serie: (canal: string) => pedir<SeloSerie>('GET', `/api/canais/${encodeURIComponent(canal)}/serie`),
  salvarSerie: (canal: string, d: Partial<SeloSerie>) => pedir<SeloSerie>('PUT', `/api/canais/${encodeURIComponent(canal)}/serie`, d),
  /** Hashtags fixas do canal (vão no fim da descrição de cada corte dele). */
  hashtagsCanal: (canal: string) => pedir<{ hashtags: string }>('GET', `/api/canais/${encodeURIComponent(canal)}/hashtags`),
  salvarHashtagsCanal: (canal: string, hashtags: string) =>
    pedir<{ hashtags: string }>('PUT', `/api/canais/${encodeURIComponent(canal)}/hashtags`, { hashtags }),
  /** "Liberar sempre este nome neste canal": o app para de bipar o nome nos próximos lotes do canal. */
  nomesLiberados: (canal: string) => pedir<{ nomes: string[] }>('GET', `/api/canais/${encodeURIComponent(canal)}/nomes_liberados`),
  tirarNomeLiberado: (canal: string, nome: string) =>
    pedir<{ nomes: string[] }>('DELETE', `/api/canais/${encodeURIComponent(canal)}/nomes_liberados?${q({ nome })}`),
  liberarNome: (canal: string, nome: string) => pedir<{ nomes: string[] }>('POST', `/api/canais/${encodeURIComponent(canal)}/nomes_liberados`, { nome }),
  /** Apaga o selo da série guardado no lote (o próximo render calcula de novo). */
  apagarSeloLote: (id: string) => pedir<{ ok: boolean }>('DELETE', `/api/lotes/${encodeURIComponent(id)}/selo_serie`),
  salvarFaturamento: (canal: string, valor: number, data?: string) =>
    pedir<SeloSerie & { desafio?: DesafioUI }>('POST', `/api/canais/${encodeURIComponent(canal)}/faturamento`, { valor, ...(data ? { data } : {}) }),
  enviarAvatar: (f: File, p?: (x: number) => void) =>
    enviarArquivo('/api/aparencia/avatar', f, p) as { promessa: Promise<{ avatar_url: string }>; cancelar: () => void },

  lotes: () => pedir<LoteResumo[]>('GET', '/api/lotes'),
  lote: (id: string) => pedir<Lote>('GET', `/api/lotes/${encodeURIComponent(id)}`),
  criarLote: (n: NovoLote) => pedir<{ id: string }>('POST', '/api/lotes', n),
  enviarVideo: (f: File, p?: (x: number) => void) =>
    enviarArquivo('/api/upload', f, p) as { promessa: Promise<Upload>; cancelar: () => void },
  salvarPlano: (id: string, plano: Plano) => pedir<unknown>('PUT', `/api/lotes/${encodeURIComponent(id)}/plano`, plano),
  renderizar: (id: string, itens?: string[], quando?: 'noite', extra?: { avisos_aceitos?: string[]; so_fortes?: boolean }) =>
    pedir<unknown>('POST', `/api/lotes/${encodeURIComponent(id)}/renderizar`, { ...(itens ? { itens } : {}), ...(quando ? { quando, ...extra } : {}) }),
  reanalisar: (id: string) => pedir<unknown>('POST', `/api/lotes/${encodeURIComponent(id)}/reanalisar`),
  gerarPrevia: (id: string, item: string) =>
    pedir<unknown>('POST', `/api/lotes/${encodeURIComponent(id)}/previa/${encodeURIComponent(item)}`),
  apagarLote: (id: string) => pedir<unknown>('DELETE', `/api/lotes/${encodeURIComponent(id)}`),
  linhaDoTempo: (id: string, video: string, barras = 400) =>
    pedir<LinhaDoTempo>('GET', `/api/lotes/${encodeURIComponent(id)}/linha_do_tempo/${encodeURIComponent(video)}?barras=${barras}`),
  transcricao: (id: string, video: string) =>
    pedir<Transcricao>('GET', `/api/lotes/${encodeURIComponent(id)}/transcricao/${encodeURIComponent(video)}`),

  cortes: (o: { busca?: string; filtro?: string; ordem?: string } = {}) =>
    pedir<CorteBiblioteca[]>('GET', `/api/cortes?${q(o)}`),
  editarCorte: (lote: string, item: string, d: EdicaoBiblioteca) =>
    pedir<{ ok: boolean; agendamento?: 'cancelado' | 'tarde' | null }>('PUT', `/api/cortes/${encodeURIComponent(lote)}/${encodeURIComponent(item)}`, d),

  entrarClaude: () => pedir<{ ok: boolean }>('POST', '/api/claude/entrar'),
  estadoEntrarClaude: () => pedir<{ abrindo: boolean; logado: boolean; link: string | null }>('GET', '/api/claude/entrar'),
  sinal: () => pedir<{ ok: boolean }>('POST', '/api/sinal'),
  sair: () => pedir<{ ok: boolean }>('POST', '/api/sair'),
  eventos: () => pedir<Evento[]>('GET', '/api/eventos'),
  atualizacao: (forcar = false) => pedir<Atualizacao>('GET', `/api/atualizacao${forcar ? '?forcar=true' : ''}`),
  instalarAtualizacao: () => pedir<{ ok: boolean; versao: string }>('POST', '/api/atualizacao/instalar'),
  salvarChaveGithub: (chave: string) => pedir<Atualizacao>('PUT', '/api/atualizacao/chave', { chave }),
  escolherPasta: (para?: 'downloads') =>
    pedir<{ caminho: string; videos: number; minutos?: number }>('POST', `/api/escolher_pasta${para ? `?para=${para}` : ''}`),
  /** 1.8.1: janela do Windows que mostra os vídeos (um ou vários); vazio se cancelar */
  /** no navegador do dia a dia (Chrome, se tiver), não na janela do app; false = a tela abre do jeito antigo */
  abrirSite: (url: string) => pedir<{ aberto: boolean }>('POST', '/api/abrir_site', { url }),
  escolherVideos: () => pedir<{ caminhos: string[] }>('POST', '/api/escolher_videos'),
  reagendar: (id: string) => pedir<{ ok: boolean; plano: Plano }>('POST', `/api/lotes/${encodeURIComponent(id)}/reagendar`),
  editarLote: (id: string, d: { nome?: string; postar_em?: string }) =>
    pedir<LoteResumo>('PUT', `/api/lotes/${encodeURIComponent(id)}`, d),
  /** 1.7.2: com o canal, a estimativa usa as regras do lote dele (cortes, reservas, "Mais sugestões") */
  custoIA: (minutos: number, o?: { canal?: string; cortes?: number; maisSugestoes?: boolean; total?: number }) => pedir<CustoIA>('GET',
    `/api/custo_ia?minutos=${Math.max(1, Math.round(minutos))}${o?.canal ? `&canal=${encodeURIComponent(o.canal)}` : ''}`
    + `${o?.cortes ? `&cortes=${o.cortes}` : ''}${o?.maisSugestoes !== undefined ? `&mais_sugestoes=${o.maisSugestoes ? 1 : 0}` : ''}${o?.total ? `&total=${o.total}` : ''}`),
  usoIA: () => pedir<UsoIA>('GET', '/api/uso_ia'),
  /** incluirCartao: também as cópias do cartão de memória de lotes prontos (normalmente guardadas para sempre). */
  limpeza: (incluirCartao = false) => pedir<PreviaLimpeza>('GET', `/api/limpeza${incluirCartao ? '?incluir_cartao=true' : ''}`),
  limpar: (incluirCartao = false) => pedir<ResultadoLimpeza>('POST', `/api/limpeza${incluirCartao ? '?incluir_cartao=true' : ''}`),

  consultarLink: (url: string) => pedir<ConsultaLink>('POST', '/api/downloads/consultar', { url }),
  /** 1.7.8: abre o Explorador com o arquivo baixado já selecionado */
  mostrarDownload: (id: string) => pedir<{ ok: boolean; caminho?: string }>('POST', '/api/abrir_pasta', { alvo: 'download', id }),
  /** Abre a pasta no Explorador de Arquivos do Windows (no PC onde o app roda). */
  abrirPasta: (alvo: 'prontos' | 'downloads' | 'dados' | 'arquivo', lote?: string, caminho?: string) =>
    pedir<{ ok: boolean; caminho: string }>('POST', '/api/abrir_pasta', { alvo, ...(lote ? { lote } : {}), ...(caminho ? { caminho } : {}) }),

  downloads: () => pedir<Download[]>('GET', '/api/downloads'),
  baixar: (d: NovoDownload) => pedir<{ id: string }>('POST', '/api/downloads', d),
  apagarDownload: (id: string) => pedir<unknown>('DELETE', `/api/downloads/${encodeURIComponent(id)}`),
  /** Vídeos de uma pasta (ou o próprio arquivo), em ordem natural pelo nome, com duração e miniatura. */
  pastaVideos: (caminho: string) => pedir<VideoPasta[]>('GET', `/api/pasta_videos?${q({ caminho })}`),

  referencias: (canal?: string) => pedir<Referencia[]>('GET', `/api/referencias${canal ? `?canal=${encodeURIComponent(canal)}` : ''}`),
  criarReferencia: (nome: string, links: string[], canal?: string, tema?: TemaReferencia) =>
    pedir<{ id: string }>('POST', '/api/referencias', { nome, links, canal, tema: tema ?? '' }),
  editarReferencia: (id: string, d: { guia?: string; ativa?: boolean }) =>
    pedir<unknown>('PUT', `/api/referencias/${encodeURIComponent(id)}`, d),
  completarReferencias: (canal: string) => pedir<{ ok: boolean; n: number }>('POST', `/api/referencias/completar?canal=${encodeURIComponent(canal)}`),
  analisarReferencia: (id: string) => pedir<unknown>('POST', `/api/referencias/${encodeURIComponent(id)}/analisar`),
  apagarReferencia: (id: string) => pedir<unknown>('DELETE', `/api/referencias/${encodeURIComponent(id)}`),

  // Biblioteca de memes (arquivos só neste PC)
  memes: () => pedir<BibliotecaMemes>('GET', '/api/memes'),
  baixarMemes: (o: { ids?: string[]; todos?: boolean; refazer?: boolean }) =>
    pedir<{ na_fila: number; fila: FilaMemes }>('POST', '/api/memes/baixar', o),
  pararMemes: () => pedir<{ tirados: number; fila: FilaMemes }>('POST', '/api/memes/parar'),
  editarMeme: (id: string, d: EdicaoMeme) => pedir<Meme>('PUT', `/api/memes/${encodeURIComponent(id)}`, d),
  novoMeme: (d: NovoMemeLink) => pedir<Meme>('POST', '/api/memes', d),
  apagarMeme: (id: string) => pedir<{ meme: Meme | null }>('DELETE', `/api/memes/${encodeURIComponent(id)}`),
  enviarMeme: (f: File, campos: { nome: string; tags: string; tipo?: string; inicio?: string; fim?: string }, p?: (x: number) => void) =>
    enviarArquivo('/api/memes/upload', f, p, Object.fromEntries(Object.entries(campos).filter(([, v]) => v !== undefined)) as Record<string, string>) as
      { promessa: Promise<Meme>; cancelar: () => void },
  importarMemes: (f: File, p?: (x: number) => void) =>
    enviarArquivo('/api/memes/importar', f, p) as { promessa: Promise<BibliotecaMemes & { importados: number; arquivos: number }>; cancelar: () => void },
}

// Previsão do tempo da tela Hoje (Open-Meteo, pelo app: o navegador não fala com o serviço direto)
export const apiClima = {
  /** cidade = null quando nenhuma foi escolhida; sem internet vem o último cache com desatualizado = true */
  clima: () => pedir<Clima>('GET', '/api/clima'),
  cidades: (busca: string) => pedir<CidadeClima[]>('GET', `/api/clima/cidades?${q({ q: busca })}`),
}

export const urlExportarMemes = '/api/memes/exportar'

export const urlVideoOriginal = (lote: string, video: string) => `/api/video?${q({ lote, video })}`
export const urlMiniatura = (lote: string, video: string, t: number) =>
  MOCK ? null : `/api/miniatura?${q({ lote, video, t: t.toFixed(1) })}`
