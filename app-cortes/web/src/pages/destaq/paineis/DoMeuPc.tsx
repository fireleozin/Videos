// "Do meu PC": a pessoa escolhe uma imagem, um som ou um vídeo dela, e o app guarda uma cópia no projeto.
import { useState } from 'react'
import { FolderOpen } from 'lucide-react'
import { api } from '../../../api/client'
import { apiDestaq } from '../../../api/destaq'
import type { OpcaoAcervo } from '../../../api/tiposDestaq'
import { useToast } from '../../../components/Toast'
import { Botao } from '../../../components/ui'
import { useEditor } from '../editor'
import { useEscolherVideos } from '../escolherVideos'

export function DoMeuPc({ rotulo = 'Do meu PC', dedo, trazer }: { rotulo?: string; dedo?: boolean; trazer: (x: OpcaoAcervo) => void }) {
  const { id } = useEditor()
  const toast = useToast()
  const { escolher, abrindo, elemento } = useEscolherVideos(true, 'midia')
  const [levando, setLevando] = useState<string | null>(null)
  async function escolherArquivo() {
    try {
      const { doPc, soltos } = await escolher()
      let caminho = doPc[0]?.caminho
      if (!caminho && soltos[0]) {
        setLevando('Copiando')
        caminho = (await api.enviarVideo(soltos[0], (x) => setLevando(`Copiando ${Math.floor(x * 100)}%`)).promessa).caminho
      }
      if (!caminho) return
      setLevando('Trazendo')
      trazer(await apiDestaq.arquivo(id, { caminho }))
    } catch (e) { toast.erro(e) } finally { setLevando(null) }
  }
  return <>{elemento}<Botao tam="sm" icone={FolderOpen} carregando={abrindo || levando !== null} className={dedo ? 'w-full !h-11' : 'w-full'} onClick={() => void escolherArquivo()}>{levando ?? rotulo}</Botao></>
}
