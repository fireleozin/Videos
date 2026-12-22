// O que a prévia tem a dizer agora: o preparo, a prévia provisória e o borrão que segue ou ficou sem o alvo. O texto é um só; o
// lugar muda: ao lado do vídeo em pé, ou na barra, quando o vídeo ocupa a largura toda (um aviso nunca fica em cima dele).
import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { MOCK } from '../../../api/client'
import type { Preparo, Protecao, VideoProj } from '../../../api/tiposDestaq'
import { porcento } from '../../../lib/destaq/porcento'
import { useEditor } from '../editor'
import { resumoPreparo } from '../EstadosEditor'
import { aCoisa, coisaDe, estaCerto, fraseDa, semBorrao, useParadas } from './alvo'
import type { Parada } from './alvo'
import { marcarDeNovo } from './marcarDeNovo'
import type { PlayerEditor } from './usePlayer'

export interface Aviso {
  chave: 'perdeu' | 'saiu' | 'preparando' | 'fonte' | 'seguindo' | 'pronta'
  /** etiqueta onde não cabe o texto */
  curto: string
  texto: string
  /** o que a barra mostra, se não for o `texto` */
  naBarra?: string
  /** só na explicação */
  mais?: string
  /** a hora escrita no `texto`: tocar nela leva até lá */
  hora?: { em: string; ir: () => void }
  acao?: { rotulo: string; fazer: () => void }
  acao2?: { rotulo: string; fazer: () => void }
  /** 0 a 1 */
  barra?: number
}
const CURTO: Record<string, string> = { placa: 'Placa', rosto: 'Rosto', tela: 'Tela', documento: 'Documento' }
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

/** o vídeo está nesta parada? (até um pouco depois dela, com a placa já à mostra) */
const nela = (t: number, x: Parada) => t > x.t - 0.3 && t < x.t + 1.5
/** `lado`: ao lado do vídeo. `barra`: na barra de tocar (um só, o mais importante). */
export function useAvisos(p: PlayerEditor): { lado: Aviso[]; barra: Aviso | null } {
  const ed = useEditor(), { projeto, preparo, protecoes, edl } = ed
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
  // vale a parada em que o vídeo está; longe de todas, a primeira, com a hora dela
  const paradas = useParadas(projeto, edl), aqui = useSyncExternalStore(ed.relogio.assinar, () => paradas.find((x) => nela(ed.relogio.t, x))?.chave)
  const daVez = (saiu: boolean) => { const l = paradas.filter((x) => (x.motivo === 'saiu') === saiu); return l.find((x) => x.chave === aqui) ?? l[0] }
  const daParada = (x: Parada | undefined): Aviso | null => {
    if (!x) return null
    const coisa = coisaDe(x.d.motivo), nome = x.d.motivo in CURTO ? CURTO[x.d.motivo] : 'Marcado', saiu = x.motivo === 'saiu', [frase, em] = semBorrao(x)
    return {
      chave: saiu ? 'saiu' : 'perdeu', curto: saiu ? `${nome} pode aparecer` : `${nome} sem borrão`,
      ...(x.chave === aqui ? { texto: saiu ? `${coisa} saiu da imagem aqui. Se voltar, marque de novo.` : fraseDa(x) } : { texto: `${frase}${em}.`, hora: { em, ir: () => { ed.relogio.pausar(); ed.irPara(x.d.video, x.s) } } }),
      acao: { rotulo: 'Marcar de novo', fazer: () => marcarDeNovo(ed, x.d, x) }, ...(saiu ? { acao2: { rotulo: 'Está certo', fazer: () => estaCerto(projeto.id, x) } } : {}),
    }
  }
  const perdeu = daParada(daVez(false)), saiu = daParada(daVez(true))
  const andam = [...new Set(projeto.desfoques.filter((d) => d.estado === 'seguindo').map((d) => aCoisa(d.motivo)))], segue = `Seguindo ${juntar(andam)}…`
  const seguindo: Aviso | null = andam.length ? { chave: 'seguindo', curto: segue, texto: segue } : null

  let doPreparo: Aviso | null = null
  if (anda) {
    const de = (k: number) => (r.n > 1 ? `o vídeo ${k + 1} de ${r.n}` : 'o vídeo'), falta = faltaPrevia(projeto.videos, preparo)
    const [texto, curto, barra] = r.trazendo >= 0 ? [`Buscando ${de(r.trazendo)}.`, 'Buscando', undefined]
      : r.base < 1 ? [`Preparando a prévia: ${porcento(r.base)}%, ${falta === null ? 'calculando o tempo…' : `${falta < 60 ? 'falta' : 'faltam'} ${tempoQueFalta(falta)}.`}`, `${porcento(r.base)}%`, r.base]
        : [`Ouvindo ${de(r.ouvindo)}: ${porcento(r.fala)}%.`, `${porcento(r.fala)}%`, r.fala]
    doPreparo = { chave: 'preparando', curto, texto, mais: 'Já dá para editar e pedir no chat.', barra }
  } else if (pronta) doPreparo = { chave: 'pronta', curto: 'Pronta', texto: 'Prévia pronta.' }

  const tem = (l: (Aviso | null)[]) => l.filter((x): x is Aviso => !!x)
  if (emPe) return { lado: tem([perdeu, saiu, daFonte, seguindo]), barra: doPreparo }
  const [um, ...resto] = tem([perdeu, saiu, doPreparo, daFonte, seguindo])
  // o selo não some atrás do preparo: a barra diz que a prévia é provisória, e quanto falta
  const selo = um === doPreparo && daFonte && fonte === 'original' && doPreparo && r.base < 1 && r.trazendo < 0
  return { lado: [], barra: um ? { ...um, ...(selo ? { naBarra: um.texto.replace('Preparando a prévia:', 'Prévia provisória:') } : {}), mais: [um.mais, ...resto.map((x) => x.texto)].filter(Boolean).join(' ') || undefined } : null }
}
