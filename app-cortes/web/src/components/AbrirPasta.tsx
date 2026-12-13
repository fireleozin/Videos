import { useState } from 'react'
import { FolderOpen } from 'lucide-react'
import { api } from '../api/client'
import { Botao } from './ui'
import { useToast } from './Toast'

/** Botão "Abrir pasta": pede ao motor para abrir a pasta no Explorador (em vez de mostrar caminhos). */
export function BotaoAbrirPasta({ alvo, lote, rotulo = 'Abrir pasta', tam = 'sm', variante = 'secundario' }: {
  alvo: 'prontos' | 'downloads' | 'dados'
  lote?: string
  rotulo?: string
  tam?: 'sm' | 'md'
  variante?: 'secundario' | 'fantasma'
}) {
  const toast = useToast()
  const [abrindo, setAbrindo] = useState(false)
  return (
    <Botao tam={tam} variante={variante} icone={FolderOpen} carregando={abrindo}
      title="Abre a pasta no Explorador de Arquivos do Windows"
      onClick={async () => {
        setAbrindo(true)
        try {
          await api.abrirPasta(alvo, lote)
          toast.info('Pasta aberta no Explorador de Arquivos.')
        } catch (e) {
          toast.erro(e)
        } finally {
          setAbrindo(false)
        }
      }}>
      {rotulo}
    </Botao>
  )
}
