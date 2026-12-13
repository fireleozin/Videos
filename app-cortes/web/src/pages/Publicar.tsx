import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { CheckCircle2, Clock, ExternalLink, Hash, Instagram, Lock, Music2, Plus, Send, Undo2, X, Youtube } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { api } from '../api/client'
import type { CorteBiblioteca } from '../api/types'
import { useTrilha } from '../components/Layout'
import { Miniatura, Video } from '../components/Midia'
import { useToast } from '../components/Toast'
import { Botao, BotaoCopiar, Cartao, Esqueleto, Pagina, Segmentado, Selo, Vazio } from '../components/ui'
import { cx, mmss } from '../lib/formato'
import { useDados } from '../lib/hooks'

type Rede = 'shorts' | 'tiktok' | 'reels'
const REDES: Record<Rede, { nome: string; icone: LucideIcon; url: string; estudio: string; dica: string }> = {
  shorts: { nome: 'YouTube Shorts', icone: Youtube, url: 'https://studio.youtube.com', estudio: 'Abrir o YouTube Studio',
    dica: 'O YouTube separa título e descrição: cole o título no campo “Título” e a descrição com as hashtags em “Descrição”.' },
  tiktok: { nome: 'TikTok', icone: Music2, url: 'https://www.tiktok.com/upload', estudio: 'Abrir o TikTok Studio',
    dica: 'No TikTok vai tudo junto na legenda: use “Copiar tudo”. O título fica na primeira linha.' },
  reels: { nome: 'Instagram e Facebook', icone: Instagram, url: 'https://www.instagram.com', estudio: 'Abrir o Instagram',
    dica: 'No Reels e no Facebook também vai tudo na legenda: use “Copiar tudo”. Até 30 hashtags.' },
}

const separar = (h: string) => h.split(/[\s,]+/).map((x) => x.trim()).filter(Boolean).map((x) => (x.startsWith('#') ? x : `#${x}`))

export default function Publicar() {
  useTrilha([{ rotulo: 'Compartilhar' }, { rotulo: 'Publicar' }])
  const toast = useToast()
  const [q, setQ] = useSearchParams()
  const { dados, carregando, setDados } = useDados(() => api.cortes({ ordem: 'recentes' }))
  const [rede, setRede] = useState<Rede>('shorts')
  const [titulo, setTitulo] = useState('')
  const [descricao, setDescricao] = useState('')
  const [tags, setTags] = useState<string[]>([])
  const [novaTag, setNovaTag] = useState('')
  const [salvando, setSalvando] = useState(false)

  const pendentes = useMemo(() => {
    const l = (dados ?? []).filter((c) => !c.postado || (c.lote === q.get('lote') && c.item_id === q.get('item')))
    return l.sort((a, b) => b.criado - a.criado || (a.horario || '99').localeCompare(b.horario || '99'))
  }, [dados, q])
  const atual = pendentes.find((c) => c.lote === q.get('lote') && c.item_id === q.get('item')) ?? pendentes[0]

  useEffect(() => {
    if (!atual) return
    setTitulo(atual.titulo)
    setDescricao(atual.descricao)
    setTags(separar(atual.hashtags))
  }, [atual?.lote, atual?.item_id]) // eslint-disable-line react-hooks/exhaustive-deps

  const escolher = (c: CorteBiblioteca) => setQ({ lote: c.lote, item: c.item_id }, { replace: true })
  const hashtags = tags.join(' ')
  const tudo = [titulo, descricao, hashtags].filter(Boolean).join('\n\n')
  const mudou = atual && (titulo !== atual.titulo || descricao !== atual.descricao || hashtags !== separar(atual.hashtags).join(' '))

  async function salvarTextos() {
    if (!atual || !mudou) return
    try {
      await api.editarCorte(atual.lote, atual.item_id, { titulo, descricao, hashtags })
      setDados((d) => d?.map((c) => (c === atual ? { ...c, titulo, descricao, hashtags, legenda_completa: tudo } : c)))
    } catch (e) {
      toast.erro(e)
    }
  }

  async function marcar(v: boolean) {
    if (!atual) return
    setSalvando(true)
    try {
      await salvarTextos()
      await api.editarCorte(atual.lote, atual.item_id, { postado: v })
      setDados((d) => d?.map((c) => (c.lote === atual.lote && c.item_id === atual.item_id ? { ...c, postado: v } : c)))
      if (v) {
        toast.ok('Marcado como postado.')
        const prox = pendentes.find((c) => c !== atual && !c.postado)
        if (prox) escolher(prox)
      }
    } catch (e) {
      toast.erro(e)
    } finally {
      setSalvando(false)
    }
  }

  const R = REDES[rede]
  return (
    <Pagina larga titulo="Publicar" descricao="Publicação assistida: copie os textos sugeridos, abra a rede e suba o vídeo. Depois marque como postado.">
      <div className="mb-5 flex items-center gap-3">
        <Segmentado valor="assistida" mudar={() => {}} opcoes={[{ valor: 'assistida', rotulo: 'Publicação assistida' }]} />
        <span className="flex h-9 items-center gap-1.5 rounded-[10px] border border-dashed border-linha2 px-3 text-[13px] text-texto3" title="Chega na Fase 3">
          <Lock className="h-3.5 w-3.5" />Envio direto · em breve
        </span>
      </div>

      {carregando && !dados && <div className="grid grid-cols-[280px_1fr] gap-6"><Esqueleto className="h-[520px]" /><Esqueleto className="h-[520px]" /></div>}
      {dados && !atual && (
        <Vazio icone={Send} titulo="Nada esperando para postar" texto="Todos os vídeos prontos já foram marcados como postados. Renderize um lote novo para ter mais." />
      )}
      {atual && (
        <div className="grid grid-cols-[260px_minmax(0,1fr)] gap-6 xl:grid-cols-[280px_minmax(0,1fr)]">
          {/* fila */}
          <Cartao className="h-fit overflow-hidden">
            <div className="border-b border-linha px-4 py-3 text-[13px] font-medium">Para postar <span className="num text-texto3">{pendentes.filter((c) => !c.postado).length}</span></div>
            <ul className="max-h-[640px] divide-y divide-linha overflow-y-auto">
              {pendentes.map((c) => {
                const ativo = c === atual
                return (
                  <li key={`${c.lote}/${c.item_id}`}>
                    <button onClick={() => escolher(c)} className={cx('flex w-full items-center gap-3 px-3 py-2.5 text-left', ativo ? 'bg-violeta/[0.09]' : 'hover:bg-painel2')}>
                      <Miniatura src={c.miniatura_url} className="h-14 w-8 shrink-0 rounded-md" vertical />
                      <span className="min-w-0 flex-1">
                        <span className={cx('line-clamp-2 text-[13px] leading-[18px]', ativo ? 'font-medium text-texto' : 'text-texto2')}>{c.titulo}</span>
                        <span className="mt-0.5 flex items-center gap-1.5 text-[12px] text-texto3">
                          {c.horario && <><Clock className="h-3 w-3" />{c.horario} · </>}{mmss(c.duracao)}
                          {c.postado && <CheckCircle2 className="h-3 w-3 text-verde" />}
                        </span>
                      </span>
                    </button>
                  </li>
                )
              })}
            </ul>
          </Cartao>

          <div className="grid min-w-0 grid-cols-[minmax(0,300px)_minmax(0,1fr)] gap-6">
            {/* vídeo */}
            <div>
              <div className="overflow-hidden rounded-2xl border border-linha bg-black">
                <Video src={atual.url} poster={atual.miniatura_url} controls className={atual.formato === 'horizontal' ? 'aspect-video w-full' : 'aspect-[9/16] w-full'} textoSem="Vídeo pronto" />
              </div>
              <div className="mt-3 flex flex-wrap gap-1.5">
                <Selo>{atual.formato === 'horizontal' ? '16:9 · YouTube' : '9:16 · Shorts, TikTok, Reels'}</Selo>
                <Selo>{mmss(atual.duracao)}</Selo>
                {atual.horario && <Selo cor="violeta" icone={Clock}>Postar às {atual.horario}</Selo>}
              </div>
              {atual.url && <a href={atual.url} download className="mt-3 block text-[13px] text-violeta-claro hover:underline">Baixar o arquivo de vídeo</a>}
            </div>

            {/* textos */}
            <div className="min-w-0 space-y-4">
              <Cartao className="p-5">
                <h3 className="mb-4 text-[15px] font-semibold">Textos da publicação</h3>
                <div className="flex items-baseline justify-between"><label htmlFor="pub-titulo" className="rotulo">Título</label>
                  <span className={cx('num text-[12px]', titulo.length > 100 ? 'text-vermelho' : 'text-texto3')}>{titulo.length}/100</span></div>
                <input id="pub-titulo" className="campo" value={titulo} onChange={(e) => setTitulo(e.target.value)} onBlur={salvarTextos} />
                <label htmlFor="pub-desc" className="rotulo mt-4">Descrição</label>
                <textarea id="pub-desc" rows={4} className="campo resize-y leading-5" value={descricao} onChange={(e) => setDescricao(e.target.value)} onBlur={salvarTextos} />
                <div className="rotulo mt-4">Hashtags</div>
                <div className="flex flex-wrap items-center gap-1.5 rounded-[10px] border border-linha bg-painel2 p-2">
                  {tags.map((t) => (
                    <span key={t} className="flex h-7 items-center gap-1 rounded-full bg-violeta/15 pl-2.5 pr-1 text-[13px] text-violeta-claro">
                      {t}<button aria-label={`Tirar ${t}`} onClick={() => setTags(tags.filter((x) => x !== t))} className="rounded-full p-0.5 hover:bg-violeta/30"><X className="h-3 w-3" /></button>
                    </span>
                  ))}
                  <span className="flex flex-1 items-center gap-1">
                    <Hash className="h-3.5 w-3.5 text-texto3" />
                    <input value={novaTag} onChange={(e) => setNovaTag(e.target.value)} placeholder="Adicionar" aria-label="Nova hashtag"
                      onKeyDown={(e) => { if ((e.key === 'Enter' || e.key === ' ') && novaTag.trim()) { e.preventDefault(); setTags([...new Set([...tags, ...separar(novaTag)])]); setNovaTag('') } }}
                      onBlur={salvarTextos}
                      className="min-w-[80px] flex-1 bg-transparent text-[13px] outline-none placeholder:text-texto3" />
                    {novaTag && <button aria-label="Adicionar hashtag" onClick={() => { setTags([...new Set([...tags, ...separar(novaTag)])]); setNovaTag('') }}><Plus className="h-4 w-4 text-texto2" /></button>}
                  </span>
                </div>
                <div className="mt-4 flex flex-wrap gap-2">
                  <BotaoCopiar tam="md" texto={titulo} rotulo="Copiar título" />
                  <BotaoCopiar tam="md" texto={[descricao, hashtags].filter(Boolean).join('\n\n')} rotulo="Copiar descrição" />
                  <BotaoCopiar tam="md" variante="primario" texto={tudo} rotulo="Copiar tudo" />
                </div>
              </Cartao>

              <Cartao className="p-5">
                <div className="mb-3 flex items-center justify-between">
                  <h3 className="text-[15px] font-semibold">Onde publicar</h3>
                  <Segmentado tam="sm" valor={rede} mudar={setRede} opcoes={(Object.keys(REDES) as Rede[]).map((r) => ({ valor: r, rotulo: REDES[r].nome, icone: REDES[r].icone }))} />
                </div>
                <p className="text-[13px] leading-5 text-texto2">{R.dica}</p>
                <div className="mt-4 flex items-center justify-between gap-3">
                  <a href={R.url} target="_blank" rel="noreferrer"
                    className="inline-flex h-9 items-center gap-2 rounded-[10px] border border-linha bg-painel2 px-3.5 text-[14px] font-medium hover:border-linha2"><ExternalLink className="h-4 w-4" />{R.estudio}</a>
                  {atual.postado
                    ? <Botao icone={Undo2} variante="fantasma" carregando={salvando} onClick={() => marcar(false)}>Desfazer “postado”</Botao>
                    : <Botao icone={CheckCircle2} variante="primario" carregando={salvando} onClick={() => marcar(true)}>Marcar como postado</Botao>}
                </div>
                <p className="mt-4 border-t border-linha pt-3 text-[12px] text-texto3">Antes de postar, confirme que o vídeo não tem música alta nem transmissão com direitos (futebol, novela, rádio): isso gera strike.</p>
              </Cartao>

              <div className="flex items-center gap-3 rounded-card border border-dashed border-linha2 p-4 text-texto3">
                <Lock className="h-5 w-5 shrink-0" />
                <div className="text-[13px] leading-5"><span className="font-medium text-texto2">Envio direto (em breve)</span><br />Publicar no YouTube, TikTok e Instagram sem sair do app, no horário certo.</div>
              </div>
            </div>
          </div>
        </div>
      )}
    </Pagina>
  )
}
