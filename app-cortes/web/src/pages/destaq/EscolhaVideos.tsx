// Escolher vídeos: do PC (nada é copiado), arrastando, por link ou vindos do celular. Serve ao projeto novo e ao "+" do
// projeto aberto.
import { Fragment, useCallback, useEffect, useRef, useState } from 'react'
import type { PointerEvent as Ponteiro, ReactNode } from 'react'
import { ChevronDown, ChevronUp, GripVertical, Link2, Loader2, Music2, Smartphone, X } from 'lucide-react'
import { api } from '../../api/client'
import type { ArquivoEscolhido } from '../../api/tiposDestaq'
import { useToast } from '../../components/Toast'
import { Miniatura } from '../../components/Midia'
import { Aviso, Barra, Botao, BotaoIcone, useConfirmar } from '../../components/ui'
import { bytes, cx, mmss, plural } from '../../lib/formato'
import { PLATAFORMA, detectarPlataforma, ehLink } from '../../lib/plataforma'
import { DoCelular, useCelular } from './DoCelular'
import { ehVideo, useEscolherVideos } from './escolherVideos'
import type { SomSolto } from './sonsCelular'

export interface Video {
  chave: string; tipo: 'arquivo' | 'link'; nome: string; estado: 'pronto' | 'enviando' | 'erro'
  caminho?: string; url?: string; progresso?: number; erro?: string; tamanho?: number; dur?: number | null
  gravado?: string | null; vertical?: boolean; mini?: string | null; cancelar?: () => void
}
/** a partir daqui, copiar demora e ocupa: pergunta antes */
const GRANDE = 200 * 1024 * 1024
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

export type VideosEscolhidos = ReturnType<typeof useVideosEscolhidos>
export function useVideosEscolhidos({ comeco = [], naMaoNoComeco = false, sonsNoComeco = [], aoSom, aoMexer }: { comeco?: Video[]; naMaoNoComeco?: boolean; sonsNoComeco?: SomSolto[]; /** som que veio do celular; sem isto, fica em `sons` */ aoSom?: (l: SomSolto[]) => void; /** a pessoa mexeu na escolha: some o erro de antes */ aoMexer?: () => void } = {}) {
  const toast = useToast()
  const [videos, setCrus] = useState<Video[]>(comeco)
  const [naMao, setNaMao] = useState(naMaoNoComeco)
  const [recusados, setRecusados] = useState<string[]>([])
  const [arrastando, setArrastando] = useState(false)
  const [aberta, setAberta] = useState<'link' | 'celular' | null>(null)
  const { escolher, abrindo, elemento } = useEscolherVideos()
  const ordemNaMao = useRef(naMao)
  ordemNaMao.current = naMao
  const mexeu = useRef(aoMexer)
  mexeu.current = aoMexer
  const setVideos = useCallback((f: (l: Video[]) => Video[]) => setCrus((l) => arrumar(f(l), ordemNaMao.current)), [])
  const mudar = useCallback((chave: string, m: Partial<Video>) => setVideos((l) => l.map((v) => (v.chave === chave ? { ...v, ...m } : v))), [setVideos])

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
  const [paraCopiar, setParaCopiar] = useState<File[]>([])
  const copiarJa = useCallback((arquivos: File[]) => {
    for (const f of arquivos) {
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
  /** arquivos soltos na janela (ou do seletor do navegador): entram copiando. Se for muita coisa, a tela pergunta antes */
  const enviar = useCallback((arquivos: File[]) => {
    mexeu.current?.()
    setRecusados(arquivos.filter((f) => !ehVideo(f)).map((f) => f.name))
    const l = arquivos.filter(ehVideo)
    if (l.reduce((s, f) => s + f.size, 0) < GRANDE) { copiarJa(l); return }
    setParaCopiar((x) => [...x, ...l.filter((f) => !x.some((y) => y.name === f.name && y.size === f.size))])
  }, [copiarJa])
  const naoCopiar = useCallback(() => setParaCopiar([]), [])
  const copiar = () => { copiarJa(paraCopiar); naoCopiar() }
  async function abrirJanela() {
    mexeu.current?.()
    try {
      const r = await escolher()
      if (r.soltos.length) enviar(r.soltos)
      else { setRecusados([]); doPc(r.doPc) }
    } catch (e) { toast.erro(e) }
  }
  const tirar = (v: Video) => { envios.current.get(v.chave)?.(); envios.current.delete(v.chave); setVideos((l) => l.filter((x) => x.chave !== v.chave)) }
  // som não entra na lista de vídeos: espera o projeto existir, ou vai direto para ele
  const [sons, setSons] = useState<SomSolto[]>(sonsNoComeco)
  const juntarSons = (l: SomSolto[]) => setSons((s) => [...s, ...l.filter((n) => !s.some((x) => mesmo(x.caminho, n.caminho)))])
  const celular = useCelular(aberta === 'celular', doPc, aoSom ?? juntarSons), { recebendo } = celular
  const ordenar = (l: Video[] | null) => { ordemNaMao.current = !!l; setNaMao(!!l); setCrus((x) => arrumar(l ?? x, !!l)) }
  const porLinks = (us: string[]) => setVideos((l) => [...l, ...us.filter((u) => !l.some((v) => v.url === u)).map((u): Video => ({ chave: `l:${u}`, tipo: 'link', nome: u.replace(/^https?:\/\/(www\.)?/i, ''), url: u, estado: 'pronto' }))])

  // soltar em qualquer lugar da tela; ao sair daqui, o envio pela metade para
  const vivo = useRef(true)
  useEffect(() => {
    vivo.current = true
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

  const prontos = videos.filter((v) => v.estado === 'pronto'), enviando = videos.filter((v) => v.estado === 'enviando')
  const pct = enviando.length ? Math.floor((enviando.reduce((t, v) => t + (v.progresso ?? 0), 0) / enviando.length) * 100) : 0
  return {
    videos, naMao, ordenar, recusados, limparRecusados: () => setRecusados([]), arrastando, abrindo, elemento, abrirJanela, enviar, paraCopiar, copiar, naoCopiar, doPc, tirar, porLinks, limpar: () => { setCrus([]); setSons([]) }, sons, tirarSom: (s: SomSolto) => setSons((l) => l.filter((x) => x !== s)), aberta, setAberta, celular, recebendo,
    prontos, arquivos: prontos.filter((v) => v.tipo === 'arquivo').map((v) => v.caminho!), links: prontos.filter((v) => v.tipo === 'link').map((v) => v.url!),
    /** algum vídeo ainda está chegando: o que dizer no botão enquanto isso */
    chegando: enviando.length ? `Copiando ${plural(enviando.length, 'vídeo', 'vídeos')}: ${pct}%` : recebendo ? `Recebendo do celular: ${recebendo.pct}%` : '',
  }
}

/** "Colar um link" e "Trazer do celular", com o que cada um abre embaixo. */
export function OutrosJeitos({ v }: { v: VideosEscolhidos }) {
  const confirmar = useConfirmar()
  const { aberta, setAberta } = v
  const abrir = async (x: 'link' | 'celular') => {
    if (aberta === 'celular' && v.recebendo && !(await confirmar(PERGUNTA_CELULAR(v.recebendo)))) return
    setAberta(aberta === x ? null : x)
  }
  return (
    <>
      <div className="flex flex-wrap gap-2">
        <Botao variante="fantasma" icone={Link2} aria-expanded={aberta === 'link'} className={cx('max-[999px]:h-11', aberta === 'link' && 'border-primario-borda text-texto')} onClick={() => void abrir('link')}>Colar um link</Botao>
        <Botao variante="fantasma" icone={Smartphone} aria-expanded={aberta === 'celular'} className={cx('max-[999px]:h-11', aberta === 'celular' && 'border-primario-borda text-texto')} onClick={() => void abrir('celular')}>Trazer do celular</Botao>
      </div>
      {aberta === 'link' && <PorLink adicionar={v.porLinks} />}
      {aberta === 'celular' && <Caixa><DoCelular c={v.celular} /></Caixa>}
    </>
  )
}
export const PERGUNTA_CELULAR = ({ n, comSom }: { n: number; comSom: boolean }) => ({ titulo: 'Parar de receber do celular?', texto: `${n === 1 ? `1 ${comSom ? 'arquivo' : 'vídeo'} ainda não chegou inteiro e fica` : `${n} ${comSom ? 'arquivos' : 'vídeos'} ainda não chegaram inteiros e ficam`} de fora. Os que já chegaram continuam aqui.`, confirmar: 'Parar', cancelar: 'Continuar recebendo' })

/** Projeto novo: ainda não há onde pôr o som. Ele fica guardado, e o editor pergunta assim que abrir. */
export function SonsEsperando({ v }: { v: VideosEscolhidos }) {
  if (!v.sons.length) return null
  const um = v.sons.length === 1
  return (
    <div role="status" data-sons-esperando className="mt-3 rounded-xl border border-linha2 bg-painel2/60 px-3.5 py-2.5">
      <ul className="space-y-0.5">{v.sons.map((s) => (
        <li key={s.caminho} className="flex min-h-9 items-center gap-2.5"><Music2 className="h-4 w-4 shrink-0 text-tl-musica" aria-hidden />
          <span className="min-w-0 flex-1 text-[13px] font-medium leading-[18px] text-texto [overflow-wrap:anywhere]">{s.nome}</span>
          <BotaoIcone icone={X} rotulo={`Tirar ${s.nome}`} onClick={() => v.tirarSom(s)} className="border border-linha/70 max-[999px]:!h-11 max-[999px]:!w-11" /></li>
      ))}</ul>
      <p className="mt-1 text-[13px] leading-5 text-texto2">{um ? 'É um som, e está guardado.' : 'São sons, e estão guardados.'} Quando o projeto abrir, você escolhe se {um ? 'ele entra' : 'eles entram'} como som ou como narração.{!v.videos.length && ' Para começar, escolha pelo menos um vídeo.'}</p>
    </div>
  )
}

export function AvisoRecusados({ v }: { v: VideosEscolhidos }) {
  const { recusados } = v
  if (!recusados.length) return null
  return (
    <Aviso tipo="alerta" className="mt-3" acao={<BotaoIcone icone={X} rotulo="Fechar aviso" onClick={() => v.limparRecusados()} />}>
      <span role="alert">{recusados.length === 1 ? <><b className="font-medium text-texto">{recusados[0]}</b> não é um vídeo e ficou de fora.</> : <><b className="font-medium text-texto">{recusados.length} arquivos</b> não são vídeos e ficaram de fora: {recusados.slice(0, 3).join(', ')}{recusados.length > 3 && '…'}</>}</span>
    </Aviso>
  )
}

// ------------------------------------------------------------------ lista com a ordem
export function ListaVideos({ videos, naMao, trocar, tirar }: { videos: Video[]; naMao: boolean; trocar: (l: Video[]) => void; tirar: (v: Video) => void }) {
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
  const dias = new Set(videos.filter((v) => v.gravado).map((v) => v.gravado!.slice(0, 10))), mesmoDia = dias.size < 2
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
                {/* tela estreita: o nome todo, em duas linhas se precisar (o que muda de um vídeo para o outro costuma estar no fim) */}
                <div className="truncate text-[14px] font-medium text-texto max-[699px]:whitespace-normal max-[699px]:text-[13px] max-[699px]:leading-[17px] max-[699px]:[overflow-wrap:anywhere]" title={v.caminho ?? v.url ?? v.nome}>{v.tipo === 'link' ? v.nome : <Nome nome={v.nome} />}</div>
                <Detalhe v={v} mesmoDia={mesmoDia} />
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
/** Em tela estreita o nome vai sem a extensão, e a linha quebra depois de "_": nunca ".m" numa linha e "p4" na outra. */
function Nome({ nome }: { nome: string }) {
  const [, antes, fim] = /^(.+?)(\.\w{2,4})?$/.exec(nome) ?? [nome, nome]
  return <>{antes.split(/(?<=_)/).map((x, k) => <Fragment key={k}>{k > 0 && <wbr />}{x}</Fragment>)}{fim && <span className="max-[699px]:hidden">{fim}</span>}</>
}
function Capa({ v }: { v: Video }) {
  const P = v.tipo === 'link' ? PLATAFORMA[detectarPlataforma(v.url!) ?? 'outro'] : null
  return (
    <span className="flex h-12 w-[52px] shrink-0 items-center justify-center overflow-hidden rounded-lg border border-linha bg-painel2 min-[700px]:w-[76px]">
      {P ? <P.icone className="h-5 w-5 text-texto2" aria-hidden /> : v.estado === 'enviando' ? <Loader2 className="h-5 w-5 text-texto3 motion-safe:animate-spin" aria-hidden /> : <Miniatura src={v.mini} className="h-full w-full" vertical />}
    </span>
  )
}
function Detalhe({ v, mesmoDia }: { v: Video; mesmoDia: boolean }) {
  const c = 'num mt-0.5 text-[12px] leading-4'
  if (v.estado === 'erro') return <p className={cx(c, 'text-erro')}>Não copiou: {v.erro}</p>
  if (v.estado === 'enviando') return <div className="mt-1.5 flex items-center gap-2"><Barra valor={v.progresso ?? 0} className="w-full max-w-[180px]" /><span className="num text-[12px] text-texto2">{Math.floor((v.progresso ?? 0) * 100)}%</span></div>
  if (v.tipo === 'link') return <p className={cx(c, 'truncate text-texto2')}>{PLATAFORMA[detectarPlataforma(v.url!) ?? 'outro'].nome} · o app baixa ao começar</p>
  const q = quando(v.gravado)
  return <p className={cx(c, 'truncate text-texto2 max-[699px]:whitespace-normal')}>{v.dur != null && mmss(v.dur)}{v.dur != null && q && ' · '}{q && <><span className="max-[699px]:hidden">gravado </span><span className={cx(mesmoDia && 'max-[699px]:hidden')}>{q.slice(0, -5)}</span>{q.slice(-5)}</>}{!!v.tamanho && <span className="max-[699px]:hidden">{(v.dur != null || q) && ' · '}{bytes(v.tamanho)}</span>}</p>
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
