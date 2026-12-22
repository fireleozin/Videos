// O que a prévia tem a dizer agora: o preparo, a prévia provisória e o borrão que segue ou perdeu o alvo. O texto é um só; o
// lugar muda: ao lado do vídeo em pé, ou na barra, quando o vídeo ocupa a largura toda (um aviso nunca fica em cima dele).
import { useCallback, useEffect, useRef, useState } from 'react'
import { MOCK } from '../../../api/client'
import type { Desfoque, Preparo, Projeto, Protecao, VideoProj } from '../../../api/tiposDestaq'
import { paraFinal } from '../../../lib/destaq/edl.ts'
import type { Edl } from '../../../lib/destaq/edl.ts'
import { porcento } from '../../../lib/destaq/porcento'
import { useEditor } from '../editor'
import { resumoPreparo } from '../EstadosEditor'
import type { Motivo, PedidoDeArea } from './MarcarArea'
import type { PlayerEditor } from './usePlayer'

export interface Aviso {
  chave: 'perdeu' | 'preparando' | 'fonte' | 'seguindo' | 'pronta'
  /** etiqueta onde não cabe o texto */
  curto: string
  texto: string
  /** o que a barra mostra, se não for o `texto` */
  naBarra?: string
  /** só na explicação */
  mais?: string
  acao?: { rotulo: string; fazer: () => void }
  /** 0 a 1 */
  barra?: number
}
const juntar = (l: string[]) => (l.length > 1 ? `${l.slice(0, -1).join(', ')} e ${l[l.length - 1]}` : l[0])

/** Só cita o que o canal protege, mais o dado pessoal, que o app protege sempre. */
export function textoProvisoria(protecoes: Protecao[], deitada: boolean): string {
  const tem = (id: string) => protecoes.some((x) => x.id === id && x.ligada)
  const l = [...(tem('placa') ? ['a placa'] : []), ...(tem('bipe') ? ['o palavrão'] : []), 'o telefone falado'], um = l.length === 1
  return `Prévia provisória: ${juntar(l)} ainda ${um ? 'aparece' : 'aparecem'} aqui. No vídeo pronto ${um ? 'sai protegido' : 'saem protegidos'}.${deitada ? ' O enquadramento ainda vai se ajustar.' : ''}`
}
export const tempoQueFalta = (s: number) => (s < 60 ? 'menos de 1 min' : `uns ${Math.round(s / 60)} min`)
/** segundos até a prévia de todos ficar pronta. O vídeo da fila que ainda não tem conta entra no ritmo dos outros; null = nenhum tem */
export function faltaPrevia(videos: VideoProj[], preparo: Preparo): number | null {
  const l = videos.filter((v) => !v.sumiu && ['fazendo', 'fila'].includes(preparo[v.id]?.base.estado ?? ''))
  const sabe = l.filter((v) => typeof preparo[v.id].falta_s === 'number')
  if (!sabe.length) return null
  const maior = Math.max(...sabe.map((v) => preparo[v.id].falta_s!)), dur = sabe.reduce((t, v) => t + v.dur, 0)
  return maior + (l.length > sabe.length ? (maior / Math.max(dur, 1)) * l.filter((v) => !sabe.includes(v)).reduce((t, v) => t + v.dur, 0) : 0)
}
/** O borrão que perdeu o alvo e ainda não foi marcado de novo dali (o que está cortado do vídeo não conta). */
export const alvoPerdido = (p: Projeto, e: Edl): Desfoque | null => p.desfoques.find((d) => d.estado === 'perdeu'
  && paraFinal(e, d.video, Math.max(d.inicio, d.fim - 0.05)) !== null
  && !p.desfoques.some((x) => x.id !== d.id && x.video === d.video && x.inicio <= d.fim + 0.1 && x.fim > d.fim + 0.1)) ?? null

/** Leva a agulha até onde o alvo sumiu e abre a marcação de lá, com a caixa onde ele estava. */
export function useMarcarDeNovo(): (d: Desfoque) => void {
  const ed = useEditor(), { irPara, relogio, abrirLinha } = ed
  return useCallback((d) => {
    relogio.pausar()
    abrirLinha(false)
    irPara(d.video, d.fim)
    const q = d.quadros?.[d.quadros.length - 1], motivo = (['placa', 'rosto'].includes(d.motivo) ? d.motivo : 'placa') as Motivo
    const detail: PedidoDeArea = { motivo, rotulo: 'Marque o alvo de novo.', ...(q ? { area: { x: q[1], y: q[2], w: q[3], h: q[4] } } : {}) }
    setTimeout(() => window.dispatchEvent(new CustomEvent('destaq:marcar-area', { detail })), 60)
  }, [irPara, relogio, abrirLinha])
}

/** `lado`: ao lado do vídeo. `barra`: na barra de tocar (um só, o mais importante). */
export function useAvisos(p: PlayerEditor): { lado: Aviso[]; barra: Aviso | null } {
  const { projeto, preparo, protecoes, edl } = useEditor()
  const marcar = useMarcarDeNovo()
  const { video, fonte, ruim } = p.agora
  const v = preparo[video], filme = projeto.videos.find((x) => x.id === video), emPe = projeto.formato === 'vertical'
  const r = resumoPreparo(projeto.videos, preparo), anda = r.n > 0 && (r.base < 1 || r.fala < 1 || r.trazendo >= 0)
  const comErro = projeto.videos.some((x) => !x.sumiu && (preparo[x.id]?.base.estado === 'erro' || preparo[x.id]?.fala.estado === 'erro'))

  // "Prévia pronta" só para quem viu a espera, e some sozinha
  const viu = useRef(false), [pronta, setPronta] = useState(false)
  useEffect(() => {
    if (anda) { viu.current = true; setPronta(false); return }
    if (!viu.current || !r.n || comErro) return
    viu.current = false
    setPronta(true)
    const t = setTimeout(() => setPronta(false), 7000)
    return () => clearTimeout(t)
  }, [anda, r.n, comErro])

  let daFonte: Aviso | null = null
  if (fonte === 'original') daFonte = { chave: 'fonte', curto: 'Prévia provisória', texto: textoProvisoria(protecoes, emPe && !!filme && filme.w > filme.h) }
  else if (fonte === 'sem' && v && !filme?.sumiu && v.base.estado !== 'erro') {
    const f = v.falta_s
    const texto = v.base.estado === 'ok' ? (MOCK ? '' : 'Não consegui abrir a prévia deste vídeo. A imagem é uma amostra.')
      : ruim ? `O navegador não abre esta filmagem. A prévia ${typeof f === 'number' ? `chega em ${tempoQueFalta(f)}` : 'está sendo preparada'}; enquanto isso, dá para cortar pela fala e pelas miniaturas.`
        : 'A imagem é uma amostra até a prévia ficar pronta.'
    if (texto) daFonte = { chave: 'fonte', curto: 'Imagem de amostra', texto }
  }
  const sumiu = alvoPerdido(projeto, edl)
  const perdeu: Aviso | null = sumiu && { chave: 'perdeu', curto: 'Perdi o alvo', texto: 'Perdi o alvo aqui. Marque de novo.', acao: { rotulo: 'Marcar', fazer: () => marcar(sumiu) } }
  const seguindo: Aviso | null = projeto.desfoques.some((d) => d.estado === 'seguindo') ? { chave: 'seguindo', curto: 'Seguindo o alvo…', texto: 'Seguindo o alvo…' } : null

  let doPreparo: Aviso | null = null
  if (anda) {
    const de = (k: number) => (r.n > 1 ? `o vídeo ${k + 1} de ${r.n}` : 'o vídeo'), falta = faltaPrevia(projeto.videos, preparo)
    const [texto, curto, barra] = r.trazendo >= 0 ? [`Buscando ${de(r.trazendo)}.`, 'Buscando', undefined]
      : r.base < 1 ? [`Preparando a prévia: ${porcento(r.base)}%, ${falta === null ? 'calculando o tempo…' : `${falta < 60 ? 'falta' : 'faltam'} ${tempoQueFalta(falta)}.`}`, `${porcento(r.base)}%`, r.base]
        : [`Ouvindo ${de(r.ouvindo)}: ${porcento(r.fala)}%.`, `${porcento(r.fala)}%`, r.fala]
    doPreparo = { chave: 'preparando', curto, texto, mais: 'Já dá para editar e pedir no chat.', barra }
  } else if (pronta) doPreparo = { chave: 'pronta', curto: 'Pronta', texto: 'Prévia pronta.' }

  const tem = (l: (Aviso | null)[]) => l.filter((x): x is Aviso => !!x)
  if (emPe) return { lado: tem([perdeu, daFonte, seguindo]), barra: doPreparo }
  const [um, ...resto] = tem([perdeu, doPreparo, daFonte, seguindo])
  // o selo não some atrás do preparo: a barra diz que a prévia é provisória, e quanto falta
  const selo = um === doPreparo && daFonte && fonte === 'original' && doPreparo && r.base < 1 && r.trazendo < 0
  return { lado: [], barra: um ? { ...um, ...(selo ? { naBarra: um.texto.replace('Preparando a prévia:', 'Prévia provisória:') } : {}), mais: [um.mais, ...resto.map((x) => x.texto)].filter(Boolean).join(' ') || undefined } : null }
}
