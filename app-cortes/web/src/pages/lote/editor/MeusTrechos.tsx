import { useEffect, useRef, useState } from 'react'
import { AlertTriangle, ArrowDown, ArrowUp, Flag, FlagTriangleRight, Headphones, Scissors, Trash2 } from 'lucide-react'
import type { Lote, Trecho } from '../../../api/types'
import { api } from '../../../api/client'
import { apiEditor } from '../../../api/editorApi'
import { Botao, BotaoIcone, Interruptor, Modal } from '../../../components/ui'
import { Video } from '../../../components/Midia'
import { useToast } from '../../../components/Toast'
import { useDados } from '../../../lib/hooks'
import { cx, mmss } from '../../../lib/formato'
import { cor } from '../../../lib/tema'
import { CampoTempo } from '../CampoTempo'
import { horaNoRelogio } from '../Revisao141'
import { LinhaDoTempo } from '../LinhaDoTempo'

export const MAX_VIDEOS = 5
const MAX_TRECHOS = 20
const CURTO_MIN = 14

/** G1 "Meus trechos": marcar à mão (sem IA) os pedaços de um ou mais vídeos (até 5) e criar um corte com eles.
 *  O corte novo passa pelo mesmo acabamento dos outros (legenda, bipes, horário, prévia). */
export function MeusTrechos({ aberto, fechar, lote, aoCriar, salvarAntes, inicial, motorista = false }: {
  aberto: boolean
  /** 1.6.2 (R3): "Criar corte daqui" da busca na fala: já abre com este pedaço marcado */
  inicial?: Trecho | null
  fechar: () => void
  lote: Lote
  /** canal do lote é de motorista (textos das novelinhas) */
  motorista?: boolean
  /** grava a revisão antes (o corte novo entra no plano do servidor) */
  salvarAntes?: () => Promise<boolean>
  /** o corte foi criado (id novo): a revisão recarrega e mostra ele */
  aoCriar: (id: string) => void
}) {
  const toast = useToast()
  const [videoId, setVideoId] = useState(inicial?.video ?? lote.videos[0]?.id ?? 'V1')
  const [atual, setAtual] = useState(inicial?.inicio ?? 0)
  const [trechos, setTrechos] = useState<Trecho[]>(inicial ? [inicial] : [])
  const [inicioMarcado, setInicioMarcado] = useState<number | null>(null)
  const [gancho, setGancho] = useState('')
  const [tirarPausas, setTirarPausas] = useState(true)
  const [criando, setCriando] = useState(false)
  const player = useRef<HTMLVideoElement>(null)
  const pararEm = useRef<number | null>(null)
  const video = lote.videos.find((v) => v.id === videoId)
  const tl = useDados(() => (aberto ? api.linhaDoTempo(lote.id, videoId) : Promise.resolve(undefined)), [lote.id, videoId, aberto])
  useEffect(() => { if (!aberto) { setTrechos([]); setInicioMarcado(null); setGancho('') } }, [aberto])
  // pedaço vindo da busca: o vídeo já começa nele (ao carregar o arquivo)
  const irInicial = useRef(inicial?.inicio ?? null)
  useEffect(() => {
    const v = player.current
    if (!v) return
    const f = () => {
      setAtual(v.currentTime)
      if (pararEm.current != null && v.currentTime >= pararEm.current) { pararEm.current = null; v.pause() }
    }
    v.addEventListener('timeupdate', f)
    return () => v.removeEventListener('timeupdate', f)
  }, [videoId, video?.url, aberto])

  const buscar = (t: number) => { setAtual(t); if (player.current) player.current.currentTime = t }
  const nVideos = new Set(trechos.map((t) => t.video)).size
  const novoVideoBloqueado = !trechos.some((t) => t.video === videoId) && nVideos >= MAX_VIDEOS
  const total = trechos.reduce((s, t) => s + t.fim - t.inicio, 0)
  const estimado = tirarPausas ? total * 0.9 : total
  const dur = video?.duracao ?? 0

  function marcarFim() {
    const fim = Math.min(atual, dur || atual)
    const ini = inicioMarcado ?? Math.max(0, fim - 10)
    if (fim - ini < 0.5) { toast.erro('O fim precisa vir depois do início (pelo menos meio segundo).'); return }
    setTrechos((l) => [...l, { video: videoId, inicio: +ini.toFixed(2), fim: +fim.toFixed(2) }])
    setInicioMarcado(null)
  }
  function mover(i: number, d: number) {
    setTrechos((l) => { const n = [...l]; const j = i + d; if (j < 0 || j >= n.length) return l; [n[i], n[j]] = [n[j], n[i]]; return n })
  }
  function ouvir(t: Trecho) {
    if (t.video !== videoId) setVideoId(t.video)
    setTimeout(() => { buscar(t.inicio); pararEm.current = t.fim; void player.current?.play().catch(() => {}) }, t.video !== videoId ? 400 : 0)
  }
  async function criar() {
    setCriando(true)
    try {
      if (salvarAntes && !(await salvarAntes())) return
      const r = await apiEditor.meusTrechos(lote.id, { trechos, titulo_gancho: gancho.trim() || undefined, tirar_pausas: tirarPausas })
      toast.ok(`Corte criado${r.horario ? ` para as ${r.horario}` : ''}. A prévia está sendo gerada.`)
      for (const a of r.avisos) toast.info(a)
      aoCriar(r.id)
      fechar()
    } catch (e) {
      toast.erro(e)
    } finally {
      setCriando(false)
    }
  }

  const faixas = [
    ...trechos.map((t, i) => ({ t, i })).filter(({ t }) => t.video === videoId)
      .map(({ t, i }) => ({ chave: `m${i}`, rotulo: `${i + 1}`, inicio: t.inicio, fim: t.fim, selecionada: true })),
    ...(video?.hilights ?? []).map((t, k) => ({ chave: `h${k}`, rotulo: '', inicio: t, fim: t + 0.6, cor: cor('tl-hilight') })),
    ...(inicioMarcado !== null && atual > inicioMarcado ? [{ chave: 'novo', rotulo: 'novo', inicio: inicioMarcado, fim: atual, cor: cor('tl-novo') }] : []),
  ]

  return (
    <Modal aberto={aberto} fechar={fechar} largura="max-w-[1180px]" semPadding
      titulo={<span className="flex items-center gap-2"><Scissors className="h-4 w-4 text-primario-claro" aria-hidden />Meus trechos: criar um corte à mão</span>}>
      <div className="grid grid-cols-1 gap-4 p-4 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
        <div className="min-w-0 space-y-3">
          {lote.videos.length > 1 && (
            <div className="flex gap-1 overflow-x-auto" role="tablist" aria-label="Vídeos do lote">
              {lote.videos.map((v, i) => (
                <button key={v.id} type="button" role="tab" aria-selected={v.id === videoId} onClick={() => { setVideoId(v.id); setInicioMarcado(null) }}
                  className={cx('shrink-0 rounded-lg border px-2.5 py-1 text-[12px]', v.id === videoId ? 'border-primario-borda/60 bg-primario-fundo text-texto' : 'border-transparent text-texto2 hover:bg-painel2')}>
                  Vídeo {i + 1}<span className="num ml-1 text-texto3">{mmss(v.duracao)}</span>
                </button>
              ))}
            </div>
          )}
          <Video ref={player} key={videoId} src={video?.url || null} poster={video?.miniatura_url} controls
            onLoadedMetadata={(e) => { if (irInicial.current != null) { e.currentTarget.currentTime = irInicial.current; irInicial.current = null } }}
            className="mx-auto aspect-video w-full max-w-[min(100%,calc(36vh*16/9))] rounded-xl" textoSem="O vídeo aparece aqui" />
          <div className="flex flex-wrap items-center gap-2">
            <Botao icone={Flag} variante={inicioMarcado !== null ? 'suave' : 'secundario'} disabled={novoVideoBloqueado}
              onClick={() => setInicioMarcado(Math.min(atual, dur || atual))}>
              {inicioMarcado !== null ? `Início em ${mmss(inicioMarcado)}` : 'Marcar o início aqui'}
            </Botao>
            <Botao icone={FlagTriangleRight} variante="primario" disabled={novoVideoBloqueado || trechos.length >= MAX_TRECHOS} onClick={marcarFim}
              title={inicioMarcado === null ? 'Sem o início marcado, pega os 10 s antes daqui' : undefined}>
              Marcar o fim e guardar
            </Botao>
            <span className="num text-[12px] text-texto3">agora: {mmss(atual)}</span>
          </div>
          <LinhaDoTempo dados={tl.dados} carregando={tl.carregando} faixas={faixas} atual={atual} aoBuscar={buscar} legenda={false}
            dica="Clique para ir ao ponto · pare no começo da cena e marque" />
          {!!video?.hilights?.length && (
            <div className="flex flex-wrap items-center gap-1.5" aria-label="Momentos que você marcou neste vídeo">
              <span className="text-[12px] text-texto3">Você marcou aqui:</span>
              {video.hilights.map((t) => {
                const hora = horaNoRelogio(video, t)
                return (
                  <button key={t} type="button" onClick={() => buscar(Math.max(0, t - 8))}
                    title="Vai para uns segundos antes da marca (HiLight da GoPro ou “marca essa”)"
                    className="inline-flex h-8 items-center gap-1 rounded-lg border border-info/30 bg-info/10 px-2 text-[12px] font-medium text-info hover:bg-info/15">
                    <Flag className="h-3 w-3" aria-hidden /><span className="num">{hora ?? mmss(t)}</span>{hora && <span className="num font-normal text-texto3">({mmss(t)})</span>}
                  </button>
                )
              })}
            </div>
          )}
          {novoVideoBloqueado && <p className="flex items-center gap-1.5 text-[13px] text-atencao"><AlertTriangle className="h-3.5 w-3.5" />Um corte junta no máximo {MAX_VIDEOS} vídeos.</p>}
        </div>

        <div className="min-w-0 space-y-3">
          <div>
            <div className="mb-1 flex items-baseline justify-between">
              <span className="text-[13px] font-medium text-texto">Trechos do corte, nesta ordem</span>
              <span className="num text-[12px] text-texto3">{trechos.length}/{MAX_TRECHOS}</span>
            </div>
            {!trechos.length ? (
              <p className="rounded-xl border border-dashed border-linha2 px-3 py-5 text-center text-[13px] leading-5 text-texto2">
                Toque o vídeo, marque o início e o fim de cada pedaço que você quer.<br />Dá para juntar pedaços de até {MAX_VIDEOS} vídeos.
              </p>
            ) : (
              <ol className="max-h-[230px] space-y-1.5 overflow-y-auto pr-1">
                {trechos.map((t, i) => (
                  <li key={i} className="flex flex-wrap items-center gap-1.5 rounded-lg border border-linha bg-painel2/40 px-2 py-1.5">
                    <span className="num w-5 text-[12px] text-texto3">{i + 1}.</span>
                    {lote.videos.length > 1 && <span className="text-[12px] text-texto2">V{lote.videos.findIndex((v) => v.id === t.video) + 1}</span>}
                    <CampoTempo rotulo={`Início do trecho ${i + 1}`} valor={t.inicio} max={t.fim - 0.5}
                      mudar={(s) => setTrechos((l) => l.map((x, j) => (j === i ? { ...x, inicio: s } : x)))} />
                    <span className="text-texto3">–</span>
                    <CampoTempo rotulo={`Fim do trecho ${i + 1}`} valor={t.fim} min={t.inicio + 0.5} max={lote.videos.find((v) => v.id === t.video)?.duracao}
                      mudar={(s) => setTrechos((l) => l.map((x, j) => (j === i ? { ...x, fim: s } : x)))} />
                    <span className="num text-[12px] text-texto2">{mmss(t.fim - t.inicio)}</span>
                    <span className="ml-auto flex">
                      <BotaoIcone icone={Headphones} rotulo={`Ouvir o trecho ${i + 1}`} onClick={() => ouvir(t)} />
                      <BotaoIcone icone={ArrowUp} rotulo={`Subir o trecho ${i + 1}`} disabled={i === 0} onClick={() => mover(i, -1)} />
                      <BotaoIcone icone={ArrowDown} rotulo={`Descer o trecho ${i + 1}`} disabled={i === trechos.length - 1} onClick={() => mover(i, 1)} />
                      <BotaoIcone icone={Trash2} rotulo={`Tirar o trecho ${i + 1}`} onClick={() => setTrechos((l) => l.filter((_, j) => j !== i))} />
                    </span>
                  </li>
                ))}
              </ol>
            )}
          </div>
          <div>
            <label className="rotulo mb-1" htmlFor="meus-gancho">Gancho na tela <span className="font-normal text-texto3">(opcional)</span></label>
            <input id="meus-gancho" value={gancho} onChange={(e) => setGancho(e.target.value)} maxLength={120}
              placeholder="Deixe vazio e o app sugere um pela fala" className="campo h-9 text-[14px]" />
          </div>
          <Interruptor compacto ligado={tirarPausas} mudar={setTirarPausas} rotulo="Tirar pausas"
            descricao={`${motorista ? 'Nas novelinhas, desligue' : 'Desligue'} se as pausas fazem parte da cena.`} />
          <div className={cx('rounded-xl border px-3 py-2 text-[13px]', trechos.length && estimado < CURTO_MIN ? 'border-atencao/30 bg-atencao/[0.06]' : 'border-linha bg-painel2/40')}>
            <span className="num font-medium text-texto">Total {mmss(total)}</span>
            {tirarPausas && total > 0 && <span className="text-texto3"> · uns {mmss(estimado)} sem as pausas</span>}
            {trechos.length > 0 && estimado < CURTO_MIN && <p className="mt-0.5 flex items-center gap-1.5 text-atencao"><AlertTriangle className="h-3.5 w-3.5" />Curto demais: um corte precisa de pelo menos {CURTO_MIN} s.</p>}
            {estimado >= 66 && <p className="mt-0.5 text-texto2">Passa de 1 minuto: conta como corte longo (monetização).</p>}
          </div>
          <div className="flex justify-end gap-2">
            <Botao variante="fantasma" onClick={fechar}>Cancelar</Botao>
            <Botao variante="primario" icone={Scissors} disabled={!trechos.length} carregando={criando} onClick={criar}>Criar o corte</Botao>
          </div>
        </div>
      </div>
    </Modal>
  )
}
