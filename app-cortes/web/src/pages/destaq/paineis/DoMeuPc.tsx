// "Do meu PC": a pessoa escolhe uma imagem, um som ou um vídeo dela, e o app guarda uma cópia no projeto.
import { useState } from 'react'
import { FolderOpen } from 'lucide-react'
import { api } from '../../../api/client'
import { apiDestaq } from '../../../api/destaq'
import type { OpcaoAcervo } from '../../../api/tiposDestaq'
import { useToast } from '../../../components/Toast'
import { Botao } from '../../../components/ui'
import { finalParaMontado } from '../../../lib/destaq/edl.ts'
import { useEditor } from '../editor'
import type { Editor } from '../editor'
import { useEscolherVideos } from '../escolherVideos'
import { naAgulha, porEEscolher } from './comum'

export type JeitoDoSom = 'som' | 'narracao'
/** Um som da pessoa no ponto em que o vídeo está. false = não há vídeo ali. */
export function porSom(ed: Editor, x: OpcaoAcervo, jeito: JeitoDoSom): boolean {
  const a = naAgulha(ed), { relogio, edl } = ed, comum = { origem: x.origem, ref: x.ref, nome: x.nome, midia: 'som' }
  if (!a) return false
  if (jeito === 'som') return porEEscolher(ed, { op: 'midia.inserir', ...a, fim: a.inicio + Math.max(0.2, x.dur ?? 1.5), ...comum }) !== null
  // presa ao tempo do vídeo, e não a uma cena; o som do vídeo abaixa enquanto ela toca. Perto do fim, recua para caber inteira
  const dur = Math.max(0.2, x.dur ?? 2), t = Math.max(0, Math.min(relogio.t, edl.total_final - dur)), linha = finalParaMontado(edl, t)
  const foi = porEEscolher(ed, { op: 'midia.inserir', ...a, fim: a.inicio + dur, ...comum, papel: 'narracao', linha: Math.round(linha * 1000) / 1000, dur, abaixar_original_db: -14 }) !== null
  if (t < relogio.t) relogio.ir(t)
  return foi
}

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
