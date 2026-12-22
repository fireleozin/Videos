// Um arquivo da pessoa direto no vídeo, sem passar pelo Colocar: soltou da pasta em cima do editor, ou clicou em "Escolher do
// computador" no chat (evento 'destaq:trazer-arquivo'). Vídeo solto entra pela janela "Mais vídeos".
import { useEffect, useRef, useState } from 'react'
import { Loader2, UploadCloud } from 'lucide-react'
import { api } from '../../api/client'
import { apiDestaq } from '../../api/destaq'
import { useToast } from '../../components/Toast'
import { plural } from '../../lib/formato'
import { useEditor } from './editor'
import { ehVideo, useEscolherVideos } from './escolherVideos'
import { naAgulha, porEEscolher } from './paineis/comum'

export const pedirArquivo = () => window.dispatchEvent(new Event('destaq:trazer-arquivo'))
const ehMidia = (f: File) => /^(image|audio)\//.test(f.type) || /\.(png|jpe?g|webp|gif|mp3|wav|m4a|ogg)$/i.test(f.name)

export function TrazerArquivo({ maisVideos }: { maisVideos: (f: File[]) => void }) {
  const ed = useEditor()
  const toast = useToast()
  const { escolher, elemento } = useEscolherVideos(true, 'midia')
  const [levando, setLevando] = useState<string | null>(null)
  const [sobre, setSobre] = useState(false)

  async function por(arquivos: (File | { caminho: string })[]) {
    try {
      for (const f of arquivos) {
        setLevando('Trazendo o arquivo')
        const caminho = 'caminho' in f ? f.caminho : (await api.enviarVideo(f, (x) => setLevando(`Copiando: ${Math.floor(x * 100)}%`)).promessa).caminho
        const x = await apiDestaq.arquivo(ed.id, { caminho })
        const e = agora.current.ed, a = naAgulha(e)
        if (!a) { toast.erro('Não há vídeo neste ponto.'); return }
        porEEscolher(e, { op: 'midia.inserir', ...a, fim: a.inicio + Math.max(0.2, x.dur ?? 1.5), origem: x.origem, ref: x.ref, nome: x.nome, midia: x.midia })
      }
    } catch (e) { toast.erro(e) } finally { setLevando(null) }
  }
  async function daPasta() {
    try { const { doPc, soltos } = await escolher(); await por(doPc.length ? doPc.slice(0, 1) : soltos.slice(0, 1)) } catch (e) { toast.erro(e) }
  }
  function soltar(l: File[]) {
    const videos = l.filter(ehVideo), midias = l.filter((f) => !ehVideo(f) && ehMidia(f)), n = l.length - videos.length - midias.length
    if (n) toast.erro(`${plural(n, 'arquivo ficou', 'arquivos ficaram')} de fora: só entra vídeo, imagem ou som.`)
    if (videos.length) maisVideos(videos)
    if (midias.length) void por(midias)
  }
  const agora = useRef({ ed, daPasta, soltar })
  agora.current = { ed, daPasta, soltar }
  useEffect(() => {
    const pedir = () => void agora.current.daPasta()
    let conta = 0
    // com uma janela aberta, quem recebe (ou não) é ela
    const nosso = (e: DragEvent) => !!e.dataTransfer?.types.includes('Files') && !document.querySelector('[aria-modal="true"]')
    const entra = (e: DragEvent) => { if (nosso(e)) { conta++; setSobre(true) } }
    const sai = (e: DragEvent) => { if (e.dataTransfer?.types.includes('Files') && --conta <= 0) { conta = 0; setSobre(false) } }
    // sempre segura o arquivo: senão o navegador sai do editor para abrir ele
    const passa = (e: DragEvent) => { if (e.dataTransfer?.types.includes('Files')) e.preventDefault() }
    const solta = (e: DragEvent) => { passa(e); conta = 0; setSobre(false); if (nosso(e)) agora.current.soltar([...(e.dataTransfer?.files ?? [])]) }
    const pares = [['dragenter', entra], ['dragleave', sai], ['dragover', passa], ['drop', solta]] as const
    pares.forEach(([n, f]) => window.addEventListener(n, f))
    window.addEventListener('destaq:trazer-arquivo', pedir)
    return () => { pares.forEach(([n, f]) => window.removeEventListener(n, f)); window.removeEventListener('destaq:trazer-arquivo', pedir) }
  }, [])

  return (
    <>
      {elemento}
      {sobre && (
        <div aria-hidden className="pointer-events-none fixed inset-3 z-50 flex items-center justify-center rounded-2xl border-2 border-dashed border-primario-borda bg-fundo/85">
          <span className="flex items-center gap-2.5 text-[17px] font-semibold text-texto"><UploadCloud className="h-6 w-6" />Solte para pôr no projeto</span>
        </div>
      )}
      {levando && (
        <div role="status" className="fixed bottom-6 left-1/2 z-50 flex -translate-x-1/2 items-center gap-2 rounded-xl border border-linha2 bg-painel2 px-3.5 py-2.5 text-[13px] text-texto shadow-flutua max-[999px]:bottom-20">
          <Loader2 className="h-4 w-4 animate-spin text-texto2" aria-hidden /><span className="num">{levando}</span>
        </div>
      )}
    </>
  )
}
