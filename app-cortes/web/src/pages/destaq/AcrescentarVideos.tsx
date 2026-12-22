// Mais vídeos num projeto aberto: o "+" no fim da faixa Vídeo, o Colocar e o chat abrem esta janela (evento
// 'destaq:adicionar-video'). A pessoa diz se eles entram onde o vídeo está parado ou no fim; depois dá para arrastar.
import { useCallback, useEffect, useRef, useState } from 'react'
import { FolderOpen, Plus, X } from 'lucide-react'
import { useToast } from '../../components/Toast'
import type { Projeto } from '../../api/tiposDestaq'
import { Aviso, Botao, BotaoIcone, Modal, Segmentado, useConfirmar } from '../../components/ui'
import type { ControleProjeto } from '../../lib/destaq/controle'
import { paraOrigem } from '../../lib/destaq/edl.ts'
import type { Edl } from '../../lib/destaq/edl.ts'
import { cx, plural } from '../../lib/formato'
import { AvisoCopia } from './AvisoCopia'
import { AvisoRecusados, ListaVideos, OutrosJeitos, PERGUNTA_CELULAR, useVideosEscolhidos } from './EscolhaVideos'
import { useEditor } from './editor'
import { mmssCurto } from './nomes'
import { MusicasChegando } from './paineis/MusicasChegando'
import { SonsDoCelular } from './paineis/SonsDoCelular'
import { sonsCelular } from './sonsCelular'
import { TrazerArquivo } from './TrazerArquivo'

type Lugar = 'aqui' | 'fim'
/** `aqui`: já vem marcado "Aqui" (quem pediu estava olhando para este ponto) */
export const pedirMaisVideos = (lugar: Lugar = 'fim') => window.dispatchEvent(new CustomEvent('destaq:adicionar-video', { detail: lugar }))

export function AcrescentarVideos() {
  const { relogio } = useEditor()
  const [aberto, setAberto] = useState<{ soltos: File[]; lugar: Lugar } | null>(null)
  useEffect(() => {
    const abrir = (e: Event) => { relogio.pausar(); setAberto({ soltos: [], lugar: (e as CustomEvent<unknown>).detail === 'aqui' ? 'aqui' : 'fim' }) }
    window.addEventListener('destaq:adicionar-video', abrir)
    return () => window.removeEventListener('destaq:adicionar-video', abrir)
  }, [relogio])
  return <><TrazerArquivo maisVideos={(f) => { relogio.pausar(); setAberto({ soltos: f, lugar: 'fim' }) }} />{aberto ? <Janela {...aberto} fechar={() => setAberto(null)} /> : <SonsDoCelular />}<MusicasChegando /></>
}

const PERTO = 0.1
/** Onde a agulha está dentro do vídeo: a emenda já serve; no meio de um pedaço, é preciso dividir. null = no fim (não há "aqui"). */
export function lugarAqui(p: Projeto, edl: Edl, t: number): { antes_de: string } | { dividir: { trecho: string; video: string; em: number } } | null {
  const o = t < edl.total_final - 0.05 ? paraOrigem(edl, t) : null, k = o ? p.trechos.findIndex((x) => x.id === o.trecho) : -1, x = p.trechos[k]
  if (!o || !x) return null
  if (o.s - x.inicio < PERTO) return { antes_de: x.id }
  if (x.fim - o.s < PERTO) return p.trechos[k + 1] ? { antes_de: p.trechos[k + 1].id } : null
  return { dividir: { trecho: x.id, video: x.video, em: Math.round(o.s * 1000) / 1000 } }
}
/** Divide e espera o app confirmar: só ele sabe o nome do pedaço da direita. null = não deu (o app já disse por quê). */
function dividir(c: ControleProjeto, d: { trecho: string; video: string; em: number }): Promise<string | null> {
  const direita = () => c.ler().projeto?.trechos.find((x) => x.video === d.video && Math.abs(x.inicio - d.em) < 0.05 && !x.id.startsWith('tmp-'))?.id ?? null
  c.mandar([{ op: 'trecho.dividir', trecho: d.trecho, em: d.em }])
  return new Promise((ok) => {
    const olhar = () => { const r = c.ler(); if (r.pendentes && r.salvar !== 'erro') return; sair(); clearTimeout(t); ok(direita()) }
    const t = setTimeout(() => { sair(); ok(direita()) }, 10000), sair = c.assinar(olhar)
    olhar()
  })
}

function Janela({ soltos, lugar: lugarPedido, fechar }: { /** arquivos que a pessoa já soltou no editor */ soltos: File[]; lugar: Lugar; fechar: () => void }) {
  const { controle, projeto, irPara, salvar, edl, relogio } = useEditor()
  const [ponto] = useState(relogio.t), aqui = lugarAqui(projeto, edl, ponto)
  const [lugarEscolhido, setLugar] = useState(lugarPedido), lugar = aqui ? lugarEscolhido : 'fim'
  const toast = useToast()
  const confirmar = useConfirmar()
  const [erro, setErro] = useState('')
  const [indo, setIndo] = useState(false)
  const v = useVideosEscolhidos({ aoMexer: () => setErro(''), aoSom: (l) => sonsCelular.guardar(projeto.id, l) })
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
      const sim = await confirmar(e.recebendo ? PERGUNTA_CELULAR(e.recebendo) : { titulo: 'Parar de copiar?', texto: 'O vídeo que está sendo copiado fica de fora do projeto.', confirmar: 'Parar', cancelar: 'Continuar copiando' })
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
    const n = prontos.length
    try {
      let antes_de: string | null = null
      if (lugar === 'aqui' && aqui) {
        antes_de = 'dividir' in aqui ? await dividir(controle, aqui.dividir) : aqui.antes_de
        if (!antes_de) throw new Error('Não consegui dividir o vídeo aqui. Tente de novo ou escolha “No fim”.')
      }
      const antes = new Set(controle.ler().projeto?.trechos.map((t) => t.id))
      const r = await controle.acrescentarVideos({ arquivos: v.arquivos, links: v.links, antes_de })
      const novo = r.projeto.trechos.find((t) => !antes.has(t.id))
      if (!vivo.current) return
      fechar()
      const em = antes_de ? `em ${mmssCurto(ponto)}` : 'no fim do projeto'
      toast.ok(n === 1 ? `O vídeo entrou ${em}.` : `${n} vídeos entraram ${em}.`)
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
          <p className="text-[14px] leading-[22px] text-texto2">{arrastando ? 'Pode soltar.' : nada ? 'Escolha um ou vários. Depois dá para mudar de lugar.' : 'Eles entram nesta ordem.'}</p>
          {aqui && <div className="mt-3" role="group" aria-label="Onde eles entram">
            <p className="mb-1.5 text-[13px] text-texto2">Onde {nada ? 'entram' : prontos.length === 1 ? 'ele entra' : 'eles entram'}?</p>
            <Segmentado<Lugar> className="flex w-full max-[999px]:[&>button]:h-11" valor={lugar} mudar={setLugar} opcoes={[{ valor: 'aqui', rotulo: `Aqui, em ${mmssCurto(ponto)}` }, { valor: 'fim', rotulo: 'No fim' }]} />
            <p className="mt-1 text-[12px] leading-[18px] text-texto2">{lugar === 'aqui' ? 'Onde o vídeo está parado. O que vem depois continua em seguida.' : 'Depois de tudo o que já está no projeto.'}</p>
          </div>}
          <AvisoCopia v={v} className="mt-3" />
          {!nada && <div className="mt-3"><ListaVideos videos={videos} naMao={v.naMao} tirar={v.tirar} trocar={v.ordenar} /></div>}
          <div className="mt-3 flex flex-wrap gap-2">
            <Botao variante={nada ? 'primario' : 'secundario'} icone={nada ? FolderOpen : Plus} carregando={v.abrindo} className="max-[999px]:h-11" onClick={() => void v.abrirJanela()}>{nada ? 'Escolher vídeos' : 'Escolher mais'}</Botao>
            <div className="contents [&>div:first-child]:contents"><OutrosJeitos v={v} /></div>
          </div>
          <SonsDoCelular dentro />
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
