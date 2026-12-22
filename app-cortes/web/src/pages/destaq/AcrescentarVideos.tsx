// Mais vídeos num projeto aberto: o "+" no fim da faixa Vídeo, o Colocar e o chat abrem esta janela (evento
// 'destaq:adicionar-video'). Os vídeos entram no fim; depois dá para arrastar.
import { useCallback, useEffect, useRef, useState } from 'react'
import { FolderOpen, Plus, X } from 'lucide-react'
import { useToast } from '../../components/Toast'
import { Aviso, Botao, BotaoIcone, Modal, useConfirmar } from '../../components/ui'
import { cx, plural } from '../../lib/formato'
import { AvisoRecusados, ListaVideos, OutrosJeitos, PERGUNTA_CELULAR, useVideosEscolhidos } from './EscolhaVideos'
import { useEditor } from './editor'
import { TrazerArquivo } from './TrazerArquivo'

export const pedirMaisVideos = () => window.dispatchEvent(new Event('destaq:adicionar-video'))

export function AcrescentarVideos() {
  const { relogio } = useEditor()
  const [aberto, setAberto] = useState<File[] | null>(null)
  useEffect(() => {
    const abrir = () => { relogio.pausar(); setAberto([]) }
    window.addEventListener('destaq:adicionar-video', abrir)
    return () => window.removeEventListener('destaq:adicionar-video', abrir)
  }, [relogio])
  return <><TrazerArquivo maisVideos={(f) => { relogio.pausar(); setAberto(f) }} />{aberto && <Janela soltos={aberto} fechar={() => setAberto(null)} />}</>
}

function Janela({ soltos, fechar }: { /** arquivos que a pessoa já soltou no editor */ soltos: File[]; fechar: () => void }) {
  const { controle, projeto, irPara, salvar } = useEditor()
  const toast = useToast()
  const confirmar = useConfirmar()
  const [erro, setErro] = useState('')
  const [indo, setIndo] = useState(false)
  const v = useVideosEscolhidos({ aoMexer: () => setErro('') })
  const { videos, prontos, chegando, arrastando, recebendo, enviar } = v
  useEffect(() => { if (soltos.length) enviar(soltos) }, [soltos, enviar])
  const vivo = useRef(true)
  useEffect(() => { vivo.current = true; return () => { vivo.current = false } }, [])

  // o Esc que responde a pergunta também chega aqui: enquanto ela está aberta, não vale
  const perguntando = useRef(false)
  const estado = useRef({ recebendo, copiando: !!chegando, fechar })
  estado.current = { recebendo, copiando: !!chegando, fechar }
  const sair = useCallback(async () => {
    const e = estado.current
    if (perguntando.current) return
    if (e.copiando) {
      perguntando.current = true
      const sim = await confirmar(e.recebendo ? PERGUNTA_CELULAR(e.recebendo.n) : { titulo: 'Parar de copiar?', texto: 'O vídeo que está sendo copiado fica de fora do projeto.', confirmar: 'Parar', cancelar: 'Continuar copiando' })
      setTimeout(() => { perguntando.current = false }, 0)
      if (!sim) return
    }
    estado.current.fechar()
  }, [confirmar])

  // app fechado: o pedido fica guardado e entra sozinho, não há o que esperar aqui
  useEffect(() => { if (indo && salvar === 'esperando_app') fechar() }, [indo, salvar, fechar])
  async function por() {
    if (indo || !prontos.length || chegando) return
    setIndo(true); setErro('')
    const antes = new Set(projeto.trechos.map((t) => t.id)), n = prontos.length
    try {
      const r = await controle.acrescentarVideos({ arquivos: v.arquivos, links: v.links, antes_de: null })
      const novo = r.projeto.trechos.find((t) => !antes.has(t.id))
      if (!vivo.current) return
      fechar()
      toast.ok(n === 1 ? 'O vídeo entrou no fim do projeto.' : `${n} vídeos entraram no fim do projeto.`)
      if (novo) setTimeout(() => irPara(novo.video, novo.inicio), 80)
    } catch (e) {
      if (vivo.current) { setErro(e instanceof Error ? e.message : String(e)); setIndo(false) } else toast.erro(e)
    }
  }
  const nada = !videos.length
  return (
    <Modal aberto fechar={() => void sair()} semPadding largura="max-w-[600px] max-[479px]:-mx-3 max-[479px]:w-[calc(100%+24px)] max-[479px]:shrink-0">
      <div className="dc-toque" aria-label="Mais vídeos no projeto" role="group">
        <div className="sticky top-0 z-10 flex items-center justify-between gap-3 rounded-t-2xl border-b border-linha bg-painel px-4 py-2.5 min-[700px]:px-5">
          <h3 className="text-[15px] font-semibold text-texto">Mais vídeos no projeto</h3>
          <BotaoIcone icone={X} rotulo="Fechar" className="border border-linha/70 max-[999px]:!h-11 max-[999px]:!w-11" onClick={() => void sair()} />
        </div>
        {v.elemento}
        <div className={cx('p-4 transition-colors min-[700px]:p-5', arrastando && 'bg-primario-fundo')}>
          <p className="text-[14px] leading-[22px] text-texto2">{arrastando ? 'Pode soltar.' : nada ? 'Escolha um ou vários. Eles entram no fim, e depois dá para mudar de lugar.' : 'Eles entram no fim do projeto, nesta ordem.'}</p>
          {!nada && <div className="mt-3"><ListaVideos videos={videos} naMao={v.naMao} tirar={v.tirar} trocar={v.ordenar} /></div>}
          <div className="mt-3 flex flex-wrap gap-2">
            <Botao variante={nada ? 'primario' : 'secundario'} icone={nada ? FolderOpen : Plus} carregando={v.abrindo} className="max-[999px]:h-11" onClick={() => void v.abrirJanela()}>{nada ? 'Escolher vídeos' : 'Escolher mais'}</Botao>
            <div className="contents [&>div:first-child]:contents"><OutrosJeitos v={v} /></div>
          </div>
          <AvisoRecusados v={v} />
          {erro && <Aviso tipo="erro" className="mt-3"><span role="alert">{erro}</span></Aviso>}
        </div>
        {(!nada || chegando) && (
          <div className="sticky bottom-0 z-10 flex items-center justify-end gap-2 rounded-b-2xl border-t border-linha bg-painel px-4 py-3 min-[700px]:px-5">
            <Botao variante="fantasma" className="max-[999px]:h-11 max-[479px]:hidden" onClick={() => void sair()}>Cancelar</Botao>
            <Botao variante="primario" className="max-[999px]:h-11 max-[479px]:w-full" disabled={!prontos.length || !!chegando} carregando={indo} onClick={() => void por()}>{chegando || `Pôr ${plural(prontos.length, 'vídeo', 'vídeos')} no projeto`}</Botao>
          </div>
        )}
      </div>
    </Modal>
  )
}
