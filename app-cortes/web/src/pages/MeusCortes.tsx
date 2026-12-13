import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { CheckCircle2, Clock, Copy, Download, ExternalLink, Film, Play, Search, Send } from 'lucide-react'
import { api } from '../api/client'
import type { CorteBiblioteca } from '../api/types'
import { useTrilha } from '../components/Layout'
import { Miniatura, Video } from '../components/Midia'
import { useToast } from '../components/Toast'
import { BotaoCopiar, Esqueleto, Modal, Pagina, Segmentado, Selecao, Selo, Vazio } from '../components/ui'
import { copiar, cx, mmss, relativo } from '../lib/formato'
import { useDados } from '../lib/hooks'

function Cartao({ c, tocar }: { c: CorteBiblioteca; tocar: () => void }) {
  const toast = useToast()
  const horizontal = c.formato === 'horizontal'
  const acao = 'flex h-9 w-9 items-center justify-center rounded-full bg-black/60 text-white backdrop-blur hover:bg-violeta'
  return (
    <div className="group">
      <div className="relative aspect-[9/16] overflow-hidden rounded-xl border border-linha bg-painel2">
        {horizontal && <Miniatura src={c.miniatura_url} className="absolute inset-0 h-full w-full scale-125 blur-xl opacity-60" />}
        <Miniatura src={c.miniatura_url} vertical className={cx('absolute inset-0 h-full w-full', horizontal && '!object-contain')} />
        <div className="pointer-events-none absolute inset-x-0 top-0 flex justify-between p-2">
          {c.postado ? <Selo cor="verde" icone={CheckCircle2} className="bg-[#0d1f18]">Postado</Selo>
            : c.horario ? <Selo cor="violeta" icone={Clock} className="bg-[#1a1530]">Agendado {c.horario}</Selo> : <span />}
        </div>
        <span className="num pointer-events-none absolute bottom-2 right-2 rounded bg-black/75 px-1.5 text-[11px] font-medium leading-[18px] text-white">{mmss(c.duracao)}</span>
        {horizontal && <span className="pointer-events-none absolute bottom-2 left-2 rounded bg-black/75 px-1.5 text-[11px] leading-[18px] text-white">16:9</span>}
        {/* ações ao passar o mouse */}
        <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-black/55 opacity-0 transition-opacity focus-within:opacity-100 group-hover:opacity-100">
          <button onClick={tocar} aria-label={`Assistir ${c.titulo}`} className="flex h-12 w-12 items-center justify-center rounded-full bg-white text-black hover:bg-violeta-claro"><Play className="ml-0.5 h-5 w-5" fill="currentColor" /></button>
          <div className="flex gap-2">
            <button className={acao} title="Copiar legenda" aria-label="Copiar legenda"
              onClick={async () => (await copiar(c.legenda_completa)) ? toast.ok('Legenda copiada.') : toast.erro('Não consegui copiar.')}><Copy className="h-4 w-4" /></button>
            <Link className={acao} title="Publicar" aria-label="Publicar" to={`/publicar?lote=${encodeURIComponent(c.lote)}&item=${encodeURIComponent(c.item_id)}`}><Send className="h-4 w-4" /></Link>
            {c.url ? <a className={acao} title="Baixar" aria-label="Baixar" href={c.url} download><Download className="h-4 w-4" /></a> : null}
            <Link className={acao} title="Abrir o lote" aria-label="Abrir o lote" to={`/lotes/${encodeURIComponent(c.lote)}`}><ExternalLink className="h-4 w-4" /></Link>
          </div>
        </div>
      </div>
      <div className="mt-2 px-0.5">
        <div className="line-clamp-2 text-[13px] font-medium leading-[18px]" title={c.titulo}>{c.titulo}</div>
        <div className="mt-1 truncate text-[12px] text-texto3">{relativo(c.criado)}{c.lote_nome ? ` · ${c.lote_nome}` : ''}</div>
      </div>
    </div>
  )
}

export default function MeusCortes() {
  useTrilha([{ rotulo: 'Acervo' }, { rotulo: 'Meus cortes' }])
  const nav = useNavigate()
  const [texto, setTexto] = useState('')
  const [busca, setBusca] = useState('')
  const [filtro, setFiltro] = useState<'todos' | 'cortes' | 'edicao'>('todos')
  const [ordem, setOrdem] = useState<'recentes' | 'nota'>('recentes')
  const [tocando, setTocando] = useState<CorteBiblioteca | null>(null)
  useEffect(() => {
    const t = setTimeout(() => setBusca(texto.trim()), 300)
    return () => clearTimeout(t)
  }, [texto])
  const { dados, carregando, erro } = useDados(() => api.cortes({ busca, filtro, ordem }), [busca, filtro, ordem])
  const postados = dados?.filter((c) => c.postado).length ?? 0

  return (
    <Pagina larga titulo="Meus cortes"
      descricao={dados ? `${dados.length} ${dados.length === 1 ? 'vídeo' : 'vídeos'} · ${postados} já postados` : 'Todos os vídeos prontos, de todos os lotes.'}>
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <div className="relative w-[320px]">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-texto3" />
          <input className="campo pl-9" placeholder="Buscar por título ou hashtag" value={texto} onChange={(e) => setTexto(e.target.value)} aria-label="Buscar" />
        </div>
        <Segmentado valor={filtro} mudar={setFiltro} opcoes={[{ valor: 'todos', rotulo: 'Todos' }, { valor: 'cortes', rotulo: 'Cortes' }, { valor: 'edicao', rotulo: 'Edição' }]} />
        <Selecao value={ordem} onChange={(e) => setOrdem(e.target.value as 'recentes' | 'nota')} className="ml-auto w-[190px]" aria-label="Ordenar">
          <option value="recentes">Mais recentes</option>
          <option value="nota">Melhor qualidade</option>
        </Selecao>
      </div>

      {carregando && !dados && (
        <div className="grid grid-cols-5 gap-4 xl:grid-cols-6">{Array.from({ length: 6 }, (_, i) => <Esqueleto key={i} className="aspect-[9/16] rounded-xl" />)}</div>
      )}
      {erro && !dados && <Vazio icone={Film} titulo="Não consegui carregar os cortes" texto={erro} />}
      {dados && dados.length === 0 && (busca || filtro !== 'todos'
        ? <Vazio icone={Search} titulo="Nada encontrado" texto="Tente outra palavra ou mude o filtro." />
        : <Vazio icone={Film} titulo="Nenhum vídeo pronto ainda" texto="Quando você renderizar um lote, os vídeos aparecem aqui para copiar a legenda, baixar e marcar como postado."
            acao={<button onClick={() => nav('/lotes')} className="text-[14px] text-violeta-claro hover:underline">Ver lotes esperando revisão</button>} />)}
      {dados && dados.length > 0 && (
        <div className="grid grid-cols-5 gap-x-4 gap-y-6 xl:grid-cols-6 2xl:grid-cols-7">
          {dados.map((c) => <Cartao key={`${c.lote}/${c.item_id}`} c={c} tocar={() => setTocando(c)} />)}
        </div>
      )}

      <Modal aberto={!!tocando} fechar={() => setTocando(null)} titulo={tocando?.titulo} largura={tocando?.formato === 'horizontal' ? 'max-w-4xl' : 'max-w-[440px]'}>
        {tocando && (
          <div>
            <div className="overflow-hidden rounded-xl bg-black">
              <Video src={tocando.url} poster={tocando.miniatura_url} controls autoPlay
                className={tocando.formato === 'horizontal' ? 'aspect-video w-full' : 'aspect-[9/16] w-full'} textoSem="Vídeo pronto" />
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              <BotaoCopiar texto={tocando.titulo} rotulo="Título" />
              <BotaoCopiar texto={tocando.legenda_completa} rotulo="Legenda completa" variante="suave" />
              <Link to={`/lotes/${encodeURIComponent(tocando.lote)}`} className="ml-auto self-center text-[13px] text-violeta-claro hover:underline">Abrir o lote</Link>
            </div>
          </div>
        )}
      </Modal>
    </Pagina>
  )
}
