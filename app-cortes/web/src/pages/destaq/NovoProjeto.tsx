// Projeto novo, numa tela só: escolher os vídeos (do PC sem copiar, arrastando, por link ou vindos do celular), conferir a
// ordem e começar.
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { PointerEvent as Ponteiro, ReactNode } from 'react'
import { ArrowRight, ChevronDown, ChevronUp, CalendarClock, FolderOpen, GripVertical, Link2, Loader2, MonitorPlay, Plus, ShieldCheck, Smartphone, UploadCloud, X } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { api } from '../../api/client'
import { apiDestaq } from '../../api/destaq'
import type { ArquivoEscolhido, Formato } from '../../api/tiposDestaq'
import { useToast } from '../../components/Toast'
import { Miniatura } from '../../components/Midia'
import { Aviso, Barra, Botao, BotaoIcone, Campo, Pagina, Segmentado, Selecao } from '../../components/ui'
import { useCanais, useOpcoesCanal } from '../../lib/contexto'
import { bytes, cx, duracaoLonga, mmss, plural } from '../../lib/formato'
import { PLATAFORMA, detectarPlataforma, ehLink } from '../../lib/plataforma'
import { ehVideo, escolherCopia, useEscolherVideos } from './escolherVideos'

interface Video {
  chave: string; tipo: 'arquivo' | 'link'; nome: string; estado: 'pronto' | 'enviando' | 'erro'
  caminho?: string; url?: string; progresso?: number; erro?: string; tamanho?: number; dur?: number | null
  gravado?: string | null; vertical?: boolean; mini?: string | null; cancelar?: () => void
}
interface Rascunho { videos: Video[]; naMao: boolean; formato: Formato | null; canal: string; nome: string }

// ir a outra tela e voltar não perde o que já foi escolhido (só enquanto o app está aberto)
let rascunho: Rascunho | null = null
let soltosNaLista: File[] = []
/** arquivos soltos na lista de projetos abrem esta tela já com eles */
export const levarSoltos = (f: File[]) => { soltosNaLista = f }

const local = (ms: number) => { const d = new Date(ms); return new Date(ms - d.getTimezoneOffset() * 60000).toISOString().slice(0, 19) }
const quando = (iso?: string | null) => { const d = iso ? new Date(iso) : null; return d && !isNaN(+d) ? d.toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }).replace(',', '') : '' }
const mesmo = (a?: string, b?: string) => !!a && !!b && a.replace(/\\/g, '/').toLowerCase() === b.replace(/\\/g, '/').toLowerCase()

/** os links entram depois dos arquivos (só dá para saber a hora deles depois de baixar) */
const arrumar = (l: Video[], naMao: boolean) => [...l].sort((a, b) => {
  if (a.tipo !== b.tipo) return a.tipo === 'link' ? 1 : -1
  if (naMao || a.tipo === 'link') return 0
  if (!a.gravado !== !b.gravado) return a.gravado ? -1 : 1
  return (a.gravado ?? '').localeCompare(b.gravado ?? '') || a.nome.localeCompare(b.nome, 'pt-BR', { numeric: true })
})

/** duração e jeito (em pé ou deitado), lidos no navegador */
function lerArquivo(f: File): Promise<Partial<Video>> {
  return new Promise((ok) => {
    const v = document.createElement('video'), url = URL.createObjectURL(f)
    const fim = (r: Partial<Video>) => { clearTimeout(t); URL.revokeObjectURL(url); ok(r) }
    const t = setTimeout(() => fim({}), 8000)
    v.preload = 'metadata'
    v.onloadedmetadata = () => fim({ ...(isFinite(v.duration) ? { dur: v.duration } : {}), ...(v.videoWidth ? { vertical: v.videoHeight > v.videoWidth } : {}) })
    v.onerror = () => fim({})
    v.src = url
  })
}

export function NovoProjeto({ voltar }: { voltar: () => void }) {
  const nav = useNavigate()
  const toast = useToast()
  const { dados: canais } = useCanais()
  const [videos, setCrus] = useState<Video[]>(() => rascunho?.videos ?? [])
  const [naMao, setNaMao] = useState(rascunho?.naMao ?? false)
  const [formatoEscolhido, setFormato] = useState<Formato | null>(rascunho?.formato ?? null)
  const [canalEscolhido, setCanal] = useState(rascunho?.canal ?? '')
  const [nome, setNome] = useState(rascunho?.nome ?? '')
  const [recusados, setRecusados] = useState<string[]>([])
  const [erro, setErro] = useState('')
  const [criando, setCriando] = useState(false)
  const [abaExtra, setExtra] = useState<'link' | 'celular' | null>(null)
  const [arrastando, setArrastando] = useState(false)
  const { escolher, abrindo, elemento } = useEscolherVideos()
  const ordemNaMao = useRef(naMao)
  ordemNaMao.current = naMao
  const setVideos = useCallback((f: (l: Video[]) => Video[]) => setCrus((l) => arrumar(f(l), ordemNaMao.current)), [])
  const mudar = useCallback((chave: string, m: Partial<Video>) => setVideos((l) => l.map((v) => (v.chave === chave ? { ...v, ...m } : v))), [setVideos])

  const canal = canalEscolhido || canais?.padrao || ''
  useEffect(() => { rascunho = { videos: videos.filter((v) => v.estado === 'pronto'), naMao, formato: formatoEscolhido, canal: canalEscolhido, nome } }, [videos, naMao, formatoEscolhido, canalEscolhido, nome])

  // ---------------------------------------------------------------- chegada dos vídeos
  const completar = useCallback((chave: string, caminho: string) => {
    api.pastaVideos(caminho).then(([x]) => {
      if (x) setVideos((l) => l.map((v) => (v.chave === chave ? { ...v, dur: v.dur ?? x.duracao, vertical: v.vertical ?? x.vertical, mini: v.mini ?? x.miniatura_url, tamanho: v.tamanho || x.tamanho } : v)))
    }).catch(() => { /* sem miniatura: o vídeo entra do mesmo jeito */ })
  }, [setVideos])
  const doPc = useCallback((l: ArquivoEscolhido[]) => {
    const novos = l.map((a): Video => ({ chave: `p:${a.caminho}`, tipo: 'arquivo', nome: a.nome, estado: 'pronto', caminho: a.caminho, tamanho: a.tamanho, gravado: a.gravado_em, dur: a.dur, vertical: a.vertical, mini: a.miniatura_url }))
    setVideos((v) => [...v, ...novos.filter((n, k) => !v.some((x) => mesmo(x.caminho, n.caminho)) && novos.findIndex((y) => y.chave === n.chave) === k)])
    for (const n of novos) if (n.dur == null || n.vertical == null || !n.mini) completar(n.chave, n.caminho!)
  }, [completar, setVideos])
  const envios = useRef(new Map<string, () => void>())
  const enviar = useCallback((arquivos: File[]) => {
    setErro('')
    setRecusados(arquivos.filter((f) => !ehVideo(f)).map((f) => f.name))
    for (const f of arquivos.filter(ehVideo)) {
      const chave = `a:${f.name}:${f.size}:${f.lastModified}`
      if (envios.current.has(chave)) continue
      const { promessa, cancelar } = api.enviarVideo(f, (progresso) => mudar(chave, { progresso }))
      envios.current.set(chave, cancelar)
      setVideos((l) => [...l.filter((v) => v.chave !== chave), { chave, tipo: 'arquivo', nome: f.name, estado: 'enviando', progresso: 0, tamanho: f.size, gravado: f.lastModified ? local(f.lastModified) : null }])
      void lerArquivo(f).then((r) => mudar(chave, r))
      promessa.then((u) => { mudar(chave, { estado: 'pronto', caminho: u.caminho }); completar(chave, u.caminho) })
        .catch((e) => mudar(chave, { estado: 'erro', erro: String(e?.message ?? e) }))
        .finally(() => envios.current.delete(chave))
    }
  }, [completar, mudar, setVideos])
  async function abrirJanela() {
    setErro('')
    try {
      const r = await escolher()
      if (r.soltos.length) enviar(r.soltos)
      else { setRecusados([]); doPc(r.doPc) }
    } catch (e) { toast.erro(e) }
  }
  const tirar = (v: Video) => { envios.current.get(v.chave)?.(); envios.current.delete(v.chave); setVideos((l) => l.filter((x) => x.chave !== v.chave)) }

  // soltar em qualquer lugar da tela; ao sair daqui, o envio pela metade para
  const vivo = useRef(true)
  useEffect(() => {
    vivo.current = true
    if (soltosNaLista.length) { const f = soltosNaLista; soltosNaLista = []; enviar(f) }
    let conta = 0
    const deArquivo = (e: DragEvent) => !!e.dataTransfer?.types.includes('Files')
    const entra = (e: DragEvent) => { if (deArquivo(e)) { conta++; setArrastando(true) } }
    const sai = (e: DragEvent) => { if (deArquivo(e) && --conta <= 0) { conta = 0; setArrastando(false) } }
    const sobre = (e: DragEvent) => { if (deArquivo(e)) e.preventDefault() }
    const solta = (e: DragEvent) => { if (!deArquivo(e)) return; e.preventDefault(); conta = 0; setArrastando(false); enviar([...(e.dataTransfer?.files ?? [])]) }
    const pares = [['dragenter', entra], ['dragleave', sai], ['dragover', sobre], ['drop', solta]] as const
    pares.forEach(([n, f]) => window.addEventListener(n, f))
    const mapa = envios.current
    return () => {
      vivo.current = false
      pares.forEach(([n, f]) => window.removeEventListener(n, f))
      setTimeout(() => { if (!vivo.current) mapa.forEach((c) => c()) }, 0)
    }
  }, [enviar])

  // ---------------------------------------------------------------- contas da tela
  const prontos = videos.filter((v) => v.estado === 'pronto')
  const enviando = videos.filter((v) => v.estado === 'enviando')
  const nLinks = videos.filter((v) => v.tipo === 'link').length
  const dur = videos.reduce((t, v) => t + (v.dur ?? 0), 0)
  const emPe = videos.filter((v) => v.vertical === true).length, deitados = videos.filter((v) => v.vertical === false).length
  const sugerido: Formato = deitados > emPe ? 'horizontal' : 'vertical'
  const formato = formatoEscolhido ?? sugerido
  const nomeSugerido = useMemo(() => {
    const g = videos.find((v) => v.gravado)?.gravado
    const d = g ? new Date(g) : new Date()
    return `Vídeo de ${(isNaN(+d) ? new Date() : d).toLocaleDateString('pt-BR', { day: 'numeric', month: 'long' })}`
  }, [videos])
  const pctEnvio = enviando.length ? Math.floor((enviando.reduce((t, v) => t + (v.progresso ?? 0), 0) / enviando.length) * 100) : 0

  const ocupado = useRef(false)
  async function comecar() {
    if (ocupado.current || !prontos.length || enviando.length) return
    ocupado.current = true
    setCriando(true); setErro('')
    try {
      const { id } = await apiDestaq.criar({
        arquivos: prontos.filter((v) => v.tipo === 'arquivo').map((v) => v.caminho!), links: prontos.filter((v) => v.tipo === 'link').map((v) => v.url!),
        nome: nome.trim() || nomeSugerido, formato, canal,
      })
      setCrus([]); setNome('')
      rascunho = null
      nav(`/destaq-cut/${encodeURIComponent(id)}`, { replace: true })
    } catch (e) {
      ocupado.current = false
      setCriando(false)
      setErro(e instanceof Error ? e.message : String(e))
    }
  }

  const botaoComecar = (
    <Botao variante="primario" tam="lg" className="w-full" disabled={!prontos.length || enviando.length > 0} carregando={criando} onClick={() => void comecar()}>
      {enviando.length ? `Copiando ${plural(enviando.length, 'vídeo', 'vídeos')}: ${pctEnvio}%` : 'Começar'}{!enviando.length && !criando && <ArrowRight className="h-4 w-4" aria-hidden />}
    </Botao>
  )
  const dica = erro ? '' : !videos.length ? 'Escolha pelo menos um vídeo.' : enviando.length ? 'Quando terminar de copiar, é só começar.' : 'O app começa a ouvir os vídeos e você já pode ir pedindo.'
  const extras = (
    <>
      <div className="flex flex-wrap gap-2">
        <Botao variante="fantasma" icone={Link2} aria-expanded={abaExtra === 'link'} className={cx('max-[999px]:h-11', abaExtra === 'link' && 'border-primario-borda text-texto')} onClick={() => setExtra(abaExtra === 'link' ? null : 'link')}>Colar um link</Botao>
        <Botao variante="fantasma" icone={Smartphone} aria-expanded={abaExtra === 'celular'} className={cx('max-[999px]:h-11', abaExtra === 'celular' && 'border-primario-borda text-texto')} onClick={() => setExtra(abaExtra === 'celular' ? null : 'celular')}>Estão no celular</Botao>
      </div>
      {abaExtra === 'link' && <PorLink adicionar={(us) => setVideos((l) => [...l, ...us.filter((u) => !l.some((v) => v.url === u)).map((u): Video => ({ chave: `l:${u}`, tipo: 'link', nome: u.replace(/^https?:\/\/(www\.)?/i, ''), url: u, estado: 'pronto' }))])} />}
      {abaExtra === 'celular' && <DoCelular colarLink={() => setExtra('link')} />}
    </>
  )

  return (
    <div className="flex min-h-full flex-col max-[699px]:[&>div]:px-4 max-[999px]:[&>div:first-child]:flex-1 max-[999px]:[&>div]:pb-6">
      <Pagina titulo="Projeto novo" descricao="Escolha os vídeos e comece. O app não corta nada sozinho: você vai pedindo a edição no chat."
        acoes={<Botao variante="fantasma" className="max-[999px]:h-11 max-[699px]:hidden" onClick={voltar}>Cancelar</Botao>}>
        {elemento}
        <div className="grid items-start gap-5 min-[1000px]:grid-cols-[minmax(0,1fr)_300px] min-[1280px]:grid-cols-[minmax(0,1fr)_340px]">
          <section aria-label="Vídeos" className="min-w-0">
            {videos.length === 0 ? (
              <div className={cx('rounded-card border border-dashed p-5 transition-colors min-[700px]:p-7', arrastando ? 'border-primario-borda bg-primario-fundo' : 'border-linha2 bg-painel')}>
                <div className="flex flex-col items-center py-3 text-center">
                  <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl border border-linha bg-painel2 text-texto"><UploadCloud className="h-7 w-7" strokeWidth={1.7} aria-hidden /></div>
                  <h2 className="text-[19px] font-bold text-texto">{arrastando ? 'Pode soltar' : 'Quais vídeos entram?'}</h2>
                  <p className="mt-1.5 max-w-[44ch] text-[14px] leading-[22px] text-texto2">Escolha um ou vários de uma vez, ou arraste para cá.{!escolherCopia() && ' Pelo botão, nada é copiado: eles ficam onde estão.'}</p>
                  <Botao variante="primario" tam="lg" icone={FolderOpen} carregando={abrindo} className="mt-5" onClick={() => void abrirJanela()}>Escolher vídeos</Botao>
                </div>
                <div className="mt-4 border-t border-linha pt-4 [&>div:first-child]:justify-center">{extras}</div>
              </div>
            ) : (
              <>
                <div className="mb-2.5 flex flex-wrap items-center gap-x-3 gap-y-2">
                  <h2 className="text-[15px] font-bold text-texto">Ordem dos vídeos</h2>
                  <span className="num text-[13px] text-texto2">{plural(videos.length, 'vídeo', 'vídeos')}{dur > 0 && ` · ${duracaoLonga(dur)}`}</span>
                  <span className="flex-1" />
                  {naMao && <Botao variante="fantasma" tam="sm" icone={CalendarClock} className="max-[999px]:h-11" onClick={() => { ordemNaMao.current = false; setNaMao(false); setVideos((l) => l) }}>Ordem da gravação</Botao>}
                </div>
                <ListaVideos videos={videos} naMao={naMao} tirar={tirar} trocar={(l) => { ordemNaMao.current = true; setNaMao(true); setCrus(arrumar(l, true)) }} />
                {nLinks > 0 && nLinks < videos.length && <p className="mt-2 text-[13px] leading-5 text-texto2">Os vídeos de link entram depois dos outros. No projeto dá para mudar de lugar.</p>}
                <div className={cx('mt-4 rounded-card border border-dashed p-4 transition-colors', arrastando ? 'border-primario-borda bg-primario-fundo' : 'border-linha2')}>
                  <div className="flex flex-wrap items-start gap-2">
                    <Botao icone={Plus} carregando={abrindo} className="max-[999px]:h-11" onClick={() => void abrirJanela()}>{arrastando ? 'Pode soltar' : 'Mais vídeos'}</Botao>
                    <div className="contents [&>div:first-child]:contents">{extras}</div>
                  </div>
                </div>
              </>
            )}
            {recusados.length > 0 && (
              <Aviso tipo="alerta" className="mt-3" acao={<BotaoIcone icone={X} rotulo="Fechar aviso" onClick={() => setRecusados([])} />}>
                <span role="alert">{recusados.length === 1 ? <><b className="font-medium text-texto">{recusados[0]}</b> não é um vídeo e ficou de fora.</> : <><b className="font-medium text-texto">{recusados.length} arquivos</b> não são vídeos e ficaram de fora: {recusados.slice(0, 3).join(', ')}{recusados.length > 3 && '…'}</>}</span>
              </Aviso>
            )}
          </section>

          <section aria-label="Como vai ser o vídeo" className="cartao p-4 min-[1000px]:sticky min-[1000px]:top-5 min-[700px]:p-5 curta:!p-4">
            <div className="rotulo">Formato</div>
            <Segmentado<Formato> className="flex w-full max-[999px]:[&>button]:h-11" valor={formato} mudar={setFormato}
              opcoes={[{ valor: 'vertical', rotulo: 'Em pé', icone: Smartphone }, { valor: 'horizontal', rotulo: 'Deitado', icone: MonitorPlay }]} />
            <p className="mt-1.5 text-[12px] leading-[18px] text-texto2">
              {emPe > 0 && deitados > 0 ? `${emPe} em pé e ${plural(deitados, 'deitado', 'deitados')}: o app enquadra.` : formato === 'vertical' ? 'Para TikTok, Reels e Shorts.' : 'Para o YouTube.'}
            </p>
            {(canais?.canais.length ?? 0) > 1 && (
              <Campo rotulo="Canal" htmlFor="dc-canal" className="mt-4 curta:mt-3">
                <Selecao id="dc-canal" value={canal} onChange={(e) => setCanal(e.target.value)} className="max-[999px]:[&>select]:h-11">
                  {canais!.canais.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}
                </Selecao>
              </Campo>
            )}
            <LinhaProtecoes canal={canal} />
            <Campo rotulo="Nome (se quiser)" htmlFor="dc-nome" className="mt-4 curta:mt-3">
              <input id="dc-nome" className="campo max-[999px]:h-11" value={nome} maxLength={80} placeholder={nomeSugerido} autoComplete="off" onChange={(e) => setNome(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') void comecar() }} />
            </Campo>
            <div className="mt-5 curta:mt-4 max-[999px]:hidden">
              {erro && <Aviso tipo="erro" className="mb-3"><span role="alert">{erro}</span></Aviso>}
              {botaoComecar}
              <p className="mt-2 min-h-[18px] text-center text-[12px] leading-[18px] text-texto2" aria-live="polite">{dica}</p>
            </div>
          </section>
        </div>
      </Pagina>
      {/* tela estreita: o botão fica sempre à mão, embaixo */}
      <div className="sticky bottom-0 z-20 border-t border-linha bg-fundo px-4 pb-[calc(12px+env(safe-area-inset-bottom))] pt-3 min-[1000px]:hidden">
        {erro && <Aviso tipo="erro" className="mb-3"><span role="alert">{erro}</span></Aviso>}
        {botaoComecar}
        {!prontos.length && !enviando.length && !erro && <p className="mt-2 text-center text-[12px] leading-4 text-texto2">{dica}</p>}
      </div>
    </div>
  )
}

function LinhaProtecoes({ canal }: { canal: string }) {
  const op = useOpcoesCanal(canal)
  const l = [op?.desfocar_placas && 'placa borrada', op?.bipe_palavrao && 'bipe no palavrão'].filter(Boolean) as string[]
  if (!l.length) return null
  const t = l.join(' e ')
  return <p className="mt-2 flex items-start gap-1.5 text-[12px] leading-[18px] text-texto2"><ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sucesso" aria-hidden />{t[0].toUpperCase() + t.slice(1)}.</p>
}

// ------------------------------------------------------------------ lista com a ordem
function ListaVideos({ videos, naMao, trocar, tirar }: { videos: Video[]; naMao: boolean; trocar: (l: Video[]) => void; tirar: (v: Video) => void }) {
  const lista = useRef<HTMLUListElement>(null)
  const [arrasto, setArrasto] = useState<{ de: number; para: number } | null>(null)
  const [anuncio, setAnuncio] = useState('')
  // cada um só anda entre os do mesmo tipo (os links ficam no fim)
  const faixa = (i: number): [number, number] => { const k = videos.findIndex((v) => v.tipo === 'link'); const corte = k < 0 ? videos.length : k; return i < corte ? [0, corte] : [corte, videos.length] }
  function mover(de: number, para: number) {
    const [a, b] = faixa(de), alvo = Math.max(a, Math.min(b - 1, para))
    if (alvo === de) return
    const l = [...videos], [x] = l.splice(de, 1)
    l.splice(alvo, 0, x)
    trocar(l)
    setAnuncio(`${x.nome}: posição ${alvo + 1} de ${videos.length}`)
  }
  function passo(i: number, d: -1 | 1) {
    const chave = videos[i].chave
    mover(i, i + d)
    // a linha muda de lugar na página: o foco volta para o mesmo botão (ou para o outro, se este chegou na ponta)
    setTimeout(() => {
      const b = (x: number) => lista.current?.querySelector<HTMLButtonElement>(`[data-chave="${CSS.escape(chave)}"] [data-passo="${x}"]:not(:disabled)`)
      ;(b(d) ?? b(-d))?.focus()
    }, 0)
  }
  // arrastar com mouse ou dedo: só a linha-guia anda; a ordem muda ao soltar
  function pegar(e: Ponteiro<HTMLElement>, de: number) {
    if (e.button) return
    e.preventDefault()
    const [a, b] = faixa(de)
    let para = de
    setArrasto({ de, para })
    const anda = (x: PointerEvent) => {
      const rs = [...(lista.current?.children ?? [])].map((li) => li.getBoundingClientRect())
      let alvo = rs.filter((r, k) => k !== de && x.clientY > r.top + r.height / 2).length
      alvo = Math.max(a, Math.min(b - 1, alvo))
      if (alvo !== para) { para = alvo; setArrasto({ de, para }) }
    }
    const fim = (x: PointerEvent) => {
      window.removeEventListener('pointermove', anda); window.removeEventListener('pointerup', fim); window.removeEventListener('pointercancel', fim)
      setArrasto(null)
      if (x.type === 'pointerup') mover(de, para)
    }
    window.addEventListener('pointermove', anda); window.addEventListener('pointerup', fim); window.addEventListener('pointercancel', fim)
  }
  const linhaGuia = (i: number) => {
    if (!arrasto || arrasto.para === arrasto.de) return false
    return arrasto.para < arrasto.de ? (i === arrasto.para ? 'cima' : false) : i === arrasto.para ? 'baixo' : false
  }
  return (
    <>
      <p className="-mt-1 mb-2.5 text-[13px] leading-5 text-texto2">{videos.length < 2 ? 'Dá para juntar mais vídeos no mesmo projeto.' : naMao ? 'Na ordem que você deixou.' : <>Na ordem em que foram gravados. <span className="max-[699px]:hidden">Arraste ou use</span><span className="min-[700px]:hidden">Use</span> as setas para mudar.</>}</p>
      <ul ref={lista} aria-label="Ordem dos vídeos" className="cartao divide-y divide-linha overflow-hidden">
        {videos.map((v, i) => {
          const g = linhaGuia(i), [a, b] = faixa(i)
          return (
            <li key={v.chave} data-chave={v.chave} className={cx('relative flex items-center gap-2.5 py-2 pl-2 pr-2 min-[700px]:gap-3', arrasto?.de === i && 'opacity-40')}>
              {g && <span aria-hidden className={cx('absolute inset-x-0 z-10 h-[3px] bg-primario-borda', g === 'cima' ? 'top-0' : 'bottom-0')} />}
              {videos.length > 1 && <span aria-hidden title="Arraste para mudar a ordem" onPointerDown={(e) => pegar(e, i)} className={cx('hidden h-11 w-6 shrink-0 cursor-grab touch-none items-center justify-center rounded-md text-texto3 hover:bg-painel2 hover:text-texto active:cursor-grabbing min-[700px]:flex', b - a < 2 && 'invisible')}><GripVertical className="h-4 w-4" /></span>}
              <span className="num w-5 shrink-0 text-center text-[13px] font-medium text-texto2">{i + 1}</span>
              <Capa v={v} />
              <div className="min-w-0 flex-1">
                <div className="truncate text-[14px] font-medium text-texto" title={v.caminho ?? v.url ?? v.nome}>{v.nome}</div>
                <Detalhe v={v} />
              </div>
              <span className="flex shrink-0 gap-1">
                {b - a > 1 && <span className="flex gap-1 max-[699px]:flex-col max-[699px]:gap-0.5">
                  <BotaoIcone icone={ChevronUp} rotulo={`Subir ${v.nome}`} data-passo={-1} disabled={i === a} onClick={() => passo(i, -1)} className="border border-linha/70 max-[999px]:!h-11 max-[999px]:!w-11" />
                  <BotaoIcone icone={ChevronDown} rotulo={`Descer ${v.nome}`} data-passo={1} disabled={i === b - 1} onClick={() => passo(i, 1)} className="border border-linha/70 max-[999px]:!h-11 max-[999px]:!w-11" />
                </span>}
                <BotaoIcone icone={X} rotulo={`Tirar ${v.nome}`} onClick={() => tirar(v)} className="self-center border border-linha/70 max-[999px]:!h-11 max-[999px]:!w-11" />
              </span>
            </li>
          )
        })}
      </ul>
      <p className="sr-only" aria-live="polite">{anuncio}</p>
    </>
  )
}
function Capa({ v }: { v: Video }) {
  const P = v.tipo === 'link' ? PLATAFORMA[detectarPlataforma(v.url!) ?? 'outro'] : null
  return (
    <span className="flex h-12 w-[52px] shrink-0 items-center justify-center overflow-hidden rounded-lg border border-linha bg-painel2 min-[700px]:w-[76px]">
      {P ? <P.icone className="h-5 w-5 text-texto2" aria-hidden /> : v.estado === 'enviando' ? <Loader2 className="h-5 w-5 text-texto3 motion-safe:animate-spin" aria-hidden /> : <Miniatura src={v.mini} className="h-full w-full" vertical />}
    </span>
  )
}
function Detalhe({ v }: { v: Video }) {
  const c = 'num mt-0.5 text-[12px] leading-4'
  if (v.estado === 'erro') return <p className={cx(c, 'text-erro')}>Não copiou: {v.erro}</p>
  if (v.estado === 'enviando') return <div className="mt-1.5 flex items-center gap-2"><Barra valor={v.progresso ?? 0} className="w-full max-w-[180px]" /><span className="num text-[12px] text-texto2">{Math.floor((v.progresso ?? 0) * 100)}%</span></div>
  if (v.tipo === 'link') return <p className={cx(c, 'truncate text-texto2')}>{PLATAFORMA[detectarPlataforma(v.url!) ?? 'outro'].nome} · o app baixa ao começar</p>
  const q = quando(v.gravado)
  return <p className={cx(c, 'truncate text-texto2')}>{v.dur != null && mmss(v.dur)}{v.dur != null && q && ' · '}{q && <><span className="max-[699px]:hidden">gravado </span>{q}</>}{!!v.tamanho && <span className="max-[699px]:hidden">{(v.dur != null || q) && ' · '}{bytes(v.tamanho)}</span>}</p>
}

// ------------------------------------------------------------------ link e celular
const Caixa = ({ children }: { children: ReactNode }) => <div className="mt-3 w-full rounded-xl border border-linha bg-painel2/50 p-3.5 text-left">{children}</div>
function PorLink({ adicionar }: { adicionar: (urls: string[]) => void }) {
  const [t, setT] = useState('')
  const [ruim, setRuim] = useState(false)
  function por() {
    const l = t.split(/\s+/).filter(Boolean), bons = l.filter(ehLink)
    if (bons.length) adicionar([...new Set(bons)])
    setT(l.filter((x) => !ehLink(x)).join(' '))
    setRuim(!l.length || bons.length < l.length)
  }
  return (
    <Caixa>
      <label className="rotulo" htmlFor="dc-link">Link do vídeo</label>
      <div className="flex gap-2">
        <input id="dc-link" autoFocus type="url" inputMode="url" className="campo max-[999px]:h-11" value={t} placeholder="https://" spellCheck={false} aria-invalid={ruim} aria-describedby="dc-link-ajuda"
          onChange={(e) => { setT(e.target.value); setRuim(false) }} onKeyDown={(e) => { if (e.key === 'Enter') por() }} />
        <Botao className="max-[999px]:h-11" disabled={!t.trim()} onClick={por}>Pôr</Botao>
      </div>
      <p id="dc-link-ajuda" className={cx('mt-1.5 text-[12px] leading-[18px]', ruim ? 'text-erro' : 'text-texto2')} role={ruim ? 'alert' : undefined}>{ruim ? 'O link precisa começar com https://' : 'YouTube, TikTok, Instagram, Twitch, Kick ou Google Drive.'}</p>
    </Caixa>
  )
}
function DoCelular({ colarLink }: { colarLink: () => void }) {
  return (
    <Caixa>
      <h3 className="text-[14px] font-semibold text-texto">Trazer os vídeos do celular</h3>
      <ul className="mt-2 space-y-2.5 text-[13px] leading-5 text-texto2">
        <li><b className="font-medium text-texto">Pelo cabo:</b> ligue o celular no PC, copie os vídeos para uma pasta do PC e clique em "Escolher vídeos". Direto do celular eles não aparecem na janela.</li>
        <li><b className="font-medium text-texto">Sem cabo:</b> mande os vídeos para o Google Drive pelo celular e cole aqui o link de compartilhar.</li>
      </ul>
      <Botao tam="sm" icone={Link2} className="mt-3 max-[999px]:h-11" onClick={colarLink}>Colar o link do Drive</Botao>
    </Caixa>
  )
}
