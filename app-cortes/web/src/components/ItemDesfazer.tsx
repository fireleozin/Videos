import type { ReactNode } from 'react'
import { Play } from 'lucide-react'
import { cx, mmss } from '../lib/formato'
import { Botao } from './ui'

/** Uma coisa que o app fez sozinho, com o momento, o que foi dito e os botões para ouvir e desfazer. */
export function ItemDesfazer({ tempo, texto, detalhe, aoOuvir, acao, extra, apagado }: {
  /** segundo no vídeo original */
  tempo: number
  /** o que foi dito (entre aspas na tela) */
  texto: string
  /** "repetição", "endereço"… */
  detalhe?: ReactNode
  aoOuvir?: () => void
  /** botão de desfazer ("Devolver", "Tirar bipe", "Mostrar") */
  acao: { rotulo: string; fazer: () => void; perigo?: boolean; titulo?: string }
  /** outro botão (ex.: "Corrigir…") */
  extra?: ReactNode
  apagado?: boolean
}) {
  return (
    <li className={cx('flex flex-wrap items-center gap-x-3 gap-y-1 py-2', apagado && 'opacity-60')}>
      <span className="num w-[44px] shrink-0 text-[12px] text-texto3">{mmss(tempo)}</span>
      <span className="min-w-[140px] flex-1 text-[13px] leading-5 text-texto">
        <span className="text-texto2">“</span>{texto || '…'}<span className="text-texto2">”</span>
        {detalhe && <span className="ml-1.5 text-[12px] text-texto3">· {detalhe}</span>}
      </span>
      <span className="flex shrink-0 items-center gap-1">
        {aoOuvir && <Botao tam="sm" variante="fantasma" icone={Play} onClick={aoOuvir} title="Toca este momento no vídeo original">Ouvir</Botao>}
        {extra}
        <Botao tam="sm" variante={acao.perigo ? 'perigo' : 'secundario'} onClick={acao.fazer} title={acao.titulo}>{acao.rotulo}</Botao>
      </span>
    </li>
  )
}
