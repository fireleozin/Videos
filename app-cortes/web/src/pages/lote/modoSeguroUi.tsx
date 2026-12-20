import { AlertTriangle, ShieldCheck } from 'lucide-react'
import { Botao } from '../../components/ui'
import { DICA_MODO_SEGURO, avisoGerar } from './modoSeguro'

/** 1.6.3: linha âmbar em cima do "Gerar" quando a prévia de algum item travou (ou deu erro) neste PC, com o atalho
 *  "Gerar no modo seguro". Não aparece quando está tudo bem. */
export function AvisoGerar({ itens, edicao, aoSeguro, gerando, desligado }: {
  itens: { id: string; previa_travou?: boolean; previa_falha?: string }[]
  edicao?: boolean
  aoSeguro?: () => void
  gerando?: boolean
  desligado?: boolean
}) {
  const texto = avisoGerar(itens, edicao)
  if (!texto) return null
  return (
    <div role="status" className="mb-2.5 flex items-center gap-2 rounded-lg border border-atencao/25 bg-atencao/[0.06] py-1 pl-2.5 pr-1 text-[13px] leading-5">
      <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-atencao" aria-hidden />
      <span className="min-w-0 flex-1 text-texto">{texto}</span>
      {aoSeguro && (
        <Botao tam="sm" variante="fantasma" icone={ShieldCheck} title={DICA_MODO_SEGURO} carregando={gerando} disabled={desligado}
          className="shrink-0 text-texto" onClick={aoSeguro}>Gerar no modo seguro</Botao>
      )}
    </div>
  )
}
