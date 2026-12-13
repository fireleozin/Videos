import { useState } from 'react'
import { FolderOpen } from 'lucide-react'
import { api } from '../api/client'
import { Botao } from './ui'
import { useToast } from './Toast'

/** Botão "Abrir pasta": pede ao motor para abrir a pasta no Explorador (em vez de mostrar caminhos). */
export function BotaoAbrirPasta({ alvo, lote, caminho, rotulo, tam = 'sm', variante = 'secundario' }: {
  alvo: 'prontos' | 'downloads' | 'dados' | 'arquivo'
  lote?: string
  /** Com alvo "arquivo": caminho relativo à pasta do lote (ex.: "prontos/18h00_C1.mp4"). */
  caminho?: string
  rotulo?: string
  tam?: 'sm' | 'md'
  variante?: 'secundario' | 'fantasma'
}) {
  const toast = useToast()
  const [abrindo, setAbrindo] = useState(false)
  const arquivo = alvo === 'arquivo'
  return (
    <Botao tam={tam} variante={variante} icone={FolderOpen} carregando={abrindo}
      title={arquivo ? 'Abre a pasta com o vídeo já selecionado: é só arrastar para o TikTok Studio' : 'Abre a pasta no Explorador de Arquivos do Windows'}
      onClick={async () => {
        setAbrindo(true)
        try {
          await api.abrirPasta(alvo, lote, caminho)
          toast.info(arquivo ? 'O Explorador abriu com o vídeo selecionado.' : 'Pasta aberta no Explorador de Arquivos.')
        } catch (e) {
          toast.erro(e)
        } finally {
          setAbrindo(false)
        }
      }}>
      {rotulo ?? (arquivo ? 'Mostrar no Explorador' : 'Abrir pasta')}
    </Botao>
  )
}

/** Caminho do vídeo pronto relativo à pasta do lote, tirado da URL ".../arquivo/prontos/x.mp4?v=…". */
export function caminhoNoLote(url: string | null | undefined, arquivo?: string): string | undefined {
  const m = (url ?? '').match(/\/arquivo\/([^?#]+)/)
  if (m) return decodeURIComponent(m[1])
  const nome = (arquivo ?? '').split(/[\\/]/).pop()
  return nome ? `prontos/${nome}` : undefined
}
