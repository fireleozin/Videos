import { Link } from 'react-router-dom'
import { api } from '../../api/client'
import { Interruptor } from '../../components/ui'
import { useDados } from '../../lib/hooks'

/** 1.8.1: cartão e plim no valor falado, na narração e no "Só juntar os vídeos". O visual e o que entra vêm de Estilo dos vídeos. */
export function CartaoPlim({ ligado, mudar, compacto }: { ligado: boolean; mudar: (v: boolean) => void; compacto?: boolean }) {
  const { dados: ap } = useDados(api.aparencia)
  const desligadoNoEstilo = ap?.memes.popup_dinheiro === false
  const numeros = ap?.memes.popup_numeros !== false
  return (
    <>
      <Interruptor compacto={compacto} ligado={ligado} mudar={mudar} rotulo="Cartão e plim no dinheiro"
        descricao={`Quando a fala diz um valor, aparece “R$ 300” com um plim${numeros ? '. Distância e horas também ganham cartão' : ''}. No máximo 2 a cada 30 segundos.`} />
      {ligado && desligadoNoEstilo && (
        <p className="mb-2 text-[12px] leading-[18px] text-atencao">
          Não vai aparecer: o cartão de dinheiro está desligado em <Link to="/aparencia" className="font-medium underline underline-offset-2">Estilo dos vídeos › Memes e extras</Link>.
        </p>
      )}
    </>
  )
}
