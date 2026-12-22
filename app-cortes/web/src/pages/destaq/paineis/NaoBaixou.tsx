// O meme ou som que não baixou: a mesma frase e os mesmos dois botões em Ajustar, na linha do tempo e em Gerar.
import { RotateCcw } from 'lucide-react'
import type { Item } from '../../../api/tiposDestaq'
import { Botao } from '../../../components/ui'
import { cx } from '../../../lib/formato'
import { useEditor } from '../editor'
import type { Editor } from '../editor'
import { semFoco } from './comum'

/** Trocar abre a lista que mora em Ajustar. O painel pode ainda não estar na tela: o pedido espera ele abrir. */
const pedida: { id: string | null } = { id: null }
export const AVISO_TROCAR = 'destaq:trocar-midia'
export function pegarTroca(id: string): boolean {
  if (pedida.id !== id) return false
  pedida.id = null
  return true
}
export function pedirTroca(ed: Pick<Editor, 'escolher' | 'setAba' | 'abrirLinha' | 'setFoco' | 'foco'>, id: string) {
  pedida.id = id
  if (ed.foco) ed.setFoco(false)
  ed.abrirLinha(false)
  ed.escolher({ tipo: 'item', id })
  ed.setAba('ajustar')
  window.dispatchEvent(new Event(AVISO_TROCAR))
}

export function BotoesNaoBaixou({ item, depois, className }: { item: Item; /** fecha o painel de onde a pessoa veio */ depois?: () => void; className?: string }) {
  const ed = useEditor()
  const alto = cx(ed.largura === 'celular' && '!h-11', className)
  return (
    <>
      <Botao tam="sm" icone={RotateCcw} className={alto} {...semFoco} onClick={() => ed.mandar([{ op: 'midia.mudar', id: item.id, ref: item.ref, estado: 'esperando' }])}>Tentar de novo</Botao>
      <Botao tam="sm" className={alto} {...semFoco} onClick={() => { depois?.(); pedirTroca(ed, item.id) }}>Trocar</Botao>
    </>
  )
}
