// 1.6.2: aba "Legenda" do editor (E1) e "Buscar na fala" (R3). No modo de demonstração (?mock=1) responde aqui mesmo.
import { MOCK, pedirAoApp } from './client'
import type { ItemOcultar, Trecho } from './types'

/** Troca de texto de uma frase da legenda, só deste vídeo (tempo do vídeo de origem, como os trechos). */
export interface TrocaLegenda {
  id: string
  video: string
  inicio: number
  fim: number
  /** o texto novo (vazio = a frase sai da legenda; o áudio fica) */
  texto: string
  /** o texto de antes, para mostrar e voltar */
  original?: string
  /** "os dois" da edição completa: vale nas duas versões, só na longa (YouTube) ou só na curta */
  versao?: 'ambas' | 'longa' | 'curta'
}

export interface PalavraTempo { t: number; fim: number; w: string }

export interface LinhaLegenda {
  id: string
  video: string
  trecho: number
  inicio: number
  fim: number
  /** onde a frase começa no player do editor (trechos em sequência) */
  t_corte: number
  original: string
  texto: string | null
  troca: string | null
  versao: 'ambas' | 'longa' | 'curta'
  palavras: PalavraTempo[]
  /** as palavras como vão sair (com o tempo de cada uma) */
  novas: PalavraTempo[]
  /** a frase tem bipe no áudio */
  bipe: boolean
  /** palavrões escritos na troca que o áudio ainda não bipa */
  palavroes_sem_bipe: PalavraTempo[]
  /** a fala desta troca não está mais na transcrição */
  sumiu?: boolean
}

export interface ResultadoBusca {
  lote: string
  video: string
  video_n: number
  nome: string
  inicio: number
  fim: number
  antes: string
  achado: string
  depois: string
  /** o pedaço sugerido para "Criar corte daqui" (encaixado nas frases) */
  frase_ini: number
  frase_fim: number
  /** cortes do lote que já usam este momento */
  cortes: { id: string; horario: string; aprovado: boolean }[]
}

/** canal: o do lote (o "jeito de falar" gravado é só dele) */
export interface RespostaLinhas { linhas: LinhaLegenda[]; sem_transcricao: boolean; canal: string }

export interface RespostaBusca { q: string; resultados: ResultadoBusca[]; total: number; mais: boolean }

declare module './types' {
  interface ItemOcultar {
    /** 1.6.2: bipe posto à mão na aba "Legenda" (fica mesmo quando o app refaz a lista) */
    manual?: boolean
  }
  interface Corte {
    /** 1.6.2 (E1): frases da legenda reescritas só neste vídeo */
    legenda_trocas?: TrocaLegenda[]
  }
  interface Edicao {
    legenda_trocas?: TrocaLegenda[]
    /** o que o vídeo esconde (bipes); a edição também tem */
    ocultar?: ItemOcultar[]
  }
}

const id = encodeURIComponent

export const apiLegenda = {
  linhas: (lote: string, corpo: { trechos: Trecho[]; legenda_trocas?: TrocaLegenda[]; ocultar?: ItemOcultar[]; curta?: boolean }) =>
    MOCK ? Promise.resolve(linhasDeExemplo(corpo.trechos, corpo.legenda_trocas ?? []))
      : pedirAoApp<RespostaLinhas>('POST', `/api/lotes/${id(lote)}/legenda`, corpo),
  buscar: (q: string, lote?: string) =>
    MOCK ? Promise.resolve(buscaDeExemplo(q, lote ?? ''))
      : pedirAoApp<RespostaBusca>('GET', `/api/busca_fala?q=${id(q)}${lote ? `&lote=${id(lote)}` : ''}`),
}

// ---------------------------------------------------------------- modo de demonstração
const FALA = ['Hoje eu faturei trinta mil no ano, mano.', 'Obrigado, obrigado por você.', 'Entrou um passageiro da Mercedes agora.',
  'Que caralho, olha o trânsito.', 'Bora pra mais uma corrida.', 'Ela falou que eu era o ex dela.']

function linhasDeExemplo(trechos: Trecho[], trocas: TrocaLegenda[]): RespostaLinhas {
  const linhas: LinhaLegenda[] = []
  let t0 = 0
  trechos.forEach((tr, k) => {
    let t = tr.inicio + 0.4
    let n = 0
    while (t < tr.fim - 1) {
      const frase = FALA[(Math.floor(tr.inicio) + n) % FALA.length].replace('caralho', 'c*ralho')
      const ws = frase.split(' ')
      const palavras = ws.map((w, i) => ({ t: +(t + i * 0.38).toFixed(2), fim: +(t + i * 0.38 + 0.34).toFixed(2), w }))
      const ini = palavras[0].t
      const fim = palavras[palavras.length - 1].fim
      if (fim > tr.fim) break
      const troca = trocas.find((x) => x.video === tr.video && Math.abs(x.inicio - ini) < 0.05) ?? null
      const novasT = troca ? troca.texto.split(/\s+/).filter(Boolean) : ws
      const passo = (fim - ini) / Math.max(novasT.length, 1)
      linhas.push({
        id: troca?.id ?? `${tr.video}@${ini.toFixed(2)}`, video: tr.video, trecho: k, inicio: ini, fim, t_corte: +(t0 + ini - tr.inicio).toFixed(2),
        original: frase, texto: troca?.texto ?? null, troca: troca?.id ?? null, versao: troca?.versao ?? 'ambas', palavras,
        novas: troca ? novasT.map((w, i) => ({ t: +(ini + i * passo).toFixed(2), fim: +(ini + (i + 1) * passo).toFixed(2), w: w.replace(/porra/i, 'p*rra') })) : palavras,
        bipe: frase.includes('c*ralho'),
        palavroes_sem_bipe: troca && /porra/i.test(troca.texto) ? [{ t: ini, fim: ini + 0.4, w: 'p*rra' }] : [],
      })
      t = fim + 0.9
      n++
    }
    t0 += tr.fim - tr.inicio
  })
  return { linhas, sem_transcricao: false, canal: 'danilo' }
}

function buscaDeExemplo(q: string, lote: string): RespostaBusca {
  const sem = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
  const alvo = sem(q.trim())
  const resultados: ResultadoBusca[] = []
  for (let v = 1; v <= 2; v++) {
    FALA.forEach((f, i) => {
      const k = sem(f).indexOf(alvo)
      if (!alvo || k < 0) return
      const t = 30 * v + i * 17
      resultados.push({ lote, video: `V${v}`, video_n: v, nome: `GH01058${v}.MP4`, inicio: t, fim: t + 0.6,
        antes: f.slice(0, k), achado: f.slice(k, k + alvo.length), depois: f.slice(k + alvo.length),
        frase_ini: t - 3, frase_fim: t + 17, cortes: i === 0 ? [{ id: 'C1', horario: '18:00', aprovado: true }] : [] })
    })
  }
  return { q, resultados, total: resultados.length, mais: false }
}
