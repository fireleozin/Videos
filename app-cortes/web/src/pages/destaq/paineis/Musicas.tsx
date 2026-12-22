// Escolher uma música: as que já estão neste PC e a busca no YouTube, sem sair do editor. Serve ao "+ Colocar" e ao "Trocar a
// música". O aviso de risco é o mesmo da tela Música, uma vez por canal.
import { useEffect, useRef, useState } from 'react'
import { Check, Download, RotateCcw, Search, ShieldCheck } from 'lucide-react'
import { Link } from 'react-router-dom'
import { apiMusica, esquecerBiblioteca, mmssMusica } from '../../../api/musica'
import type { BibliotecaMusica, Faixa, ResultadoBusca } from '../../../api/musica'
import type { Op } from '../../../api/tiposDestaq'
import { AvisoRiscoMusica, BotaoTocar, SeloRisco, alternarAudio, pararAudio, usePararAoSair } from '../../../components/Musica'
import { useToast } from '../../../components/Toast'
import { Aviso, Barra, Botao, ErroCarregar, Esqueleto } from '../../../components/ui'
import { useCanais } from '../../../lib/contexto'
import { cx } from '../../../lib/formato'
import { useEditor } from '../editor'
import { chegando, useChegando } from './chegando'
import type { Chegando, MusicaEscolhida } from './chegando'
import { entrarNoVideo } from './MusicasChegando'

const semAcento = (t: string) => t.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
const semInternet = (m: string) => (typeof navigator !== 'undefined' && navigator.onLine === false) || /internet/i.test(m)
const Titulo = ({ children }: { children: React.ReactNode }) => <h4 className="px-1.5 pb-1 pt-2 text-[12px] font-medium tracking-normal text-texto3">{children}</h4>

/** `op`: a mudança que põe (ou troca) a música, no ponto em que o vídeo está agora; null = não há onde pôr (quem chama já disse por quê). */
export function ListaMusicas({ canal, op, escolher, verbo = 'Pôr', dedo }:
  { canal: string; op: (f: { id: string; titulo: string }) => Op | null; escolher: (op: Op) => void; verbo?: string; dedo?: boolean }) {
  usePararAoSair()
  useEffect(() => chegando.abriu(), [])
  const ed = useEditor(), toast = useToast(), canais = useCanais()
  const [b, setB] = useState<BibliotecaMusica | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [vez, setVez] = useState(0)
  const [soLivres, setSoLivres] = useState(false)
  const [q, setQ] = useState('')
  const [achadas, setAchadas] = useState<{ q: string; l: ResultadoBusca[] } | null>(null)
  const [erroBusca, setErroBusca] = useState('')
  const [buscando, setBuscando] = useState(false)
  const [aceitando, setAceitando] = useState(false)
  const [pedindo, setPedindo] = useState<string | null>(null)
  const vindo = useChegando(ed.id), prontas = vindo.filter((x) => x.estado !== 'baixando').length
  useEffect(() => {
    let vivo = true
    apiMusica.biblioteca(canal || undefined).then((x) => { if (vivo) { setB(x); setErro(null) } }).catch((e) => { if (vivo) setErro(e instanceof Error ? e.message : String(e)) })
    return () => { vivo = false }
  }, [canal, vez, prontas])

  const vezBusca = useRef(0)
  async function buscar() {
    const t = q.trim()
    if (t.length < 2 || buscando) return
    const n = ++vezBusca.current
    pararAudio()
    setBuscando(true); setErroBusca(''); setSoLivres(false)
    try { const r = (await apiMusica.buscar(t)).resultados; if (n === vezBusca.current) setAchadas({ q: t, l: r }) } catch (e) { if (n === vezBusca.current) { setErroBusca(e instanceof Error ? e.message : String(e)); setAchadas(null) } } finally { if (n === vezBusca.current) setBuscando(false) }
  }
  async function aceitar() {
    setAceitando(true)
    try { await apiMusica.aceitarAviso(canal || b?.canal || ''); setB((x) => x && { ...x, aviso_aceito: true }) } catch (e) { toast.erro(e) } finally { setAceitando(false) }
  }
  async function baixar(m: MusicaEscolhida, ja?: Op) {
    // o ponto é o de agora: quando a música chegar, o vídeo pode estar em outro lugar
    const o = ja ?? op({ id: `yt_${m.video_id}`, titulo: m.titulo })
    if (!o || pedindo) return
    setPedindo(m.video_id)
    try {
      const { id } = await apiMusica.baixar(m, canal || b?.canal || '')
      esquecerBiblioteca()
      chegando.por({ id, projeto: ed.id, canal, musica: m, op: { ...o, faixa: id } })
    } catch (e) { toast.erro(e) } finally { setPedindo(null) }
  }
  const usar = (f: { id: string; titulo: string }) => { pararAudio(); const o = op(f); if (o) escolher(o) }

  if (erro && !b) return <ErroCarregar compacto titulo="Não consegui abrir as músicas" erro={erro} tentar={() => setVez(vez + 1)} className="m-3" />
  if (!b) return <div className="space-y-2 p-3"><Esqueleto className="h-9 w-full" /><Esqueleto className="h-10 w-full" /><Esqueleto className="h-10 w-full" /></div>
  const daqui = b.faixas.filter((f) => f.estado === 'pronto' || f.estado === 'analisando')
  // com as duas coisas na lista, dá para ver só as que não têm risco sem sair do projeto
  const temLivre = daqui.some((f) => !f.risco) && daqui.some((f) => f.risco), livres = soLivres && temLivre
  const t = semAcento(q.trim()), filtradas = (t ? daqui.filter((f) => semAcento(`${f.titulo} ${f.autor}`).includes(t)) : daqui).filter((f) => !livres || !f.risco)
  const offline = !!erroBusca && semInternet(erroBusca)
  // sem internet: mostra o que há, mesmo que o nome não bata
  const lista = offline && !filtradas.length ? daqui.filter((f) => !livres || !f.risco) : filtradas
  const alto = dedo ? '!h-11' : undefined
  return (
    <>
      <form className="flex shrink-0 gap-1.5 px-3 pb-2" onSubmit={(e) => { e.preventDefault(); void buscar() }}>
        <div className="relative min-w-0 flex-1">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-texto3" aria-hidden />
          <input data-foco value={q} maxLength={100} autoComplete="off" onChange={(e) => { setQ(e.target.value); setErroBusca('') }} placeholder="Música ou artista" aria-label="Nome da música ou do artista" className={cx('campo h-9 py-0 pl-8 pr-2', alto)} />
        </div>
        <Botao type="submit" className={alto} carregando={buscando} disabled={q.trim().length < 2} title="Procura no YouTube e baixa só o som">Buscar</Botao>
      </form>
      <div className="min-h-0 flex-1 overflow-y-auto px-1.5 pb-2" aria-busy={buscando}>
        {vindo.length > 0 && <ul aria-label="Músicas baixando" className="mx-1.5 mb-1 space-y-1">{vindo.map((x) => <LinhaVindo key={x.id} x={x} dedo={dedo} deNovo={() => void baixar(x.musica, x.op)} />)}</ul>}
        {offline && <Aviso tipo="alerta" className="mx-1.5 mb-1" acao={<Botao tam="sm" icone={RotateCcw} className={alto} onClick={() => void buscar()}>Tentar de novo</Botao>}><span role="alert">Sem internet. Aqui estão os que já estão neste PC.</span></Aviso>}
        {erroBusca && !offline && <Aviso tipo="erro" className="mx-1.5 mb-1" titulo="A busca não deu certo"><span role="alert">{erroBusca}</span></Aviso>}
        {temLivre && (
          <div className="flex items-center justify-between gap-2 pb-0.5 pr-1.5">
            <Titulo>Neste PC</Titulo>
            <Botao tam="sm" variante="fantasma" aria-pressed={livres} icone={livres ? Check : ShieldCheck} className={cx(alto, livres && '!border-primario-borda !bg-primario-fundo !text-texto')} onClick={() => setSoLivres(!livres)}>Só sem risco</Botao>
          </div>
        )}
        {lista.length > 0 && <>
          {!temLivre && (!!achadas || !!t || vindo.length > 0) && <Titulo>Neste PC</Titulo>}
          <ul aria-label="Músicas neste PC">{lista.map((f) => <LinhaMusica key={f.id} f={f} verbo={verbo} dedo={dedo} usar={() => usar(f)} />)}</ul>
        </>}
        {!daqui.length && !achadas && !buscando && !vindo.length && !erroBusca && <p className="px-1.5 py-2 text-[13px] leading-5 text-texto2">Você ainda não tem música aqui. Escreva o nome de uma e clique em Buscar.</p>}
        {!!t && !lista.length && (!achadas || livres) && !buscando && !erroBusca && daqui.length > 0 && <p className="px-1.5 py-2 text-[13px] leading-5 text-texto2">Nenhuma das suas tem esse nome. Clique em Buscar para procurar no YouTube.</p>}
        {buscando && !achadas && <div className="space-y-2 p-1.5" role="status" aria-label="Buscando no YouTube"><Esqueleto className="h-10 w-full" /><Esqueleto className="h-10 w-full" /></div>}
        {achadas && !livres && !b.aviso_aceito && (
          <div className={cx('px-1.5 pt-2 [&_.bg-primario]:!h-auto [&_.bg-primario]:!whitespace-normal [&_.bg-primario]:!py-1.5', dedo ? '[&_.bg-primario]:!min-h-11' : '[&_.bg-primario]:!min-h-9')} data-risco>
            <AvisoRiscoMusica nomeCanal={canais.nomeDe(canal || b.canal) || canal || b.canal} aoAceitar={() => void aceitar()} aceitando={aceitando}
              semRisco={temLivre ? <Botao icone={ShieldCheck} className={alto} onClick={() => { setQ(''); setSoLivres(true) }}>Ver só as sem risco</Botao> : <span className="text-[12px] text-texto3">Prefere sem risco? Veja “Onde baixar músicas livres”, no fim desta lista.</span>} />
          </div>
        )}
        {achadas && !livres && <>
          <Titulo>No YouTube</Titulo>
          {!achadas.l.length && <p className="px-1.5 py-1 text-[13px] leading-5 text-texto2">Nada encontrado para “{achadas.q}”. Tente outro nome.</p>}
          <ul aria-label="Músicas no YouTube">{achadas.l.map((r) => (
            <LinhaAchada key={r.video_id} r={r} dedo={dedo} verbo={verbo} pode={b.aviso_aceito} vindo={vindo.some((x) => x.id === `yt_${r.video_id}` && x.estado === 'baixando')} pedindo={pedindo === r.video_id}
              daqui={daqui.find((f) => f.id === `yt_${r.video_id}`)} usar={usar} baixar={() => void baixar(r)} />
          ))}</ul>
        </>}
        <Link to="/musica?aba=livres" className={cx('mt-1 flex items-center gap-2 rounded-[10px] px-1.5 py-1 text-[13px] leading-[18px] text-texto2 hover:bg-painel2', dedo ? 'min-h-11' : 'min-h-9')}>
          <ShieldCheck className="h-4 w-4 shrink-0 text-sucesso" aria-hidden /><span className="min-w-0 flex-1"><span className="text-texto underline underline-offset-2">Onde baixar músicas livres</span>. Abre a tela Música; o projeto fica salvo.</span>
        </Link>
      </div>
    </>
  )
}

function LinhaVindo({ x, dedo, deNovo }: { x: Chegando; dedo?: boolean; deNovo: () => void }) {
  const ed = useEditor()
  const erroDela = x.estado === 'erro'
  return (
    <li data-vindo={x.estado} className="flex items-center gap-2 rounded-[10px] border border-linha bg-painel2/60 px-2 py-1.5">
      <span className="min-w-0 flex-1">
        <span className="block truncate text-[13px] leading-[18px] text-texto" title={x.musica.titulo}>{x.musica.titulo}</span>
        {erroDela ? <span className="block text-[12px] leading-4 text-erro">Não baixou. {x.erro}</span>
          : x.estado === 'pronta' ? <span className="block text-[12px] leading-4 text-texto2">Chegou.</span>
            : <span className="mt-1 flex items-center gap-2"><Barra valor={x.progresso} className="flex-1" /><span className="num text-[12px] leading-4 text-texto2">{Math.floor(x.progresso * 100)}%</span></span>}
      </span>
      {erroDela && <Botao tam="sm" icone={RotateCcw} className={dedo ? '!h-11' : undefined} onClick={deNovo}>Tentar de novo</Botao>}
      {x.estado === 'pronta' && <Botao tam="sm" className={dedo ? '!h-11' : undefined} onClick={() => entrarNoVideo(ed, x)}>Pôr no vídeo</Botao>}
    </li>
  )
}

function LinhaMusica({ f, verbo, dedo, usar }: { f: Faixa; verbo: string; dedo?: boolean; usar: () => void }) {
  return (
    <li className="flex items-center gap-2 rounded-[10px] px-1.5 py-1 hover:bg-painel2">
      <BotaoTocar url={f.arquivo_url} rotulo={f.titulo} className={dedo ? 'h-11 w-11' : undefined} onClick={f.arquivo_url ? () => alternarAudio(f.arquivo_url!) : undefined} />
      <span className="min-w-0 flex-1">
        <span className="block truncate text-[14px] text-texto" title={f.titulo}>{f.titulo}</span>
        <span className="num flex items-center gap-2 text-[12px] leading-4 text-texto3">{mmssMusica(f.duracao)}{f.risco && <SeloRisco curto />}</span>
      </span>
      <Botao tam="sm" className={dedo ? '!h-11' : undefined} aria-label={`${verbo} ${f.titulo}`} onClick={usar}>{verbo}</Botao>
    </li>
  )
}

function LinhaAchada({ r, daqui, pode, vindo, pedindo, verbo, dedo, usar, baixar }:
  { r: ResultadoBusca; /** já foi baixada */ daqui?: Faixa; pode: boolean; vindo: boolean; pedindo: boolean; verbo: string; dedo?: boolean; usar: (f: Faixa) => void; baixar: () => void }) {
  const toast = useToast()
  const [url, setUrl] = useState<string | null>(null)
  const [abrindo, setAbrindo] = useState(false)
  async function ouvir() {
    if (url) { alternarAudio(url, 20); return }
    setAbrindo(true)
    try { const p = await apiMusica.previa(r); setUrl(p.url); alternarAudio(p.url, p.segundos) } catch (e) { toast.erro(e) } finally { setAbrindo(false) }
  }
  const nao = r.longa ? 'Passa de 20 min. Procure uma música só, não uma coletânea.' : r.ao_vivo ? 'É ao vivo: não dá para baixar.' : ''
  const alto = dedo ? '!h-11' : undefined
  return (
    <li className="flex items-center gap-2 rounded-[10px] px-1.5 py-1 hover:bg-painel2">
      <BotaoTocar url={url} rotulo={`20 segundos de ${r.titulo}`} carregando={abrindo} onClick={() => void ouvir()} className={dedo ? 'h-11 w-11' : undefined} />
      <span className="min-w-0 flex-1">
        <span className="line-clamp-2 text-[13px] leading-[18px] text-texto [overflow-wrap:anywhere]" title={r.titulo}>{r.titulo}</span>
        <span className={cx('num block text-[12px] leading-4 text-texto3', !nao && 'truncate')}>{abrindo ? 'preparando 20 segundos…' : nao || [r.autor, mmssMusica(r.duracao)].filter(Boolean).join(' · ')}</span>
      </span>
      {daqui ? <Botao tam="sm" className={alto} aria-label={`${verbo} ${r.titulo}`} onClick={() => usar(daqui)}>{verbo}</Botao>
        : vindo ? <span className="shrink-0 pr-1 text-[12px] text-texto2">Baixando</span>
          : <Botao tam="sm" icone={Download} className={alto} disabled={!pode || !!nao} carregando={pedindo} aria-label={`Baixar e ${verbo.toLowerCase()} ${r.titulo}`} title={!pode ? 'Leia o aviso acima e clique em “Entendi”' : 'Baixa só o som'} onClick={() => { pararAudio(); baixar() }}>{verbo}</Botao>}
    </li>
  )
}
