// Achar um meme, um som ou uma música: serve ao "+ Colocar" e ao "Trocar por outro".
import { useEffect, useRef, useState } from 'react'
import { Download, Image as IconeImagem, Music2, Search, Smile } from 'lucide-react'
import { Link } from 'react-router-dom'
import { apiDestaq } from '../../../api/destaq'
import { apiMusica, mmssMusica } from '../../../api/musica'
import type { Faixa } from '../../../api/musica'
import type { BuscaAcervo, OpcaoAcervo } from '../../../api/tiposDestaq'
import { BotaoTocar, SeloRisco, alternarAudio, pararAudio, usePararAoSair, useTocando } from '../../../components/Musica'
import { Botao, ErroCarregar, Esqueleto } from '../../../components/ui'
import { cx } from '../../../lib/formato'
import { gravarGuardado, lerGuardado } from '../../../lib/guardado'
import { duracao } from '../nomes'

export type QualAcervo = 'meme' | 'som'
const ehDaqui = (qual: QualAcervo, x: OpcaoAcervo) => (qual === 'som' ? x.midia === 'som' : x.origem === 'meme' || x.midia !== 'som')
const urlDe = (x: OpcaoAcervo) => x.url ?? apiDestaq.urlAcervo(x.origem, x.ref)
const chave = (x: OpcaoAcervo) => `${x.origem}:${x.ref}`
export function lembrarUsado(x: OpcaoAcervo) {
  const antes = lerGuardado<OpcaoAcervo[]>('destaq-usados', [])
  gravarGuardado('destaq-usados', [x, ...antes.filter((y) => chave(y) !== chave(x))].slice(0, 12))
}

function Miniatura({ x, tocando }: { x: OpcaoAcervo; tocando: boolean }) {
  const [falhou, setFalhou] = useState(false)
  const classe = 'h-9 w-12 shrink-0 rounded-md border border-linha bg-painel3 object-contain'
  if (x.midia === 'video' && tocando) return <video src={urlDe(x)} autoPlay playsInline className={classe} />
  const img = x.miniatura ?? (x.midia === 'imagem' ? urlDe(x) : undefined)
  if (img && !falhou) return <img src={img} alt="" loading="lazy" onError={() => setFalhou(true)} className={classe} />
  return <span className={cx(classe, 'flex items-center justify-center text-texto3')}>{x.midia === 'imagem' ? <IconeImagem className="h-4 w-4" /> : <Smile className="h-4 w-4" />}</span>
}

function LinhaAcervo({ x, baixar, escolher, verbo, dedo }: { x: OpcaoAcervo; baixar?: boolean; escolher: () => void; verbo: string; dedo?: boolean }) {
  const somTocando = useTocando()
  const [video, setVideo] = useState(false)
  const url = urlDe(x)
  return (
    <li className="flex items-center gap-2 rounded-[10px] px-1.5 py-1 hover:bg-painel2">
      {!baixar && x.midia !== 'imagem' && (
        <BotaoTocar url={x.midia === 'som' ? url : null} rotulo={x.nome} className={dedo ? 'h-11 w-11' : undefined}
          onClick={x.midia === 'video' ? () => { if (somTocando) pararAudio(); setVideo(!video) } : undefined} />
      )}
      {x.midia !== 'som' && <Miniatura x={x} tocando={video} />}
      <span className="min-w-0 flex-1">
        <span className="block truncate text-[14px] text-texto" title={x.nome}>{x.nome}</span>
        <span className="num block text-[12px] leading-4 text-texto3">{x.midia === 'som' ? 'Som' : x.midia === 'video' ? 'Vídeo' : 'Imagem'}{x.dur && x.midia !== 'imagem' ? `, ${duracao(x.dur)}` : ''}</span>
      </span>
      <Botao tam="sm" icone={baixar ? Download : undefined} aria-label={baixar ? `Baixar e pôr ${x.nome}` : `${verbo} ${x.nome}`} onClick={() => { pararAudio(); if (!baixar) lembrarUsado(x); escolher() }}>{baixar ? 'Baixar e pôr' : verbo}</Botao>
    </li>
  )
}

const Grupo = ({ nome, children }: { nome: string; children: React.ReactNode }) => <><h4 className="px-1.5 pb-1 pt-2 text-[12px] font-medium tracking-normal text-texto3">{nome}</h4><ul>{children}</ul></>

export function ListaAcervo({ qual, escolher, verbo = 'Pôr', dedo }: { qual: QualAcervo; escolher: (x: OpcaoAcervo, baixar: boolean) => void; verbo?: string; dedo?: boolean }) {
  usePararAoSair()
  const [q, setQ] = useState('')
  const [r, setR] = useState<BuscaAcervo | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [vez, setVez] = useState(0)
  const [usados] = useState(() => lerGuardado<OpcaoAcervo[]>('destaq-usados', []).filter((x) => ehDaqui(qual, x)).slice(0, 4))
  const primeira = useRef(true)
  useEffect(() => {
    let vivo = true
    const t = setTimeout(() => {
      apiDestaq.acervo(q.trim(), qual === 'som' ? 'som' : '').then((x) => { if (vivo) { setR(x); setErro(null) } }).catch((e) => { if (vivo) setErro(e instanceof Error ? e.message : String(e)) })
    }, primeira.current ? 0 : 300)
    primeira.current = false
    return () => { vivo = false; clearTimeout(t) }
  }, [q, qual, vez])
  const daqui = (l?: OpcaoAcervo[]) => (l ?? []).filter((x) => ehDaqui(qual, x))
  const opcoes = daqui(r?.opcoes), fora = daqui(r?.para_baixar), reserva = (r?.reserva ?? []).filter((x) => qual === 'meme' && !opcoes.some((y) => chave(y) === chave(x)))
  const buscando = !!q.trim()
  const linha = (x: OpcaoAcervo, baixar = false) => <LinhaAcervo key={chave(x)} x={x} baixar={baixar} dedo={dedo} verbo={verbo} escolher={() => escolher(x, baixar)} />
  return (
    <>
      <div className="relative shrink-0 px-3 pb-2">
        <Search className="pointer-events-none absolute left-[22px] top-2.5 h-4 w-4 text-texto3" aria-hidden />
        <input data-foco value={q} onChange={(e) => setQ(e.target.value)} placeholder={qual === 'som' ? 'Buscar som: moeda, sino, vento' : 'Buscar meme: risada, susto, raiva'} aria-label={qual === 'som' ? 'Buscar som' : 'Buscar meme'} className="campo h-9 py-0 pl-9" />
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto px-1.5 pb-2" aria-busy={!r && !erro}>
        {erro ? <ErroCarregar compacto titulo="Não consegui abrir a lista" erro={erro} tentar={() => setVez(vez + 1)} className="m-1.5" />
          : !r ? <div className="space-y-2 p-1.5"><Esqueleto className="h-10 w-full" /><Esqueleto className="h-10 w-full" /><Esqueleto className="h-10 w-full" /></div> : (
            <>
              <span className="sr-only" role="status">{opcoes.length + fora.length ? `${opcoes.length + fora.length} na lista` : 'Nada encontrado'}</span>
              {!buscando && usados.length > 0 && <Grupo nome="Usados há pouco">{usados.map((x) => linha(x))}</Grupo>}
              {opcoes.length > 0 && (buscando || !usados.length ? <ul>{opcoes.map((x) => linha(x))}</ul> : <Grupo nome="Neste PC">{opcoes.filter((x) => !usados.some((y) => chave(y) === chave(x))).map((x) => linha(x))}</Grupo>)}
              {opcoes.length + fora.length === 0 && <p className="px-1.5 py-3 text-[13px] leading-5 text-texto2">Não achei “{q.trim()}”. Tente outra palavra{reserva.length ? ' ou use uma destas figuras' : ''}. Para trazer os seus, abra <Link to="/memes" className="text-primario-claro underline underline-offset-2">Memes</Link>.</p>}
              {opcoes.length + fora.length === 0 && reserva.length > 0 && <Grupo nome="Figuras">{reserva.map((x) => linha(x))}</Grupo>}
              {fora.length > 0 && <Grupo nome="Ainda não estão neste PC">{fora.map((x) => linha(x, true))}</Grupo>}
            </>
          )}
      </div>
    </>
  )
}

export function ListaMusicas({ canal, escolher, verbo = 'Pôr', dedo }: { canal: string; escolher: (f: Faixa) => void; verbo?: string; dedo?: boolean }) {
  usePararAoSair()
  const [l, setL] = useState<Faixa[] | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [vez, setVez] = useState(0)
  useEffect(() => {
    let vivo = true
    apiMusica.biblioteca(canal || undefined).then((b) => { if (vivo) { setL(b.faixas.filter((f) => f.estado === 'pronto' || f.estado === 'analisando')); setErro(null) } }).catch((e) => { if (vivo) setErro(e instanceof Error ? e.message : String(e)) })
    return () => { vivo = false }
  }, [canal, vez])
  if (erro) return <ErroCarregar compacto titulo="Não consegui abrir as músicas" erro={erro} tentar={() => setVez(vez + 1)} className="m-3" />
  if (!l) return <div className="space-y-2 p-3"><Esqueleto className="h-10 w-full" /><Esqueleto className="h-10 w-full" /></div>
  if (!l.length) {
    return (
      <div className="flex flex-col items-center gap-2 px-6 pb-6 pt-3 text-center">
        <Music2 className="h-6 w-6 text-texto2" aria-hidden />
        <p className="text-[14px] font-medium text-texto">Você ainda não tem música aqui</p>
        <p className="text-[13px] leading-5 text-texto2">Baixe uma na tela Música e ela aparece nesta lista.</p>
        <Link to="/musica" data-foco className="text-[14px] font-medium text-primario-claro underline underline-offset-2">Abrir a tela Música</Link>
      </div>
    )
  }
  return (
    <div className="min-h-0 flex-1 overflow-y-auto px-1.5 pb-2">
      <ul>
        {l.map((f) => (
          <li key={f.id} className="flex items-center gap-2 rounded-[10px] px-1.5 py-1 hover:bg-painel2">
            <BotaoTocar url={f.arquivo_url} rotulo={f.titulo} className={dedo ? 'h-11 w-11' : undefined} onClick={f.arquivo_url ? () => alternarAudio(f.arquivo_url!) : undefined} />
            <span className="min-w-0 flex-1">
              <span className="block truncate text-[14px] text-texto" title={f.titulo}>{f.titulo}</span>
              <span className="num flex items-center gap-2 text-[12px] leading-4 text-texto3">{mmssMusica(f.duracao)}{f.risco && <SeloRisco curto />}</span>
            </span>
            <Botao tam="sm" aria-label={`${verbo} ${f.titulo}`} onClick={() => { pararAudio(); escolher(f) }}>{verbo}</Botao>
          </li>
        ))}
      </ul>
      <p className="px-1.5 pt-2 text-[12px] text-texto3">Quer outra? <Link to="/musica" className="text-primario-claro underline underline-offset-2">Abrir a tela Música</Link></p>
    </div>
  )
}
