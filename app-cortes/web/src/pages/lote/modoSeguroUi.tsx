import { AlertTriangle, ShieldCheck } from 'lucide-react'
import type { Lote } from '../../api/types'
import { apiPC } from '../../api/pc'
import { Botao } from '../../components/ui'
import { useApp } from '../../lib/contexto'
import { useDados } from '../../lib/hooks'
import { cx } from '../../lib/formato'
import { DICA_MODO_SEGURO, avisoGerar, falhaDeTrava } from './modoSeguro'
import { falhasDeRender } from './Prontos'

/** A última geração deste lote travou (lote em erro ou pronto com falhas por trava/lentidão)? */
export function ultimaGeracaoTravou(lote: Lote): boolean {
  if (lote.etapa !== 'erro' && lote.etapa !== 'pronto') return false
  return falhasDeRender(lote).some((f) => falhaDeTrava(f.motivo))
}

/** 1.6.3: linha âmbar em cima do "Gerar" quando a prévia de algum item travou (ou deu erro) neste PC, ou quando a
 *  última geração travou, com o atalho "Gerar no modo seguro". Também avisa "Vídeo pesado para este PC" (Edição
 *  completa): quando as duas coisas valem, vira UMA faixa só, no mesmo estilo. Não aparece quando está tudo bem. Em
 *  telas baixas (até 820 px de altura) mostra a versão curta do texto, para o rodapé fixo não comer a tela. */
export function AvisoGerar({ itens, edicao, travouAntes, aoSeguro, gerando, desligado, pesado, temNoite }: {
  itens: { id: string; horario?: string; previa_travou?: boolean; previa_falha?: string }[]
  edicao?: boolean
  travouAntes?: boolean
  aoSeguro?: () => void
  gerando?: boolean
  desligado?: boolean
  /** vídeo pesado para este PC (useVideoPesado) */
  pesado?: boolean
  /** a tela tem "Gerar à noite" (no rodapé, ao lado de "Gerar"): o aviso de vídeo pesado aponta para ele */
  temNoite?: boolean
}) {
  const aviso = avisoGerar(itens, edicao, travouAntes)
  if (!aviso && !pesado) return null
  const texto = aviso
    ? (pesado ? `${aviso.texto} O vídeo também é pesado para este PC: vai demorar.` : aviso.texto)
    : `Vídeo pesado para este PC: vai demorar. Deixe o PC livre (feche jogos e o navegador) enquanto gera${temNoite ? ', ou use “Gerar à noite”' : ''}.`
  const curto = aviso
    ? (pesado ? `${aviso.curto} Vídeo pesado: vai demorar.` : aviso.curto)
    : `Vídeo pesado para este PC: vai demorar. ${temNoite ? 'Deixe o PC livre ou use “Gerar à noite”.' : 'Deixe o PC livre enquanto gera.'}`
  return (
    <div role="status" className="mb-2.5 flex items-center gap-2 rounded-lg border border-atencao/25 bg-atencao/[0.06] py-1 pl-2.5 pr-1 text-[13px] leading-5">
      <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-atencao" aria-hidden />
      <span className={cx('min-w-0 flex-1 text-texto', !(aviso && aoSeguro) && 'py-1')} title={texto}>
        <span className="[@media(max-height:820px)]:hidden">{texto}</span>
        <span className="hidden [@media(max-height:820px)]:inline">{curto}</span>
      </span>
      {aviso && aoSeguro && (
        <Botao tam="sm" variante="fantasma" icone={ShieldCheck} title={DICA_MODO_SEGURO} carregando={gerando} disabled={desligado}
          className="shrink-0 text-texto" onClick={aoSeguro}>Gerar no modo seguro</Botao>
      )}
    </div>
  )
}

/** Fonte 4K? Usa o lado menor da imagem (vale para vídeo deitado e em pé). Motor antigo não manda o tamanho: false. */
const eh4k = (v: { largura?: number; altura?: number }) => !!v.largura && !!v.altura && Math.min(v.largura, v.altura) >= 2000

/** 1.6.3 (premissas): vídeo pesado para este PC? PC mais simples e Edição completa com original em 4K, ou saída acima
 *  de 1080p. Usa o que já existe: /api/pc (modesto, sugestão do PC leve, teste lento) e o modo PC leve; o tamanho do
 *  original vem de `videos[].largura/altura` (opcional). O aviso aparece na faixa do AvisoGerar. */
export function useVideoPesado(lote: Lote): boolean {
  const { config } = useApp()
  const { dados: pc } = useDados(() => apiPC.pc().catch(() => undefined))
  const pcFraco = !!config?.pc_leve || !!pc && (pc.modesto || !!pc.sugerir_pc_leve || pc.primeiros_passos.pc_lento)
  const pesado = lote.modo === 'edicao' && (lote.videos.some(eh4k) || lote.opcoes?.qualidade === '1440p')
  return pcFraco && pesado
}
