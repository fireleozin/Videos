// Peças da Música (1.5.0) usadas na tela Música e na revisão: tocador único, aviso de risco por canal,
// selo de risco e a escolha da música do lote e de cada corte.
import { useEffect, useState, useSyncExternalStore } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, ChevronRight, FileAudio, Music2, Pause, Play } from 'lucide-react'
import type { EscolhaMusicaCorte, EscolhaMusicaLote } from '../api/types'
import { apiMusica, bibliotecaCompartilhada, rotuloBpm } from '../api/musica'
import type { BibliotecaMusica, Faixa } from '../api/musica'
import { Botao, Deslizante, Interruptor, Segmentado, Selecao, Selo } from './ui'
import { cx } from '../lib/formato'
import { useToast } from './Toast'

// ------------------------------------------------------------------ tocador único (uma música por vez)
let audio: HTMLAudioElement | null = null
let tocando: string | null = null
const ouvintes = new Set<() => void>()
const avisar = () => ouvintes.forEach((f) => f())

function elemento(): HTMLAudioElement {
  if (!audio) {
    audio = new Audio()
    audio.preload = 'none'
    audio.addEventListener('ended', () => { tocando = null; avisar() })
    audio.addEventListener('error', () => { tocando = null; avisar() })
  }
  return audio
}

/** Toca a URL (ou para, se for a que já está tocando). `ate`: para sozinho depois de tantos segundos. */
export function alternarAudio(url: string, ate?: number) {
  const a = elemento()
  if (tocando === url) { a.pause(); tocando = null; avisar(); return }
  a.src = url
  a.currentTime = 0
  tocando = url
  avisar()
  void a.play().catch(() => { tocando = null; avisar() })
  if (ate) {
    const alvo = url
    setTimeout(() => { if (tocando === alvo) { a.pause(); tocando = null; avisar() } }, ate * 1000)
  }
}
export function pararAudio() { if (audio) audio.pause(); tocando = null; avisar() }

export function useTocando(): string | null {
  return useSyncExternalStore((f) => { ouvintes.add(f); return () => { ouvintes.delete(f) } }, () => tocando)
}

/** Para a música ao sair da tela. */
export function usePararAoSair() {
  useEffect(() => () => pararAudio(), [])
}

export function BotaoTocar({ url, rotulo, carregando, onClick, className }:
  { url: string | null; rotulo: string; carregando?: boolean; onClick?: () => void; className?: string }) {
  const atual = useTocando()
  const ativo = !!url && atual === url
  return (
    <button type="button" aria-label={ativo ? `Parar ${rotulo}` : `Ouvir ${rotulo}`} title={ativo ? 'Parar' : 'Ouvir'}
      disabled={!url && !onClick}
      onClick={(e) => { e.stopPropagation(); if (onClick) onClick(); else if (url) alternarAudio(url) }}
      className={cx('inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full border transition-[background-color,border-color,transform] duration-150 active:scale-[.95] disabled:opacity-40',
        ativo ? 'border-primario bg-primario text-primario-texto' : 'border-linha2 bg-painel2 text-texto hover:border-texto3', className)}>
      {carregando ? <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-t-transparent" aria-hidden />
        : ativo ? <Pause className="h-4 w-4" fill="currentColor" /> : <Play className="ml-0.5 h-4 w-4" fill="currentColor" />}
    </button>
  )
}

// ------------------------------------------------------------------ risco de strike
export const TEXTO_RISCO = 'Música de artista baixada do YouTube pode dar strike ou bloqueio por direitos autorais: o vídeo pode ficar sem som, sem monetização ou ser derrubado, e strikes repetidos derrubam o canal. A escolha é sua. Para não correr risco, use as músicas livres (Biblioteca de Áudio do YouTube ou Pixabay).'

export function SeloRisco({ curto }: { curto?: boolean }) {
  return <Selo cor="amarelo" titulo={TEXTO_RISCO}>{curto ? 'Risco' : 'Risco de strike'}</Selo>
}

export function AvisoRiscoMusica({ nomeCanal, aoAceitar, aceitando }: { nomeCanal: string; aoAceitar: () => void; aceitando?: boolean }) {
  return (
    <div role="alert" className="rounded-xl border border-atencao/35 bg-atencao/[0.08] p-4">
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-atencao" aria-hidden />
        <div className="min-w-0 flex-1">
          <h3 className="text-[15px] font-semibold text-texto">Antes de usar música do YouTube no canal {nomeCanal}</h3>
          <p className="mt-1 max-w-[75ch] text-[13px] leading-5 text-texto2">{TEXTO_RISCO}</p>
          <ul className="mt-2 list-disc space-y-0.5 pl-5 text-[13px] leading-5 text-texto2">
            <li>TikTok e Reels costumam só tirar o som; no YouTube vem a reivindicação e, às vezes, o strike.</li>
            <li>O arquivo fica só neste PC, na pasta do app.</li>
            <li>O aviso aparece uma vez por canal. Cada música do YouTube continua marcada com o selo “Risco”.</li>
          </ul>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <Botao variante="primario" carregando={aceitando} onClick={aoAceitar}>Entendi, quero usar mesmo assim</Botao>
            <span className="text-[12px] text-texto3">Prefere sem risco? Veja a aba “Músicas livres”.</span>
          </div>
        </div>
      </div>
    </div>
  )
}

// ------------------------------------------------------------------ escolha na revisão
function useBiblioteca(canal?: string) {
  const [dados, setDados] = useState<BibliotecaMusica | null>(null)
  const [erro, setErro] = useState(false)
  useEffect(() => {
    let vivo = true
    bibliotecaCompartilhada(canal).then((d) => { if (vivo) setDados(d) }).catch(() => { if (vivo) setErro(true) })
    return () => { vivo = false }
  }, [canal])
  return { dados, erro }
}

const prontas = (b: BibliotecaMusica | null) => (b?.faixas ?? []).filter((f) => f.estado === 'pronto' || f.estado === 'analisando')

function rotuloFaixa(f: Faixa) {
  return `${f.titulo} · ${rotuloBpm(f)}`
}

function OpcoesFaixas({ faixas }: { faixas: Faixa[] }) {
  const livres = faixas.filter((f) => !f.risco)
  const yt = faixas.filter((f) => f.risco)
  return (
    <>
      {livres.length > 0 && <optgroup label="Músicas livres (sem risco)">{livres.map((f) => <option key={f.id} value={f.id}>{rotuloFaixa(f)}</option>)}</optgroup>}
      {yt.length > 0 && <optgroup label="Do YouTube (risco de strike)">{yt.map((f) => <option key={f.id} value={f.id}>{rotuloFaixa(f)}</option>)}</optgroup>}
    </>
  )
}

/** Ajuste fino do volume da música em % (-50 a +100), recolhido; a barra marca onde fica o 0 (sem ajuste). */
function AjusteFino({ valor, mudar }: { valor: number; mudar: (v: number) => void }) {
  const [aberto, setAberto] = useState(valor !== 0)
  const MIN = -50, MAX = 100
  const zero = ((0 - MIN) / (MAX - MIN)) * 100
  return (
    <div className="mt-1">
      <button type="button" aria-expanded={aberto} onClick={() => setAberto(!aberto)}
        className="-mx-1 inline-flex h-8 items-center gap-1 rounded-md px-1 text-[13px] text-texto2 hover:text-texto">
        <ChevronRight className={cx('h-3.5 w-3.5 transition-transform', aberto && 'rotate-90')} aria-hidden />
        Ajuste fino{valor !== 0 && <span className="num text-texto">: {valor > 0 ? '+' : ''}{valor}%</span>}
      </button>
      {aberto && (
        <div className="flex items-end gap-2 pb-4">
          <div className="relative min-w-0 flex-1">
            <Deslizante rotulo="Volume da música, além do nível" valor={valor} min={MIN} max={MAX} passo={5}
              sufixo={valor > 0 ? '% a mais' : valor < 0 ? '% (mais baixo)' : '% (sem ajuste)'} mudar={mudar} />
            {/* marca do 0 na barra */}
            <span aria-hidden className="pointer-events-none absolute bottom-[9px] h-3.5 w-0.5 -translate-x-1/2 rounded bg-texto2/70" style={{ left: `${zero}%` }} />
            <span aria-hidden className="pointer-events-none absolute -bottom-3 -translate-x-1/2 text-[11px] text-texto3" style={{ left: `${zero}%` }}>0</span>
          </div>
          {valor !== 0 && <Botao tam="sm" variante="fantasma" onClick={() => mudar(0)}>Zerar</Botao>}
        </div>
      )}
    </div>
  )
}

/** A faixa escolhida para o lote foi apagada da biblioteca (o vídeo sairia sem música)? */
export function useMusicaSumiu(valor?: EscolhaMusicaLote, canal?: string) {
  const { dados } = useBiblioteca(canal)
  return valor?.modo === 'faixa' && !!dados && !dados.faixas.some((f) => f.id === valor.faixa)
}

/** "Música do lote" (revisão): como nas Configurações, sem música ou uma faixa da biblioteca; ritmo e volume. */
export function MusicaDoLote({ valor, mudar, canal, edicao }:
  { valor?: EscolhaMusicaLote; mudar: (v: EscolhaMusicaLote) => void; canal?: string; edicao?: boolean }) {
  const { dados, erro } = useBiblioteca(canal)
  const v: EscolhaMusicaLote = valor ?? { modo: 'config' }
  const faixas = prontas(dados)
  const escolhida = v.modo === 'faixa' ? dados?.faixas.find((f) => f.id === v.faixa) : undefined
  const sumiu = v.modo === 'faixa' && !!dados && !escolhida
  const cfgLigada = !!dados && (edicao ? dados.config.musica_edicao : dados.config.musica_cortes)
  const valorSel = v.modo === 'faixa' ? (v.faixa ?? '') : v.modo
  const temMusica = v.modo === 'faixa' ? !!escolhida : v.modo === 'config' ? cfgLigada : false
  return (
    <section aria-labelledby="musica-lote-titulo" className="mb-3 rounded-xl border border-linha bg-painel px-3.5 py-3">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <h3 id="musica-lote-titulo" className="flex items-center gap-1.5 text-[14px] font-medium text-texto">
          <Music2 className="h-4 w-4 text-texto2" aria-hidden />Música {edicao ? 'do vídeo' : 'do lote'}
        </h3>
        <Selecao aria-labelledby="musica-lote-titulo" className="min-w-[200px] flex-1" value={valorSel}
          onChange={(e) => {
            const x = e.target.value
            if (x === 'config' || x === 'nenhuma') mudar({ ...v, modo: x, faixa: undefined })
            else mudar({ ...v, modo: 'faixa', faixa: x })
          }}>
          <option value="config">{`Como nas Configurações${dados ? (cfgLigada ? ' (com música)' : ' (sem música)') : ''}`}</option>
          <option value="nenhuma">Sem música</option>
          <OpcoesFaixas faixas={faixas} />
          {sumiu && <option value={v.faixa}>Faixa apagada da biblioteca</option>}
        </Selecao>
        {escolhida && <BotaoTocar url={escolhida.arquivo_url} rotulo={escolhida.titulo} />}
        {escolhida?.risco && <SeloRisco />}
      </div>
      {sumiu && <p className="mt-2 text-[12px] text-atencao">Essa faixa foi apagada da biblioteca: o vídeo sai sem música. Escolha outra.</p>}
      {erro && <p className="mt-2 text-[12px] text-texto3">Não consegui carregar a lista de músicas agora.</p>}
      {temMusica && (
        <div className="mt-2 border-t border-linha pt-1.5">
          <Interruptor compacto ligado={!!v.ritmo} mudar={(r) => mudar({ ...v, ritmo: r })} rotulo="Cortar no ritmo"
            descricao="Trocas de cena, pop-ups e zoom caem na batida mais perto (até 0,12 s). Só mexe no silêncio: a fala nunca é cortada." />
          <div className="mt-1 flex flex-wrap items-center justify-between gap-2">
            <span className="text-[14px] text-texto" id="musica-vol">Volume da música</span>
            <div role="group" aria-labelledby="musica-vol">
              <Segmentado tam="sm" valor={v.volume ?? 'medio'} mudar={(x) => mudar({ ...v, volume: x })}
                opcoes={[{ valor: 'baixo', rotulo: 'Baixo' }, { valor: 'medio', rotulo: 'Médio' }, { valor: 'alto', rotulo: 'Alto' }]} />
            </div>
          </div>
          {/* 1.6.1 (M1): ajuste fino por cima do nível (ex.: "+30%"), recolhido; abre sozinho se já tem ajuste */}
          <AjusteFino valor={v.ajuste ?? 0} mudar={(x) => mudar({ ...v, ajuste: x })} />
        </div>
      )}
      <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">
        {temMusica ? (edicao
          ? 'A voz fica sempre por cima: a música abaixa sozinha enquanto alguém fala (também na narração por cima), repete até o fim e some devagar no final. '
          : 'A voz fica sempre por cima: a música abaixa sozinha enquanto alguém fala. Cada corte pode trocar em “Mais ajustes”. ') : ''}
        <Link to="/musica" className="text-primario-claro underline-offset-2 hover:underline">Buscar ou baixar músicas</Link>
      </p>
    </section>
  )
}

/** Música de UM corte ("Mais ajustes"): a do lote, sem música ou outra faixa. */
export function MusicaDoCorte({ id, valor, mudar, canal }:
  { id: string; valor?: EscolhaMusicaCorte; mudar: (v: EscolhaMusicaCorte) => void; canal?: string }) {
  const { dados } = useBiblioteca(canal)
  const v: EscolhaMusicaCorte = valor ?? { modo: 'lote' }
  const faixas = prontas(dados)
  const escolhida = v.modo === 'faixa' ? dados?.faixas.find((f) => f.id === v.faixa) : undefined
  return (
    <div className="mt-2">
      <label className="rotulo" htmlFor={`musica-${id}`}>Música deste corte</label>
      <div className="flex items-center gap-2">
        <Selecao id={`musica-${id}`} className="min-w-0 flex-1" value={v.modo === 'faixa' ? (v.faixa ?? '') : v.modo}
          onChange={(e) => {
            const x = e.target.value
            mudar(x === 'lote' || x === 'nenhuma' ? { modo: x } : { modo: 'faixa', faixa: x })
          }}>
          <option value="lote">A mesma do lote</option>
          <option value="nenhuma">Sem música</option>
          <OpcoesFaixas faixas={faixas} />
          {v.modo === 'faixa' && dados && !escolhida && <option value={v.faixa}>Faixa apagada</option>}
        </Selecao>
        {escolhida && <BotaoTocar url={escolhida.arquivo_url} rotulo={escolhida.titulo} className="h-8 w-8" />}
      </div>
      {escolhida?.risco && <p className="mt-1 flex items-center gap-1.5 text-[12px] text-texto3"><SeloRisco curto />música do YouTube</p>}
    </div>
  )
}

/** Selo no cartão do corte quando ele usa música própria. */
export function SeloMusicaCorte({ valor, canal }: { valor?: EscolhaMusicaCorte; canal?: string }) {
  const { dados } = useBiblioteca(canal)
  if (!valor || valor.modo === 'lote') return null
  if (valor.modo === 'nenhuma') return <Selo icone={Music2} titulo="Este corte sai sem música">Sem música</Selo>
  const f = dados?.faixas.find((x) => x.id === valor.faixa)
  return <Selo icone={Music2} cor={f?.risco ? 'amarelo' : 'cinza'} titulo={f ? `${f.titulo}${f.risco ? ` · ${TEXTO_RISCO}` : ''}` : 'Música própria'}>
    {f?.risco ? 'Música · risco' : 'Música própria'}
  </Selo>
}

// ------------------------------------------------------------------ "Baixar o áudio (MP3)" (D6)
/** Tira o MP3 do vídeo pronto (ou do original) para a pasta dados\musicas\audios do app, no D: (nunca na pasta
 *  Downloads do Windows, que fica no C:). */
export function BotaoMp3({ lote, item, video, tam = 'md' }: { lote: string; item?: string; video?: string; tam?: 'sm' | 'md' }) {
  const toast = useToast()
  const [fazendo, setFazendo] = useState(false)
  async function extrair() {
    setFazendo(true)
    try {
      const r = await apiMusica.extrairAudio({ lote, ...(item ? { item_id: item } : {}), ...(video ? { video } : {}) })
      toast.ok(`Áudio salvo: ${r.nome} (pasta dados\\musicas\\audios do app).`)
      try { await apiMusica.abrirPasta('audios') } catch { /* sem Explorador (demonstração): o aviso já diz onde ficou */ }
    } catch (e) {
      toast.erro(e)
    } finally {
      setFazendo(false)
    }
  }
  return (
    <Botao variante="fantasma" tam={tam} icone={FileAudio} carregando={fazendo} onClick={extrair}
      title="Salva só o som deste vídeo em MP3 na pasta de áudios do app e abre a pasta">
      Áudio MP3
    </Botao>
  )
}
