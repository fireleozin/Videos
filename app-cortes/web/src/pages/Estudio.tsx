import { useEffect, useMemo, useRef, useState } from 'react'
import { AjudaEstudio } from '../components/AjudaTelas'
import type { ReactNode } from 'react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import {
  AlertTriangle, ArrowLeft, ArrowRight, Check, ChevronDown, Clapperboard, Download as IconeDownload, FastForward, FileVideo, FolderOpen, FolderPlus, Gauge,
  EyeOff, History, Info, Layers, Loader2, MonitorPlay, Moon, Plus, RotateCcw, ScanFace, ShieldCheck, Smartphone, Sparkles, Trash2, Upload as IconeUpload, Users, X,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { ErroApi, api } from '../api/client'
import type { AcessoClaude, Avaliador, Config, Download, Enquadramento, Formato, Modo, ModeloWhisper, Qualidade } from '../api/types'
import { useTrilha } from '../components/Layout'
import { BotaoEntrarClaude, OPCOES_ACESSO, situacaoClaude } from '../components/AcessoClaude'
import { SeletorModelo, partesModelo, textoCusto } from '../components/CustoIA'
import { OrdemVideos } from '../components/OrdemVideos'
import type { VideoOrdem } from '../components/OrdemVideos'
import { PreviaCelular, aparenciaDaPrevia } from '../components/PreviaCelular'
import { useToast } from '../components/Toast'
import { Aviso, Botao, Cartao, Contador, ErroCarregar, Esqueleto, Ficha, Interruptor, Modal, Pagina, Segmentado, Selecao, Selo, useConfirmar } from '../components/ui'
import { Miniatura } from '../components/Midia'
import { bytes, cx, duracaoLonga, mmss, nomeLote, plural, relativo } from '../lib/formato'
import { paraOEstudio } from './Baixar'
import { ESCOLHA_PADRAO, EscolhaAudioEdicao, faltaNaEscolha, opcoesDaEscolha, resumoEscolha } from '../components/NarracaoEstudio'
import type { EscolhaAudio } from '../components/NarracaoEstudio'
import { useDados } from '../lib/hooks'
import { recursosDo, textoLote, useApp, useCanais, useOpcoesCanal } from '../lib/contexto'
import { LONGO_SEM_DESFOQUE_A_MAO, PLACAS_PODE_ESCAPAR } from '../lib/placas'
import { PLATAFORMA, detectarPlataforma, ehLink } from '../lib/plataforma'
import { CampoPedido } from '../components/CampoPedido'
import { apiDia } from '../api/diaADia'
import { apiPC } from '../api/pc'
import { useOferecerAbrirComWindows } from '../components/FilaNoite'

interface Fonte {
  chave: string
  tipo: 'arquivo' | 'link' | 'pasta'
  /** 1.8.1: escolhido um a um pela janela do Windows (muitos viram uma linha só em "Escolhidos") */
  solto?: boolean
  rotulo: string
  detalhe?: string
  caminho?: string
  url?: string
  progresso?: number
  estado: 'enviando' | 'pronto' | 'erro'
  erro?: string
  cancelar?: () => void
  /** Pasta escolhida pela janela do Windows: quantos vídeos tem dentro. */
  nVideos?: number
  /** Duração em segundos, quando dá para saber (arquivo enviado; pasta se o motor informar). */
  duracao?: number
  /** A pasta ou o arquivo não existe mais no PC (apagado ou mudou de lugar). */
  naoEncontrado?: boolean
}

// ------------------------------------------------------------------ rascunho (lembra a escolha ao trocar de tela)
const CHAVE_RASCUNHO = 'estudio:rascunho:v1'
/** Valores das Configurações vistos quando o rascunho foi guardado: se a pessoa mudar lá, vale o novo padrão. */
type BaseConfig = Pick<Config, 'cortes_por_lote' | 'whisper_modelo' | 'desfocar_padrao' | 'acesso_claude'>
interface Rascunho {
  v: 1
  canal: string
  passo: number
  modo: Modo
  formatoEdicao: Formato
  fontes: Fonte[]
  textoLinks: string
  pasta: string
  /** null/sem valor = o padrão do canal (Podcast: Duas pessoas; os outros: Rosto) */
  layout?: Enquadramento | null
  duracao: number | null
  quantidade: number
  qualidade: Qualidade
  acesso: AcessoClaude
  whisper: ModeloWhisper
  refsEscolhidas: string[] | null
  desfocar: boolean
  /** cena encenada / gente conhecida: não bipar nomes */
  encenada?: boolean
  /** placas de carro desfocadas (null = o padrão do canal) */
  placas?: boolean | null
  /** 1.4.1: "O que você quer neste vídeo?" (só com o Claude) */
  pedido?: string
  nome: string
  videos: VideoOrdem[]
  outrasAbertas: boolean | null
  cfgBase?: BaseConfig
}

function lerRascunho(): Rascunho | null {
  try {
    const t = sessionStorage.getItem(CHAVE_RASCUNHO)
    if (!t) return null
    const r = JSON.parse(t) as Rascunho
    if (!r || r.v !== 1 || !Array.isArray(r.fontes) || !Array.isArray(r.videos)) return null
    return r
  } catch {
    return null
  }
}
function gravarRascunho(r: Rascunho | null) {
  try {
    if (r) sessionStorage.setItem(CHAVE_RASCUNHO, JSON.stringify(r))
    else sessionStorage.removeItem(CHAVE_RASCUNHO)
  } catch { /* sem armazenamento (janela privada, cota): a página funciona sem */ }
}
/** Há algo escolhido que valeria a pena lembrar (e "Começar do zero" faz sentido)? */
const temEscolha = (r: Pick<Rascunho, 'fontes' | 'textoLinks' | 'pasta' | 'nome'>) =>
  r.fontes.length > 0 || !!r.textoLinks.trim() || !!r.pasta.trim() || !!r.nome.trim()

/** Lê a duração de um arquivo de vídeo no navegador (sem enviar nada). */
function duracaoDoArquivo(arq: File): Promise<number | undefined> {
  return new Promise((res) => {
    try {
      const v = document.createElement('video')
      const url = URL.createObjectURL(arq)
      const fim = (d?: number) => { URL.revokeObjectURL(url); res(d && isFinite(d) ? d : undefined) }
      v.preload = 'metadata'
      v.onloadedmetadata = () => fim(v.duration)
      v.onerror = () => fim()
      setTimeout(() => fim(), 8000)
      v.src = url
    } catch { res(undefined) }
  })
}

/** 1.6.3: o vídeo já é em pé? O motor novo diz em `vertical`; no antigo, a miniatura (o FFmpeg já gira o quadro de
 *  quem gravou com o celular em pé) mostra: mais alta que larga = em pé. undefined = ainda não se sabe. */
const emPeDaMiniatura = new Map<string, boolean | null>()
function useVideosEmPe(videos: VideoOrdem[]): Record<string, boolean | undefined> {
  const [, setVersao] = useState(0)
  useEffect(() => {
    let vivo = true
    for (const v of videos) {
      if (v.vertical != null || !v.miniatura_url || emPeDaMiniatura.has(v.miniatura_url)) continue
      const url = v.miniatura_url
      emPeDaMiniatura.set(url, null)
      const img = new Image()
      img.onload = () => { emPeDaMiniatura.set(url, img.naturalHeight > img.naturalWidth * 1.1); if (vivo) setVersao((n) => n + 1) }
      img.onerror = () => { emPeDaMiniatura.delete(url) }
      img.src = url
    }
    return () => { vivo = false }
  }, [videos])
  const out: Record<string, boolean | undefined> = {}
  for (const v of videos) out[v.caminho] = v.vertical ?? (v.miniatura_url ? emPeDaMiniatura.get(v.miniatura_url) ?? undefined : undefined)
  return out
}

/** Para comparar caminhos do Windows (D:\\a\\B.MP4 = d:/a/b.mp4). */
const normal = (c: string) => c.replace(/\\/g, '/').replace(/\/+$/, '').toLowerCase()

const DICA_PASTA = 'A janela abre na última pasta usada. Se for o cartão de memória, os vídeos são copiados para o disco do app e você é avisado quando puder tirar o cartão.'

const PASSOS = [
  { titulo: 'Origem', sub: 'Vídeos escolhidos' },
  { titulo: 'Formato', sub: 'Layout e duração' },
  { titulo: 'Análise', sub: 'Legendas e IA' },
]

const LAYOUTS: { id: Enquadramento; nome: string; texto: string; icone: LucideIcon; recomendado?: boolean }[] = [
  { id: 'auto', nome: 'Automático', texto: 'Segue os rostos e escolhe o melhor jeito em cada cena.', icone: Sparkles, recomendado: true },
  { id: 'rosto', nome: 'Rosto', texto: 'Recorte 9:16 acompanhando o rosto de quem fala.', icone: ScanFace },
  { id: 'duplo', nome: 'Duas pessoas', texto: 'Quem fala mais em cima, a outra pessoa embaixo. Bom para conversa e entrevista.', icone: Users },
  { id: 'cinema', nome: 'Vertical com fundo desfocado', texto: 'Mostra a cena inteira, com o fundo desfocado.', icone: MonitorPlay },
]

function MiniLayout({ id }: { id: Enquadramento }) {
  // Pequeno desenho 9:16 que explica cada layout.
  const p = (y: number, s = 1) => (
    <g transform={`translate(18 ${y}) scale(${s})`}><circle cx="0" cy="-7" r="4" fill="currentColor" /><path d="M-8 4 Q0 -4 8 4 Z" fill="currentColor" /></g>
  )
  return (
    <svg viewBox="0 0 36 64" className="h-16 w-9 shrink-0 text-primario-claro">
      <rect x=".75" y=".75" width="34.5" height="62.5" rx="5" fill="rgb(var(--painel2))" stroke="rgb(var(--linha2))" strokeWidth="1.5" />
      {id === 'auto' && <>{p(42, 1.6)}<path d="M6 10h6M6 10v6M30 10h-6M30 10v6" stroke="rgb(var(--primario-borda))" strokeWidth="1.6" fill="none" /></>}
      {id === 'rosto' && <>{p(46, 2)}<rect x="6" y="18" width="24" height="30" rx="3" fill="none" stroke="rgb(var(--primario-borda))" strokeWidth="1.4" strokeDasharray="3 2" /></>}
      {id === 'duplo' && <>{p(28, 1.3)}<path d="M1 32h34" stroke="rgb(var(--linha2))" strokeWidth="1.5" />{p(58, 1.3)}</>}
      {id === 'cinema' && <><rect x="1" y="1" width="34" height="62" rx="5" fill="rgb(var(--primario-borda))" opacity=".12" /><rect x="1" y="24" width="34" height="18" fill="rgb(var(--painel3))" />{p(40, 0.9)}</>}
    </svg>
  )
}

function CartaoOpcao({ ativo, onClick, children, className }: { ativo: boolean; onClick: () => void; children: ReactNode; className?: string }) {
  return (
    <button type="button" onClick={onClick} aria-pressed={ativo}
      className={cx('relative flex w-full items-start gap-3 rounded-xl border p-3.5 text-left transition-colors',
        // ícone na cor do tema só no cartão escolhido
        ativo ? 'border-primario-borda bg-primario-fundo shadow-[0_0_0_1px_rgb(var(--primario-borda))]' : 'border-linha bg-painel2/50 hover:border-linha2 hover:bg-painel2 [&>svg]:!text-texto2', className)}>
      {children}
      {ativo && <span className="absolute right-3 top-3 flex h-5 w-5 items-center justify-center rounded-full bg-primario"><Check className="h-3 w-3 text-primario-texto" strokeWidth={3} /></span>}
    </button>
  )
}

function Bloco({ titulo, descricao, children }: { titulo: string; descricao?: string; children: ReactNode }) {
  return (
    <section className="border-t border-linha py-5 first:border-t-0 first:pt-0">
      <h3 className="text-[14px] font-semibold text-texto">{titulo}</h3>
      {descricao && <p className="mt-0.5 text-[13px] text-texto3">{descricao}</p>}
      <div className="mt-3">{children}</div>
    </section>
  )
}

function AvisoQualidade({ cortes, pcFraco }: { cortes?: boolean; pcFraco?: boolean }) {
  return (
    <>
    {pcFraco && (
      <p className="mt-3 flex max-w-[70ch] items-start gap-1.5 text-[13px] leading-5 text-atencao">
        <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />Este PC é mais simples: em 1440p, gerar pode levar horas. O 1080p sai bem mais rápido e fica bom no YouTube.
      </p>
    )}
    <p className="mt-3 max-w-[70ch] text-[12px] leading-[18px] text-texto3">
      1440p deixa o vídeo mais nítido no <span className="text-texto2">YouTube</span> (ele usa uma compressão melhor, mesmo para quem assiste em 1080p).
      {cortes ? ' TikTok, Reels e Facebook reduzem para 1080p, então para eles não muda nada.' : ''} Gerar leva uns 75% a mais de tempo e o arquivo fica maior.
      Se o vídeo original for menor que 1440p, ele sai em 1080p.
    </p>
    </>
  )
}

/** Janela "Downloads recentes": os downloads concluídos, com caixas de seleção. */
function JanelaDownloads({ fechar, adicionar, jaNoEstudio }: {
  fechar: () => void
  adicionar: (itens: { arquivos: string[]; pasta?: string }[]) => void
  /** caminhos (normalizados) que já estão no Estúdio */
  jaNoEstudio: Set<string>
}) {
  const { dados, erro, carregando, recarregar } = useDados(api.downloads)
  const { dados: lotes } = useDados(() => api.lotes().catch(() => []))
  const prontos = useMemo(() => (dados ?? [])
    .filter((d) => d.estado === 'pronto' && !d.audio && (d.arquivos?.length || d.arquivo))
    .sort((a, b) => b.criado - a.criado), [dados])
  const [marcados, setMarcados] = useState<Set<string> | null>(null)
  const arquivosDe = (d: Download) => paraOEstudio(d).arquivos
  const jaEsta = (d: Download) => arquivosDe(d).every((a) => jaNoEstudio.has(normal(a)))
  // padrão: marcados os que ainda não viraram lote e não estão no Estúdio
  useEffect(() => {
    if (dados && marcados === null) setMarcados(new Set(prontos.filter((d) => !d.lote && !jaEsta(d)).map((d) => d.id)))
  }, [dados]) // eslint-disable-line react-hooks/exhaustive-deps
  const escolhidos = prontos.filter((d) => marcados?.has(d.id))
  const nVideos = escolhidos.reduce((t, d) => t + arquivosDe(d).length, 0)
  const tamanhos = escolhidos.map((d) => d.tamanho ?? d.bytes_total)
  const tamTotal = tamanhos.length && tamanhos.every((t) => t != null) ? tamanhos.reduce<number>((t, x) => t + (x ?? 0), 0) : null
  const nomeDoLote = (id: string) => {
    const l = lotes?.find((x) => x.id === id)
    return l ? nomeLote(l) : 'outro lote'
  }
  const alternar = (id: string) => setMarcados((s) => {
    const n = new Set(s ?? [])
    if (n.has(id)) n.delete(id)
    else n.add(id)
    return n
  })

  return (
    <Modal aberto fechar={fechar} titulo="Downloads recentes" largura="max-w-[620px]" semPadding>
      <div className="p-5">
        {!dados ? (
          erro && !carregando
            ? <ErroCarregar titulo="Não consegui carregar os downloads" erro={erro} tentar={recarregar} />
            : <div className="space-y-2" aria-label="Carregando os downloads"><Esqueleto className="h-14" /><Esqueleto className="h-14" /><Esqueleto className="h-14" /></div>
        ) : prontos.length === 0 ? (
          <div className="rounded-xl border border-dashed border-linha2 px-6 py-10 text-center">
            <IconeDownload className="mx-auto h-6 w-6 text-texto3" />
            <p className="mt-3 text-[15px] font-semibold">Nenhum download ainda</p>
            <p className="mt-1 text-[13px] text-texto2">Os vídeos que você baixar em <Link to="/baixar" className="text-primario-claro hover:underline">Baixar mídia</Link> aparecem aqui.</p>
          </div>
        ) : (
          <>
            <p className="mb-3 text-[13px] text-texto2">Os mais novos primeiro. Os que já viraram lote ficam desmarcados.</p>
            <ul className="max-h-[min(52vh,440px)] divide-y divide-linha overflow-auto rounded-xl border border-linha">
              {prontos.map((d) => {
                const Pl = PLATAFORMA[d.plataforma] ?? PLATAFORMA.outro
                const n = arquivosDe(d).length
                const tam = d.tamanho ?? (n > 1 ? d.bytes_total : undefined)
                const info = [n > 1 ? `${n} vídeos` : d.duracao != null ? mmss(d.duracao) : null, tam ? bytes(tam) : null, relativo(d.criado)].filter(Boolean).join(' · ')
                const ativo = !!marcados?.has(d.id)
                return (
                  <li key={d.id}>
                    <label className={cx('flex cursor-pointer items-center gap-3 px-3.5 py-2.5 transition-colors', ativo ? 'bg-painel2/70' : 'hover:bg-painel2/50')}>
                      <input type="checkbox" checked={ativo} onChange={() => alternar(d.id)} className="h-4 w-4 shrink-0 accent-[rgb(var(--primario))]"
                        aria-label={`Adicionar ${d.titulo}`} />
                      <span className="relative h-[42px] w-[74px] shrink-0 overflow-hidden rounded-md bg-painel2"><Miniatura src={d.miniatura_url} className="h-full w-full" /></span>
                      <span className="min-w-0 flex-1">
                        <span className="line-clamp-2 text-[14px] font-medium leading-5" title={d.titulo}>{d.titulo}</span>
                        <span className="num mt-0.5 flex flex-wrap items-center gap-x-1.5 gap-y-1 text-[12px] text-texto3">
                          <Pl.icone className="h-3.5 w-3.5 shrink-0" style={{ color: Pl.cor }} /><span>{info}</span>
                          {jaEsta(d) ? <Selo cor="verde" icone={Check} className="ml-1">Já está no Estúdio</Selo>
                            : d.lote ? <Selo icone={Layers} titulo={`Este download já foi usado no lote “${nomeDoLote(d.lote)}”`} className="ml-1 h-auto min-h-[22px] whitespace-normal py-0.5">Já usado no lote “{nomeDoLote(d.lote)}”</Selo> : null}
                        </span>
                      </span>
                    </label>
                  </li>
                )
              })}
            </ul>
          </>
        )}
      </div>
      <div className="flex items-center justify-between gap-3 border-t border-linha px-5 py-3.5">
        <span className="text-[12px] text-texto3">{prontos.length > 0 && 'Você escolhe a ordem na lista do Estúdio.'}</span>
        <span className="flex gap-2">
          <Botao variante="fantasma" onClick={fechar}>Cancelar</Botao>
          <Botao variante="primario" icone={Plus} disabled={!escolhidos.length}
            onClick={() => { adicionar(escolhidos.map(paraOEstudio)); fechar() }}>
            {escolhidos.length ? `Adicionar ${plural(nVideos, 'vídeo', 'vídeos')}${tamTotal ? ` · ${bytes(tamTotal)}` : ''}` : 'Adicionar'}
          </Botao>
        </span>
      </div>
    </Modal>
  )
}

export default function Estudio() {
  // "Começar do zero" remonta a tela inteira (estado limpo, padrões das Configurações de novo)
  const [vez, setVez] = useState(0)
  return <EstudioTela key={vez} recomecar={() => setVez((v) => v + 1)} />
}

function EstudioTela({ recomecar }: { recomecar: () => void }) {
  useTrilha([{ rotulo: 'Criar' }, { rotulo: 'Estúdio' }])
  const nav = useNavigate()
  const toast = useToast()
  const confirmar = useConfirmar()
  // rascunho desta aba (sessionStorage): volta a escolha ao sair e voltar para o Estúdio
  const [inicial] = useState(lerRascunho)
  const [continuando] = useState(() => !!inicial && temEscolha(inicial))
  const [busca] = useSearchParams()
  const local = useLocation()
  const { dados: config, recarregar: atualizarConfig } = useDados(api.config)
  const { dados: aparencia, erro: erroAparencia, recarregar: recarregarAparencia } = useDados(api.aparencia)
  const { sistema } = useApp()
  const canais = useCanais()
  const [canalEscolhido, setCanal] = useState<string | null>(inicial?.canal || null)
  const canal = canalEscolhido ?? canais.dados?.padrao ?? ''
  // 1.7.2: o que o tipo do canal mostra (privacidade de passageiro e placas, rótulos dos layouts) e as regras do lote
  const canalObj = canais.canalDe(canal)
  const recursos = recursosDo(canalObj)
  // canal lembrado que não existe mais: volta para o padrão
  useEffect(() => {
    if (canalEscolhido && canais.dados && !canais.dados.canais.some((c) => c.id === canalEscolhido)) setCanal(null)
  }, [canais.dados, canalEscolhido])
  // só as referências DESTE canal (as de um canal nunca entram nos cortes de outro)
  const { dados: refs } = useDados(() => (canal ? api.referencias(canal) : Promise.resolve(undefined)), [canal])

  const [passo, setPasso] = useState(() => (inicial?.fontes.some((f) => f.estado === 'pronto') ? Math.min(2, Math.max(0, inicial.passo | 0)) : 0))
  // ao trocar de passo, volta ao topo da área de conteúdo (senão o passo novo abre no meio da página)
  const primeiroPasso = useRef(true)
  useEffect(() => {
    if (primeiroPasso.current) { primeiroPasso.current = false; return }
    document.getElementById('conteudo')?.scrollTo({ top: 0, behavior: 'smooth' })
  }, [passo])
  const [modo, setModo] = useState<Modo>(inicial?.modo ?? 'cortes')
  const [formatoEdicao, setFormatoEdicao] = useState<Formato>(inicial?.formatoEdicao ?? 'horizontal')
  // 1.4.1: de onde vem o áudio da edição completa e o tipo do vídeo (conversa, vlog, narração por cima)
  const [audioEd, setAudioEd] = useState<EscolhaAudio>(ESCOLHA_PADRAO)
  const [fontes, setFontes] = useState<Fonte[]>(() => inicial?.fontes ?? [])
  const fontesAgora = useRef(fontes)
  fontesAgora.current = fontes
  const fontesRef = useRef(fontes)
  fontesRef.current = fontes
  const [textoLinks, setTextoLinks] = useState(inicial?.textoLinks ?? '')
  const [pasta, setPasta] = useState(inicial?.pasta ?? '')
  // 1.7.2: sem escolha, o enquadramento é o padrão do tipo do canal (Podcast/entrevista: Duas pessoas)
  const [layoutEscolha, setLayout] = useState<Enquadramento | null>(inicial?.layout ?? null)
  const layout: Enquadramento = layoutEscolha ?? (canalObj?.tipo === 'podcast' ? 'duplo' : 'auto')
  const [duracao, setDuracao] = useState<number | null>(inicial?.duracao ?? null)
  const [quantidade, setQuantidade] = useState(inicial?.quantidade ?? 5)
  const [qualidade, setQualidade] = useState<Qualidade>(inicial?.qualidade ?? '1080p')
  // 1.6.3: PC mais simples (poucos núcleos/memória, teste lento ou modo PC leve): a edição completa começa em 1080p
  // (1440p leva uns 75% a mais para gerar, o que num PC fraco vira horas)
  const { dados: infoPC } = useDados(() => apiPC.pc().catch(() => undefined))
  const pcFraco = !!config?.pc_leve || !!infoPC && (infoPC.modesto || !!infoPC.sugerir_pc_leve || infoPC.primeiros_passos.pc_lento)
  // trocar o modo muda a qualidade padrão (só quando a pessoa troca; o rascunho volta como estava)
  const modoAntes = useRef(modo)
  useEffect(() => {
    if (modoAntes.current === modo) return
    modoAntes.current = modo
    setQualidade(modo === 'edicao' && !pcFraco ? '1440p' : '1080p')
  }, [modo]) // eslint-disable-line react-hooks/exhaustive-deps
  const [acesso, setAcesso] = useState<AcessoClaude>(inicial?.acesso ?? 'assinatura')
  const [whisper, setWhisper] = useState<ModeloWhisper>(inicial?.whisper ?? 'large-v3-turbo')
  const [refsEscolhidas, setRefsEscolhidas] = useState<string[] | null>(inicial?.refsEscolhidas ?? null)
  const [desfocar, setDesfocar] = useState(inicial?.desfocar ?? false)
  const [encenada, setEncenada] = useState(inicial?.encenada ?? false)
  /** 1.6.1 (L4): começa sozinho à noite (fila da noite) em vez de agora */
  const [aNoite, setANoite] = useState(false)
  /** 1.6.2: "Analisar e gerar à noite": de manhã os vídeos já estão prontos (aprovados pelo app) */
  const [aNoiteGerar, setANoiteGerar] = useState(false)
  const oferecerAbrirComWindows = useOferecerAbrirComWindows()
  // placas: o padrão vem do canal; null = a pessoa não mexeu
  const [placasEscolha, setPlacasEscolha] = useState<boolean | null>(inicial?.placas ?? null)
  const [placasCanal, setPlacasCanal] = useState<boolean | null>(null)
  useEffect(() => {
    if (!canal) return
    let vivo = true
    api.opcoesCanal(canal).then((r) => vivo && setPlacasCanal(!!r.opcoes.desfocar_placas)).catch(() => vivo && setPlacasCanal(null))
    return () => { vivo = false }
  }, [canal])
  const placas = placasEscolha ?? placasCanal ?? false
  // 1.7.2: canal com "Esconder nomes" desligado: nenhum nome leva bipe (o interruptor de gente conhecida não muda nada)
  const nomesSemBipeCanal = useOpcoesCanal(canal)?.ocultar_nomes === false
  const [pedido, setPedido] = useState(inicial?.pedido ?? '')
  // abaixo de 1366 px de largura, o celular da prévia fica recolhido num resumo
  const [estreita, setEstreita] = useState(() => window.matchMedia('(max-width: 1365px)').matches)
  const [previaAberta, setPreviaAberta] = useState(false)
  useEffect(() => {
    const m = window.matchMedia('(max-width: 1365px)')
    const f = () => setEstreita(m.matches)
    m.addEventListener('change', f)
    return () => m.removeEventListener('change', f)
  }, [])
  const [nome, setNome] = useState(inicial?.nome ?? '')
  const [enviando, setEnviando] = useState(false)
  const [arrastando, setArrastando] = useState(false)
  const contaArraste = useRef(0)
  const [escolhendoPasta, setEscolhendoPasta] = useState<false | 'videos' | 'pasta'>(false)
  const [destaque, setDestaque] = useState<string | null>(null)
  const [outrasAbertas, setOutrasAbertas] = useState<boolean | null>(inicial?.outrasAbertas ?? null)
  const [janelaDownloads, setJanelaDownloads] = useState(false)
  const inputArquivo = useRef<HTMLInputElement>(null)
  // lista "Vídeos e ordem": os vídeos de cada pasta/arquivo do PC, marcados e na ordem em que entram no lote
  const [videos, setVideos] = useState<VideoOrdem[]>(() => inicial?.videos ?? [])
  const videosAgora = useRef(videos)
  videosAgora.current = videos
  /** Ordem em que a janela "Escolher vídeos" devolveu os arquivos: cada um é lido à parte e as respostas chegam embaralhadas. */
  const ordemEscolha = useRef(new Map<string, number>())
  if (!ordemEscolha.current.size) (inicial?.fontes ?? []).filter((f) => f.solto).forEach((f, i) => ordemEscolha.current.set(f.chave, i + 1))   // saiu da tela no meio da leitura
  const [listas, setListas] = useState<Record<string, 'carregando' | 'pronto' | 'erro'>>({})
  const pedidos = useRef(new Set<string>())
  /** Pastas/arquivos que vieram do rascunho: na primeira leitura, confere se ainda existem e tira da lista o que sumiu. */
  const revalidar = useRef(new Set((inicial?.fontes ?? []).filter((f) => f.tipo !== 'link' && f.estado === 'pronto').map((f) => f.chave)))
  /** Vindo de "Baixar mídia" com a pasta: marca só os arquivos daquele download (os outros aparecem desmarcados). */
  const marcarSo = useRef<Record<string, Set<string>>>({})
  const avaliador: Avaliador = acesso === 'offline' ? 'heuristica' : 'claude'
  const situacao = situacaoClaude(acesso, sistema?.claude ? { ...sistema.claude, tem_chave: config?.tem_chave ?? sistema.claude.tem_chave } : undefined)

  // valores padrão vindos das configurações (com rascunho: só o que mudou lá desde então)
  // 1.8.1: compara com a última configuração vista: trocar o modelo aqui mesmo não pode desfazer o que a pessoa já escolheu no lote
  const cfgVista = useRef<BaseConfig | undefined>(inicial?.cfgBase)
  useEffect(() => {
    if (!config) return
    const base = cfgVista.current
    cfgVista.current = config
    const mudou = <K extends keyof BaseConfig>(k: K) => (base ? base[k] !== config[k] : !inicial)
    // (a quantidade segue as regras do lote do CANAL: efeito abaixo)
    if (mudou('whisper_modelo')) setWhisper(config.whisper_modelo)
    if (mudou('desfocar_padrao')) setDesfocar(config.desfocar_padrao)
    if (mudou('acesso_claude')) setAcesso(config.acesso_claude ?? 'assinatura')
  }, [config]) // eslint-disable-line react-hooks/exhaustive-deps
  // 1.7.2: a quantidade segue as regras do lote do canal escolhido (o rascunho guardado vale na 1ª vez)
  const cortesDoCanal = canalObj?.lote?.cortes
  const quantidadeInicial = useRef(inicial?.quantidade != null)
  useEffect(() => {
    if (cortesDoCanal == null) return
    if (quantidadeInicial.current) { quantidadeInicial.current = false; return }
    setQuantidade(cortesDoCanal)
  }, [canal, cortesDoCanal]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (refs && refsEscolhidas === null) setRefsEscolhidas(refs.filter((r) => r.ativa && r.guia && (!r.canal || r.canal === canal)).map((r) => r.id))
  }, [refs, refsEscolhidas]) // eslint-disable-line react-hooks/exhaustive-deps
  // trocou de canal: as referências escolhidas voltam às do canal novo
  const canalAntes = useRef(canal)
  useEffect(() => {
    if (canalAntes.current === canal) return
    canalAntes.current = canal
    setRefsEscolhidas(null)
  }, [canal])

  // guarda o rascunho a cada mudança (com uma pequena espera) e ao sair da tela
  const limpo = useRef(false)
  const rascunho = useRef<Rascunho | null>(null)
  const algoEscolhido = temEscolha({ fontes, textoLinks, pasta, nome })
  useEffect(() => {
    const guardar = fontes
      .filter((f) => f.estado === 'pronto' || (f.naoEncontrado && f.caminho))   // envio em andamento ou com erro não volta
      .map(({ cancelar, progresso, ...f }) => (void cancelar, void progresso, f))
    const cfgBase: BaseConfig | undefined = config
      ? { cortes_por_lote: config.cortes_por_lote, whisper_modelo: config.whisper_modelo, desfocar_padrao: config.desfocar_padrao, acesso_claude: config.acesso_claude }
      : inicial?.cfgBase
    rascunho.current = {
      v: 1, canal, passo, modo, formatoEdicao, fontes: guardar, textoLinks, pasta, layout: layoutEscolha, duracao, quantidade, qualidade, acesso, whisper,
      refsEscolhidas, desfocar, encenada, placas: placasEscolha, pedido, nome, videos, outrasAbertas, cfgBase,
    }
    const t = setTimeout(() => { if (!limpo.current) gravarRascunho(rascunho.current) }, 250)
    return () => clearTimeout(t)
  }, [canal, passo, modo, formatoEdicao, fontes, textoLinks, pasta, layoutEscolha, duracao, quantidade, qualidade, acesso, whisper, refsEscolhidas, desfocar, encenada, placasEscolha, pedido, nome, videos, outrasAbertas, config]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => { if (!limpo.current && rascunho.current) gravarRascunho(rascunho.current) }, [])

  async function comecarDoZero() {
    if (fontes.length && !(await confirmar({
      titulo: 'Começar do zero?',
      texto: 'Os vídeos escolhidos saem da lista e as opções voltam ao padrão. Nada é apagado do seu PC.',
      confirmar: 'Começar do zero',
    }))) return
    fontes.forEach((f) => f.cancelar?.())
    limpo.current = true
    gravarRascunho(null)
    recomecar()
  }

  /** Acrescenta downloads (ou vídeos de um lote) às origens, sem tirar o que já estava escolhido.
   *  Com a pasta: lista a pasta inteira e deixa marcados só os arquivos que vieram (os outros aparecem desmarcados). */
  function acrescentarDownloads(itens: { arquivos: string[]; pasta?: string }[]) {
    const porPasta = new Map<string, string[]>()
    for (const it of itens) {
      const arquivos = it.arquivos.filter(Boolean)
      if (it.pasta?.trim()) porPasta.set(it.pasta.trim(), [...(porPasta.get(it.pasta.trim()) ?? []), ...arquivos])
      else arquivos.forEach((a) => adicionarCaminho(a))
    }
    for (const [p, arquivos] of porPasta) {
      const chave = `p:${p}`
      if (arquivos.length) marcarSo.current[chave] = new Set([...(marcarSo.current[chave] ?? []), ...arquivos.map(normal)])
      if (fontesRef.current.some((f) => f.chave === chave)) {
        // a pasta já estava na lista: lê de novo para trazer os arquivos novos e marcar os que vieram
        pedidos.current.delete(chave)
        setFontes((l) => [...l])
        realcar(chave)
      } else adicionarCaminho(p)
    }
  }

  // vídeos vindos de "Baixar mídia" (ou de "Juntar outro vídeo" no lote): acrescenta ao que já estava escolhido
  useEffect(() => {
    const st = local.state as { arquivo?: string; arquivos?: string[]; pasta?: string; modo?: Modo; canal?: string } | null
    const arquivos = (st?.arquivos ?? []).filter(Boolean)
    const um = st?.arquivo || busca.get('arquivo')
    if (st?.pasta || arquivos.length) acrescentarDownloads([{ arquivos, pasta: st?.pasta }])
    else if (um) adicionarCaminho(um)
    const m = st?.modo || (busca.get('modo') as Modo | null)
    if (m === 'edicao' || m === 'cortes') setModo(m)
    if (st?.canal) setCanal(st.canal)
    // já usado: tira da URL/histórico para não acrescentar de novo ao recarregar a página
    if (st || busca.has('arquivo') || busca.has('modo')) {
      const resto = new URLSearchParams(busca)
      resto.delete('arquivo')
      resto.delete('modo')
      nav({ pathname: local.pathname, search: resto.toString() ? `?${resto}` : '' }, { replace: true, state: null })
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // cada pasta/arquivo do PC pronto vira itens da lista "Vídeos e ordem" (ordem natural pelo nome; novos vão para o fim)
  useEffect(() => {
    for (const f of fontes) {
      if (f.tipo === 'link' || f.estado !== 'pronto' || !f.caminho || pedidos.current.has(f.chave)) continue
      const chave = f.chave
      pedidos.current.add(chave)
      setListas((l) => ({ ...l, [chave]: 'carregando' }))
      api.pastaVideos(f.caminho).then((itens) => {
        if (!pedidos.current.has(chave)) return   // tirada da lista enquanto lia
        const so = marcarSo.current[chave]
        delete marcarSo.current[chave]
        const usarSo = !!so && itens.some((i) => so.has(normal(i.caminho)))
        const conferir = revalidar.current.delete(chave)
        setVideos((v) => {
          const achados = new Set(itens.map((i) => normal(i.caminho)))
          // rascunho: o que não está mais na pasta sai da lista; o resto mantém a marcação e a ordem
          const frescos = new Map(itens.map((i) => [normal(i.caminho), i]))
          let base = conferir
            ? v.filter((x) => x.origem !== chave || achados.has(normal(x.caminho)))
              .map((x) => (x.origem === chave ? { ...x, ...frescos.get(normal(x.caminho)), origem: x.origem, marcado: x.marcado } : x))
            : v
          if (usarSo) base = base.map((x) => (so!.has(normal(x.caminho)) && !x.marcado ? { ...x, marcado: true } : x))
          const ja = new Set(base.map((x) => normal(x.caminho)))
          const novos = itens.filter((i) => !ja.has(normal(i.caminho)))
            .map((i) => ({ ...i, origem: chave, marcado: usarSo ? so!.has(normal(i.caminho)) : true }))
          // escolhido na janela: entra antes do primeiro que foi escolhido depois dele; o que já estava na lista não se mexe
          const vez = ordemEscolha.current.get(chave)
          const onde = vez === undefined ? -1 : base.findIndex((x) => (ordemEscolha.current.get(x.origem) ?? -1) > vez)
          return onde < 0 ? [...base, ...novos] : [...base.slice(0, onde), ...novos, ...base.slice(onde)]
        })
        setListas((l) => ({ ...l, [chave]: 'pronto' }))
        if (f.tipo === 'pasta') {
          const dur = itens.every((i) => i.duracao != null) ? itens.reduce((t, i) => t + (i.duracao ?? 0), 0) : undefined
          const ehArquivo = itens.length === 1 && normal(itens[0].caminho) === normal(f.caminho!)
          setFontes((l) => l.map((x) => (x.chave === chave ? {
            ...x, nVideos: itens.length, duracao: dur ?? x.duracao,
            detalhe: ehArquivo ? x.detalhe : `Pasta no PC · ${plural(itens.length, 'vídeo', 'vídeos')}`,
          } : x)))
        }
      }).catch((e) => {
        if (!pedidos.current.has(chave)) return
        revalidar.current.delete(chave)
        delete marcarSo.current[chave]
        setListas((l) => ({ ...l, [chave]: 'erro' }))
        // a mesma conferência de quando se adiciona um caminho: não existe mais no PC
        if (e instanceof ErroApi && e.status >= 400 && e.status < 500 && /n[ãa]o encontrei/i.test(e.message)) {
          setVideos((v) => v.filter((x) => x.origem !== chave))
          setFontes((l) => l.map((x) => (x.chave === chave ? {
            ...x, estado: 'erro', naoEncontrado: true,
            erro: 'Foi apagado ou mudou de lugar. Tire da lista ou adicione de novo.',
          } : x)))
          return
        }
        setFontes((l) => l.map((x) => (x.chave === chave ? { ...x, detalhe: `Não consegui listar os vídeos (${e.message}). Ela entra inteira, em ordem pelo nome.` } : x)))
      })
    }
  }, [fontes])

  function realcar(chave: string) {
    setDestaque(chave)
    setTimeout(() => document.getElementById(`fonte-${chave}`)?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }), 60)
    setTimeout(() => setDestaque((d) => (d === chave ? null : d)), 1300)
  }

  /** Fonte com erro (cartão tirado, arquivo que mudou de lugar) escolhida outra vez: sai o erro e entra de novo. */
  function lerDeNovo(caminho: string) {
    if (!fontesAgora.current.some((x) => x.caminho === caminho && x.estado === 'erro')) return
    pedidos.current.delete(`p:${caminho}`)
    setFontes((f) => f.filter((x) => !(x.caminho === caminho && x.estado === 'erro')))
  }

  async function escolherVideos() {
    setEscolhendoPasta('videos')
    try {
      const escolhidos = (await api.escolherVideos()).caminhos
      if (!escolhidos.length) return
      // já está na lista (veio numa pasta ou foi escolhido antes): só marca; é assim que se traz a pasta, desmarca tudo e pega um
      const naLista = new Map(videosAgora.current.map((x) => [normal(x.caminho), x.marcado]))
      const repetidos = new Set(escolhidos.map(normal).filter((c) => naLista.has(c)))
      const caminhos = escolhidos.filter((c) => !repetidos.has(normal(c)))
      if (repetidos.size) {
        const desmarcados = [...repetidos].filter((c) => !naLista.get(c)).length
        if (desmarcados) {
          setVideos((v) => v.map((x) => (repetidos.has(normal(x.caminho)) ? { ...x, marcado: true } : x)))
          toast.ok(`${plural(desmarcados, 'vídeo que já estava na lista foi marcado', 'vídeos que já estavam na lista foram marcados')}.`)
        } else if (!caminhos.length) toast.info(repetidos.size === 1 ? 'Esse vídeo já está na lista.' : 'Esses vídeos já estão na lista.')
        else toast.info(`${plural(repetidos.size, 'vídeo já estava', 'vídeos já estavam')} na lista.`)
      }
      const lendo = caminhos.filter((c) => fontesAgora.current.some((x) => x.caminho === c && x.estado !== 'erro'))
      if (lendo.length) toast.info(lendo.length === 1 ? 'Esse vídeo já está sendo lido.' : 'Esses vídeos já estão sendo lidos.')
      const caminhosNovos = caminhos.filter((c) => !lendo.includes(c))
      if (!caminhosNovos.length) return
      const base = Math.max(0, ...ordemEscolha.current.values()) + 1
      caminhosNovos.forEach((c, i) => { ordemEscolha.current.set(`p:${c}`, base + i); lerDeNovo(c) })
      setFontes((f) => [...f, ...caminhosNovos.filter((c) => !f.some((x) => x.caminho === c)).map<Fonte>((c) => ({
        chave: `p:${c}`, tipo: 'pasta', solto: true, rotulo: c.split(/[\\/]/).pop() || c, detalhe: `Vídeo no PC · ${c}`, caminho: c, estado: 'pronto' }))])
      if (caminhos.length === 1) realcar(`p:${caminhos[0]}`)
    } catch (e) {
      toast.erro(e)
    } finally {
      setEscolhendoPasta(false)
    }
  }

  async function escolherPasta() {
    setEscolhendoPasta('pasta')
    try {
      const r = await api.escolherPasta()
      if (!r.caminho) return
      if (r.videos === 0) {
        toast.info('Essa pasta não tem vídeos (MP4, MOV, MKV).')
        return
      }
      adicionarCaminho(r.caminho, `Pasta no PC · ${plural(r.videos, 'vídeo', 'vídeos')}`, r.videos, r.minutos ? r.minutos * 60 : undefined)
    } catch (e) {
      toast.erro(e)
    } finally {
      setEscolhendoPasta(false)
    }
  }

  function adicionarCaminho(c: string, detalhe?: string, nVideos?: number, duracao?: number) {
    const caminho = c.trim().replace(/^"|"$/g, '')
    if (!caminho) return
    if (!/^([a-zA-Z]:[\\/]|\\\\|\/)/.test(caminho)) {
      toast.erro('Cole o caminho completo, começando pela letra do disco. Ex.: D:\\Videos\\gravacao_hoje')
      return
    }
    const nomeFinal = caminho.split(/[\\/]/).filter(Boolean).pop() || caminho
    const ehArquivo = /\.(mp4|mov|mkv|webm|m4v|avi)$/i.test(caminho)
    lerDeNovo(caminho)
    setFontes((f) => f.some((x) => x.caminho === caminho) ? f : [...f, {
      chave: `p:${caminho}`, tipo: 'pasta', rotulo: nomeFinal, detalhe: detalhe ?? `${ehArquivo ? 'Arquivo' : 'Pasta'} no PC · ${caminho}`,
      caminho, estado: 'pronto', nVideos, duracao,
    }])
    realcar(`p:${caminho}`)
    setPasta('')
  }

  function adicionarLinks() {
    const linhas = textoLinks.split(/\s+/).map((l) => l.trim()).filter(Boolean)
    const ruins = linhas.filter((l) => !ehLink(l))
    const bons = linhas.filter(ehLink)
    setFontes((f) => [...f, ...bons.filter((u) => !f.some((x) => x.url === u)).map<Fonte>((u) => {
      const p = detectarPlataforma(u) ?? 'outro'
      return { chave: `l:${u}`, tipo: 'link', rotulo: PLATAFORMA[p].nome, detalhe: u, url: u, estado: 'pronto' }
    })])
    setTextoLinks(ruins.join('\n'))
    if (ruins.length) toast.erro(`${ruins.length === 1 ? 'Um link não parece válido' : `${ruins.length} links não parecem válidos`}. Eles precisam começar com https://`)
  }

  function enviar(arquivos: FileList | File[]) {
    for (const arq of Array.from(arquivos)) {
      if (!/^video\//.test(arq.type) && !/\.(mp4|mov|mkv|webm|m4v)$/i.test(arq.name)) {
        toast.erro(`"${arq.name}" não é um vídeo.`)
        continue
      }
      const chave = `a:${arq.name}:${arq.size}:${Math.random()}`
      const { promessa, cancelar } = api.enviarVideo(arq, (p) =>
        setFontes((f) => f.map((x) => (x.chave === chave ? { ...x, progresso: p } : x))))
      setFontes((f) => [...f, { chave, tipo: 'arquivo', rotulo: arq.name, detalhe: bytes(arq.size), estado: 'enviando', progresso: 0, cancelar }])
      realcar(chave)
      duracaoDoArquivo(arq).then((d) => { if (d) setFontes((f) => f.map((x) => (x.chave === chave ? { ...x, duracao: d } : x))) })
      promessa
        .then((u) => setFontes((f) => f.map((x) => (x.chave === chave ? { ...x, estado: 'pronto', caminho: u.caminho, progresso: 1 } : x))))
        .catch((e) => setFontes((f) => f.map((x) => (x.chave === chave ? { ...x, estado: 'erro', erro: e.message } : x))))
    }
  }

  const soltos = fontes.filter((f) => f.solto && f.estado === 'pronto')
  function tirar(f: Fonte) {
    f.cancelar?.()
    setFontes((l) => l.filter((x) => x.chave !== f.chave))
    pedidos.current.delete(f.chave)
    delete marcarSo.current[f.chave]
    setVideos((v) => v.filter((x) => x.origem !== f.chave))
    setListas(({ [f.chave]: _, ...resto }) => (void _, resto))
  }

  // Arquivo solto fora da área não deve abrir o vídeo na aba (e perder o formulário).
  useEffect(() => {
    const parar = (e: DragEvent) => e.preventDefault()
    window.addEventListener('dragover', parar)
    window.addEventListener('drop', parar)
    return () => { window.removeEventListener('dragover', parar); window.removeEventListener('drop', parar) }
  }, [])

  const prontas = fontes.filter((f) => f.estado === 'pronto')
  const temPasta = fontes.some((f) => f.tipo === 'pasta' && !f.solto)
  const linksProntos = prontas.filter((f) => f.tipo === 'link')
  const locais = prontas.filter((f) => f.tipo !== 'link')
  const lendoLista = locais.some((f) => !listas[f.chave] || listas[f.chave] === 'carregando')
  const semLista = locais.filter((f) => listas[f.chave] === 'erro')   // pasta que não deu para listar: vai inteira
  const usarLista = locais.length > 0 && videos.length > 0
  const marcados = videos.filter((v) => v.marcado)
  const nadaMarcado = usarLista && !lendoLista && !marcados.length && !semLista.length && !linksProntos.length
  // 1.6.3: vídeos já em pé (celular em pé) vão inteiros; o enquadramento só vale para os deitados
  const emPe = useVideosEmPe(videos)
  const comLista = usarLista && !lendoLista && marcados.length > 0 && !linksProntos.length && !semLista.length
  const todosEmPe = comLista && marcados.every((v) => emPe[v.caminho] === true)
  const algunsEmPe = !todosEmPe && marcados.some((v) => emPe[v.caminho] === true)
  // custo estimado da IA: só quando a duração de todos os vídeos escolhidos é conhecida
  const minutosConhecidos = usarLista
    ? (!linksProntos.length && !semLista.length && !lendoLista && marcados.length && marcados.every((v) => v.duracao != null)
      ? marcados.reduce((t, v) => t + (v.duracao ?? 0), 0) / 60 : 0)
    : prontas.length && prontas.every((f) => f.duracao) ? prontas.reduce((t, f) => t + (f.duracao ?? 0), 0) / 60 : 0
  // 1.6.3: pouco vídeo rende poucos cortes (um teste de 2 min saiu com 1 corte só); avisa antes de analisar
  const videoCurto = modo === 'cortes' && quantidade > 1 && minutosConhecidos > 0 && minutosConhecidos < 10
  // 1.7.2: a estimativa segue o lote do canal escolhido (inclusive "Mais sugestões", que pede mais cortes ao Claude)
  const { dados: custo } = useDados(() => (minutosConhecidos && acesso !== 'offline'
    ? api.custoIA(minutosConhecidos, { canal: canal || undefined, cortes: modo === 'cortes' ? quantidade : undefined }) : Promise.resolve(undefined)),
    [Math.round(minutosConhecidos), acesso, canal, quantidade, modo])
  /** 1.8.1: troca o modelo aqui mesmo, sem sair do lote que está sendo montado */
  const [trocandoModelo, setTrocandoModelo] = useState(false)
  const [modeloNovo, setModeloNovo] = useState<string | null>(null)
  async function trocarModelo(m: string) {
    if (m === config?.modelo_claude) { setTrocandoModelo(false); return }
    setModeloNovo(m)
    try {
      await api.salvarConfig({ modelo_claude: m })
      atualizarConfig()
      setTrocandoModelo(false)
      toast.ok('Modelo trocado. Vale para este lote e para os próximos.')
    } catch (e) { toast.erro(e) } finally { setModeloNovo(null) }
  }
  const modeloEscolhido = custo?.modelos.find((m) => m.modelo === config?.modelo_claude) ?? custo?.modelos.find((m) => m.modelo === custo.modelo_atual)
  // "Outras origens" fica aberto até a primeira pasta; depois recolhe (a não ser que a pessoa abra)
  const outrasVisiveis = outrasAbertas ?? !temPasta
  const resumoVideos = (() => {
    if (!prontas.length) return '—'
    if (usarLista && !lendoLista) {
      const partes = [`${marcados.length} de ${plural(videos.length, 'vídeo', 'vídeos')}`]
      if (semLista.length) partes.push(`+ ${plural(semLista.length, 'pasta', 'pastas')}`)
      if (linksProntos.length) partes.push(plural(linksProntos.length, 'link', 'links'))
      return partes.join(' · ')
    }
    const pastas = prontas.filter((f) => f.tipo === 'pasta')
    const semContagem = pastas.filter((f) => f.nVideos == null).length
    const n = prontas.reduce((t, f) => t + (f.tipo === 'pasta' ? f.nVideos ?? 0 : 1), 0)
    const partes = []
    if (n) partes.push(plural(n, 'vídeo', 'vídeos'))
    if (pastas.length) partes.push(plural(pastas.length, 'pasta', 'pastas'))
    return n && pastas.length ? `${partes[0]} (${semContagem ? '+ ' : ''}${partes[1]})` : partes.join(' · ')
  })()
  const subindo = fontes.some((f) => f.estado === 'enviando')
  const podeEntrar = acesso === 'assinatura' && !!sistema?.claude.claude_code_instalado && !sistema.claude.claude_code_logado
  const claudeIndisponivel = acesso !== 'offline' && !!situacao && !situacao.ok
  const faltaAudio = modo === 'edicao' ? faltaNaEscolha(audioEd) : null
  const podeAnalisar = prontas.length > 0 && !subindo && !enviando && !claudeIndisponivel && !lendoLista && !nadaMarcado && !faltaAudio
  const formato: Formato = modo === 'edicao' ? formatoEdicao : 'vertical'
  const motivoBloqueio = !prontas.length ? 'Escolha pelo menos um vídeo em Origem.'
    : subindo ? 'Esperando terminar o envio dos arquivos…'
    : lendoLista ? 'Lendo os vídeos da pasta…'
    : nadaMarcado ? 'Marque pelo menos um vídeo em Origem.'
    : faltaAudio ? faltaAudio
    : null
  const refsComGuia = (refs ?? []).filter((r) => r.guia && (!r.canal || r.canal === canal))

  async function analisar() {
    if (!podeAnalisar) return
    // pede uma vez para o Windows avisar quando a análise terminar
    try { if ('Notification' in window && Notification.permission === 'default') void Notification.requestPermission() } catch { /* sem suporte */ }
    setEnviando(true)
    try {
      const { id } = await api.criarLote({
        modo, formato, nome: nome.trim() || undefined,
        links: prontas.filter((f) => f.tipo === 'link').map((f) => f.url!),
        // com a lista carregada: só os vídeos marcados, na ordem da lista (no lugar das pastas)
        caminhos: usarLista ? [...marcados.map((v) => v.caminho), ...semLista.map((f) => f.caminho!)] : locais.map((f) => f.caminho!),
        referencias: (refsEscolhidas ?? []).filter((id) => refsComGuia.some((r) => r.id === id)),
        canal: canal || undefined,
        ...(aNoite ? { quando: aNoiteGerar ? 'noite_gerar' as const : 'noite' as const } : {}),
        opcoes: {
          ...(modo === 'cortes' ? { quantidade, duracao_alvo_s: duracao ?? undefined } : {}),
          qualidade, avaliador, acesso_claude: acesso, whisper, modo: layout, desfocar, cenas_encenadas: encenada,
          ...(acesso !== 'offline' && pedido.trim() ? { pedido: pedido.trim() } : {}),
          ...(usarLista ? { ordem_manual: true } : {}),
          ...(modo === 'edicao' ? opcoesDaEscolha(audioEd) : {}),
          // placas valem em todos os modos (o padrão é do canal)
          desfocar_placas: placas,
        },
      })
      // lote criado: o rascunho já cumpriu o papel
      limpo.current = true
      gravarRascunho(null)
      if (aNoite) await oferecerAbrirComWindows()       // 1.6.2: se o PC reiniciar, a fila volta sozinha
      nav(`/lotes/${encodeURIComponent(id)}`)
    } catch (e) {
      toast.erro(e)
      setEnviando(false)
    }
  }

  // G7 (1.4.1): previsão aprendida com as últimas execuções neste PC (sem histórico: a estimativa grosseira)
  const { dados: previsaoPC } = useDados(() => (minutosConhecidos > 0 ? apiDia.previsao(minutosConhecidos, modo) : Promise.resolve(undefined)),
    [Math.round(minutosConhecidos), modo])
  /** 1.7.7 "Só juntar os vídeos": sem escolha de cenas, o tamanho é a soma dos vídeos e a IA não entra */
  const soJuntar = modo === 'edicao' && audioEd.fonte === 'video' && audioEd.tipo === 'juntar'
  const tamanhoLongo = soJuntar ? (minutosConhecidos > 0 ? `~${duracaoLonga(minutosConhecidos * 60)}` : 'todos os vídeos inteiros')
    : `${config?.duracao_edicao_min ?? 8}–${config?.duracao_edicao_max ?? 15} min`
  const tempoEstimado = useMemo(() => {
    // 1.6.2: "Os dois" gera também a versão curta (até 2:59): o render dela cresce com o vídeo pronto, então é a
    // fração 3 min / duração da longa do render medido; sem histórico, ~1 min por minuto de vídeo pronto (~3 min)
    const osDois = modo === 'edicao' && audioEd.destino === 'os_dois'
    const longaMin = ((config?.duracao_edicao_min ?? 8) + (config?.duracao_edicao_max ?? 15)) / 2
    const extraCurta = osDois ? Math.max(1, Math.round((previsaoPC?.render_s ? previsaoPC.render_s * Math.min(1, 3 / Math.max(longaMin, 3)) : 180) / 60)) : 0
    const curta = osDois ? ` + ~${extraCurta} min para a versão curta` : ''
    if (previsaoPC?.aprendido && previsaoPC.analise_s) {
      const min = Math.max(1, Math.round(previsaoPC.analise_s / 60))
      const render = previsaoPC.render_s ? ` + ~${Math.max(1, Math.round(previsaoPC.render_s / 60))} min para gerar` : ''
      return `~${min} min para analisar${render}${curta} (medido neste PC)`
    }
    // Estimativa grosseira para a RX 6600: transcrição + escolha + prévias, por hora de vídeo.
    const porHora = (whisper === 'large-v3-turbo' ? 9 : 5) + (acesso === 'offline' ? 0.5 : 2) + (modo === 'cortes' ? quantidade * 0.4 : 2)
    return `~${Math.round(porHora)} min por hora de vídeo${curta}`
  }, [whisper, avaliador, modo, quantidade, previsaoPC, audioEd.destino, config?.duracao_edicao_min, config?.duracao_edicao_max]) // eslint-disable-line react-hooks/exhaustive-deps

  // 1.6.1: a versão curta de um 16:9 sai em pé (9:16, seguindo o rosto); com narração por cima mantém o formato
  const curtaEmPe = formatoEdicao === 'vertical' || audioEd.fonte === 'video'
  const resumoSaida = modo === 'cortes'
    ? `${quantidade} cortes${duracao ? ` × ${duracao} s` : ''} · ${qualidade}`
    : audioEd.destino === 'curto'
      ? `1 vídeo de até 2:59 · ${curtaEmPe ? '9:16' : '16:9'} · ${qualidade}`
      : audioEd.destino === 'os_dois'
        ? `1 vídeo de ${tamanhoLongo} (${formatoEdicao === 'horizontal' ? '16:9' : '9:16'}) + versão de até 2:59 (${curtaEmPe ? '9:16' : '16:9'}) · ${qualidade}`
        : `1 vídeo de ${tamanhoLongo} · ${formatoEdicao === 'horizontal' ? '16:9' : '9:16'} · ${qualidade}`

  return (
    <Pagina larga titulo="Estúdio" descricao="Escolha os vídeos do dia, diga o que quer e o app encontra os melhores momentos. Nada sai do seu PC, só a análise com o Claude (se ligada)."
      acoes={(
        <>
          <AjudaEstudio />
          {continuando && <span className="flex items-center gap-1.5 text-[13px] text-texto3" role="status"><History className="h-3.5 w-3.5" />Continuando de onde você parou</span>}
          {algoEscolhido && <Botao variante="fantasma" tam="sm" icone={RotateCcw} onClick={comecarDoZero} title="Tira os vídeos escolhidos e volta as opções ao padrão">Começar do zero</Botao>}
        </>
      )}>
      {janelaDownloads && (
        <JanelaDownloads fechar={() => setJanelaDownloads(false)} adicionar={acrescentarDownloads}
          jaNoEstudio={new Set([...videos.map((v) => normal(v.caminho)), ...fontes.filter((f) => f.caminho).map((f) => normal(f.caminho!))])} />
      )}
      {/* passos */}
      <ol className="mb-6 grid grid-cols-[repeat(3,minmax(0,1fr))_minmax(0,.8fr)] gap-2" aria-label="Passos">
        {PASSOS.map((p, i) => {
          const pendente = i === 1 && !!faltaAudio
          const feito = i < passo && !pendente
          const atual = i === passo
          return (
            <li key={p.titulo} aria-current={atual ? 'step' : undefined}>
              <button type="button" disabled={i > 0 && prontas.length === 0} onClick={() => setPasso(i)}
                className={cx('flex w-full items-center gap-3 rounded-xl border px-3.5 py-2.5 text-left transition-colors disabled:cursor-default',
                  atual ? 'border-primario-borda/60 bg-primario-fundo' : 'border-linha bg-painel hover:enabled:border-linha2')}>
                <span className={cx('num flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-[13px] font-semibold',
                  feito ? 'bg-primario text-primario-texto' : pendente && i < passo ? 'border-2 border-atencao text-atencao' : atual ? 'border-2 border-primario-borda text-primario-claro' : 'border border-linha2 text-texto3')}>
                  {feito ? <Check className="h-4 w-4" strokeWidth={3} /> : pendente && i < passo ? <AlertTriangle className="h-3.5 w-3.5" aria-label="Falta algo" /> : i + 1}
                </span>
                <span className="min-w-0">
                  <span className={cx('block text-[14px] font-medium', atual || feito ? 'text-texto' : 'text-texto2')}>{p.titulo}</span>
                  <span className="block truncate text-[12px] text-texto3">{p.sub}</span>
                </span>
              </button>
            </li>
          )
        })}
        {/* depois da análise a revisão acontece no lote: não é um passo desta tela */}
        <li className="flex items-center gap-3 rounded-xl border border-dashed border-linha2 px-3.5 py-2.5 text-texto3" aria-label="Depois: revisar no lote">
          <Layers className="h-5 w-5 shrink-0" />
          <span className="min-w-0">
            <span className="block text-[13px] font-medium text-texto2">Depois</span>
            <span className="block truncate text-[12px]">Revisar os cortes no lote</span>
          </span>
        </li>
      </ol>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-[minmax(0,1fr)_300px] min-[1366px]:grid-cols-[minmax(0,1fr)_340px] 2xl:grid-cols-[minmax(0,1fr)_380px]">
        <Cartao className="p-6">
          {/* ---------------------------------------------------------- PASSO 1: ORIGEM */}
          {passo === 0 && (
            <div>
              <Bloco titulo="Canal">
                <div className="flex flex-wrap items-center gap-3">
                  {!canais.dados ? (canais.erro && !canais.carregando
                    ? <ErroCarregar compacto className="w-full" titulo="Não consegui carregar os canais" erro={canais.erro} tentar={canais.recarregar} />
                    : <Esqueleto className="h-9 w-64" />) : (
                    <Selecao value={canal} onChange={(e) => setCanal(e.target.value)} className="w-[320px]" aria-label="Canal deste lote">
                      {canais.dados.canais.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}
                    </Selecao>
                  )}
                  <p className="min-w-[220px] flex-1 text-[13px] leading-5 text-texto2">As regras e as referências deste canal guiam os cortes. As de outros canais não entram.</p>
                </div>
              </Bloco>

              <Bloco titulo="O que fazer com os vídeos?">
                <div className="grid grid-cols-2 gap-3">
                  <CartaoOpcao ativo={modo === 'cortes'} onClick={() => setModo('cortes')}>
                    <Smartphone className="mt-0.5 h-5 w-5 shrink-0 text-primario-claro" />
                    <span className="pr-6"><span className="block font-medium">Cortes</span>
                      <span className="mt-0.5 block text-[13px] leading-5 text-texto2">Vídeos curtos em pé para TikTok, Reels, Shorts e Facebook.</span></span>
                  </CartaoOpcao>
                  <CartaoOpcao ativo={modo === 'edicao'} onClick={() => setModo('edicao')}>
                    <Clapperboard className="mt-0.5 h-5 w-5 shrink-0 text-primario-claro" />
                    <span className="pr-6"><span className="block font-medium">Edição completa</span>
                      <span className="mt-0.5 block text-[13px] leading-5 text-texto2">Um vídeo longo para o YouTube, com capítulos.</span></span>
                  </CartaoOpcao>
                </div>
              </Bloco>

              <Bloco titulo="Vídeos">
                <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
                  {/* 1.8.1: a janela de pasta do Windows esconde os vídeos; quem quer ver e pegar um ou alguns usa a outra */}
                  <Botao variante="secundario" icone={FileVideo} disabled={!!escolhendoPasta} carregando={escolhendoPasta === 'videos'} onClick={escolherVideos}
                    title="Você vê os arquivos e pega um ou vários (segure Ctrl ou Shift para marcar vários)">Escolher vídeos…</Botao>
                  <Botao variante="secundario" icone={temPasta ? FolderPlus : FolderOpen} disabled={!!escolhendoPasta} carregando={escolhendoPasta === 'pasta'} onClick={escolherPasta}
                    title={`Traz todos os vídeos da pasta e das que estão dentro. ${DICA_PASTA}`}>{temPasta ? 'Adicionar outra pasta' : 'Escolher pasta…'}</Botao>
                  <Botao variante="secundario" icone={IconeDownload} onClick={() => setJanelaDownloads(true)}
                    title="Escolha entre os vídeos que você baixou em Baixar mídia">Downloads recentes</Botao>
                </div>
                <p className="mt-2 text-[12px] leading-[18px] text-texto3">Celular, câmera ou cartão ligado no PC. As partes de uma mesma gravação da GoPro (GH01, GH02…) se juntam sozinhas.</p>

                {/* "Outras origens": cabeçalho e conteúdo no mesmo cartão */}
                <div className={cx('mt-5 overflow-hidden rounded-xl border transition-colors',
                  outrasVisiveis ? 'border-linha2 bg-painel2/30' : 'border-contorno bg-painel2 hover:border-primario-borda')}>
                  <button type="button" onClick={() => setOutrasAbertas(!outrasVisiveis)} aria-expanded={outrasVisiveis} aria-controls="outras-origens"
                    onDragEnter={() => { if (!outrasVisiveis) setOutrasAbertas(true) }}
                    className={cx('flex min-h-11 w-full items-center gap-3 px-3.5 py-2 text-left transition-colors', outrasVisiveis ? 'bg-painel2/60 hover:bg-painel2' : 'hover:bg-painel3')}>
                    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-painel3 text-primario-claro"><IconeUpload className="h-4 w-4" /></span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-[14px] font-semibold text-texto">Outras origens</span>
                      <span className="block text-[13px] leading-5 text-texto2">Arrastar vídeos, colar links ou o caminho de uma pasta</span>
                    </span>
                    <span className="flex shrink-0 items-center gap-1 text-[13px] font-medium text-texto2">{outrasVisiveis ? 'Recolher' : 'Abrir'}
                      <ChevronDown className={cx('h-4 w-4 transition-transform', outrasVisiveis && 'rotate-180')} /></span>
                  </button>
                  {outrasVisiveis && (
                    <div id="outras-origens" className="border-t border-linha p-4">
                      <div
                        onDragEnter={(e) => { e.preventDefault(); contaArraste.current++; setArrastando(true) }}
                        onDragOver={(e) => e.preventDefault()}
                        onDragLeave={() => { contaArraste.current = Math.max(0, contaArraste.current - 1); if (!contaArraste.current) setArrastando(false) }}
                        onDrop={(e) => { e.preventDefault(); e.stopPropagation(); contaArraste.current = 0; setArrastando(false); enviar(e.dataTransfer.files) }}
                        className={cx('flex items-center gap-4 rounded-xl border border-dashed p-4 transition-colors',
                          arrastando ? 'border-primario-borda bg-primario-fundo' : 'border-contorno-fino bg-painel2/40')}
                      >
                        <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-painel3 text-primario-claro"><IconeUpload className="h-5 w-5" /></div>
                        <div className="min-w-0 flex-1">
                          <div className="text-[14px] font-medium">Arraste os vídeos para cá</div>
                          <div className="text-[13px] text-texto3">MP4, MOV, MKV ou WEBM, do celular ou da câmera</div>
                        </div>
                        <Botao icone={FileVideo} onClick={() => inputArquivo.current?.click()}>Escolher arquivos</Botao>
                        <input ref={inputArquivo} type="file" accept="video/*,.mkv" multiple hidden onChange={(e) => { if (e.target.files) enviar(e.target.files); e.target.value = '' }} />
                      </div>

                      {/* as duas colunas terminam na mesma linha: os botões "Adicionar" ficam alinhados */}
                      <div className="mt-4 grid grid-cols-2 gap-4">
                        <div className="flex flex-col">
                          <label className="rotulo" htmlFor="links">Links</label>
                          <textarea id="links" className="campo h-[84px] resize-none" value={textoLinks} onChange={(e) => setTextoLinks(e.target.value)}
                            placeholder={'YouTube, TikTok, Instagram ou Google Drive\nUm por linha'}
                            onKeyDown={(e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) adicionarLinks() }} />
                          <div className="mt-auto flex items-center justify-between gap-2 pt-2">
                            <div className="flex min-w-0 gap-1.5">
                              {[...new Set(textoLinks.split(/\s+/).map(detectarPlataforma).filter(Boolean))].map((p) => {
                                const P = PLATAFORMA[p!]
                                return <span key={p} className="flex items-center gap-1 text-[12px] text-texto2"><P.icone className="h-3.5 w-3.5" style={{ color: P.cor }} />{P.nome}</span>
                              })}
                            </div>
                            <Botao tam="sm" icone={Plus} disabled={!textoLinks.trim()} onClick={adicionarLinks}>Adicionar links</Botao>
                          </div>
                        </div>
                        <div className="flex flex-col">
                          <label className="rotulo" htmlFor="pasta">Ou cole o caminho da pasta</label>
                          <input id="pasta" className="campo" value={pasta} onChange={(e) => setPasta(e.target.value)}
                            onKeyDown={(e) => e.key === 'Enter' && adicionarCaminho(pasta)} placeholder="D:\Videos\gravacao_hoje" spellCheck={false} />
                          <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">Copie da barra de endereço do Explorador. Vídeos do celular no cabo USB não aparecem como pasta: copie os vídeos do celular para uma pasta do D: antes.</p>
                          <div className="mt-auto flex justify-end pt-2">
                            <Botao tam="sm" icone={FolderOpen} disabled={!pasta.trim()} onClick={() => adicionarCaminho(pasta)}>Adicionar pasta</Botao>
                          </div>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              </Bloco>

              <Bloco titulo={fontes.length ? `Escolhidos (${fontes.length})` : 'Escolhidos'}>
                {fontes.length === 0 ? (
                  <p className="rounded-xl bg-painel2/50 px-4 py-5 text-center text-[13px] text-texto3">Nenhum vídeo ainda. Escolha vídeos ou uma pasta aqui em cima, ou arraste e cole links em “Outras origens”.</p>
                ) : (
                  <ul className="divide-y divide-linha overflow-hidden rounded-xl border border-linha">
                    {soltos.length > 3 && (
                      <li className="flex items-center gap-3 bg-painel2/40 px-3.5 py-2.5">
                        <FileVideo className="h-4 w-4 shrink-0 text-texto2" />
                        <div className="min-w-0 flex-1">
                          <div className="truncate text-[14px]">{soltos.length} vídeos escolhidos um a um</div>
                          <div className="truncate text-[12px] text-texto3">Estão na lista “Vídeos e ordem”, logo abaixo</div>
                        </div>
                        <Check className="h-4 w-4 text-sucesso" />
                        <button onClick={() => soltos.forEach(tirar)} aria-label={`Tirar os ${soltos.length} vídeos escolhidos um a um`} title="Tirar da lista"
                          className="rounded-md p-1 text-texto3 hover:bg-painel3 hover:text-texto"><Trash2 className="h-4 w-4" /></button>
                      </li>
                    )}
                    {fontes.filter((f) => soltos.length <= 3 || !soltos.includes(f)).map((f) => {
                      const Icone = f.tipo === 'link' ? PLATAFORMA[detectarPlataforma(f.url!) ?? 'outro'].icone : f.tipo === 'pasta' && !f.solto ? FolderOpen : FileVideo
                      return (
                        <li key={f.chave} id={`fonte-${f.chave}`} className={cx('flex items-center gap-3 bg-painel2/40 px-3.5 py-2.5 transition-shadow', destaque === f.chave && 'ring-1 ring-inset ring-primario-borda/50')}>
                          <Icone className="h-4 w-4 shrink-0 text-texto2" />
                          <div className="min-w-0 flex-1">
                            <div className="truncate text-[14px]">{f.rotulo}</div>
                            {f.estado === 'enviando' ? (
                              <div className="mt-1 flex items-center gap-2">
                                <div className="h-1 flex-1 overflow-hidden rounded-full bg-painel3"><div className="h-full bg-primario shadow-fio transition-[width]" style={{ width: `${(f.progresso ?? 0) * 100}%` }} /></div>
                                <span className="num text-[12px] text-texto2">{Math.round((f.progresso ?? 0) * 100)}%</span>
                              </div>
                            ) : f.estado === 'erro' ? (
                              <div className="truncate text-[12px] text-erro" title={[f.caminho, f.erro].filter(Boolean).join('\n')}>{f.erro}</div>
                            ) : (
                              <div className="truncate text-[12px] text-texto3">{f.detalhe}</div>
                            )}
                          </div>
                          {f.estado === 'pronto' && <Check className="h-4 w-4 text-sucesso" />}
                          {f.naoEncontrado && <Selo cor="vermelho">Não encontrado</Selo>}
                          {f.estado === 'enviando' && <Loader2 className="h-4 w-4 animate-spin text-primario-claro" />}
                          <button onClick={() => tirar(f)} aria-label={`Tirar ${f.rotulo}`} title={f.estado === 'enviando' ? 'Cancelar envio' : 'Tirar da lista'}
                            className="rounded-md p-1 text-texto3 hover:bg-painel3 hover:text-texto">
                            {f.estado === 'enviando' ? <X className="h-4 w-4" /> : <Trash2 className="h-4 w-4" />}
                          </button>
                        </li>
                      )
                    })}
                  </ul>
                )}
                {usarLista && <OrdemVideos videos={videos} mudar={setVideos} carregando={lendoLista} />}
                {!usarLista && lendoLista && (
                  <p className="mt-3 flex items-center gap-2 text-[13px] text-texto3"><Loader2 className="h-4 w-4 animate-spin text-primario-claro" />Lendo os vídeos da pasta…</p>
                )}
                {nadaMarcado && <p className="mt-2 flex items-center gap-1.5 text-[13px] text-atencao"><AlertTriangle className="h-3.5 w-3.5 shrink-0" />Marque pelo menos um vídeo para continuar.</p>}
                {videoCurto && (
                  <Aviso tipo="info" icone={Info} className="mt-3" titulo={`Pouco vídeo: ${duracaoLonga(minutosConhecidos * 60)} no total`}>
                    Devem sair poucos cortes, às vezes só 1. Para os {quantidade} do lote, junte mais vídeos (uns 20 minutos no total).
                  </Aviso>
                )}
              </Bloco>
            </div>
          )}

          {/* ---------------------------------------------------------- PASSO 2: FORMATO */}
          {passo === 1 && (
            <div>
              {modo === 'edicao' && (
                <Bloco titulo="Formato do vídeo final">
                  <div className="grid grid-cols-2 gap-3">
                    <CartaoOpcao ativo={formatoEdicao === 'horizontal'} onClick={() => setFormatoEdicao('horizontal')}>
                      <MonitorPlay className="mt-0.5 h-5 w-5 shrink-0 text-primario-claro" />
                      <span className="pr-6"><span className="block font-medium">Deitado 16:9</span>
                        <span className="mt-0.5 block text-[13px] leading-5 text-texto2">YouTube normal. A cena vai inteira, sem recorte.</span></span>
                    </CartaoOpcao>
                    <CartaoOpcao ativo={formatoEdicao === 'vertical'} onClick={() => setFormatoEdicao('vertical')}>
                      <Smartphone className="mt-0.5 h-5 w-5 shrink-0 text-primario-claro" />
                      <span className="pr-6"><span className="block font-medium">Em pé 9:16</span>
                        <span className="mt-0.5 block text-[13px] leading-5 text-texto2">Vídeo longo para ver no celular. {todosEmPe ? (marcados.length === 1 ? 'O vídeo já está em pé.' : 'Os vídeos já estão em pé.') : 'Escolha o enquadramento abaixo.'}</span></span>
                    </CartaoOpcao>
                  </div>
                </Bloco>
              )}
              {modo === 'edicao' && (
                <Bloco titulo="Áudio e tipo do vídeo" descricao="Muitos vlogs são gravados primeiro e narrados depois; outros vídeos são só a fala da gravação. Escolha como é este.">
                  <EscolhaAudioEdicao valor={audioEd} mudar={setAudioEd}
                    caminhos={usarLista ? [...marcados.map((v) => v.caminho), ...semLista.map((f) => f.caminho!)] : locais.map((f) => f.caminho!)} />
                </Bloco>
              )}
              {formato === 'vertical' && todosEmPe ? (
                <Bloco titulo="Enquadramento">
                  <p className="flex items-center gap-2 rounded-xl bg-painel2/50 px-4 py-3 text-[13px] text-texto2">
                    <Smartphone className="h-4 w-4 shrink-0 text-primario-claro" />
                    {marcados.length === 1 ? 'O vídeo já está em pé: vai inteiro, sem recorte.' : 'Os vídeos já estão em pé: vão inteiros, sem recorte.'}
                  </p>
                </Bloco>
              ) : formato === 'vertical' ? (
                <Bloco titulo="Enquadramento" descricao={algunsEmPe
                  ? 'Como transformar os vídeos deitados em vídeo em pé (os que já estão em pé vão inteiros). Dá para trocar em cada corte depois.'
                  : `Como transformar o vídeo deitado${recursos.motorista ? ' da GoPro' : ''} em vídeo em pé. Dá para trocar em cada corte depois.`}>
                  <div className="grid grid-cols-2 gap-3">
                    {LAYOUTS.map((l0) => {
                      // "Duas pessoas" vale para qualquer canal. Só o canal interno de motorista (o do Danilo) troca o
                      // texto; canal antigo que ficou "podcast" na 1.7.2 continua com "Duas pessoas" recomendado.
                      const podcast = canalObj?.tipo === 'podcast'
                      const l1 = podcast ? { ...l0, recomendado: l0.id === 'duplo' } : l0
                      const l = l1.id === 'duplo' && recursos.motorista ? { ...l1, texto: 'Motorista em cima, passageiro embaixo.' } : l1
                      return (
                      <CartaoOpcao key={l.id} ativo={layout === l.id} onClick={() => setLayout(l.id)}>
                        <MiniLayout id={l.id} />
                        <span className="min-w-0 pr-6">
                          <span className="flex items-center gap-2 font-medium">{l.nome}
                            {l.recomendado && <span className="rounded bg-sucesso/10 px-1.5 text-[12px] font-medium leading-[18px] text-sucesso">Recomendado</span>}</span>
                          <span className="mt-1 block text-[13px] leading-5 text-texto2">{l.texto}</span>
                        </span>
                      </CartaoOpcao>
                    )})}
                  </div>
                </Bloco>
              ) : null}

              {modo === 'cortes' ? (
                <>
                  <Bloco titulo="Duração de cada corte" descricao={(canalObj?.lote?.longos ?? config?.cortes_longos ?? 0) > 0
                    ? `Em "Conforme as regras", ${canalObj?.lote?.longos ?? config?.cortes_longos} dos cortes passam de 1 minuto (monetização do TikTok) e os outros ficam no tamanho que a história pedir.`
                    : 'Em "Conforme as regras", cada corte fica no tamanho que a história pedir (sem corte longo obrigatório neste canal).'}>
                    <div className="flex flex-wrap gap-2">
                      <Ficha ativo={duracao === null} onClick={() => setDuracao(null)}>Conforme as regras</Ficha>
                      {[20, 30, 45, 60, 75, 90].map((s) => <Ficha key={s} ativo={duracao === s} onClick={() => setDuracao(s)}><span className="num">{s} s</span></Ficha>)}
                    </div>
                    {duracao !== null && (
                      <p className="mt-3 text-[12px] leading-[18px] text-texto3">
                        Os cortes saem perto de {duracao} s quando o assunto rende; o app não estica com silêncio.
                        {minutosConhecidos > 0 && minutosConhecidos < 10 && ` Com ${Math.max(1, Math.round(minutosConhecidos))} min de vídeo, cabem uns ${Math.max(1, Math.floor((minutosConhecidos * 60) / Math.max(duracao, 45)))}.`}
                        {duracao < 66 && (canalObj?.lote?.longos ?? 0) > 0 && ' Para monetizar no TikTok, prefira 75 s ou mais.'}
                      </p>
                    )}
                  </Bloco>
                  <Bloco titulo="Quantidade e qualidade">
                    <div className="flex flex-wrap items-center gap-8">
                      <div><div className="rotulo">Quantos cortes</div><Contador valor={quantidade} mudar={setQuantidade} min={1} max={15} sufixo={quantidade === 1 ? 'corte' : 'cortes'} /></div>
                      <div><div className="rotulo">Qualidade</div><Segmentado valor={qualidade} mudar={setQualidade} opcoes={[{ valor: '720p', rotulo: '720p' }, { valor: '1080p', rotulo: '1080p' }, { valor: '1440p', rotulo: '1440p' }]} /></div>
                    </div>
                    {canalObj?.lote && quantidade !== canalObj.lote.cortes && <p className="mt-3 text-[12px] text-texto3">
                      As regras de {canalObj.nome} pedem {canalObj.lote.cortes} por lote{canalObj.lote.horarios.length ? ` (${canalObj.lote.horarios.map((h) => (h.endsWith(':00') ? `${h.slice(0, 2)}h` : h)).join(', ')})` : ''}.</p>}
                    {qualidade === '1440p' && <AvisoQualidade cortes pcFraco={pcFraco} />}
                  </Bloco>
                </>
              ) : (
                <Bloco titulo="Duração e qualidade">
                  <p className="mb-3 text-[13px] text-texto2">{audioEd.destino === 'curto'
                    ? `O vídeo final fica com até 2:59 (Reels, TikTok e Shorts): o app tira os trechos mais fracos, sem acelerar a fala${formatoEdicao === 'horizontal' && curtaEmPe ? '. Sai em pé (9:16), seguindo o rosto' : ''}.`
                    : audioEd.destino === 'os_dois'
                      ? `${soJuntar ? 'O vídeo longo tem todos os vídeos somados' : `O vídeo longo fica entre ${config?.duracao_edicao_min ?? 8} e ${config?.duracao_edicao_max ?? 15} minutos`}; a versão curta, até 2:59${formatoEdicao === 'horizontal' && curtaEmPe ? ', em pé (9:16)' : ''}.`
                      : soJuntar ? 'O vídeo final tem o tamanho de todos os vídeos somados. Nada é cortado.'
                      : `O vídeo final fica entre ${config?.duracao_edicao_min ?? 8} e ${config?.duracao_edicao_max ?? 15} minutos (muda em Configurações).`}</p>
                  <Segmentado valor={qualidade} mudar={setQualidade} opcoes={[{ valor: '720p', rotulo: '720p' }, { valor: '1080p', rotulo: '1080p' }, { valor: '1440p', rotulo: '1440p' }]} />
                  {qualidade === '1440p' && <AvisoQualidade pcFraco={pcFraco} />}
                </Bloco>
              )}
            </div>
          )}

          {/* ---------------------------------------------------------- PASSO 3: ANÁLISE */}
          {passo === 2 && (
            <div>
              <Bloco titulo="Como escolher os momentos">
                <div className="grid grid-cols-3 gap-3">
                  {OPCOES_ACESSO.map((o) => (
                    <CartaoOpcao key={o.id} ativo={acesso === o.id} onClick={() => setAcesso(o.id)} className="flex-col">
                      <o.icone className="h-5 w-5 shrink-0 text-primario-claro" />
                      <span className="pr-6">
                        <span className="block font-medium">{o.nome}</span>
                        <span className={cx('mt-1 inline-block rounded px-1.5 text-[12px] leading-[18px]', o.id === 'offline' ? 'bg-sucesso/10 text-sucesso' : 'bg-painel3 text-texto2')}>{o.selo}</span>
                        <span className="mt-1.5 block text-[13px] leading-5 text-texto2">{o.id === 'api' ? 'Usa a chave colocada em Configurações.' : o.texto}</span>
                      </span>
                    </CartaoOpcao>
                  ))}
                </div>
                {situacao && !situacao.ok && (
                  <Aviso tipo="alerta" icone={AlertTriangle} className="mt-3" acao={podeEntrar ? <BotaoEntrarClaude tam="sm" /> : <Link to="/configuracoes?aba=ia" state={{ voltar: '/estudio' }} className="text-[13px] font-medium text-primario-claro hover:underline">Resolver</Link>}>
                    {situacao.texto}. {acesso === 'assinatura' ? 'Enquanto isso, o lote pode usar “Sem IA”.' : ''}
                  </Aviso>
                )}
                {acesso !== 'offline' && modeloEscolhido && (
                  <p className="mt-3 flex flex-wrap items-center gap-x-2 text-[13px] text-texto2">
                    <span>Modelo: <span className="font-medium text-texto">{partesModelo(modeloEscolhido.nome).nome}</span></span>
                    <span className="text-texto3">·</span>
                    <span className="num">{acesso === 'assinatura' ? 'na assinatura, o uso conta no limite do seu plano' : `custo estimado ${textoCusto(modeloEscolhido.usd)} para ${Math.round(minutosConhecidos)} min de vídeo${modo === 'cortes' && custo?.extras_ia ? `, com ${custo.extras_ia} sugestões extras` : ''}`}</span>
                    <button type="button" onClick={() => setTrocandoModelo(true)} className="text-primario-claro hover:underline">Trocar modelo</button>
                  </p>
                )}
                <Modal aberto={trocandoModelo} fechar={() => setTrocandoModelo(false)} titulo="Modelo do Claude" largura="max-w-2xl">
                  <SeletorModelo custo={custo} valor={modeloNovo ?? config?.modelo_claude ?? ''} acesso={acesso} desativado={!!modeloNovo} mudar={trocarModelo} />
                </Modal>
              </Bloco>

              <Bloco titulo="O que você quer neste vídeo? (opcional)" descricao={`Um pedido só para este lote. O Claude segue isto antes das regras do canal; privacidade, a regra do lote (${textoLote(canalObj)}) e nada de encher linguiça continuam valendo.`}>
                <CampoPedido id="pedido-lote" valor={pedido} mudar={setPedido} desativado={acesso === 'offline'}
                  motivoDesativado="Disponível com o Claude ligado (Configurações › Inteligência)." />
              </Bloco>

              <Bloco titulo="Legendas" descricao="A transcrição roda no seu PC, em português.">
                <div className="grid grid-cols-2 gap-3">
                  <CartaoOpcao ativo={whisper === 'large-v3-turbo'} onClick={() => setWhisper('large-v3-turbo')}>
                    <Sparkles className="mt-0.5 h-5 w-5 shrink-0 text-primario-claro" />
                    <span className="pr-6"><span className="block font-medium">Precisa</span><span className="mt-0.5 block text-[13px] text-texto2">Erra menos as palavras. Recomendada.</span></span>
                  </CartaoOpcao>
                  <CartaoOpcao ativo={whisper === 'small'} onClick={() => setWhisper('small')}>
                    <Gauge className="mt-0.5 h-5 w-5 shrink-0 text-primario-claro" />
                    <span className="pr-6"><span className="block font-medium">Rápida</span><span className="mt-0.5 block text-[13px] text-texto2">Quase o dobro da velocidade; confira as legendas.</span></span>
                  </CartaoOpcao>
                </div>
              </Bloco>

              <Bloco titulo="Referências de estilo" descricao={`Só as do canal ${canais.nomeDe(canal)}: ritmo, ganchos e legendas.`}>
                {!refs ? <Esqueleto className="h-9 w-2/3" /> : refsComGuia.length === 0 ? (
                  <p className="text-[13px] text-texto3">Este canal ainda não tem referências. <Link to={`/referencias?canal=${encodeURIComponent(canal)}`} className="text-primario-claro hover:underline">Cadastrar referências para {canais.nomeDe(canal)}</Link>.</p>
                ) : (
                  <div className="flex flex-wrap gap-2">
                    {refsComGuia.map((r) => {
                      const ativo = (refsEscolhidas ?? []).includes(r.id)
                      return (
                        <Ficha key={r.id} ativo={ativo} onClick={() => setRefsEscolhidas((l) => ativo ? (l ?? []).filter((x) => x !== r.id) : [...(l ?? []), r.id])}>
                          {ativo && <Check className="h-3.5 w-3.5 text-primario-claro" />}{r.nome}
                        </Ficha>
                      )
                    })}
                  </div>
                )}
              </Bloco>

              <Bloco titulo="Privacidade">
                <Interruptor ligado={desfocar} mudar={setDesfocar} rotulo={recursos.motorista ? 'Desfocar passageiros' : 'Desfocar rostos de outras pessoas'}
                  descricao={recursos.motorista ? 'Desfoca todos os rostos menos o de quem está dirigindo. Dá para ligar ou desligar em cada corte depois.'
                    : 'Desfoca todos os rostos menos o de quem fala mais. Dá para ligar ou desligar em cada corte depois.'} />
                {/* 1.7.4: sempre visível, em qualquer canal (sumia ao desligar e não dava para religar); o padrão é o do canal */}
                <Interruptor ligado={placas} mudar={(v) => setPlacasEscolha(v === placasCanal ? null : v)}
                  rotulo={<>Desfocar placas de carro{placasCanal && placasEscolha == null && <span className="ml-2 text-[12px] font-normal text-texto3">padrão do canal</span>}</>}
                  descricao={!recursos.motorista ? PLACAS_PODE_ESCAPAR
                    : `O app procura as placas e desfoca desde o primeiro quadro, em cortes e na edição completa.${modo === 'edicao' ? '' : ' Confira na prévia.'}`} />
                {nomesSemBipeCanal && !recursos.motorista ? (
                  <p className="py-3 text-[13px] leading-5 text-texto2"><span className="font-medium text-texto">Nomes sem bipe (padrão do canal).</span> Em {canais.nomeDe(canal)}, “Esconder nomes” está desligado em Configurações › Canal › Privacidade. Endereço, telefone e CPF continuam sempre com bipe.</p>
                ) : (
                  <Interruptor ligado={encenada} mudar={setEncenada} rotulo={recursos.motorista ? (nomesSemBipeCanal ? 'Cena encenada (novelinha com conhecidos)' : 'Cena encenada / gente conhecida: não bipar nomes') : 'Gente conhecida: não bipar nomes'}
                    descricao={recursos.motorista
                      ? (nomesSemBipeCanal ? 'Os nomes já saem sem bipe neste canal (padrão do canal). Marque nas novelinhas com amigos: o app não cobra autorização de passageiro. Endereço, telefone e CPF continuam sempre com bipe.'
                        : 'Para as novelinhas com amigos: os nomes ditos ficam sem bipe. Endereço, telefone e CPF continuam sempre com bipe.')
                      : 'Para vídeos com amigos ou convidados: os nomes ditos ficam sem bipe. Endereço, telefone e CPF continuam sempre com bipe.'} />
                )}
                <ul className="mt-2 space-y-1.5 rounded-xl border border-linha bg-painel2/40 px-3.5 py-2.5 text-[13px] leading-5 text-texto2">
                  <li className="flex gap-2"><ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-texto3" aria-hidden />
                    <span>{recursos.motorista
                      ? 'Passageiro de verdade (que não é conhecido) só aparece com o rosto à vista se ele autorizou. Na revisão, o app avisa os cortes que pedem autorização.'
                      : 'Quem aparece sem ser do canal só fica com o rosto à vista se autorizou. Na revisão, o app avisa os cortes que falam da vida de outra pessoa.'}</span></li>
                  <li className="flex gap-2"><EyeOff className="mt-0.5 h-4 w-4 shrink-0 text-texto3" aria-hidden />
                    <span>{modo === 'edicao' ? LONGO_SEM_DESFOQUE_A_MAO
                      : <>Precisa desfocar outra coisa (um documento, uma tela)? Na revisão, abra o corte em <span className="font-medium text-texto">Editar › Desfoque</span> e arraste no quadro.</>}</span></li>
                </ul>
              </Bloco>

              <Bloco titulo="Quando processar">
                <Interruptor ligado={aNoite} mudar={setANoite} rotulo="Processar à noite"
                  descricao={`Começa sozinho ${(config?.fila_noite_hora || '01:00').startsWith('01:') ? 'à' : 'às'} ${config?.fila_noite_hora || '01:00'} (com o app aberto; pode fechar a janela). Bom para lote grande: de manhã já está pronto para revisar. A hora muda em Configurações.`} />
                {aNoite && (
                  <div className="ml-1 border-l-2 border-linha2 pl-4">
                    <Interruptor ligado={aNoiteGerar} mudar={setANoiteGerar} rotulo={modo === 'edicao' ? 'E já gerar o vídeo' : 'E já gerar os vídeos'}
                      descricao={modo === 'edicao'
                        ? 'Depois de analisar, o app gera o vídeo com os trechos que a revisão traria. Se algum trecho falar da vida de outra pessoa, ele só analisa e espera você. De manhã: assista antes de postar; dá para revisar e gerar de novo.'
                        : `Depois de analisar, o app aprova sozinho os cortes que a revisão traria marcados (${textoLote(canalObj)}) e gera os vídeos. Nunca aprova o que pede autorização (vida de outra pessoa${recursos.motorista ? ', passageiro' : ''}) nem transmissão com direitos. De manhã: confira antes de postar; dá para revisar e gerar de novo.`} />
                  </div>
                )}
              </Bloco>

              <Bloco titulo="Nome do lote">
                <div>
                  <label className="rotulo" htmlFor="nome">Nome (opcional)</label>
                  <input id="nome" className="campo max-w-sm" value={nome} onChange={(e) => setNome(e.target.value)} placeholder={recursos.motorista ? 'Ex.: corridas de sexta' : 'Ex.: gravação de sexta'} maxLength={40} />
                </div>
              </Bloco>
            </div>
          )}

          {/* navegação dos passos */}
          <div className="mt-2 flex items-center justify-between border-t border-linha pt-5">
            {passo > 0 ? <Botao variante="fantasma" icone={ArrowLeft} onClick={() => setPasso(passo - 1)}>Voltar</Botao> : <span />}
            {passo < 2 ? (
              <span className="flex items-center gap-3">
                {passo === 1 && faltaAudio && <span className="text-[13px] text-atencao">{faltaAudio.replace(/ \(passo Formato\)/, '')}</span>}
                <Botao variante="primario" disabled={prontas.length === 0 || subindo || nadaMarcado || (passo === 1 && !!faltaAudio)} onClick={() => setPasso(passo + 1)}>
                  {subindo ? 'Esperando o envio…' : 'Continuar'} <ArrowRight className="h-4 w-4" />
                </Botao>
              </span>
            ) : (
              <span className="flex items-center gap-3">
                {motivoBloqueio && <span className="text-[13px] text-texto3">{motivoBloqueio}</span>}
                <Botao variante="primario" tam="lg" icone={aNoite ? Moon : Sparkles} disabled={!podeAnalisar} carregando={enviando} onClick={analisar}>{aNoite ? (aNoiteGerar ? 'Analisar e gerar à noite' : 'Pôr na fila da noite') : 'Analisar e encontrar momentos'}</Botao>
              </span>
            )}
          </div>
        </Cartao>

        {/* ---------------------------------------------------------- coluna da prévia */}
        <aside className="h-fit space-y-4 xl:sticky xl:top-6">
          <Cartao className="p-5">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-[14px] font-semibold">{estreita ? 'Resumo do lote' : 'Prévia ao vivo'}</h3>
              <Link to="/aparencia" className="-my-1 -mr-2 inline-flex h-8 items-center whitespace-nowrap rounded-lg px-2 text-[13px] text-primario-claro hover:bg-painel2 hover:underline">Mudar estilo</Link>
            </div>
            {/* abaixo de 1366 px o celular fica recolhido (o formulário precisa do espaço); o resumo continua */}
            {estreita && (
              <button type="button" onClick={() => setPreviaAberta((v) => !v)} aria-expanded={previaAberta}
                className="mb-3 flex h-9 w-full items-center justify-center gap-1.5 rounded-[10px] border border-linha bg-painel2/60 text-[13px] text-texto2 hover:border-linha2 hover:text-texto">
                <Smartphone className="h-4 w-4" />{previaAberta ? 'Recolher a prévia do celular' : 'Ver a prévia do celular'}
                <ChevronDown className={cx('h-3.5 w-3.5 transition-transform', previaAberta && 'rotate-180')} />
              </button>
            )}
            {(!estreita || previaAberta) && (
            <div className="flex justify-center rounded-xl bg-[radial-gradient(circle_at_50%_30%,rgb(var(--primario)/var(--brilho-a)),transparent_70%)] py-2">
              {aparencia ? (
                <PreviaCelular aparencia={aparenciaDaPrevia(aparencia, canalObj?.identidade, config)} modo={layout} horizontal={formato === 'horizontal'}
                  largura={formato === 'horizontal' ? 300 : 240} titulo={modo === 'edicao' ? '' : undefined} motorista={recursos.motorista} />
              ) : erroAparencia ? (
                <ErroCarregar className="w-full border-0 bg-transparent py-8" titulo="Não consegui carregar a prévia" erro={erroAparencia} tentar={recarregarAparencia} />
              ) : <Esqueleto className="h-[320px] w-[186px] rounded-[30px]" />}
            </div>
            )}
            <dl className="mt-4 space-y-2 text-[13px]">
              {[
                ['Canal', canais.nomeDe(canal) || '—'],
                ['Saída', resumoSaida],
                ...(modo === 'edicao' ? [['Tipo do vídeo', resumoEscolha(audioEd)]] : []),
                ['Legendas', soJuntar ? 'Desligada (dá para ligar na revisão)' : `${whisper === 'small' ? 'Rápida' : 'Precisa'} · PT-BR`],
                ['Avaliação', soJuntar ? 'Não usa IA' : claudeIndisponivel && situacao ? situacao.texto : acesso === 'offline' ? 'Sem IA (offline)' : `Claude (${acesso === 'api' ? 'chave' : 'assinatura'})${config?.critico_editorial === false ? '' : ' + revisor'}`],
                ['Vídeos', resumoVideos],
                ['Privacidade', desfocar && placas ? `${recursos.motorista ? 'Passageiros' : 'Rostos'} e placas desfocados` : desfocar ? (recursos.motorista ? 'Passageiros desfocados' : 'Rostos desfocados') : placas ? 'Placas desfocadas' : 'Nada desfocado'],
                ...(nomesSemBipeCanal ? [['Nomes', 'Sem bipe (padrão do canal)']] : encenada ? [['Nomes', recursos.motorista ? 'Sem bipe (cena encenada)' : 'Sem bipe (gente conhecida)']] : []),
                ['Tempo estimado', tempoEstimado],
                ...(aNoite ? [['Quando', `Vai ${aNoiteGerar ? 'analisar e gerar' : 'rodar'} à noite (${config?.fila_noite_hora || '01:00'})`]] : []),
              ].map(([k, v]) => (
                <div key={k} className="flex justify-between gap-4"><dt className="text-texto3">{k}</dt>
                  <dd className={cx('text-right', k === 'Avaliação' && claudeIndisponivel && !soJuntar ? 'text-atencao' : 'text-texto')}>
                    {k === 'Avaliação' && claudeIndisponivel && !soJuntar && <AlertTriangle className="mr-1 inline h-3.5 w-3.5 -translate-y-px" />}{v}</dd></div>
              ))}
            </dl>
            {claudeIndisponivel && situacao && (
              <div className="mt-4 rounded-xl border border-atencao/30 bg-atencao/[0.07] p-3 text-[13px] leading-5">
                <div className="flex gap-2 text-atencao"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" /><span>{situacao.texto}. Sem isso, a análise não começa.</span></div>
                <div className="mt-2.5 flex flex-wrap items-center gap-2 pl-6">
                  {podeEntrar ? <BotaoEntrarClaude tam="sm" /> : <Link to="/configuracoes?aba=ia" state={{ voltar: '/estudio' }} className="text-[13px] font-medium text-primario-claro hover:underline">Resolver</Link>}
                  <Botao tam="sm" onClick={() => setAcesso('offline')}>Usar “Sem IA” desta vez</Botao>
                </div>
              </div>
            )}
            {/* um único botão principal (no fim do passo Análise); aqui só um atalho para quem já está satisfeito com o padrão */}
            {passo < 2 && (
              <Botao className={cx(claudeIndisponivel ? 'mt-3' : 'mt-4', 'w-full')} icone={FastForward} disabled={prontas.length === 0 || subindo || nadaMarcado}
                title="Mantém o formato e as opções padrão e vai direto para o último passo" onClick={() => setPasso(2)}>
                Pular para a análise
              </Botao>
            )}
            {motivoBloqueio && <p className="mt-2 text-center text-[13px] text-texto3">{motivoBloqueio}</p>}
          </Cartao>
        </aside>
      </div>
    </Pagina>
  )
}
