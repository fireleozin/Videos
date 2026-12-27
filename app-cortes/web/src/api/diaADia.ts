// Rotas da 1.4.1 (uso do dia a dia). Contrato em docs/API.md › "Rotas da 1.4.1".
// Com ?mock=1 respondem dados de exemplo daqui mesmo (mockDiaADia.ts), sem passar pelo mock geral.
import { ErroApi, MOCK, MSG_SEM_CONEXAO, enviarArquivo, pedirAoApp } from './client'
import type { ResultadoPost } from './types'

async function pedir<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  if (MOCK) {
    const { responderDia } = await import('./mockDiaADia')
    return responderDia(metodo, caminho, corpo) as Promise<T>
  }
  return pedirAoApp<T>(metodo, caminho, corpo)
}
const e = encodeURIComponent

export interface AnexoSalvo { nome: string; bytes: number; tipo: 'imagem' | 'arquivo' }
export interface RelatoSalvo { id: string; nome: string; texto: string; pasta: string; zip: string; anexos: AnexoSalvo[] }

async function relatarComAnexos(descricao: string, anexos: { arquivo: File; nome: string }[]): Promise<RelatoSalvo> {
  if (MOCK) {
    const { responderDia } = await import('./mockDiaADia')
    return responderDia('POST', '/api/diagnostico/relato', {
      descricao, anexos: anexos.map((a) => ({ nome: a.nome, bytes: a.arquivo.size, tipo: a.arquivo.type })),
    }) as Promise<RelatoSalvo>
  }
  const form = new FormData()
  form.append('descricao', descricao)
  for (const a of anexos) form.append('anexos', a.arquivo, a.nome)
  let r: Response
  try {
    r = await fetch('/api/diagnostico/relato', { method: 'POST', body: form })
  } catch {
    throw new ErroApi(0, MSG_SEM_CONEXAO)
  }
  if (!r.ok) {
    let msg = r.status === 413 ? 'Os anexos ficaram grandes demais. Tire algum e tente de novo.' : `Erro ${r.status}`
    try { const j = await r.json(); if (typeof j?.detail === 'string') msg = j.detail } catch { /* sem corpo JSON */ }
    if ([502, 503, 504].includes(r.status)) throw new ErroApi(0, MSG_SEM_CONEXAO)
    throw new ErroApi(r.status, msg)
  }
  return r.json() as Promise<RelatoSalvo>
}

// ------------------------------------------------------------------ tipos
export interface EstadoExportar {
  id: string
  estado: 'copiando' | 'pronto' | 'erro' | 'cancelado'
  destino: string
  total: number
  feitos: number
  pulados: number
  bytes_total: number
  bytes_feitos: number
  progresso: number
  atual: string
  erro: string | null
  eta_s: number | null
}

export interface Previsao {
  etapas: { etapa: string; segundos: number; n: number }[]
  analise_s: number | null
  render_s: number | null
  aprendido: boolean
  execucoes: number
  minutos: number
}

export interface LinkCelular { token: string; url: string; qr_svg: string | null; expira_em: number; ip: string; porta: number }
/** "Mandar o dia para o celular": um QR com os vídeos prontos do dia, cada um com os textos do post */
export interface ItemCelularDia { titulo: string; descricao: string; hashtags: string; comentario: string; video_url: string; horario: string
  /** redes em que ainda não foi marcado como postado (1.8.3) */
  falta?: string[]; versao?: '' | 'longa' | 'curta'; lote?: string; item_id?: string }
export interface LinkCelularDia extends LinkCelular { expira?: number; itens: ItemCelularDia[] }

export interface ResumoPacote {
  canal: string
  nome: string
  existe: boolean
  regras: boolean
  referencias: number
  estilo: boolean
  logo: boolean
  dias_serie: number
  dias_novos: number
  dias_diferentes: string[]
  exportado_em?: number
  /** 1.7.2: canal já é o padrão deste PC */
  padrao_atual?: boolean
  /** 1.7.2: o PC só tem um canal, sem lotes: o importado deve virar o padrão */
  sugerir_padrao?: boolean
  /** 1.7.2: esse canal é o "Meu canal" de fábrica, vazio: sai e o importado toma o lugar */
  substitui_meu_canal?: boolean
}
export interface ResultadoImportar { canal: string; criado: boolean; referencias: number; dias_atualizados: number; logo: boolean; regras: boolean; padrao?: boolean; removido?: string }

export interface MudancaAgenda {
  lote: string
  item_id: string
  titulo: string
  motivo: 'sobra' | 'conflito'
  de: { dia: string | null; horario: string | null }
  para: { dia: string; horario: string }
}
export interface Estoque {
  sobras: { lote: string; item_id: string; titulo: string; dia: string; horario: string }[]
  conflitos: { dia: string; horario: string; itens: { lote: string; item_id: string; titulo: string }[] }[]
  mudancas: MudancaAgenda[]
  sem_vaga: number
}

export interface ValorOuvido {
  video: string
  tempo: number
  t_no_corte: number
  ouvido: string
  texto: string
  frase: string
  acao: 'manter' | 'tirar' | 'corrigir'
}
export interface ValoresCorte { itens: ValorOuvido[]; sem_transcricao: boolean }
export interface OuvidoFechamento { valor: number; texto: string; lote: string; data: string; frase: string }

export interface ResumoDisco {
  livre_gb: number | null
  gb_por_dia: number | null
  dias_medidos: number
  dias_restantes: number | null
  copias: { lote: string; nome: string; bytes: number; gb: number; tem_cartao: boolean }[]
  copias_gb: number
}

export interface PendenteResultado { lote: string; item_id: string; titulo: string; miniatura_url: string | null; postado_ha_dias: number }

// ------------------------------------------------------------------ rotas
export const apiDia = {
  diagnostico: () => pedir<{ texto: string; gerado_em: number }>('GET', '/api/diagnostico'),
  /** "Relatar problema": texto + anexos (prints colados, arquivos) num multipart. Grava a pasta do relato e o .zip. */
  relatar: (descricao: string, anexos: { arquivo: File; nome: string }[] = []) => relatarComAnexos(descricao, anexos),
  abrirRelato: (id: string) => pedir<{ ok: boolean; caminho: string }>('POST', `/api/diagnostico/relato/${e(id)}/abrir`),

  exportar: (itens: { lote: string; item: string }[], destino: string, com_legenda = true) =>
    pedir<EstadoExportar>('POST', '/api/exportar', { itens, destino, com_legenda }),
  estadoExportar: (id: string) => pedir<EstadoExportar>('GET', `/api/exportar/${e(id)}`),
  cancelarExportar: (id: string) => pedir<EstadoExportar>('DELETE', `/api/exportar/${e(id)}`),
  abrirDestino: (id: string) => pedir<{ ok: boolean; caminho: string }>('POST', `/api/exportar/${e(id)}/abrir`),
  escolherDestino: () => pedir<{ caminho: string }>('POST', '/api/escolher_pasta?para=exportar'),

  previsao: (minutos: number, modo: 'cortes' | 'edicao' = 'cortes') =>
    pedir<Previsao>('GET', `/api/previsao?minutos=${Math.max(0.1, minutos)}&modo=${modo}`),

  salvarComentario: (lote: string, item: string, texto: string) =>
    pedir<{ comentario_fixar: string; comentario_editado: boolean }>('PUT', `/api/cortes/${e(lote)}/${e(item)}/comentario`, { texto }),
  salvarResultado: (lote: string, item: string, d: Partial<Record<'views' | 'curtidas' | 'comentarios' | 'compartilhamentos', number | string>> & { rede?: string }) =>
    pedir<{ resultado_post: ResultadoPost }>('PUT', `/api/cortes/${e(lote)}/${e(item)}/resultado`, d),
  resultadosPendentes: () => pedir<PendenteResultado[]>('GET', '/api/resultados/pendentes'),

  abrirCelular: (lote: string, item: string) => pedir<LinkCelular>('POST', '/api/celular', { lote, item }),
  abrirCelularDia: (data: string) => pedir<LinkCelularDia>('POST', '/api/celular/dia', { data }),
  manterCelular: (token: string) => pedir<{ ativo: boolean; expira_em: number; baixou: boolean }>('POST', `/api/celular/${e(token)}/manter`),
  fecharCelular: (token: string) => pedir<{ ok: boolean }>('DELETE', `/api/celular/${e(token)}`),

  urlPacote: (canal: string) => `/api/canais/${e(canal)}/pacote`,
  conferirPacote: (f: File) => MOCK
    ? pedir<ResumoPacote>('POST', '/api/canais/pacote/conferir', { nome: f.name })
    : (enviarArquivo('/api/canais/pacote/conferir', f).promessa as Promise<ResumoPacote>),
  importarPacote: (f: File, trocarLogo: boolean, tornarPadrao = false) => MOCK
    ? pedir<ResultadoImportar>('POST', '/api/canais/pacote/importar', { nome: f.name, tornar_padrao: tornarPadrao })
    : (enviarArquivo('/api/canais/pacote/importar', f, undefined, { trocar_logo: trocarLogo ? '1' : '0', tornar_padrao: tornarPadrao ? '1' : '0' }).promessa as Promise<ResultadoImportar>),

  estoque: (hoje: string, agora: string) => pedir<Estoque>('GET', `/api/agenda/estoque?hoje=${e(hoje)}&agora=${e(agora)}`),
  aplicarEstoque: (mudancas: MudancaAgenda[]) => pedir<{ movidos: number }>('POST', '/api/agenda/estoque', { mudancas }),

  valores: (lote: string, item: string) => pedir<ValoresCorte>('GET', `/api/lotes/${e(lote)}/valores/${e(item)}`),
  valorOuvido: (canal: string, data?: string) =>
    pedir<{ ouvido: OuvidoFechamento | null }>('GET', `/api/canais/${e(canal)}/valor_ouvido${data ? `?data=${e(data)}` : ''}`),

  disco: () => pedir<ResumoDisco>('GET', '/api/disco'),
  apagarCopias: (lotes: string[]) => pedir<{ gb: number; lotes: string[] }>('POST', '/api/disco/apagar_copias', { lotes }),

  refazerPedido: (lote: string, pedido: string) => pedir<{ ok: boolean; pedido: string }>('POST', `/api/lotes/${e(lote)}/refazer_pedido`, { pedido }),
}

/** Quantos dias de gravação ainda cabem no disco, numa frase inteira: { destaque, resto } para pôr o destaque em
 *  negrito. 12 → "Dá para **mais ~12 dias** de gravação."; 0 → "**Quase sem espaço** para mais um dia de gravação." */
export function textoDias(n: number | null | undefined): { antes: string; destaque: string; depois: string } | null {
  if (n == null) return null
  if (n <= 0) return { antes: '', destaque: 'Quase sem espaço', depois: ' para mais um dia de gravação.' }
  if (n > 60) return { antes: 'Dá para ', destaque: 'mais de 2 meses', depois: ' de gravação.' }
  return { antes: 'Dá para ', destaque: `mais ~${n} ${n === 1 ? 'dia' : 'dias'}`, depois: ' de gravação.' }
}
