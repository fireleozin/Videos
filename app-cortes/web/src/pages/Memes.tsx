import { useEffect, useMemo, useRef, useState } from 'react'
import {
  AudioLines, Ban, Check, CircleDashed, Clock, Download, ExternalLink, Film, Flame, Image as ImageIcon, Laugh, Link2, Loader2, Lock,
  Plus, RefreshCw, RotateCcw, Scissors, Search, Send, Square, Trash2, Upload,
} from 'lucide-react'
import { MOCK, api, urlExportarMemes } from '../api/client'
import type { BibliotecaMemes, EtiquetaMeme, Meme, StatusMeme } from '../api/types'
import { useTrilha } from '../components/Layout'
import { useToast } from '../components/Toast'
import { Barra, Botao, BotaoIcone, Cartao, ErroCarregar, Esqueleto, Ficha, Modal, Pagina, Segmentado, Selo, Vazio, useConfirmar } from '../components/ui'
import { cx, lerTempo } from '../lib/formato'
import { useDados } from '../lib/hooks'

// ------------------------------------------------------------------ rótulos
export const ETIQUETAS: EtiquetaMeme[] = ['risada', 'choque', 'vergonha', 'fail', 'vitoria', 'suspense', 'dinheiro', 'confusao', 'raiva', 'tchau']
export const ROTULO_ETIQUETA: Record<EtiquetaMeme, string> = {
  risada: 'Risada', choque: 'Choque', vergonha: 'Vergonha alheia', fail: 'Deu ruim', vitoria: 'Vitória', suspense: 'Suspense',
  dinheiro: 'Dinheiro', confusao: 'Confusão', raiva: 'Raiva', tchau: 'Tchau',
}
const ROTULO_TIPO = { som: 'Som', video: 'Vídeo', imagem: 'Imagem' } as const
const ICONE_TIPO = { som: AudioLines, video: Film, imagem: ImageIcon } as const
const MAX = { som: 5, video: 4 } as const

/** 2.4 → "2,4 s" */
const seg = (s: number | null | undefined) =>
  s == null ? '–' : `${(Math.round(s * 10) / 10).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} s`
const num = (s: number) => (Math.round(s * 100) / 100).toLocaleString('pt-BR', { maximumFractionDigits: 2 })
const idYoutube = (url: string | null) => url?.match(/(?:v=|youtu\.be\/|shorts\/)([\w-]{6,})/)?.[1] ?? null
const trecho = (m: Meme) => Math.min(m.fim - m.inicio, MAX[m.tipo as 'som' | 'video'] ?? 5)

type FiltroStatus = 'todos' | StatusMeme

// ------------------------------------------------------------------ etiquetas (escolha)
function EscolherEtiquetas({ valor, mudar }: { valor: EtiquetaMeme[]; mudar: (v: EtiquetaMeme[]) => void }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {ETIQUETAS.map((t) => {
        const ativo = valor.includes(t)
        return (
          <Ficha key={t} ativo={ativo} className="h-7 px-2.5 text-[12px]"
            onClick={() => mudar(ativo ? valor.filter((x) => x !== t) : [...valor, t])}>
            {ativo && <Check className="h-3 w-3" />}{ROTULO_ETIQUETA[t]}
          </Ficha>
        )
      })}
    </div>
  )
}

function CampoSegundos({ id, rotulo, valor, mudar, ajuda, exemplo = '0' }:
  { id: string; rotulo: string; valor: string; mudar: (v: string) => void; ajuda?: string; exemplo?: string }) {
  const ruim = valor.trim() !== '' && lerTempo(valor) == null
  return (
    <div>
      <label className="rotulo" htmlFor={id}>{rotulo}</label>
      <div className="relative">
        <input id={id} inputMode="decimal" className={cx('campo pr-9 num', ruim && 'border-erro')} value={valor} onChange={(e) => mudar(e.target.value)} placeholder={exemplo} />
        <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-[13px] text-texto3">s</span>
      </div>
      {ajuda && <p className="mt-1 text-[12px] text-texto3">{ajuda}</p>}
    </div>
  )
}

// ------------------------------------------------------------------ prévia de um trecho (antes de baixar de novo)
function PreviaTrecho({ m, ini, fim }: { m: Meme; ini: number | null; fim: number | null }) {
  const [tocar, setTocar] = useState(0)
  const yt = idYoutube(m.url)
  const valido = ini != null && fim != null && fim > ini
  useEffect(() => { setTocar(0) }, [ini, fim])
  if (!valido) return <div className="flex h-[150px] items-center justify-center rounded-lg border border-dashed border-linha2 text-[13px] text-texto3">Escolha início e fim para ouvir.</div>
  if (m.origem === 'arquivo' && m.original_url) {
    const src = `${m.original_url}#t=${ini},${fim}`
    return m.tipo === 'video'
      ? <video key={src} src={src} controls preload="metadata" className="h-[150px] w-full rounded-lg bg-black object-contain" />
      : <audio key={src} src={src} controls preload="metadata" className="w-full" />
  }
  if (yt) {
    if (!tocar) {
      return (
        <button type="button" onClick={() => setTocar(Date.now())}
          className="flex h-[150px] w-full flex-col items-center justify-center gap-2 rounded-lg border border-linha2 bg-painel2 text-[13px] text-texto2 hover:border-texto3 hover:text-texto">
          <AudioLines className="h-6 w-6 text-primario-claro" />
          Ouvir o trecho de {num(ini)} s a {num(fim)} s no YouTube
          <span className="text-[12px] text-texto3">(a prévia arredonda para segundos inteiros)</span>
        </button>
      )
    }
    const src = `https://www.youtube-nocookie.com/embed/${yt}?start=${Math.floor(ini)}&end=${Math.ceil(fim)}&autoplay=1&rel=0&modestbranding=1&t=${tocar}`
    return <iframe key={src} src={src} title={`Prévia de ${m.nome}`} allow="autoplay; encrypted-media" className="h-[150px] w-full rounded-lg border-0 bg-black" />
  }
  return (
    <div className="flex h-[150px] flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-linha2 px-4 text-center text-[13px] text-texto3">
      Sem prévia para este site. Salve e ouça o resultado no cartão.
      {m.url && <a href={m.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-medium text-primario-claro hover:underline">Abrir o vídeo<ExternalLink className="h-3.5 w-3.5" /></a>}
    </div>
  )
}

function ModalAjustar({ m, fechar, salvo }: { m: Meme; fechar: () => void; salvo: (m: Meme) => void }) {
  const toast = useToast()
  const [ini, setIni] = useState(num(m.inicio))
  const [fim, setFim] = useState(num(m.fim))
  const [tags, setTags] = useState<EtiquetaMeme[]>(m.tags)
  const [salvando, setSalvando] = useState(false)
  const nIni = lerTempo(ini)
  const nFim = lerTempo(fim)
  const imagem = m.tipo === 'imagem'
  const erroTrecho = imagem ? null
    : nIni == null || nFim == null ? 'Use números em segundos (ex.: 1,5).'
      : nFim <= nIni ? 'O fim precisa vir depois do início.'
        : nFim - nIni > 30 ? 'Escolha até 30 segundos.' : null
  const mudouTrecho = !imagem && nIni != null && nFim != null && (Math.abs(nIni - m.inicio) > 0.009 || Math.abs(nFim - m.fim) > 0.009)
  const max = MAX[m.tipo as 'som' | 'video'] ?? 5

  async function salvar() {
    if (erroTrecho) return
    setSalvando(true)
    try {
      const novo = await api.editarMeme(m.id, { tags, ...(mudouTrecho ? { inicio: nIni!, fim: nFim! } : {}) })
      salvo(novo)
      toast.ok(mudouTrecho ? 'Trecho salvo. O app baixa de novo só esse pedaço.' : 'Etiquetas salvas.')
      fechar()
    } catch (e) {
      toast.erro(e)
    } finally {
      setSalvando(false)
    }
  }

  return (
    <Modal aberto fechar={fechar} titulo={`Ajustar “${m.nome}”`} largura="max-w-lg">
      {!imagem && (
        <>
          <div className="grid grid-cols-2 gap-3">
            <CampoSegundos id="aj-ini" rotulo="Começa em" valor={ini} mudar={setIni} />
            <CampoSegundos id="aj-fim" rotulo="Termina em" valor={fim} mudar={setFim} />
          </div>
          <p className={cx('mt-2 text-[12px] leading-[18px]', erroTrecho ? 'text-erro' : 'text-texto3')}>
            {erroTrecho ?? `Tempos do vídeo original. O app tira o silêncio das pontas e o meme pronto tem no máximo ${max} s.`}
          </p>
          <div className="mt-3"><PreviaTrecho m={m} ini={nIni} fim={nFim} /></div>
          {m.arquivo_url && (
            <div className="mt-3">
              <div className="rotulo">Como está agora ({seg(m.duracao)})</div>
              {m.tipo === 'video'
                ? <video src={m.arquivo_url} controls preload="metadata" className="h-[120px] w-full rounded-lg bg-black object-contain" />
                : <audio src={m.arquivo_url} controls preload="metadata" className="w-full" />}
            </div>
          )}
        </>
      )}
      <div className={cx(!imagem && 'mt-5')}>
        <div className="rotulo">Etiquetas (quando usar)</div>
        <EscolherEtiquetas valor={tags} mudar={setTags} />
      </div>
      <div className="mt-6 flex justify-end gap-2">
        <Botao variante="fantasma" onClick={fechar}>Cancelar</Botao>
        <Botao variante="primario" icone={Check} carregando={salvando} disabled={!!erroTrecho} onClick={salvar}>
          {mudouTrecho ? 'Salvar e baixar de novo' : 'Salvar'}
        </Botao>
      </div>
    </Modal>
  )
}

// ------------------------------------------------------------------ adicionar meme
function ModalAdicionar({ aberto, fechar, criado }: { aberto: boolean; fechar: () => void; criado: (m: Meme) => void }) {
  const toast = useToast()
  const [modo, setModo] = useState<'link' | 'arquivo'>('link')
  const [nome, setNome] = useState('')
  const [url, setUrl] = useState('')
  const [arquivo, setArquivo] = useState<File | null>(null)
  const [tipo, setTipo] = useState<'som' | 'video'>('som')
  const [ini, setIni] = useState('')
  const [fim, setFim] = useState('')
  const [tags, setTags] = useState<EtiquetaMeme[]>([])
  const [enviando, setEnviando] = useState<number | null>(null)
  const input = useRef<HTMLInputElement>(null)
  useEffect(() => {
    if (!aberto) { setNome(''); setUrl(''); setArquivo(null); setIni(''); setFim(''); setTags([]); setEnviando(null) }
  }, [aberto])
  const nIni = ini.trim() ? lerTempo(ini) : 0
  const nFim = fim.trim() ? lerTempo(fim) : null
  const linkOk = /^https?:\/\/\S+$/.test(url.trim())
  const ehVideo = !!arquivo && arquivo.type.startsWith('video/')
  const ehImagem = !!arquivo && arquivo.type.startsWith('image/')
  const erroTrecho = nIni == null || (fim.trim() && nFim == null) ? 'Use números em segundos (ex.: 1,5).'
    : nFim != null && nFim <= nIni ? 'O fim precisa vir depois do início.' : null
  const pronto = !erroTrecho && (modo === 'link' ? linkOk && nome.trim() : !!arquivo)

  async function adicionar() {
    if (!pronto) return
    try {
      if (modo === 'link') {
        setEnviando(1)
        const m = await api.novoMeme({ url: url.trim(), nome: nome.trim(), tipo, tags, inicio: nIni ?? 0, ...(nFim != null ? { fim: nFim } : {}) })
        criado(m)
        toast.ok('Meme adicionado. O app baixa o trecho em seguida.')
      } else {
        setEnviando(0)
        const { promessa } = api.enviarMeme(arquivo!, {
          nome: nome.trim(), tags: tags.join(','), tipo: ehImagem ? '' : ehVideo ? tipo : 'som',
          inicio: ehImagem ? '' : ini.trim(), fim: ehImagem ? '' : fim.trim(),
        }, (p) => setEnviando(p))
        const m = await promessa
        criado(m)
        toast.ok('Meme pronto e aprovado.')
      }
      fechar()
    } catch (e) {
      toast.erro(e)
      setEnviando(null)
    }
  }

  return (
    <Modal aberto={aberto} fechar={fechar} titulo="Adicionar meme" largura="max-w-lg">
      <Segmentado className="w-full" valor={modo} mudar={setModo}
        opcoes={[{ valor: 'link', rotulo: 'Por link', icone: Link2 }, { valor: 'arquivo', rotulo: 'Enviar do PC', icone: Upload }]} />
      {modo === 'link' ? (
        <div className="mt-4 space-y-4">
          <div>
            <label className="rotulo" htmlFor="mm-url">Link do vídeo</label>
            <input id="mm-url" className="campo" value={url} onChange={(e) => setUrl(e.target.value)} spellCheck={false}
              placeholder="https://www.youtube.com/watch?v=… ou link do TikTok" />
            {url.trim() && !linkOk && <p className="mt-1 text-[12px] text-erro">Cole o link completo, começando com https://</p>}
          </div>
          <div>
            <div className="rotulo">O que usar</div>
            <Segmentado valor={tipo} mudar={setTipo} opcoes={[{ valor: 'som', rotulo: 'Só o som', icone: AudioLines }, { valor: 'video', rotulo: 'Vídeo com som', icone: Film }]} />
          </div>
        </div>
      ) : (
        <div className="mt-4 space-y-4">
          <input ref={input} type="file" accept="audio/*,video/*,image/*,.mp3,.m4a,.wav,.ogg,.opus,.mp4,.mov,.webm,.png,.jpg,.jpeg,.webp,.gif" hidden
            onChange={(e) => { const f = e.target.files?.[0]; if (f) { setArquivo(f); if (!nome.trim()) setNome(f.name.replace(/\.[^.]+$/, '')) } e.target.value = '' }} />
          <button type="button" onClick={() => input.current?.click()}
            className="flex w-full items-center gap-3 rounded-xl border border-dashed border-linha2 bg-painel2/50 px-4 py-4 text-left hover:border-texto3">
            <Upload className="h-5 w-5 shrink-0 text-primario-claro" />
            <span className="min-w-0">
              <span className="block truncate text-[14px] font-medium">{arquivo ? arquivo.name : 'Escolher arquivo do PC'}</span>
              <span className="block text-[12px] text-texto3">Áudio (MP3, M4A, WAV), vídeo (MP4) ou imagem (PNG, JPG)</span>
            </span>
          </button>
          {ehVideo && (
            <div>
              <div className="rotulo">O que usar</div>
              <Segmentado valor={tipo} mudar={setTipo} opcoes={[{ valor: 'video', rotulo: 'Vídeo com som', icone: Film }, { valor: 'som', rotulo: 'Só o som', icone: AudioLines }]} />
            </div>
          )}
        </div>
      )}
      <div className="mt-4">
        <label className="rotulo" htmlFor="mm-nome">Nome</label>
        <input id="mm-nome" className="campo" value={nome} onChange={(e) => setNome(e.target.value)} placeholder="Ex.: Risada do Faustão" />
      </div>
      {!(modo === 'arquivo' && ehImagem) && (
        <>
          <div className="mt-4 grid grid-cols-2 gap-3">
            <CampoSegundos id="mm-ini" rotulo="Começa em (opcional)" valor={ini} mudar={setIni} />
            <CampoSegundos id="mm-fim" rotulo="Termina em (opcional)" valor={fim} mudar={setFim} exemplo={tipo === 'video' && (modo === 'link' || ehVideo) ? '4' : '5'} />
          </div>
          <p className={cx('mt-1.5 text-[12px] leading-[18px]', erroTrecho ? 'text-erro' : 'text-texto3')}>
            {erroTrecho ?? 'Em branco: o app pega o começo. O silêncio das pontas sai sozinho; o meme pronto tem no máximo 5 s (som) ou 4 s (vídeo).'}
          </p>
        </>
      )}
      <div className="mt-4">
        <div className="rotulo">Etiquetas (quando usar)</div>
        <EscolherEtiquetas valor={tags} mudar={setTags} />
      </div>
      {enviando != null && modo === 'arquivo' && (
        <div className="mt-4">
          <div className="mb-1 text-[12px] text-texto3">{enviando < 1 ? 'Enviando…' : 'Preparando o meme…'}</div>
          <Barra valor={enviando} indeterminada={enviando >= 1} />
        </div>
      )}
      <div className="mt-6 flex justify-end gap-2">
        <Botao variante="fantasma" onClick={fechar}>Cancelar</Botao>
        <Botao variante="primario" icone={Plus} disabled={!pronto} carregando={enviando != null} onClick={adicionar}>Adicionar</Botao>
      </div>
    </Modal>
  )
}

// ------------------------------------------------------------------ cartão
function Midia({ m, aoBaixar }: { m: Meme; aoBaixar: () => void }) {
  const caixa = 'flex h-[124px] flex-col items-center justify-center gap-2 rounded-lg px-3 text-center text-[13px]'
  if (m.baixando) {
    return (
      <div className={cx(caixa, 'border border-linha bg-painel2/60 text-texto2')}>
        {m.baixando === 'baixando' ? <Loader2 className="h-5 w-5 animate-spin text-primario-claro" /> : <Clock className="h-5 w-5 text-texto3" />}
        {m.baixando === 'baixando' ? 'Baixando o trecho…' : 'Na fila para baixar'}
      </div>
    )
  }
  if (m.erro) {
    return (
      <div className={cx(caixa, 'border border-erro/30 bg-erro/[0.06]')}>
        <span className="line-clamp-3 text-[12px] leading-[17px] text-erro">{m.erro}</span>
        {m.status !== 'fora' && <Botao tam="sm" icone={RotateCcw} onClick={aoBaixar}>Tentar de novo</Botao>}
      </div>
    )
  }
  if (m.arquivo_url) {
    if (m.tipo === 'video') return <video src={m.arquivo_url} controls preload="metadata" className="h-[124px] w-full rounded-lg bg-black object-contain" />
    if (m.tipo === 'imagem') return <img src={m.arquivo_url} alt={m.nome} className="h-[124px] w-full rounded-lg bg-painel2 object-contain" />
    return (
      <div className={cx(caixa, 'border border-linha bg-painel2/60')}>
        <AudioLines className="h-6 w-6 text-primario-claro/80" />
        <audio src={m.arquivo_url} controls preload="none" className="h-9 w-full" />
      </div>
    )
  }
  if (m.baixado) {
    return <div className={cx(caixa, 'border border-linha bg-painel2/60 text-texto2')}><Check className="h-5 w-5 text-sucesso" />Arquivo pronto neste PC</div>
  }
  return (
    <div className={cx(caixa, 'border border-dashed border-linha2 text-texto3')}>
      {m.status === 'fora' ? 'Fora da biblioteca' : 'Ainda não baixado'}
      {m.status !== 'fora' && <Botao tam="sm" icone={Download} onClick={aoBaixar}>Baixar</Botao>}
    </div>
  )
}

function CartaoMeme({ m, aoMudar, aoApagar, aoAjustar, aoBaixar }:
  { m: Meme; aoMudar: (s: StatusMeme) => void; aoApagar: () => void; aoAjustar: () => void; aoBaixar: () => void }) {
  const Icone = ICONE_TIPO[m.tipo]
  const fora = m.status === 'fora'
  const info = m.tipo === 'imagem' ? 'Imagem'
    : `${ROTULO_TIPO[m.tipo]} · ${m.baixado && m.duracao ? seg(m.duracao) : `trecho de ${seg(trecho(m))}`}`
  return (
    <Cartao className="flex flex-col p-3.5">
      <div className="flex items-start gap-2.5">
        <span className={cx('mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg',
          m.status === 'aprovado' ? 'bg-sucesso/10 text-sucesso' : 'bg-painel3 text-texto2')}>
          <Icone className="h-4 w-4" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="truncate text-[14px] font-semibold" title={m.titulo || m.nome}>{m.nome}</div>
          <div className="num mt-0.5 flex items-center gap-1.5 overflow-hidden whitespace-nowrap text-[12px] text-texto3">
            <span className="truncate">{info}{m.proprio ? ' · seu' : ''}</span>
            {m.em_alta && <span className="inline-flex shrink-0 items-center gap-0.5 text-atencao" title="Som em alta nas redes"><Flame className="h-3 w-3" />em alta</span>}
          </div>
        </div>
      </div>
      <div className="mt-2.5 flex min-h-[22px] flex-wrap gap-1">
        {m.status === 'aprovado' && <Selo cor="verde" icone={Check}>Aprovado</Selo>}
        {m.status === 'a_conferir' && <Selo cor="amarelo" icone={CircleDashed} titulo="Ouça e decida: Aprovar ou Fora">A conferir</Selo>}
        {fora && <Selo icone={Ban}>Fora</Selo>}
        {m.tags.map((t) => <Selo key={t} cor="violeta">{ROTULO_ETIQUETA[t]}</Selo>)}
        {m.trocado && <Selo cor="amarelo" icone={RefreshCw} titulo={`O link da lista saiu do ar; o app achou outro parecido. Confira se é o mesmo meme. Antigo: ${m.url_original ?? ''}`}>Link trocado</Selo>}
        {!m.tags.length && !m.trocado && <span className="text-[12px] text-texto3">Sem etiqueta</span>}
      </div>
      {/* fora da biblioteca: só a mídia fica apagada; o texto continua legível */}
      <div className={cx('mt-3 transition-opacity', fora && m.arquivo_url && 'opacity-50 hover:opacity-100')}><Midia m={m} aoBaixar={aoBaixar} /></div>
      <div className="mt-3 flex items-center gap-1.5">
        {fora ? (
          <Botao tam="sm" icone={RotateCcw} className="flex-1" onClick={() => aoMudar('a_conferir')}>Trazer de volta</Botao>
        ) : (
          <>
            <Botao tam="sm" icone={Check} className={cx('flex-1', m.status === 'aprovado' && '!border-sucesso/35 !bg-sucesso/10 !text-sucesso')}
              aria-pressed={m.status === 'aprovado'} title={m.status === 'aprovado' ? 'Clique para voltar a "a conferir"' : 'Pode entrar nos vídeos'}
              onClick={() => aoMudar(m.status === 'aprovado' ? 'a_conferir' : 'aprovado')}>
              {m.status === 'aprovado' ? 'Aprovado' : 'Aprovar'}
            </Botao>
            <Botao tam="sm" icone={Ban} onClick={() => aoMudar('fora')} title="Não usar este meme">Fora</Botao>
          </>
        )}
        <BotaoIcone icone={Scissors} rotulo="Ajustar trecho e etiquetas" onClick={aoAjustar} />
        {m.url && <a href={m.url} target="_blank" rel="noreferrer" title="Abrir o original" aria-label="Abrir o original"
          className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-texto2 hover:bg-painel3 hover:text-texto"><ExternalLink className="h-4 w-4" /></a>}
        {m.proprio && <BotaoIcone icone={Trash2} rotulo="Apagar este meme" className="hover:text-erro" onClick={aoApagar} />}
      </div>
    </Cartao>
  )
}

// ------------------------------------------------------------------ topo
function Contador({ rotulo, valor, total, cor, ativo, onClick, titulo }:
  { rotulo: string; valor: number; total?: number; cor: string; ativo?: boolean; onClick?: () => void; titulo?: string }) {
  return (
    <button type="button" onClick={onClick} title={titulo} aria-pressed={ativo}
      className={cx('cartao flex flex-col items-start px-4 py-3 text-left transition-colors hover:border-linha2', ativo && '!border-primario-borda bg-primario-fundo')}>
      <span className="flex items-center gap-1.5 text-[12px] font-medium text-texto2"><span className={cx('h-2 w-2 rounded-full', cor)} />{rotulo}</span>
      <span className="num mt-1 text-[24px] font-semibold leading-7 tracking-[-0.01em]">
        {valor}{total != null && <span className="text-[14px] font-normal text-texto3"> de {total}</span>}
      </span>
    </button>
  )
}

function PainelDownload({ bib, baixarTodos, parar, pedindo }: { bib: BibliotecaMemes; baixarTodos: () => void; parar: () => void; pedindo: boolean }) {
  const f = bib.fila
  const faltam = bib.memes.filter((m) => m.status !== 'fora' && !m.baixado && (m.url || m.origem === 'arquivo')).length
  const atual = f.atual ? bib.memes.find((m) => m.id === f.atual) : null
  if (f.ativa) {
    const pos = Math.min(f.total, f.feitos + 1)
    return (
      <Cartao className="mb-5 p-4">
        <div className="flex items-center gap-4">
          <Loader2 className="h-5 w-5 shrink-0 animate-spin text-primario-claro" />
          <div className="min-w-0 flex-1">
            <div className="flex items-baseline justify-between gap-3 text-[14px]">
              <span className="truncate font-medium">Baixando {pos} de {f.total}{atual ? ` · ${atual.nome}` : ''}</span>
              {f.erros > 0 && <span className="num shrink-0 text-[12px] text-erro">{f.erros} com erro</span>}
            </div>
            <Barra className="mt-2" valor={f.total ? f.feitos / f.total : 0} />
            <p className="mt-1.5 text-[12px] text-texto3">Um por vez, com uma pausa entre eles, para o YouTube não pedir verificação. Pode continuar usando o app.</p>
          </div>
          <Botao tam="sm" icone={Square} carregando={pedindo} onClick={parar}>Parar</Botao>
        </div>
      </Cartao>
    )
  }
  if (!faltam) return null
  return (
    <Cartao className="mb-5 flex items-center gap-4 p-4">
      <Download className="h-5 w-5 shrink-0 text-primario-claro" />
      <div className="min-w-0 flex-1 text-[14px]">
        <div className="font-medium">{faltam === 1 ? '1 meme ainda não foi baixado' : `${faltam} memes ainda não foram baixados`}</div>
        <div className="text-[12px] text-texto3">O app baixa só o trecho de cada um (poucos segundos). Os marcados como “Fora” ficam de fora.</div>
      </div>
      <Botao icone={Download} carregando={pedindo} onClick={baixarTodos}>Baixar todos</Botao>
    </Cartao>
  )
}

// ------------------------------------------------------------------ página
export default function Memes() {
  useTrilha([{ rotulo: 'Acervo' }, { rotulo: 'Memes' }])
  const toast = useToast()
  const confirmar = useConfirmar()
  const { dados, carregando, erro, setDados, recarregar } = useDados(api.memes, [],
    (d) => (d?.fila.ativa || d?.memes.some((m) => m.baixando) ? 1500 : 0))
  const [busca, setBusca] = useState('')
  const [status, setStatus] = useState<FiltroStatus>('todos')
  const [etiqueta, setEtiqueta] = useState<EtiquetaMeme | 'todas'>('todas')
  const [ajustando, setAjustando] = useState<Meme | null>(null)
  const [adicionando, setAdicionando] = useState(false)
  const [pedindo, setPedindo] = useState(false)
  const [importando, setImportando] = useState(false)
  const inputZip = useRef<HTMLInputElement>(null)

  const lista = dados?.memes ?? []
  const n = useMemo(() => ({
    aprovado: lista.filter((m) => m.status === 'aprovado').length,
    a_conferir: lista.filter((m) => m.status === 'a_conferir').length,
    fora: lista.filter((m) => m.status === 'fora').length,
    baixados: lista.filter((m) => m.baixado).length,
    usaveis: lista.filter((m) => m.status !== 'fora').length,
  }), [lista])
  const contEtiqueta = useMemo(() => Object.fromEntries(ETIQUETAS.map((t) => [t, lista.filter((m) => m.tags.includes(t)).length])), [lista])
  const termo = busca.trim().toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '')
  const visiveis = lista.filter((m) =>
    (status === 'todos' || m.status === status)
    && (etiqueta === 'todas' || m.tags.includes(etiqueta))
    && (!termo || `${m.nome} ${m.titulo}`.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').includes(termo)))

  const trocar = (novo: Meme) => setDados((d) => d && { ...d, memes: d.memes.map((x) => (x.id === novo.id ? novo : x)) })

  async function mudarStatus(m: Meme, s: StatusMeme) {
    trocar({ ...m, status: s })
    try { trocar(await api.editarMeme(m.id, { status: s })) } catch (e) { trocar(m); toast.erro(e) }
  }

  async function baixar(o: { ids?: string[]; todos?: boolean }) {
    setPedindo(true)
    try {
      const r = await api.baixarMemes(o)
      if (o.todos) toast.info(r.na_fila ? `${r.na_fila === 1 ? '1 meme entrou' : `${r.na_fila} memes entraram`} na fila.` : 'Nada para baixar.')
      recarregar()
    } catch (e) { toast.erro(e) } finally { setPedindo(false) }
  }

  async function parar() {
    setPedindo(true)
    try { await api.pararMemes(); toast.info('Parei a fila. O que está baixando agora termina.'); recarregar() } catch (e) { toast.erro(e) } finally { setPedindo(false) }
  }

  async function apagar(m: Meme) {
    if (!(await confirmar({ titulo: `Apagar “${m.nome}”?`, texto: 'O meme e o arquivo saem deste PC. Os vídeos já feitos não mudam.', confirmar: 'Apagar', perigo: true }))) return
    try { await api.apagarMeme(m.id); setDados((d) => d && { ...d, memes: d.memes.filter((x) => x.id !== m.id) }) } catch (e) { toast.erro(e) }
  }

  async function importar(f: File) {
    setImportando(true)
    try {
      const r = await api.importarMemes(f).promessa
      setDados(r)
      toast.ok(`${r.importados === 1 ? '1 meme recebido' : `${r.importados} memes recebidos`}${r.arquivos ? ` (${r.arquivos} já prontos)` : ''}.`)
    } catch (e) { toast.erro(e) } finally { setImportando(false) }
  }

  function exportar() {
    if (MOCK) { toast.info('No modo de demonstração não há arquivo para mandar.'); return }
    const a = document.createElement('a')
    a.href = urlExportarMemes
    a.download = ''
    document.body.appendChild(a)
    a.click()
    a.remove()
    toast.info('Mande o arquivo .zip para o outro PC e abra em Memes › Receber memes.')
  }

  return (
    <Pagina larga titulo="Memes"
      descricao={<>Sons e vídeos curtos de reação para os cortes. <span className="font-medium text-texto">Os memes ficam só neste PC. Aprove os que quiser usar: com o meme automático ligado, o app põe um deles numa pausa do corte.</span></>}
      acoes={(
        <>
          <input ref={inputZip} type="file" accept=".zip,application/zip" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) importar(f); e.target.value = '' }} />
          <Botao variante="fantasma" icone={Upload} carregando={importando} disabled={!dados} title="Abrir o .zip de memes que alguém mandou" onClick={() => inputZip.current?.click()}>Receber memes</Botao>
          <Botao icone={Send} disabled={!n.aprovado} title="Gera um .zip com os aprovados para mandar a outro PC (ex.: o do Danilo)" onClick={exportar}>Mandar aprovados</Botao>
          <Botao variante="primario" icone={Plus} disabled={!dados} onClick={() => setAdicionando(true)}>Adicionar meme</Botao>
        </>
      )}>
      {erro && !dados && !carregando && <ErroCarregar compacto className="mb-5" titulo="Não consegui abrir a biblioteca" erro={erro} tentar={recarregar} />}
      {carregando && !dados && (
        <div className="grid grid-cols-4 gap-3">{[0, 1, 2, 3].map((i) => <Esqueleto key={i} className="h-[74px]" />)}</div>
      )}
      {dados && (
        <>
          <div className="mb-5 grid grid-cols-4 gap-3">
            <Contador rotulo="Aprovados" valor={n.aprovado} cor="bg-sucesso" ativo={status === 'aprovado'}
              titulo="Aprovados para usar nos vídeos" onClick={() => setStatus(status === 'aprovado' ? 'todos' : 'aprovado')} />
            <Contador rotulo="A conferir" valor={n.a_conferir} cor="bg-atencao" ativo={status === 'a_conferir'}
              titulo="Ouça e decida: Aprovar ou Fora" onClick={() => setStatus(status === 'a_conferir' ? 'todos' : 'a_conferir')} />
            <Contador rotulo="Fora" valor={n.fora} cor="bg-texto3" ativo={status === 'fora'}
              titulo="Fora dos vídeos" onClick={() => setStatus(status === 'fora' ? 'todos' : 'fora')} />
            <Contador rotulo="Baixados" valor={n.baixados} total={n.usaveis} cor="bg-primario" titulo="Com o arquivo pronto neste PC" />
          </div>

          <PainelDownload bib={dados} pedindo={pedindo} baixarTodos={() => baixar({ todos: true })} parar={parar} />

          <div className="mb-3 flex flex-wrap items-center gap-3">
            <div className="relative w-[300px]">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-texto3" />
              <input className="campo pl-9" value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Buscar pelo nome" aria-label="Buscar meme pelo nome" />
            </div>
            <Segmentado<FiltroStatus> valor={status} mudar={setStatus} opcoes={[
              { valor: 'todos', rotulo: 'Todos' }, { valor: 'a_conferir', rotulo: 'A conferir' },
              { valor: 'aprovado', rotulo: 'Aprovados' }, { valor: 'fora', rotulo: 'Fora' },
            ]} />
            <span className="num ml-auto text-[13px] text-texto3">{visiveis.length === 1 ? '1 meme' : `${visiveis.length} memes`}</span>
          </div>
          <div className="mb-5 flex flex-wrap gap-1.5" role="group" aria-label="Filtrar por etiqueta">
            <Ficha ativo={etiqueta === 'todas'} onClick={() => setEtiqueta('todas')}>Todas as etiquetas</Ficha>
            {ETIQUETAS.filter((t) => contEtiqueta[t] > 0 || etiqueta === t).map((t) => (
              <Ficha key={t} ativo={etiqueta === t} onClick={() => setEtiqueta(etiqueta === t ? 'todas' : t)}>
                {ROTULO_ETIQUETA[t]}<span className="num text-[12px] text-texto3">{contEtiqueta[t]}</span>
              </Ficha>
            ))}
          </div>

          {visiveis.length === 0 ? (
            lista.length === 0
              ? <Vazio icone={Laugh} titulo="Nenhum meme ainda" texto="Adicione um pelo link (YouTube, TikTok…) ou envie um arquivo do PC."
                  acao={<Botao icone={Plus} onClick={() => setAdicionando(true)}>Adicionar meme</Botao>} />
              : <Vazio icone={Search} titulo="Nenhum meme com esses filtros" texto="Troque a etiqueta, o status ou a busca."
                  acao={<Botao onClick={() => { setBusca(''); setStatus('todos'); setEtiqueta('todas') }}>Limpar filtros</Botao>} />
          ) : (
            <div className="grid grid-cols-[repeat(auto-fill,minmax(270px,1fr))] gap-3">
              {visiveis.map((m) => (
                <CartaoMeme key={m.id} m={m} aoMudar={(s) => mudarStatus(m, s)} aoApagar={() => apagar(m)}
                  aoAjustar={() => setAjustando(m)} aoBaixar={() => baixar({ ids: [m.id] })} />
              ))}
            </div>
          )}

          <p className="mt-8 flex items-center gap-1.5 text-[12px] text-texto3">
            <Lock className="h-3.5 w-3.5" />Os arquivos ficam em {dados.pasta}. Nada disso vai para a internet nem para a atualização do app.
          </p>
        </>
      )}
      {ajustando && <ModalAjustar m={ajustando} fechar={() => setAjustando(null)} salvo={(novo) => { trocar(novo); recarregar() }} />}
      <ModalAdicionar aberto={adicionando} fechar={() => setAdicionando(false)}
        criado={(m) => { setDados((d) => d && { ...d, memes: [m, ...d.memes.filter((x) => x.id !== m.id)] }); recarregar() }} />
    </Pagina>
  )
}
