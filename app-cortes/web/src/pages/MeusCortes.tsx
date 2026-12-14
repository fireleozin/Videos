import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { CheckCircle2, Clock, Copy, ExternalLink, Film, FolderOpen, History, Play, Search, Send, X } from 'lucide-react'
import { caminhoNoLote } from '../components/AbrirPasta'
import { api } from '../api/client'
import type { CorteBiblioteca } from '../api/types'
import { useTrilha } from '../components/Layout'
import { Miniatura, Video } from '../components/Midia'
import { useToast } from '../components/Toast'
import { Botao, BotaoCopiar, ErroCarregar, Esqueleto, Modal, Pagina, Segmentado, Selecao, Selo, Vazio } from '../components/ui'
import { copiar, cx, diaDeEpoch, mmss, relativo, rotuloDia, situacaoHorario, textoHorario } from '../lib/formato'
import { useApp } from '../lib/contexto'
import { infoRede, redesDe } from '../components/Postagem'
import { useDados } from '../lib/hooks'

function Cartao({ c, tocar }: { c: CorteBiblioteca; tocar: () => void }) {
  const toast = useToast()
  const { config } = useApp()
  const horizontal = c.formato === 'horizontal'
  const acao = 'flex h-8 w-8 items-center justify-center rounded-lg bg-black/60 text-white backdrop-blur transition-[background-color,transform] duration-150 hover:bg-primario hover:text-primario-texto active:scale-[.97]'
  const redes = redesDe(c.postado_em, c.modo, config)
  const em = c.postado_em ?? Object.fromEntries(redes.map((r) => [r, c.postado]))
  const feitas = redes.filter((r) => em[r]).length
  const diaC = c.dia ?? diaDeEpoch(c.criado)
  const dia = rotuloDia(diaC)
  return (
    <div className="group">
      <div className="relative aspect-[9/16] overflow-hidden rounded-xl border border-linha bg-painel2">
        {horizontal && <Miniatura src={c.miniatura_url} className="absolute inset-0 h-full w-full scale-125 blur-xl opacity-60" />}
        <Miniatura src={c.miniatura_url} vertical className={cx('absolute inset-0 h-full w-full', horizontal && '!object-contain')} />
        <div className="pointer-events-none absolute inset-x-0 top-0 flex justify-between p-2">
          {c.postado || (redes.length > 0 && feitas === redes.length) ? <Selo cor="verde" icone={CheckCircle2} className="bg-fundo/90">Postado</Selo>
            : feitas > 0 ? <Selo icone={Send} className="bg-fundo/90" titulo={`Postado em ${redes.filter((r) => em[r]).map((r) => infoRede(r).curto).join(', ')}`}>Postado em {feitas} de {redes.length}</Selo>
            : c.descartado ? <Selo className="bg-fundo/90">Não vai ser postado</Selo>
            : c.horario ? (situacaoHorario(diaC, c.horario) === 'futuro'
              ? <Selo icone={Clock} className="max-w-[calc(100%-16px)] truncate bg-fundo/90" titulo={`Postar às ${c.horario}${dia ? `, ${dia}` : ''} (horário sugerido; nada é agendado automaticamente)`}>{c.horario}{dia ? ` · ${dia}` : ''}</Selo>
              : <Selo icone={History} className="max-w-[calc(100%-16px)] truncate bg-fundo/90" titulo={textoHorario(diaC, c.horario)}>{situacaoHorario(diaC, c.horario) === 'passou' ? `Passou das ${c.horario}` : `Era para ${dia}`}</Selo>)
            : <span />}
        </div>
        <span className="num pointer-events-none absolute bottom-2 right-2 rounded bg-black/75 px-1.5 text-[12px] font-medium leading-[18px] text-white transition-opacity group-hover:opacity-0">{mmss(c.duracao)}</span>
        {horizontal && <span className="pointer-events-none absolute bottom-2 left-2 rounded bg-black/75 px-1.5 text-[12px] leading-[18px] text-white">16:9</span>}
        {/* ações ao passar o mouse */}
        <div className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/20 to-transparent opacity-0 transition-opacity focus-within:opacity-100 group-hover:opacity-100">
          <button onClick={tocar} aria-label={`Assistir ${c.titulo}`} title="Assistir"
            className="absolute left-1/2 top-1/2 flex h-11 w-11 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-white/95 text-black transition-transform hover:scale-105 active:scale-[.97]"><Play className="ml-0.5 h-5 w-5" fill="currentColor" /></button>
          <div className="absolute inset-x-0 bottom-2 flex justify-center gap-1.5">
            <button className={acao} title="Copiar legenda" aria-label="Copiar legenda"
              onClick={async () => (await copiar(c.legenda_completa)) ? toast.ok('Legenda copiada.') : toast.erro('Não consegui copiar.')}><Copy className="h-4 w-4" /></button>
            {c.url ? <button className={acao} title="Mostrar no Explorador (o vídeo já vem selecionado)" aria-label="Mostrar no Explorador"
              onClick={async () => { try { await api.abrirPasta('arquivo', c.lote, caminhoNoLote(c.url)); toast.info('O Explorador abriu com o vídeo selecionado.') } catch (e) { toast.erro(e) } }}><FolderOpen className="h-4 w-4" /></button> : null}
            <Link className={acao} title="Abrir o lote" aria-label="Abrir o lote" to={`/lotes/${encodeURIComponent(c.lote)}`}><ExternalLink className="h-4 w-4" /></Link>
          </div>
        </div>
      </div>
      <div className="mt-2 px-0.5">
        <div className="line-clamp-2 text-[13px] font-medium leading-[18px]" title={c.titulo}>{c.titulo}</div>
        <div className="mt-1 truncate text-[12px] text-texto3">{relativo(c.criado)}{c.lote_nome ? ` · ${c.lote_nome}` : ''}</div>
        <Link to={`/publicar?lote=${encodeURIComponent(c.lote)}&item=${encodeURIComponent(c.item_id)}`}
          className="mt-2 inline-flex h-8 items-center gap-1.5 rounded-[10px] border border-linha bg-painel2 px-2.5 text-[13px] font-medium text-texto transition-colors hover:border-linha2 hover:bg-painel3">
          <Send className="h-3.5 w-3.5" />Publicar
        </Link>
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
  const limparBusca = () => { setTexto(''); setBusca('') }
  const { atividade } = useApp()
  const { dados, carregando, erro, recarregar } = useDados(() => api.cortes({ busca, filtro, ordem }), [busca, filtro, ordem])
  const postados = dados?.filter((c) => c.postado).length ?? 0

  return (
    <Pagina larga titulo="Meus cortes"
      descricao={dados ? (busca ? `${dados.length} de ${atividade?.n_cortes ?? dados.length} para “${busca}”` : `${dados.length} ${dados.length === 1 ? 'vídeo' : 'vídeos'} · ${postados} já postados`) : 'Todos os vídeos prontos, de todos os lotes.'}>
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <div className="relative w-[320px]">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-texto3" />
          <input className="campo pl-9 pr-9" placeholder="Buscar por título ou hashtag" value={texto} onChange={(e) => setTexto(e.target.value)} aria-label="Buscar"
            onKeyDown={(e) => { if (e.key === 'Escape') limparBusca() }} />
          {texto && <button type="button" aria-label="Limpar busca" title="Limpar busca (Esc)" onClick={limparBusca}
            className="absolute right-2 top-1/2 flex h-6 w-6 -translate-y-1/2 items-center justify-center rounded-md text-texto3 hover:bg-painel3 hover:text-texto"><X className="h-4 w-4" /></button>}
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
      {erro && !dados && !carregando && <ErroCarregar titulo="Não consegui carregar os cortes" erro={erro} tentar={recarregar} />}
      {dados && dados.length === 0 && (busca || filtro !== 'todos'
        ? <Vazio icone={Search} titulo="Nada encontrado" texto="Tente outra palavra ou mude o filtro."
            acao={busca ? <Botao onClick={limparBusca}>Limpar busca</Botao> : undefined} />
        : <Vazio icone={Film} titulo="Nenhum vídeo pronto ainda" texto="Quando você gerar os vídeos de um lote, eles aparecem aqui para copiar a legenda e marcar como postado."
            acao={<button onClick={() => nav('/lotes')} className="text-[14px] text-primario-claro hover:underline">Ver lotes esperando revisão</button>} />)}
      {dados && dados.length > 0 && (
        <div className="grid grid-cols-4 gap-x-4 gap-y-6 xl:grid-cols-5 min-[1400px]:grid-cols-6 2xl:grid-cols-7">
          {dados.map((c) => <Cartao key={`${c.lote}/${c.item_id}`} c={c} tocar={() => setTocando(c)} />)}
        </div>
      )}

      <Modal aberto={!!tocando} fechar={() => setTocando(null)} titulo={tocando?.titulo} largura={tocando?.formato === 'horizontal' ? 'max-w-4xl' : 'max-w-[440px]'}>
        {tocando && (
          <div>
            <div className="overflow-hidden rounded-xl bg-black">
              <Video src={tocando.url} poster={tocando.miniatura_url} controls autoPlay
                className={tocando.formato === 'horizontal' ? 'aspect-video w-full' : 'mx-auto aspect-[9/16] h-[min(66vh,720px)] w-auto'} textoSem="Vídeo pronto" />
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              <BotaoCopiar texto={tocando.titulo} rotulo="Título" />
              <BotaoCopiar texto={tocando.legenda_completa} rotulo="Legenda completa" variante="suave" />
              <Link to={`/lotes/${encodeURIComponent(tocando.lote)}`} className="ml-auto self-center text-[13px] text-primario-claro hover:underline">Abrir o lote</Link>
            </div>
          </div>
        )}
      </Modal>
    </Pagina>
  )
}
