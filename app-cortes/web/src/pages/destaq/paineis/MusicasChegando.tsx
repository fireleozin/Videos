// Fica sempre ligado no editor: acompanha as músicas que estão baixando. Com o painel aberto, a música entra sozinha quando
// chega; com ele fechado, a pessoa é avisada e decide.
import { useEffect, useRef } from 'react'
import { Music2, X } from 'lucide-react'
import { apiMusica, esquecerBiblioteca } from '../../../api/musica'
import { useTocando } from '../../../components/Musica'
import { useToast } from '../../../components/Toast'
import { Botao, BotaoIcone } from '../../../components/ui'
import { cx } from '../../../lib/formato'
import { useEditor } from '../editor'
import type { Editor } from '../editor'
import { MUSICA_ENTROU, chegando, useChegando } from './chegando'
import type { Chegando } from './chegando'
import { porEEscolher } from './comum'

/** Faz a mudança que a pessoa escolheu quando mandou baixar. false = a música que ia ser trocada já saiu do vídeo. */
export function entrarNoVideo(ed: Editor, x: Chegando): boolean {
  if (!chegando.tirar(x)) return true        // a outra janela deste projeto já pôs
  if (x.op.op === 'musica.mudar') {
    if (!ed.projeto.musicas.some((m) => m.id === x.op.id)) return false
    ed.mandar([x.op])
    return true
  }
  return !!porEEscolher(ed, x.op)
}

export function MusicasChegando() {
  const ed = useEditor()
  const toast = useToast()
  const l = useChegando(ed.id), canal = ed.projeto.canal
  const baixando = l.some((x) => x.estado === 'baixando')
  const tocando = !!useTocando()
  useEffect(() => {
    if (!baixando) return
    let vivo = true, t: ReturnType<typeof setTimeout>
    const olhar = () => void apiMusica.biblioteca(canal || undefined).then((b) => { if (vivo) { chegando.olhar(ed.id, b.faixas); t = setTimeout(olhar, 1000) } }, () => { if (vivo) t = setTimeout(olhar, 3000) })
    t = setTimeout(olhar, 500)
    return () => { vivo = false; clearTimeout(t) }
  }, [baixando, canal, ed.id])

  const agora = useRef({ ed, tocando })
  agora.current = { ed, tocando }
  const vistas = useRef(new Set<string>())
  useEffect(() => {
    for (const x of l) {
      if (x.estado === 'baixando') { vistas.current.delete(x.id); continue }
      if (vistas.current.has(x.id)) continue
      vistas.current.add(x.id)
      if (x.estado === 'erro') { if (!chegando.painelAberto()) toast.erro(`Não consegui baixar “${x.musica.titulo}”. Tente de novo em Colocar, Música.`); continue }
      esquecerBiblioteca()        // a prévia precisa achar o arquivo novo
      if (!chegando.painelAberto()) continue
      if (entrarNoVideo(agora.current.ed, x)) toast.ok(`“${x.musica.titulo}” entrou no vídeo.`)
      // ouvindo outra ou esperando outra: o painel fica
      if (!agora.current.tocando && !l.some((y) => y.estado === 'baixando')) window.dispatchEvent(new Event(MUSICA_ENTROU))
    }
  }, [l, toast])

  const x = l.find((y) => y.estado === 'pronta')
  if (!x || chegando.painelAberto()) return null
  const dedo = ed.largura === 'celular'
  return (
    <div role="status" data-musica-chegou className={cx('fixed left-1/2 z-50 flex w-[min(460px,calc(100vw-24px))] -translate-x-1/2 animate-entra items-center gap-2.5 rounded-xl border border-linha2 bg-painel2 py-2 pl-3.5 pr-2 shadow-flutua', dedo ? 'top-[56px]' : 'bottom-6')}>
      <Music2 className="h-4 w-4 shrink-0 text-tl-musica" aria-hidden />
      <p className="line-clamp-2 min-w-0 flex-1 text-[13px] leading-[18px] text-texto [overflow-wrap:anywhere]">“{x.musica.titulo}” chegou.</p>
      <Botao tam="sm" variante="primario" className={dedo ? '!h-11' : undefined} onClick={() => { if (!entrarNoVideo(ed, x)) toast.info('A música que ela ia trocar já saiu do vídeo. A nova está na lista de músicas.') }}>Pôr no vídeo</Botao>
      <BotaoIcone icone={X} rotulo="Agora não" className={cx('border border-linha/70', dedo && '!h-11 !w-11')} onClick={() => chegando.tirar(x)} />
    </div>
  )
}
